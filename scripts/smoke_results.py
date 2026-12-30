"""Require agreement between cocotb's XML verdict and cycle-level evidence."""

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

from designs.fifo.tb.scoreboard import EXPECTED, STIMULUS


class ResultError(Exception):
    def __init__(self, status: str, message: str) -> None:
        self.status = status
        super().__init__(message)


def xml_failure(path: Path, module: str, seed: int) -> str | None:
    root = ElementTree.parse(path).getroot()
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("Expected a cocotb test suite")
    suites = root.findall("testsuite") if root.tag == "testsuites" else [root]
    cases = root.findall(".//testcase")
    if not cases or (len(cases) == 1 and cases[0].find("skipped") is not None):
        raise ResultError("zero_tests", "No smoke test executed")
    if (
        len(suites) != 1
        or suites[0].findall("testcase") != cases
        or len(cases) != 1
        or cases[0].get("name") != "smoke"
        or cases[0].get("classname") != module
    ):
        raise ValueError("Expected exactly one configured smoke test")
    seed_node = cases[0].find("./properties/property[@name='random_seed']")
    if seed_node is None or seed_node.get("value") != str(seed):
        raise ValueError("Unexpected or missing simulation seed")
    failures = cases[0].findall("failure")
    if root.findall(".//error") or root.findall(".//skipped"):
        raise ResultError("simulator_failure", "cocotb reported a test error or skip")
    if len(failures) > 1 or root.findall(".//failure") != failures:
        raise ValueError("Unexpected failure elements")
    totals = dict(tests=1, failures=len(failures), errors=0, skipped=0)
    for suite in root.iter():
        if suite.tag in {"testsuite", "testsuites"}:
            for key, count in totals.items():
                if suite.get(key, str(count)) != str(count):
                    raise ValueError(f"Contradictory XML total for {key}")
    if failures and "FIFO_MISMATCH" not in failures[0].get("message", ""):
        raise ResultError("simulator_failure", "Test failed outside the RTL scoreboard")
    return failures[0].get("message") if failures else None


def read_results(directory: Path, module: str, seed: int) -> tuple[bool, list[dict[str, Any]]]:
    """Validate every completed edge, including the prefix before any failure."""
    try:
        failure = xml_failure(directory / "results.xml", module, seed)
        failed = failure is not None
        history = json.loads((directory / "evidence.json").read_text())["history"]
        if not isinstance(history, list) or not 1 <= len(history) <= len(STIMULUS):
            raise ValueError("Missing or invalid cycle history")
        if not failed and len(history) != len(STIMULUS):
            raise ValueError("Incomplete smoke trace")
        for index, record in enumerate(history):
            expected = asdict(EXPECTED[index])
            actual = record["actual"]
            if (
                record["cycle"] != index + 1
                or record["time_ns"] != 5 + index * 10
                or record["inputs"] != STIMULUS[index]
                or record["expected"] != expected
                or not isinstance(actual, dict)
                or actual.keys() != expected.keys()
            ):
                raise ValueError(f"Invalid evidence at cycle {index + 1}")
            for value in actual.values():
                if type(value) in (bool, int):
                    continue
                if not isinstance(value, str) or not (
                    set(value.lower()) <= set("01xz") and set(value.lower()) & set("xz")
                ):
                    raise ValueError("Invalid sampled signal")
            differences = {name for name in expected if expected[name] != actual[name]}
            if (
                not isinstance(record["mismatched_signals"], list)
                or len(record["mismatched_signals"]) != len(differences)
                or set(record["mismatched_signals"]) != differences
                or bool(differences) != (failed and index == len(history) - 1)
            ):
                raise ValueError("First divergence disagrees with test verdict")
        if failed:
            signals = ", ".join(history[-1]["mismatched_signals"])
            if failure != f"FIFO_MISMATCH cycle {len(history)}: {signals}":
                raise ValueError("XML failure disagrees with first divergence")
        return failed, history
    except FileNotFoundError as exc:
        raise ResultError("missing_results", str(exc)) from exc
    except (ElementTree.ParseError, ValueError, KeyError, TypeError, IndexError) as exc:
        raise ResultError("malformed_results", str(exc)) from exc
