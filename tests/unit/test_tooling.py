"""Guard against false passes in the environment checks."""

from pathlib import Path
from xml.etree import ElementTree

import pytest

from scripts import check_env
from scripts.check_toolchain import confirm_pass


@pytest.mark.parametrize("counts", ["", 'tests="1" failures="0" errors="0" skipped="0"'])
def test_passing_probe(tmp_path: Path, counts: str) -> None:
    report = tmp_path / "results.xml"
    report.write_text(
        f'<testsuites><testsuite {counts}><testcase name="invert"/></testsuite></testsuites>'
    )
    confirm_pass(report)


def test_missing_report(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        confirm_pass(tmp_path / "results.xml")


def test_malformed_report(tmp_path: Path) -> None:
    report = tmp_path / "results.xml"
    report.write_text("<testsuite>")
    with pytest.raises(ElementTree.ParseError):
        confirm_pass(report)


@pytest.mark.parametrize("names", [("other",), ("invert", "other"), ("invert", "invert")])
def test_unexpected_cases(tmp_path: Path, names: tuple[str, ...]) -> None:
    report = tmp_path / "results.xml"
    cases = "".join(f'<testcase name="{name}"/>' for name in names)
    report.write_text(f"<testsuite>{cases}</testsuite>")
    with pytest.raises(RuntimeError):
        confirm_pass(report)


@pytest.mark.parametrize("level", ["testsuite", "testsuites"])
@pytest.mark.parametrize(
    "counts", ['failures="1"', 'errors="2"', 'skipped="1"', 'tests="0"', 'errors="unknown"']
)
def test_contradictory_counts(tmp_path: Path, level: str, counts: str) -> None:
    report = tmp_path / "results.xml"
    suite = '<testsuite><testcase name="invert"/></testsuite>'
    xml = f"<testsuites>{suite}</testsuites>"
    report.write_text(xml.replace(f"<{level}>", f"<{level} {counts}>"))
    with pytest.raises(RuntimeError):
        confirm_pass(report)


@pytest.mark.parametrize("result", ["failure", "skipped", "error"])
def test_unsuccessful_probe(tmp_path: Path, result: str) -> None:
    report = tmp_path / "results.xml"
    report.write_text(f'<testsuite><testcase name="invert"><{result}/></testcase></testsuite>')
    with pytest.raises(RuntimeError):
        confirm_pass(report)


def test_no_executed_tests(tmp_path: Path) -> None:
    report = tmp_path / "results.xml"
    report.write_text("<testsuite/>")
    with pytest.raises(RuntimeError):
        confirm_pass(report)


@pytest.mark.parametrize(("missing", "status"), [("gtkwave", 0), ("vvp", 1)])
def test_missing_tool(monkeypatch: pytest.MonkeyPatch, missing: str, status: int) -> None:
    def version(command: str, flag: str) -> str | None:
        return None if command == missing else "GNU Make" if command == "make" else "1.0"

    monkeypatch.setattr(check_env, "tool_version", version)
    assert check_env.main() == status
