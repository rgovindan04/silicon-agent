"""Check settled interface values at every VCD rising edge."""

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from siliconagent.verification.results import ResultError


def rising_edges(path: Path) -> Iterator[tuple[int, dict[str, int | str]]]:
    """Stream Icarus VCD (1 ps precision), yielding after all changes at a timestamp."""
    ids: dict[str, tuple[str, int]] = {}
    state: dict[str, int | str] = {}
    tick = 0
    rising = False
    with path.open() as stream:
        for line in stream:
            line = line.strip()
            if not line:
                continue
            if line.startswith("$var "):
                fields = line.split()
                ids[fields[3]] = fields[4], int(fields[2])
            elif line.startswith("#"):
                if rising:
                    yield tick, state.copy()
                tick = int(line[1:])
                rising = False
            elif line[0] in "b01xz":
                if line.startswith("b"):
                    bits, key = line[1:].split()
                else:
                    bits, key = line[0], line[1:]
                if key not in ids:
                    continue
                name, width = ids[key]
                # Icarus shortens repeated leading unknown/high-impedance bits.
                if bits[0] in "xz":
                    bits = bits.rjust(width, bits[0])
                if name == "clk" and bits == "1" and state.get("clk") == 0:
                    rising = True
                state[name] = bits.upper() if set(bits) & set("xz") else int(bits, 2)
        if rising:
            yield tick, state.copy()


def validate_vcd(report: Path, *, directed: bool) -> None:
    def records() -> Iterator[dict[str, Any]]:
        if directed:
            with (report / "cycles.jsonl").open() as stream:
                for line in stream:
                    yield json.loads(line)
        else:
            yield from json.loads((report / "evidence.json").read_text())["history"]

    try:
        count = 0
        for (tick, signals), row in zip(
            rising_edges(report / "trace.vcd"), records(), strict=True
        ):
            count += 1
            if tick != round(row["time_ns"] * 1000):
                raise ValueError(f"Unexpected clock edge at {tick} ps")
            for name, value in {**row["inputs"], **row["actual"]}.items():
                if signals[name] != value:
                    raise ValueError(f"{name} disagrees with VCD at {tick} ps")
        if not count:
            raise ValueError("No VCD transactions")
    except (ValueError, KeyError, IndexError, TypeError, OSError, OverflowError) as exc:
        raise ResultError("waveform_error", str(exc)) from exc
