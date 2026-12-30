"""Require agreement between cocotb's XML verdict and cycle-level evidence."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from designs.fifo.tb.scoreboard import EXPECTED, STIMULUS
from siliconagent.verification.results import ResultError as ResultError
from siliconagent.verification.results import check_outputs, xml_verdicts


def read_results(directory: Path, module: str, seed: int) -> tuple[bool, list[dict[str, Any]]]:
    """Validate every completed edge, including the prefix before any failure."""
    try:
        failure = xml_verdicts(directory / "results.xml", module, seed, ["smoke"])["smoke"]
        failed = failure is not None
        history = json.loads((directory / "evidence.json").read_text())["history"]
        if not isinstance(history, list) or not 1 <= len(history) <= len(STIMULUS):
            raise ValueError("Missing or invalid cycle history")
        if not failed and len(history) != len(STIMULUS):
            raise ValueError("Incomplete smoke trace")
        for index, record in enumerate(history):
            expected = asdict(EXPECTED[index])
            if (
                record["cycle"] != index + 1
                or record["time_ns"] != 5 + index * 10
                or record["inputs"] != STIMULUS[index]
            ):
                raise ValueError(f"Invalid evidence at cycle {index + 1}")
            check_outputs(record, expected, failed and index == len(history) - 1)
        if failed:
            signals = ", ".join(history[-1]["mismatched_signals"])
            if failure != f"FIFO_MISMATCH cycle {len(history)}: {signals}":
                raise ValueError("XML failure disagrees with first divergence")
        return failed, history
    except FileNotFoundError as exc:
        raise ResultError("missing_results", str(exc)) from exc
    except (ElementTree.ParseError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise ResultError("malformed_results", str(exc)) from exc
