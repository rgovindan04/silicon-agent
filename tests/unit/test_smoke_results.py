"""Keep false passes and infrastructure failures out of the mutation score."""

import json
import subprocess
from dataclasses import asdict
from pathlib import Path
from unittest.mock import patch

import pytest

from designs.fifo.tb.scoreboard import EXPECTED, STIMULUS, Scoreboard
from scripts.mutation_smoke import detected, mutate
from scripts.run_smoke import CONFIG, run
from scripts.smoke_results import ResultError, read_results

XML = """<testsuites><testsuite tests="1">
<testcase name="smoke" classname="test_fifo"><properties>
<property name="random_seed" value="42"/></properties>{failure}</testcase>
</testsuite></testsuites>"""


def write_trace(directory: Path, *, faulty: bool) -> None:
    board = Scoreboard()
    failure = ""
    for i, inputs in enumerate(STIMULUS):
        actual = asdict(EXPECTED[i])
        if faulty and i == 2:
            actual["count"] = 2
        if board.check(5 + i * 10, inputs, EXPECTED[i], actual):
            failure = '<failure message="FIFO_MISMATCH cycle 3: count"/>'
            break
    (directory / "results.xml").write_text(XML.format(failure=failure))
    (directory / "evidence.json").write_text(json.dumps({"history": board.history}))


@pytest.mark.parametrize("faulty", [False, True])
def test_consistent_reports(tmp_path: Path, faulty: bool) -> None:
    write_trace(tmp_path, faulty=faulty)
    failed, history = read_results(tmp_path, "test_fifo", 42)
    assert failed is faulty
    assert len(history) == (3 if faulty else 5)


@pytest.mark.parametrize(
    ("xml", "status"),
    [
        (None, "missing_results"),
        ("<testsuite>", "malformed_results"),
        ("<testsuite/>", "zero_tests"),
        (XML.format(failure="<skipped/>"), "zero_tests"),
        (XML.format(failure="<error/>"), "simulator_failure"),
        (XML.format(failure="<failure/>"), "simulator_failure"),
        (XML.format(failure="").replace('tests="1"', 'errors="1"'), "malformed_results"),
        (XML.format(failure="").replace("42", "43"), "malformed_results"),
        (
            XML.format(failure='<failure message="FIFO_MISMATCH cycle 2: count"/>'),
            "malformed_results",
        ),
        (XML.format(failure=""), "malformed_results"),  # XML pass vs three-cycle failure
    ],
)
def test_invalid_xml(tmp_path: Path, xml: str | None, status: str) -> None:
    write_trace(tmp_path, faulty=True)
    path = tmp_path / "results.xml"
    if xml is None:
        path.unlink()
    else:
        path.write_text(xml)
    with pytest.raises(ResultError) as caught:
        read_results(tmp_path, "test_fifo", 42)
    assert caught.value.status == status


@pytest.mark.parametrize("body", [None, "{", "{}", '{"history":[]}'])
def test_xml_pass_needs_cycle_evidence(tmp_path: Path, body: str | None) -> None:
    (tmp_path / "results.xml").write_text(XML.format(failure=""))
    if body is not None:
        (tmp_path / "evidence.json").write_text(body)
    with pytest.raises(ResultError):
        read_results(tmp_path, "test_fifo", 42)


def test_mutation_isolated_and_requires_unique_target(tmp_path: Path) -> None:
    source = CONFIG.parent / "rtl/sync_fifo.sv"
    original = source.read_bytes()
    copy = mutate(source, tmp_path)
    assert source.read_bytes() == original
    assert copy.parent == tmp_path
    assert copy.read_bytes() == original.replace(b"2'b10:", b"2'b10, 2'b11:")
    with pytest.raises(ValueError):
        mutate(copy, tmp_path)


@pytest.mark.parametrize(
    "change",
    [
        {"cycle": 4},
        {"mismatched_signals": ["full", "count"]},
        {"expected": {"count": 0}},
        {"actual": {"count": 3}},
    ],
)
def test_only_exact_signature_scores(tmp_path: Path, change: dict[str, object]) -> None:
    write_trace(tmp_path, faulty=True)
    _, history = read_results(tmp_path, "test_fifo", 42)
    result = dict(status="functional_mismatch", exit_code=1, first_mismatch=history[-1])
    assert detected(result)
    assert not detected({**result, "status": "timeout", "exit_code": 2})
    assert not detected({"status": "passed", "exit_code": 0})
    assert not detected({**result, "first_mismatch": {**history[-1], **change}})


@pytest.mark.parametrize(
    ("stage", "error", "status"),
    [
        ("compile", subprocess.CalledProcessError(1, "iverilog"), "compilation_error"),
        ("simulate", subprocess.CalledProcessError(1, "vvp"), "simulator_failure"),
        ("simulate", subprocess.TimeoutExpired("vvp", 1), "timeout"),
    ],
)
def test_external_errors_are_infrastructure(
    tmp_path: Path, stage: str, error: Exception, status: str
) -> None:
    with (
        patch("scripts.fifo_runner.tool_version", return_value="test"),
        patch("scripts.fifo_runner.icarus_bridge", return_value=("plugin", {})),
        patch(
            "scripts.fifo_runner.subprocess.run",
            side_effect=[error] if stage == "compile" else [None, error],
        ),
    ):
        result = run(reports=tmp_path)
    assert result["exit_code"] == 2 and result["status"] == status
    assert not detected(result)


def test_configuration_error_is_reported(tmp_path: Path) -> None:
    result = run(tmp_path / "absent.yaml", tmp_path)
    assert result["exit_code"] == 2 and result["status"] == "configuration_error"
    assert (Path(result["report_dir"]) / "result.json").is_file()
