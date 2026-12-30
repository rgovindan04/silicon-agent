"""Functional coverage checks independent of the simulator."""

import pytest

from designs.fifo.tb.coverage import Coverage
from designs.fifo.tb.directed import directed_cases
from designs.fifo.tb.model import FifoModel, FifoOutputs
from designs.fifo.tb.scoreboard import Inputs

RESET = Inputs(rst_n=False, wr_en=False, rd_en=False, wr_data=0)
WRITE = Inputs(rst_n=True, wr_en=True, rd_en=False, wr_data=1)
READ = Inputs(rst_n=True, wr_en=False, rd_en=True, wr_data=0)
BOTH = Inputs(rst_n=True, wr_en=True, rd_en=True, wr_data=0)


def test_reset_crosses_and_transitions() -> None:
    coverage = Coverage(1, 2)
    with pytest.raises(ValueError, match="reset"):
        coverage.sample(WRITE, FifoOutputs(0, 1, False, False))
    empty = FifoOutputs(0, 0, True, False)
    one = FifoOutputs(0, 1, False, False)
    full = FifoOutputs(0, 2, False, True)
    coverage.sample(RESET, empty)
    coverage.sample(BOTH, one)
    coverage.sample(BOTH, one)
    coverage.sample(WRITE, full)
    coverage.sample(BOTH, one)
    coverage.sample(WRITE, full)
    coverage.sample(RESET, empty)
    counts = coverage.summary()["counts"]
    assert counts["reset.empty"] == 0
    assert counts["reset.full"] == 1
    assert counts["cross.empty.both"] == counts["cross.full.both"] == 1
    assert counts["cross.one.write"] == 2
    assert counts["request.both"] == 3
    assert counts["accepted.write"] == 3
    assert counts["accepted.both"] == counts["accepted.read"] == 1
    assert counts["boundary.overflow"] == counts["boundary.underflow"] == 1
    assert counts["transition.enter_full"] == 2
    assert counts["transition.leave_full"] == 1
    assert counts["transition.enter_empty"] == 0


def test_traversal_counters_restart_on_reset_and_between_tests() -> None:
    coverage = Coverage(1, 2)
    fifo = FifoModel(1, 2)
    for _ in range(2):
        coverage.begin_test()
        for edge in [RESET, WRITE, BOTH, BOTH, READ] * 2:
            coverage.sample(edge, fifo.step(**edge))
    counts = coverage.summary()["counts"]
    assert counts["accepted.both"] == 8
    assert counts["inferred.write_twice"] == counts["inferred.read_twice"] == 0
    assert counts["inferred.both_twice"] == 0
    for edge in [RESET, WRITE, BOTH, BOTH, BOTH, BOTH, READ]:
        coverage.sample(edge, fifo.step(**edge))
    counts = coverage.summary()["counts"]
    assert counts["inferred.write_twice"] == counts["inferred.read_twice"] == 1
    assert counts["inferred.both_twice"] == 1


@pytest.mark.parametrize(("depth", "total"), [(2, 38), (3, 43), (4, 48), (16, 48)])
def test_mandatory_bins_and_exclusions(depth: int, total: int) -> None:
    coverage = Coverage(8, depth)
    initial = coverage.summary()
    assert initial["applicable"] == total == len(initial["uncovered"])
    assert initial["hit"] == initial["percentage"] == 0
    assert len(initial["exclusions"]) == 48 - total
    assert ("cross.partial.read" in initial["exclusions"]) == (depth < 4)
    assert ("cross.near_full.write" in initial["exclusions"]) == (depth == 2)
    assert set(initial["counts"]).isdisjoint(initial["exclusions"])

    for trace in directed_cases(8, depth).values():
        coverage.begin_test()
        fifo = FifoModel(8, depth)
        for edge in trace:
            coverage.sample(edge, fifo.step(**edge))
    summary = coverage.summary()
    assert summary["uncovered"] == []
    assert summary["percentage"] == 100
    assert summary["hit"] == total


def test_partial_progress_uses_applicable_denominator() -> None:
    coverage = Coverage(1, 2)
    coverage.sample(RESET, FifoOutputs(0, 0, True, False))
    coverage.sample(WRITE, FifoOutputs(0, 1, False, False))
    result = coverage.summary()
    # One occupancy, request, cross, acceptance and transition bin.
    assert result["hit"] == 5
    assert result["percentage"] == 13.16
    assert len(result["uncovered"]) == 33
