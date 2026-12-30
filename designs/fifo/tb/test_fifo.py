"""Drive the synchronous FIFO traces and capture settled outputs."""

import json
import os
from collections.abc import Sequence
from contextlib import nullcontext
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


async def exercise(dut: HierarchyObject, name: str, vectors: Sequence[Inputs]) -> None:
    params = json.loads(os.environ["FIFO_PARAMETERS"])
    # Check the elaborated values even when the trace never reaches full.
    for param, value in params.items():
        if int(getattr(dut, param).value) != value:
            raise RuntimeError(f"Elaborated {param} differs from configuration")
    model = FifoModel(data_width=params["DATA_WIDTH"], depth=params["DEPTH"])
    scoreboard = Scoreboard()
    evidence = Path(os.environ["FIFO_EVIDENCE"])

    # The first rising edge samples reset. All later drives occur on falling edges.
    clk = cast(LogicObject, dut.clk)
    clk.value = 0
    clock = Clock(clk, 10, unit="ns")
    clock.start(start_high=False)
    with evidence.open("a") if name != "smoke" else nullcontext() as stream:
        for cycle, inputs in enumerate(vectors, 1):
            if cycle > 1:
                await FallingEdge(clk)
            drive(dut, inputs)
            await RisingEdge(clk)
            await ReadOnly()  # Both nonblocking assignments and flag logic have settled.

            expected = model.step(**inputs)
            if name == "smoke" and expected != (specified := EXPECTED[cycle - 1]):
                raise RuntimeError(
                    f"Cycle {cycle}: model {expected} disagrees with {specified}"
                )
            mismatches = scoreboard.check(get_sim_time("ns"), inputs, expected, sample(dut))
            if stream is not None:
                # Stream full records to disk, retaining only the recent window in memory.
                stream.write(json.dumps({"test": name, **scoreboard.history[-1]}) + "\n")
            if mismatches:
                break

    if name == "smoke":
        evidence.write_text(json.dumps({"history": scoreboard.history}, indent=2) + "\n")
    if mismatches:
        raise AssertionError(f"FIFO_MISMATCH cycle {cycle}: {', '.join(mismatches)}")


def register(name: str, vectors: Sequence[Inputs]) -> None:
    """One cocotb test per selected case, with a new clock, reset and model."""

    async def run_case(dut: HierarchyObject) -> None:
        await exercise(dut, name, vectors)

    globals()[name] = cocotb.test(name=name)(run_case)


if os.environ.get("FIFO_SUITE") == "directed":
    from designs.fifo.tb.directed import directed_cases

    settings = json.loads(os.environ["FIFO_PARAMETERS"])
    cases = directed_cases(settings["DATA_WIDTH"], settings["DEPTH"])
    for case in json.loads(os.environ["FIFO_TESTS"]):
        register(case, cases[case])
else:
    register("smoke", STIMULUS)
