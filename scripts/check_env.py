"""Report local development dependencies without importing the framework."""

import platform
import subprocess
import sys
from importlib.metadata import PackageNotFoundError, version


def tool_version(command: str, flag: str) -> str | None:
    try:
        output = subprocess.check_output(
            [command, flag], stderr=subprocess.STDOUT, text=True, timeout=10
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return output.strip().splitlines()[0] if output.strip() else None


def main() -> int:
    missing = []
    print(f"{'Dependency':<16} {'Need':<10} Version")
    print("-" * 65)

    def report(name: str, value: str | None, *, optional: bool = False) -> None:
        if not value and not optional:
            missing.append(name)
        need = "optional" if optional else "required"
        print(f"{name:<16} {need:<10} {value or 'missing or unusable'}")

    report("Python >=3.11", platform.python_version() if sys.version_info >= (3, 11) else None)
    for package in (
        "siliconagent",
        "cocotb",
        "PyYAML",
        "pytest",
        "ruff",
        "mypy",
        "types-PyYAML",
    ):
        try:
            report(package, version(package))
        except PackageNotFoundError:
            report(package, None)

    for name in ("git", "uv", "make", "iverilog", "vvp", "verilator", "surfer", "gtkwave"):
        flag = "-V" if name in {"iverilog", "vvp", "gtkwave"} else "--version"
        value = tool_version(name, flag)
        if name == "make" and value and "GNU Make" not in value:
            value = None
        report(name, value, optional=name in {"gtkwave", "surfer"})

    if missing:
        print("Check installation or PATH for " + ", ".join(missing), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
