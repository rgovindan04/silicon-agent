"""Validate the exact requested cocotb test inventory and sampled outputs."""

from pathlib import Path
from typing import Any
from xml.etree import ElementTree


class ResultError(Exception):
    def __init__(self, status: str, message: str) -> None:
        self.status = status
        super().__init__(message)


def xml_verdicts(path: Path, module: str, seed: int, names: list[str]) -> dict[str, str | None]:
    root = ElementTree.parse(path).getroot()
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("Expected a cocotb test suite")
    suites = root.findall("testsuite") if root.tag == "testsuites" else [root]
    cases = root.findall(".//testcase")
    if not cases or all(case.find("skipped") is not None for case in cases):
        raise ResultError("zero_tests", "No tests executed")
    if (
        len(suites) != 1
        or suites[0].findall("testcase") != cases
        or len(names) != len(set(names))
        or [c.get("name") for c in cases] != names
    ):
        raise ValueError("Missing, duplicate or unexpected tests")
    if root.findall(".//error") or root.findall(".//skipped"):
        raise ResultError("simulator_failure", "cocotb reported a test error or skip")
    verdicts: dict[str, str | None] = {}
    for case, name in zip(cases, names, strict=True):
        seeds = case.findall("./properties/property[@name='random_seed']")
        if case.get("classname") != module or [node.get("value") for node in seeds] != [
            str(seed)
        ]:
            raise ValueError(f"Wrong module or seed for {name}")
        failures = case.findall("failure")
        if len(failures) > 1:
            raise ValueError("Unexpected failure elements")
        message = failures[0].get("message", "") if failures else None
        if message is not None and not message.startswith("FIFO_MISMATCH "):
            raise ResultError("simulator_failure", f"{name} failed outside the RTL scoreboard")
        verdicts[name] = message
    failed = sum(v is not None for v in verdicts.values())
    if len(root.findall(".//failure")) != failed:
        raise ValueError("Unexpected failure outside test")
    totals = dict(tests=len(names), failures=failed, errors=0, skipped=0)
    for suite in root.iter():
        if suite.tag in {"testsuite", "testsuites"}:
            for key, count in totals.items():
                if suite.get(key, str(count)) != str(count):
                    raise ValueError(f"Contradictory XML total for {key}")
    return verdicts


def check_outputs(record: dict[str, Any], expected: dict[str, Any], failed: bool) -> None:
    actual = record["actual"]
    if (
        record["expected"] != expected
        or not isinstance(actual, dict)
        or actual.keys() != expected.keys()
    ):
        raise ValueError("Invalid signal evidence")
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
        or bool(differences) != failed
    ):
        raise ValueError("First divergence disagrees with test verdict")
