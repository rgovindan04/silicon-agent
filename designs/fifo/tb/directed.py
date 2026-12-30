"""Deterministic, reset-first FIFO transactions for any supported geometry."""

from designs.fifo.tb.scoreboard import Inputs


def _edge(write: int | None = None, *, read: bool = False, reset: bool = False) -> Inputs:
    """A zero word is a real write. Only None deasserts wr_en."""
    return Inputs(
        rst_n=not reset,
        wr_en=write is not None,
        rd_en=read,
        wr_data=0 if write is None else write,
    )


def directed_cases(width: int, depth: int) -> dict[str, list[Inputs]]:
    """Build stimulus from parameters alone, with no model or DUT feedback."""
    if width < 1 or depth < 2:
        raise ValueError("FIFO requires width >= 1 and depth >= 2")
    mask = (1 << width) - 1

    def word(i: int) -> int:
        # Break the period-two alias of a simple counter on a one-bit bus.
        if width == 1:
            return (1, 0, 0, 1, 1, 0, 1)[i % 7]
        return (mask - i) & mask

    def writes(n: int, start: int = 0) -> list[Inputs]:
        return [_edge(word(i)) for i in range(start, start + n)]

    def reads(n: int) -> list[Inputs]:
        return [_edge(read=True) for _ in range(n)]

    def both(n: int, start: int) -> list[Inputs]:
        return [_edge(word(i), read=True) for i in range(start, start + n)]

    def fill_drain(rounds: int) -> list[Inputs]:
        trace: list[Inputs] = []
        for i in range(rounds):
            trace.extend(writes(depth, i * depth))
            trace.extend(reads(depth))
        return trace

    # At each nonempty intermediate level, idle and both preserve occupancy.
    # Sweep up with writes, then down with reads. Boundary crosses are checked
    # separately so simultaneous requests cannot disturb the sweep.
    sweep = [_edge()]
    for i in range(depth):
        sweep.append(_edge(word(i)))
        sweep.append(_edge())
        if i + 1 < depth:
            sweep.append(_edge(word(i + 1), read=True))
    sweep.extend(reads(depth))

    # Exercise all data lanes even on shallow FIFOs. Read each batch in order.
    alternating = sum(1 << i for i in range(0, width, 2))
    patterns = [0, mask, alternating, mask ^ alternating]
    for bit in range(width):
        patterns.extend([1 << bit, mask ^ (1 << bit)])
    data_trace: list[Inputs] = []
    for i in range(0, len(patterns), depth):
        batch = patterns[i : i + depth]
        data_trace.extend(_edge(value) for value in batch)
        data_trace.extend(reads(len(batch)))

    # Revisit the boundary after rejected requests. A spurious pointer advance
    # may first be observable on a later legal write or read.
    # DEPTH + 1 rejections expose a one-slot drift even at small depths.
    cases = {
        "startup_reset": [_edge(reset=True), _edge()],
        "reset_during_traffic": writes(2) + reads(1) + [_edge(reset=True)] + fill_drain(1),
        "reset_with_both_requests": [
            _edge(mask),
            _edge(mask, read=True, reset=True),
            _edge(read=True),
            _edge(0),
            _edge(read=True),
        ],
        "reset_while_full": writes(depth) + [_edge(reset=True)] + fill_drain(1),
        "single_write_read": [_edge(mask), _edge(read=True)],
        "ordered_reads": writes(depth) + [_edge()] + reads(depth),
        "fill_exact_capacity": writes(depth) + [_edge()],
        "drain_from_full": fill_drain(1) + [_edge()],
        "rejected_writes_full": writes(depth)
        + [_edge(0) for _ in range(depth + 1)]
        + reads(depth)
        + fill_drain(1),
        "rejected_reads_empty": [_edge(mask)] + reads(depth + 2) + fill_drain(1),
        "simultaneous_empty": [_edge(mask, read=True), _edge(read=True)],
        "simultaneous_partial": [_edge(mask), _edge(0, read=True), _edge(read=True)],
        "simultaneous_full": writes(depth)
        + [_edge(0, read=True)]
        + reads(depth - 1)
        + fill_drain(1),
        "consecutive_simultaneous": writes(1) + both(4, 1) + reads(1),
        "hold_during_idle": [_edge(mask), _edge(read=True), _edge(), _edge(), _edge()],
        "hold_during_writes": [_edge(mask), _edge(read=True)] + writes(depth, 1) + reads(depth),
        # Keep a backlog while the producer repeatedly crosses the last address.
        "write_wraparound": writes(depth - 1)
        + both(3 * depth, depth - 1)
        + writes(1, 4 * depth - 1)
        + reads(depth),
        # Keep the consumer one transaction behind a long stream of writes.
        "read_wraparound": writes(1) + both(3 * depth, 1) + reads(1),
        "interleaved_wraparound": [
            edge
            for i in range(3)
            for edge in (writes(depth - 1, i) + both(depth + 1, depth + i) + reads(depth - 1))
        ],
        "alternating_fill_drain": fill_drain(3),
        "back_to_back_bursts": writes(2) + reads(2) + writes(2, 2) + reads(2),
        "data_patterns": data_trace,
        "occupancy_request_cross": sweep,
    }
    return {name: [_edge(reset=True), *trace] for name, trace in cases.items()}
