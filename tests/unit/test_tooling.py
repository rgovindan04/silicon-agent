"""Guard against false passes in the environment checks."""

from pathlib import Path

import pytest

from scripts import check_env
from scripts.check_toolchain import confirm_pass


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
