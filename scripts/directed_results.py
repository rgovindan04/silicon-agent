"""Replay deterministic stimulus against streamed, settled FIFO observations."""

import json
from collections import deque
from dataclasses import asdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from designs.fifo.tb.coverage import Coverage
from designs.fifo.tb.model import FifoModel, FifoOutputs
from designs.fifo.tb.scoreboard import Inputs
from scripts.fifo_config import FifoConfig
from siliconagent.verification.results import ResultError, check_outputs, xml_verdicts


def read_directed(
    cfg: FifoConfig, report: Path, cases: dict[str, list[Inputs]], result: dict[str, Any]
) -> None:
    """Commit a verdict only after XML, planned inputs and all records agree."""
    width, depth = cfg.parameters["DATA_WIDTH"], cfg.parameters["DEPTH"]
    coverage = Coverage(width, depth)
    outcomes: dict[str, Any] = {}
    failed = 0
    previous_ps = -1
    try:
        verdicts = xml_verdicts(report / "results.xml", cfg.test_module, cfg.seed, list(cases))
        # cocotb leaves a simulator precision step between independent tests.
        # Bind each local clock to its XML interval rather than a global cycle index.
        xml = ElementTree.parse(report / "results.xml")
        intervals = {}
        for case in xml.findall(".//testcase"):
            props = {
                p.get("name"): p.attrib["value"] for p in case.findall("./properties/property")
            }
            if props["sim_time_unit"] != "ns":
                raise ValueError("Expected nanosecond XML timing")
            intervals[case.attrib["name"]] = (
                round(float(props["sim_time_start"]) * 1000),
                round(float(props["sim_time_stop"]) * 1000),
            )
        with (report / "cycles.jsonl").open() as stream:
            for name, vectors in cases.items():
                start_ps, stop_ps = intervals[name]
                if start_ps <= previous_ps or not vectors or vectors[0]["rst_n"]:
                    raise ValueError(f"Missing isolated reset for {name}")
                model = FifoModel(width, depth)
                coverage.begin_test()
                recent: deque[dict[str, Any]] = deque(maxlen=16)
                info: dict[str, Any] = {"status": "passed"}
                outcomes[name] = info
                for cycle, inputs in enumerate(vectors, 1):
                    row = json.loads(stream.readline())
                    tick = round(row["time_ns"] * 1000)
                    if (
                        row["test"] != name
                        or row["cycle"] != cycle
                        or row["inputs"] != inputs
                        or tick != start_ps + 5000 + (cycle - 1) * 10000
                        or (previous_ps == -1 and tick != 5000)
                    ):
                        raise ValueError(f"Unexpected edge for {name} cycle {cycle}")
                    previous_ps = tick
                    recent.append(row)
                    info["cycles"] = cycle
                    mismatches = row["mismatched_signals"]
                    check_outputs(row, asdict(model.step(**inputs)), bool(mismatches))
                    if mismatches:
                        if (
                            verdicts[name]
                            != f"FIFO_MISMATCH cycle {cycle}: {', '.join(mismatches)}"
                        ):
                            raise ValueError(f"XML disagrees with {name} failure")
                        info.update(
                            status="functional_mismatch",
                            first_mismatch=row,
                            history=list(recent),
                        )
                        result.setdefault("first_mismatch", row)
                        failed += 1
                        break
                    coverage.sample(inputs, FifoOutputs(**row["actual"]))
                else:
                    if verdicts[name] is not None:
                        raise ValueError(f"Missing failure evidence for {name}")
                if previous_ps != stop_ps:
                    raise ValueError(f"Wrong final edge for {name}")
                info["start_ns"] = start_ps / 1000
                info["stop_ns"] = stop_ps / 1000
            if stream.read(1):
                raise ValueError("Extra transactions after final case")
    except FileNotFoundError as exc:
        raise ResultError("missing_results", str(exc)) from exc
    except (ElementTree.ParseError, KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ResultError("malformed_results", str(exc)) from exc
    summary = coverage.summary()
    status = "passed"
    if failed:
        status = "functional_mismatch"
    elif result["coverage_required"] and summary["uncovered"]:
        status = "coverage_gap"
    result.update(
        status=status,
        exit_code=int(status != "passed"),
        outcomes=outcomes,
        cycles=sum(t["cycles"] for t in outcomes.values()),
        tests={"total": len(cases), "failed": failed, "passed": len(cases) - failed},
        coverage=summary,
    )
