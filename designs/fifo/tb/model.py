"""Cycle-accurate reference for the synchronous FIFO contract in ../spec.md."""

from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class FifoOutputs:
    """Expected output values after the rising edge has settled."""

    rd_data: int
    count: int
    empty: bool
    full: bool


class FifoModel:
    """Track words in arrival order, independently of RTL storage and pointers.

    The model starts in the reset state. Drive a reset edge before comparing
    against hardware, whose power-up state is unspecified.
    """

    def __init__(self, data_width: int = 8, depth: int = 16) -> None:
        if type(data_width) is not int or data_width < 1:
            raise ValueError("data_width must be an integer >= 1")
        if type(depth) is not int or depth < 2:
            raise ValueError("depth must be an integer >= 2")

        self._depth = depth
        self._mask = (1 << data_width) - 1
        self._words: deque[int] = deque()
        self._rd_data = 0

    def step(
        self, *, rst_n: bool = True, wr_en: bool = False, rd_en: bool = False, wr_data: int = 0
    ) -> FifoOutputs:
        """Sample one edge. Accepted writes capture the low DATA_WIDTH bits."""
        if not rst_n:
            self._words.clear()
            self._rd_data = 0
        else:
            # A read cannot free space for a write on this same edge.
            before = len(self._words)
            if rd_en and before > 0:
                self._rd_data = self._words.popleft()
            if wr_en and before < self._depth:
                self._words.append(wr_data & self._mask)

        count = len(self._words)
        return FifoOutputs(self._rd_data, count, count == 0, count == self._depth)
