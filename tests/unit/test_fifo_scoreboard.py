"""Exercise first-divergence handling without a simulator."""

from dataclasses import asdict

import pytest

from designs.fifo.tb.model import FifoOutputs
from designs.fifo.tb.scoreboard import EXPECTED, STIMULUS, Scoreboard


def test_first_divergence_preserves_history() -> None:
    board = Scoreboard()
    for i in range(2):
        assert board.check(5 + 10 * i, STIMULUS[i], EXPECTED[i], asdict(EXPECTED[i])) == []
    actual = asdict(EXPECTED[2])
    actual["count"] = 2
    assert board.check(25, STIMULUS[2], EXPECTED[2], actual) == ["count"]
    actual["count"] = 3
    with pytest.raises(RuntimeError, match="first mismatch"):
        board.check(35, STIMULUS[3], EXPECTED[3], actual)
    assert [record["inputs"] for record in board.history] == list(STIMULUS[:3])
    divergence = board.history[-1]
    assert divergence["cycle"] == 3
    assert divergence["time_ns"] == 25
    assert divergence["expected"]["count"] == 1
    assert divergence["actual"]["count"] == 2
    assert divergence["mismatched_signals"] == ["count"]


def test_multiple_differences_and_unresolved_bits() -> None:
    board = Scoreboard()
    expected = FifoOutputs(42, 2, False, True)
    actual: dict[str, int | str] = {"rd_data": "001X1010", "count": 2, "empty": 1, "full": "Z"}
    assert board.check(15, STIMULUS[1], expected, actual) == ["rd_data", "empty", "full"]
    assert board.history[0]["actual"]["full"] == "Z"
