"""Drive the synchronous FIFO smoke trace and capture settled outputs."""

import json
import os
from pathlib import Path
from typing import cast

import cocotb
from cocotb.clock import Clock
from cocotb.handle import HierarchyObject, LogicObject
from cocotb.simtime import get_sim_time
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge

from designs.fifo.tb.model import FifoModel
from designs.fifo.tb.scoreboard import EXPECTED, STIMULUS, Inputs, Scoreboard


def drive(dut: HierarchyObject, inputs: Inputs) -> None:
    for name, value in inputs.items():
        getattr(dut, name).value = value


def sample(dut: HierarchyObject) -> dict[str, int | str]:
    """Preserve X/Z bit patterns as evidence instead of coercing them to integers."""
    outputs: dict[str, int | str] = {}
    for name in ("rd_data", "count", "empty", "full"):
        value = getattr(dut, name).value
        outputs[name] = int(value) if value.is_resolvable else str(value)
    return outputs


@cocotb.test()
async def smoke(dut: HierarchyObject) -> None:
    params = json.loads(os.environ["FIFO_PARAMETERS"])
    # Check the elaborated values even when the trace never reaches full.
    for name, value in params.items():
        if int(getattr(dut, name).value) != value:
            raise RuntimeError(f"Elaborated {name} differs from configuration")
    model = FifoModel(data_width=params["DATA_WIDTH"], depth=params["DEPTH"])
    scoreboard = Scoreboard()
    evidence = Path(os.environ["FIFO_EVIDENCE"])

    # The first rising edge samples reset. All later drives occur on falling edges.
    clk = cast(LogicObject, dut.clk)
    clk.value = 0
    clock = Clock(clk, 10, unit="ns")
    clock.start(start_high=False)
    for cycle, (inputs, specified) in enumerate(zip(STIMULUS, EXPECTED, strict=True), 1):
        if cycle > 1:
            await FallingEdge(clk)
        drive(dut, inputs)
        await RisingEdge(clk)
        await ReadOnly()  # Both nonblocking assignments and flag logic have settled.

        expected = model.step(**inputs)
        if expected != specified:
            raise RuntimeError(f"Cycle {cycle}: model {expected} disagrees with {specified}")
        mismatches = scoreboard.check(get_sim_time("ns"), inputs, expected, sample(dut))
        if mismatches:
            break

    evidence.write_text(json.dumps({"history": scoreboard.history}, indent=2) + "\n")
    if mismatches:
        raise AssertionError(f"FIFO_MISMATCH cycle {cycle}: {', '.join(mismatches)}")
