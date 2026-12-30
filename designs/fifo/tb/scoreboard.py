"""Smoke vectors from spec.md and a simulator-independent FIFO checker."""

from dataclasses import asdict
from typing import TypedDict

from designs.fifo.tb.model import FifoOutputs


class Inputs(TypedDict):
    rst_n: bool
    wr_en: bool
    rd_en: bool
    wr_data: int


# Drive zero for ignored data so even inactive inputs are known.
STIMULUS = (
    Inputs(rst_n=False, wr_en=False, rd_en=False, wr_data=0),
    Inputs(rst_n=True, wr_en=True, rd_en=True, wr_data=0xA5),
    Inputs(rst_n=True, wr_en=True, rd_en=True, wr_data=0x3C),
    Inputs(rst_n=True, wr_en=False, rd_en=True, wr_data=0),
    Inputs(rst_n=True, wr_en=False, rd_en=True, wr_data=0),
)

EXPECTED = (
    FifoOutputs(0, 0, True, False),
    FifoOutputs(0, 1, False, False),
    FifoOutputs(0xA5, 1, False, False),
    FifoOutputs(0x3C, 0, True, False),
    FifoOutputs(0x3C, 0, True, False),
)


class Observation(TypedDict):
    cycle: int
    time_ns: float
    inputs: Inputs
    expected: dict[str, int]
    actual: dict[str, int | str]
    mismatched_signals: list[str]


class Scoreboard:
    """Freeze on the first divergence, retaining a bounded diagnostic window."""

    def __init__(self) -> None:
        self.history: list[Observation] = []
        self.cycle = 0

    def check(
        self,
        time_ns: float,
        inputs: Inputs,
        expected: FifoOutputs,
        actual: dict[str, int | str],
    ) -> list[str]:
        if self.history and self.history[-1]["mismatched_signals"]:
            raise RuntimeError("Cannot sample after the first mismatch")
        outputs = asdict(expected)
        mismatches = [name for name, value in outputs.items() if actual[name] != value]
        self.cycle += 1
        self.history.append(
            Observation(
                cycle=self.cycle,
                time_ns=time_ns,
                inputs=inputs.copy(),
                expected=outputs,
                actual=actual.copy(),
                mismatched_signals=mismatches,
            )
        )
        del self.history[:-16]
        return mismatches
