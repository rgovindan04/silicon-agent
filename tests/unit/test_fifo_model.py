"""Check the golden model against explicit expectations from the FIFO contract."""

import pytest

from designs.fifo.tb.model import FifoModel, FifoOutputs


def test_contract_smoke_trace() -> None:
    fifo = FifoModel()
    trace = [
        fifo.step(rst_n=False),
        fifo.step(wr_en=True, wr_data=0xA5, rd_en=True),
        fifo.step(wr_en=True, wr_data=0x3C, rd_en=True),
        fifo.step(rd_en=True),
        fifo.step(rd_en=True),
    ]
    assert trace == [
        FifoOutputs(0, 0, True, False),
        FifoOutputs(0, 1, False, False),
        FifoOutputs(0xA5, 1, False, False),
        FifoOutputs(0x3C, 0, True, False),
        FifoOutputs(0x3C, 0, True, False),
    ]


@pytest.mark.parametrize(("width", "depth"), [(8, 16), (8, 3), (16, 2)])
def test_full_capacity_and_order(width: int, depth: int) -> None:
    fifo = FifoModel(data_width=width, depth=depth)
    for word in range(1, depth + 1):
        assert fifo.step(wr_en=True, wr_data=word) == FifoOutputs(0, word, False, word == depth)

    # Neither rejected write may overwrite the oldest word or appear later.
    assert fifo.step(wr_en=True, wr_data=99) == FifoOutputs(0, depth, False, True)
    assert fifo.step(wr_en=True, rd_en=True, wr_data=100) == FifoOutputs(
        1, depth - 1, False, False
    )
    for word in range(2, depth + 1):
        assert fifo.step(rd_en=True) == FifoOutputs(word, depth - word, word == depth, False)
    assert fifo.step() == FifoOutputs(depth, 0, True, False)


def test_reset_overrides_traffic_and_clears_held_output() -> None:
    fifo = FifoModel()
    fifo.step(wr_en=True, wr_data=7)
    assert fifo.step(rd_en=True, wr_en=True, wr_data=8) == FifoOutputs(7, 1, False, False)
    assert fifo.step(rst_n=False, rd_en=True, wr_en=True, wr_data=9) == FifoOutputs(
        0, 0, True, False
    )
    assert fifo.step(rd_en=True) == FifoOutputs(0, 0, True, False)


@pytest.mark.parametrize(
    ("width", "data", "expected"), [(1, 3, 1), (8, 0x1AB, 0xAB), (16, 0xCAFE, 0xCAFE)]
)
def test_write_bus_width(width: int, data: int, expected: int) -> None:
    fifo = FifoModel(data_width=width)
    fifo.step(wr_en=True, wr_data=data)
    assert fifo.step(rd_en=True).rd_data == expected


@pytest.mark.parametrize(("width", "depth"), [(0, 2), (8, 1), (-1, 16), (8, 0)])
def test_invalid_parameters(width: int, depth: int) -> None:
    with pytest.raises(ValueError):
        FifoModel(data_width=width, depth=depth)
