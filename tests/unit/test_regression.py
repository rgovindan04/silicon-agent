"""Negative tests for multi-test evidence and the full-configuration gate."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

import pytest

from designs.fifo.tb.coverage import Coverage
from designs.fifo.tb.directed import directed_cases
from designs.fifo.tb.model import FifoModel
from scripts.directed_results import read_directed
from scripts.fifo_config import load_config
from scripts.fifo_runner import CONFIG
from scripts.regression import MATRIX, aggregate
from siliconagent.verification.results import ResultError, xml_verdicts


def xml(names: list[str], failure: str = "") -> str:
    tests = "".join(
        f'<testcase classname="test_fifo" name="{name}">'
        '<properties><property name="random_seed" value="42"/></properties>'
        f"{failure if i == 1 else ''}</testcase>"
        for i, name in enumerate(names)
    )
    return f'<testsuite tests="{len(names)}">{tests}</testsuite>'


@pytest.mark.parametrize("bad", ["skip", "duplicate", "missing", "extra", "totals", "seed"])
def test_exact_inventory(tmp_path: Path, bad: str) -> None:
    names = ["startup_reset", "simultaneous_empty"]
    text = {
        "skip": xml(names, "<skipped/>"),
        "duplicate": xml(names[:1] * 2),
        "missing": xml(names[:1]),
        "extra": xml(names + ["other"]),
        "totals": xml(names).replace('tests="2"', 'tests="3"'),
        "seed": xml(names).replace("42", "43"),
    }[bad]
    path = tmp_path / "results.xml"
    path.write_text(text)
    with pytest.raises((ValueError, ResultError)):
        xml_verdicts(path, "test_fifo", 42, names)


def test_mixed_verdicts_and_bounded_history(tmp_path: Path) -> None:
    cfg = load_config(CONFIG)
    plan = directed_cases(8, 16)
    cases = {name: plan[name] for name in ("startup_reset", "ordered_reads")}
    failure = '<failure message="FIFO_MISMATCH cycle 20: rd_data"/>'
    root = ElementTree.fromstring(xml(list(cases), failure))
    for node, (start, stop) in zip(
        root.findall("testcase/properties"), [(0, 25), (25.001, 220.001)], strict=True
    ):
        for key, value in (("start", start), ("stop", stop), ("unit", "ns")):
            ElementTree.SubElement(node, "property", name="sim_time_" + key, value=str(value))
    ElementTree.ElementTree(root).write(tmp_path / "results.xml")
    path = tmp_path / "cycles.jsonl"
    with path.open("w") as stream:
        for name, trace in cases.items():
            model = FifoModel()
            for i, tx in enumerate(trace, 1):
                expected = asdict(model.step(**tx))
                actual = expected.copy()
                if i == 20:
                    actual["rd_data"] ^= 1
                record = dict(
                    test=name,
                    inputs=tx,
                    cycle=i,
                    time_ns=(i * 10 - 5) + (25.001 if name == "ordered_reads" else 0),
                    actual=actual,
                    expected=expected,
                    mismatched_signals=["rd_data"] if i == 20 else [],
                )
                stream.write(json.dumps(record) + "\n")
                if i == 20:
                    break
    result: dict[str, Any] = {"coverage_required": True}
    read_directed(cfg, tmp_path, cases, result)
    assert result["exit_code"] == 1 and result["status"] == "functional_mismatch"
    assert result["tests"] == {"total": 2, "failed": 1, "passed": 1}
    assert result["first_mismatch"]["cycle"] == 20
    assert len(result["outcomes"]["ordered_reads"]["history"]) == 16
    path.write_text("\n".join(path.read_text().splitlines()[:-1]))
    with pytest.raises(ResultError, match="Expecting value"):
        read_directed(cfg, tmp_path, cases, {})


def summary(w: int, d: int) -> dict[str, Any]:
    plan = directed_cases(w, d)
    coverage = Coverage(w, d)
    for name in coverage.counts:
        coverage.counts[name] = 1
    return dict(
        parameters={"DATA_WIDTH": w, "DEPTH": d},
        status="passed",
        exit_code=0,
        coverage_required=True,
        coverage=coverage.summary(),
        sources=["same"],
        lint="passed",
        config_sha256="same",
        cycles=sum(map(len, plan.values())),
        tests=dict(total=len(plan), passed=len(plan), failed=0),
        outcomes={
            name: dict(status="passed", cycles=len(trace)) for name, trace in plan.items()
        },
    )


def test_matrix_integrity_and_coverage_gate() -> None:
    runs = [summary(*geometry) for geometry in MATRIX]
    result = aggregate(MATRIX, runs, None)
    assert result["exit_code"] == 0 and result["tests"] == 161
    assert result["coverage"]["hit"] == 311
    assert aggregate(MATRIX, runs[:-1], None)["exit_code"] == 2
    assert aggregate(MATRIX, [runs[1], *runs[1:]], None)["exit_code"] == 2
    runs[0]["coverage"]["counts"]["reset.full"] = 0
    runs[0].update(status="coverage_gap", exit_code=1)
    result = aggregate(MATRIX, runs, None)
    assert result["status"] == "coverage_gap" and result["exit_code"] == 1
    assert result["coverage"]["uncovered"] == ["8x16/reset.full"]
    runs[1].update(status="timeout", exit_code=2)
    result = aggregate(MATRIX, runs, None)
    assert result["exit_code"] == 2 and result["coverage"]["percentage"] is None


def test_inconsistent_summary_cannot_pass() -> None:
    run = summary(8, 3)
    run.update(status="functional_mismatch", exit_code=1)
    assert aggregate(((8, 3),), [run], None)["exit_code"] == 2
    run["outcomes"]["startup_reset"].update(
        status="functional_mismatch", first_mismatch={"cycle": 3}
    )
    run["tests"].update(failed=1, passed=22)
    result = aggregate(((8, 3),), [run], None)
    assert result["exit_code"] == 1 and result["failures"] == ["8x3/startup_reset"]
