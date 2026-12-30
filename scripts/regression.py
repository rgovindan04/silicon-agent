"""Run all directed FIFO configurations or reproduce a selected subset."""

import json
import os
import sys
import time
from pathlib import Path
from tempfile import mkdtemp
from typing import Any

from designs.fifo.tb.coverage import Coverage
from designs.fifo.tb.directed import directed_cases
from scripts.fifo_runner import REPORTS, run

MATRIX = ((8, 16), (8, 3), (16, 2), (1, 2), (4, 5), (16, 7), (32, 32))


def aggregate(
    matrix: tuple[tuple[int, int], ...], runs: list[dict[str, Any]], test: str | None
) -> dict[str, Any]:
    """Count each configuration/bin separately so an easy geometry cannot mask a hole."""
    counts: dict[str, int] = {}
    exclusions: dict[str, str] = {}
    errors = []
    failures = []
    cycles = tests = 0
    if not matrix or len(matrix) != len(runs) or len(set(matrix)) != len(matrix):
        return dict(status="incomplete_matrix", exit_code=2)
    for (w, d), r in zip(matrix, runs, strict=True):
        label = f"{w}x{d}"
        plan = directed_cases(w, d)
        names = [test] if test else list(plan)
        if (
            r.get("exit_code") not in (0, 1)
            or r.get("lint") != "passed"
            or r.get("parameters") != {"DATA_WIDTH": w, "DEPTH": d}
            or r.get("sources") != runs[0].get("sources")
            or not r.get("sources")
            or r.get("config_sha256") != runs[0].get("config_sha256")
            or not r.get("config_sha256")
            or list(r.get("outcomes", {})) != names
        ):
            errors.append(label)
            continue
        outcomes = r["outcomes"]
        missing = False
        failed = 0
        for name, outcome in outcomes.items():
            if outcome.get("status") == "functional_mismatch":
                failed += 1
                if not outcome.get("first_mismatch") or not 1 <= outcome.get(
                    "cycles", 0
                ) <= len(plan[name]):
                    missing = True
                failures.append(f"{label}/{name}")
            elif outcome.get("status") != "passed" or outcome.get("cycles") != len(plan[name]):
                missing = True
        bins = r.get("coverage", {}).get("counts", {})
        mandatory = Coverage(w, d)
        status = "functional_mismatch" if failed else "passed"
        if not failed and not test and 0 in bins.values():
            status = "coverage_gap"
        if (
            missing
            or bins.keys() != mandatory.counts.keys()
            or any(type(n) is not int or n < 0 for n in bins.values())
            or r.get("status") != status
            or r["exit_code"] != int(status != "passed")
            or r.get("cycles") != sum(o["cycles"] for o in outcomes.values())
            or r.get("tests")
            != {"total": len(names), "passed": len(names) - failed, "failed": failed}
            or r.get("coverage_required") != (test is None)
        ):
            errors.append(label)
            continue
        cycles += sum(o["cycles"] for o in outcomes.values())
        tests += len(names)
        counts.update({f"{label}/{k}": v for k, v in bins.items()})
        exclusions.update({f"{label}/{k}": v for k, v in mandatory.exclusions.items()})
    uncovered = [k for k, v in counts.items() if v == 0]
    applicable = len(counts)
    hit = applicable - len(uncovered)
    status = "passed"
    if errors:
        status = "infrastructure_error"
    elif failures:
        status = "functional_mismatch"
    elif not test and uncovered:
        status = "coverage_gap"
    return dict(
        status=status,
        exit_code=2 if errors else int(status != "passed"),
        tests=tests,
        cycles=cycles,
        errors=errors,
        failures=failures,
        coverage=dict(
            required=not test,
            complete=not errors,
            applicable=applicable,
            hit=hit,
            counts=counts,
            exclusions=exclusions,
            uncovered=uncovered,
            percentage=round(100 * hit / applicable, 2) if applicable and not errors else None,
        ),
    )


def main() -> int:
    start = time.monotonic()
    config = os.getenv("CONFIG", "")
    test = os.getenv("TEST") or None
    matrix = tuple((w, d) for w, d in MATRIX if not config or config == f"{w}x{d}")
    if not matrix or (test and test not in directed_cases(*matrix[0])):
        print("Unknown CONFIG or TEST. See docs/verification.md", file=sys.stderr)
        return 2
    REPORTS.mkdir(exist_ok=True)
    folder = Path(mkdtemp(prefix="regression-", dir=REPORTS))
    runs = []
    for geometry in matrix:
        r = run(reports=folder, geometry=geometry, test=test)
        runs.append(r)
        cov = r.get("coverage", {})
        print(
            f"{geometry[0]}x{geometry[1]} {r['status']} "
            f"tests={r.get('tests', {}).get('total', 0)} "
            f"cycles={r.get('cycles', 0)} "
            f"bins={cov.get('hit', 0)}/{cov.get('applicable', 0)} {r['run_id']}"
        )
        if "error" in r:
            print(r["error"])
        if "first_mismatch" in r:
            print(r["first_mismatch"])
    result = aggregate(matrix, runs, test)
    command = (
        "make regression"
        + (f" CONFIG={config}" if config else "")
        + (f" TEST={test}" if test else "")
    )
    if os.getenv("WAVES") == "1":
        command += " WAVES=1"
    result.update(
        run_id=folder.name,
        design="fifo",
        scope="test" if test else "configuration" if config else "matrix",
        matrix=matrix,
        configurations=runs,
        reproduce=command,
        elapsed_seconds=round(time.monotonic() - start, 4),
    )
    path = folder / "result.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    if "coverage" not in result:
        print(f"{result['status']} | {path}")
        return 2
    cov = result["coverage"]
    print(
        f"{result['status']} {result['tests']} tests, {result['cycles']} cycles, "
        f"{cov['hit']}/{cov['applicable']} bins ({cov['percentage']}%) | {path}"
    )
    return int(result["exit_code"])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except OSError as exc:
        print(exc, file=sys.stderr)
        sys.exit(2)
