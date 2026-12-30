"""Exercise the simulator bridge without reading or writing any design files."""

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

MODULE = """\
`timescale 1ns/1ps
module probe(input logic a, output logic y);
    assign y = ~a;
endmodule
"""

TEST = """\
import cocotb
from cocotb.triggers import Timer

@cocotb.test()
async def invert(dut):
    for bit in (0, 1):
        dut.a.value = bit
        await Timer(1, unit="ns")
        assert int(dut.y.value) == 1 - bit
"""


def confirm_pass(report: Path) -> None:
    root = ElementTree.parse(report).getroot()
    # cocotb can omit totals. When present, they must agree with the single pass.
    for suite in root.iter():
        if suite.tag not in {"testsuites", "testsuite"}:
            continue
        for field, expected in (("tests", 1), ("failures", 0), ("errors", 0), ("skipped", 0)):
            value = suite.get(field)
            if value is not None and (not value.isdecimal() or int(value) != expected):
                raise RuntimeError(f"Unexpected {suite.tag} count: {field}={value!r}")

    cases = root.findall(".//testcase")
    if len(cases) != 1 or cases[0].get("name") != "invert":
        raise RuntimeError("Expected exactly one cocotb test named invert")
    if any(child.tag in {"error", "failure", "skipped"} for child in cases[0]):
        raise RuntimeError("The inverter test failed or was skipped")


def config(*args: str) -> str:
    return subprocess.check_output(
        [sys.executable, "-m", "cocotb_tools.config", *args], text=True, timeout=10
    ).strip()


def icarus_bridge() -> tuple[str, dict[str, str]]:
    """Load cocotb into vvp using the active interpreter and its VPI library."""
    plugin = config("--lib-name-path", "vpi", "icarus")
    env = dict(
        os.environ,
        PYGPI_PYTHON_BIN=sys.executable,
        GPI_USERS=";".join([config("--libpython"), config("--pygpi-entry-point")]),
        TOPLEVEL_LANG="verilog",
    )
    return plugin, env


def main() -> None:
    with TemporaryDirectory(prefix="siliconagent-") as directory:
        work = Path(directory)
        (work / "probe.sv").write_text(MODULE)
        (work / "probe_test.py").write_text(TEST)
        subprocess.run(
            ["iverilog", "-g2012", "-s", "probe", "-o", "probe.vvp", "probe.sv"],
            cwd=work,
            check=True,
            timeout=30,
        )
        subprocess.run(
            ["verilator", "--lint-only", "probe.sv"], cwd=work, check=True, timeout=30
        )
        plugin, env = icarus_bridge()
        env.update(
            PYTHONPATH=str(work),
            COCOTB_TOPLEVEL="probe",
            COCOTB_TEST_MODULES="probe_test",
            COCOTB_RESULTS_FILE=str(work / "results.xml"),
        )
        subprocess.run(
            ["vvp", "-m", plugin, "probe.vvp"], cwd=work, env=env, check=True, timeout=30
        )
        confirm_pass(work / "results.xml")
    print("PASS: Verilator lint and one cocotb test under Icarus/vvp")


if __name__ == "__main__":
    main()
