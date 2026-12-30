"""Functional coverage from checked FIFO interface transactions."""

from typing import Any

from designs.fifo.tb.model import FifoOutputs
from designs.fifo.tb.scoreboard import Inputs

_OCCUPANCIES = ("empty", "one", "partial", "near_full", "full")
_REQUESTS = ("idle", "write", "read", "both")
_EVENTS = (
    "accepted.write",
    "accepted.read",
    "accepted.both",
    "accepted.neither",
    "boundary.overflow",
    "boundary.underflow",
    "boundary.both_empty",
    "boundary.both_full",
    "reset.empty",
    "reset.partial",
    "reset.full",
    "reset.active",
    "transition.leave_empty",
    "transition.enter_empty",
    "transition.enter_full",
    "transition.leave_full",
    "inferred.write_twice",
    "inferred.read_twice",
    "inferred.both_twice",
)


class Coverage:
    """One configuration's mandatory bins, accumulated across independent tests."""

    def __init__(self, width: int, depth: int) -> None:
        if width < 1 or depth < 2:
            raise ValueError("Invalid FIFO dimensions")
        self.width = width
        self.depth = depth
        self.counts = dict.fromkeys(_EVENTS, 0)
        self.exclusions: dict[str, str] = {}
        for request in _REQUESTS:
            self.counts[f"request.{request}"] = 0
        for state in _OCCUPANCIES:
            bins = [f"occupancy.{state}", *(f"cross.{state}.{r}" for r in _REQUESTS)]
            if state == "partial" and depth < 4:
                self.exclusions.update(dict.fromkeys(bins, "No occupancy in 2..DEPTH-2"))
            elif state == "near_full" and depth == 2:
                self.exclusions.update(dict.fromkeys(bins, "DEPTH-1 is already covered by one"))
            else:
                self.counts.update(dict.fromkeys(bins, 0))
        self.begin_test()

    def begin_test(self) -> None:
        """Discard prior DUT state without erasing the configuration's coverage."""
        self._previous: int | None = None
        self._writes = self._reads = self._pairs = 0

    def _state(self, count: int) -> str:
        if count == 0:
            return "empty"
        if count == 1:
            return "one"
        if count == self.depth:
            return "full"
        return "near_full" if count == self.depth - 1 else "partial"

    def sample(self, inputs: Inputs, outputs: FifoOutputs) -> None:
        """Consume one matching post-edge observation from the scoreboard."""
        before = self._previous
        after = outputs.count
        wr, rd = inputs["wr_en"], inputs["rd_en"]
        hits = self.counts
        if not inputs["rst_n"]:
            # Startup has no known pre-edge occupancy.
            if before is not None:
                state = self._state(before)
                hits["reset." + (state if state in ("empty", "full") else "partial")] += 1
            hits["reset.active"] += int(wr or rd)
            self._writes = self._reads = self._pairs = 0
            self._previous = after
            return
        if before is None:
            raise ValueError("Each directed test must begin with reset")
        self._previous = after

        state = self._state(before)
        request = _REQUESTS[int(wr) + 2 * int(rd)]
        hits[f"occupancy.{state}"] += 1
        hits[f"request.{request}"] += 1
        hits[f"cross.{state}.{request}"] += 1

        full, empty = before == self.depth, before == 0
        write, read = wr and not full, rd and not empty
        accepted = ("neither", "write", "read", "both")[int(write) + 2 * int(read)]
        hits[f"accepted.{accepted}"] += 1
        hits["boundary.overflow"] += int(wr and full)
        hits["boundary.underflow"] += int(rd and empty)
        hits["boundary.both_empty"] += int(rd and wr and empty)
        hits["boundary.both_full"] += int(rd and wr and full)
        hits["transition.leave_empty"] += int(empty and after > 0)
        hits["transition.enter_empty"] += int(not empty and after == 0)
        hits["transition.enter_full"] += int(not full and after == self.depth)
        hits["transition.leave_full"] += int(full and after < self.depth)

        # Count complete pairs of traversals since reset. These are traffic
        # milestones, not measurements of the hardware's internal pointers.
        self._writes += int(write)
        self._reads += int(read)
        self._pairs += int(write and read)
        span = 2 * self.depth
        hits["inferred.write_twice"] += int(write and self._writes % span == 0)
        hits["inferred.read_twice"] += int(read and self._reads % span == 0)
        hits["inferred.both_twice"] += int(write and read and self._pairs % span == 0)

    def summary(self) -> dict[str, Any]:
        uncovered = sorted(name for name, hits in self.counts.items() if not hits)
        applicable = len(self.counts)
        hit = applicable - len(uncovered)
        return {
            "applicable": applicable,
            "hit": hit,
            "uncovered": uncovered,
            "counts": self.counts.copy(),
            "percentage": round(100 * hit / applicable, 2),
            "exclusions": self.exclusions.copy(),
        }
