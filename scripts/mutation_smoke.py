"""Score FIFO-001 independently of the underlying verification verdict."""

import json
import sys
from pathlib import Path
from typing import Any

from designs.fifo.tb.scoreboard import STIMULUS
from scripts.run_smoke import ROOT, run

CASE = ROOT / "benchmarks/mutations/FIFO-001.json"


def mutate(source: Path, directory: Path) -> Path:
    """Write one changed case arm exclusively to a new file in the run directory."""
    case = json.loads(CASE.read_text())
    signature = {"cycle": 3, "signal": "count", "expected": 1, "actual": 2}
    if case["id"] != "FIFO-001" or case["first_mismatch"] != signature:
        raise ValueError("FIFO-001 signature changed")
    if source.name != case["source"] or case["stimulus"] != list(STIMULUS):
        raise ValueError("FIFO-001 source or trace changed")
    original = source.read_text()
    if original.count(case["before"]) != 1 or case["before"] == case["after"]:
        raise ValueError("FIFO-001 requires exactly one matching case arm")
    copy = directory / source.name
    with copy.open("x") as output:
        output.write(original.replace(case["before"], case["after"]))
    return copy


def detected(result: dict[str, Any]) -> bool:
    failure = result.get("first_mismatch", {})
    return (
        result.get("status") == "functional_mismatch"
        and result.get("exit_code") == 1
        and failure.get("cycle") == 3
        and failure.get("mismatched_signals") == ["count"]
        and failure.get("expected", {}).get("count") == 1
        and failure.get("actual", {}).get("count") == 2
    )


def main() -> int:
    before = run()
    if before["exit_code"] != 0:
        print("FIFO-001 blocked by failing baseline")
        return int(before["exit_code"])
    faulty = run(mutation=mutate)
    after = run()
    preserved = before["sources"] == faulty.get("reference_sources") == after.get("sources")
    same_config = (
        before["config_sha256"] == faulty.get("config_sha256") == after.get("config_sha256")
    )
    matches = detected(faulty)
    summary = {
        "case": "FIFO-001",
        "baseline": before["run_id"],
        "mutant": faulty["run_id"],
        "recheck": after["run_id"],
        "reference_before": before["sources"],
        "reference_after": after.get("sources"),
        "preserved": preserved,
        "same_config": same_config,
        "detected": preserved and same_config and matches and after["exit_code"] == 0,
    }
    path = Path(faulty["report_dir"]) / "mutation.json"
    path.write_text(json.dumps(summary, indent=2) + "\n")
    print(f"FIFO-001 detected={summary['detected']} reference preserved={preserved} | {path}")
    if not preserved or not same_config or 2 in (faulty["exit_code"], after["exit_code"]):
        return 2
    return 0 if summary["detected"] else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, KeyError, TypeError) as exc:
        print(f"Mutation infrastructure error: {exc}", file=sys.stderr)
        sys.exit(2)
