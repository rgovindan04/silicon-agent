"""Check that the deterministic plan exercises its intended external scenarios."""

from itertools import product

import pytest

from designs.fifo.tb.directed import directed_cases
from designs.fifo.tb.model import FifoModel


@pytest.mark.parametrize(
    ("width", "depth"), [(8, 16), (8, 3), (16, 2), (1, 2), (4, 5), (16, 7), (32, 32)]
)
def test_directed_plan(width: int, depth: int) -> None:
    cases = directed_cases(width, depth)
    assert len(cases) >= 22
    assert cases == directed_cases(width, depth)
    crosses = set()
    resets = set()
    for name, trace in cases.items():
        assert name.isidentifier() and not trace[0]["rst_n"]
        model = FifoModel(width, depth)
        pre = model.step(**trace[0])
        for tx in trace[1:]:
            assert 0 <= tx["wr_data"] < (1 << width)
            if tx["rst_n"]:
                crosses.add((pre.count, tx["wr_en"], tx["rd_en"]))
            else:
                resets.add((pre.count, tx["wr_en"], tx["rd_en"]))
            pre = model.step(**tx)
    assert crosses == set(product(range(depth + 1), (False, True), (False, True)))
    assert {
        (0, False, False),
        (1, False, False),
        (1, True, True),
        (depth, False, False),
    } <= resets


def test_narrow_patterns_repeat_without_aliasing_every_traversal() -> None:
    model = FifoModel(1, 2)
    readback = []
    for tx in directed_cases(1, 2)["alternating_fill_drain"]:
        out = model.step(**tx)
        if tx["rd_en"]:
            readback.append(out.rd_data)
    assert len(readback) >= 6 and set(readback) == {0, 1}
    assert readback[:2] != readback[2:4]


def test_walking_pattern_exercises_each_lane() -> None:
    trace = directed_cases(32, 32)["data_patterns"]
    words = {tx["wr_data"] for tx in trace if tx["wr_en"]}
    assert {1 << bit for bit in range(32)} <= words
    assert {0, 0xFFFFFFFF, 0x55555555, 0xAAAAAAAA} <= words
