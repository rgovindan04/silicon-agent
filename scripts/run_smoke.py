"""Run the configured FIFO trace in a fresh Icarus build directory."""

import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from collections.abc import Callable
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import Any

from scripts.check_env import tool_version
from scripts.check_toolchain import icarus_bridge
from scripts.fifo_config import FifoConfig, load_config
from scripts.smoke_results import ResultError, read_results

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "designs/fifo/design.yaml"
REPORTS = ROOT / "reports"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def simulate(cfg: FifoConfig, work: Path, report: Path, result: dict[str, Any]) -> None:
    # A directive file sets precision without editing the synthesizable RTL.
    (work / "time.f").write_text("+timescale+1ns/1ps\n")
    overrides = [f"-P{cfg.top_module}.{key}={value}" for key, value in cfg.parameters.items()]
    deadline = time.monotonic() + cfg.timeout_seconds
    result["stage"] = "compile"
    with (report / "compile.log").open("w") as log:
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-Wall",
                "-s",
                cfg.top_module,
                *overrides,
                "-o",
                "fifo.vvp",
                "-f",
                "time.f",
                *cfg.sources,
            ],
            cwd=work,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=cfg.timeout_seconds,
        )
    result["stage"] = "simulate"
    plugin, env = icarus_bridge()
    env.update(
        PYTHONPATH=os.pathsep.join([str(cfg.test_directory), str(ROOT)]),
        COCOTB_TOPLEVEL=cfg.top_module,
        COCOTB_TEST_MODULES=cfg.test_module,
        COCOTB_RESULTS_FILE=str(report / "results.xml"),
        COCOTB_RANDOM_SEED=str(cfg.seed),
        FIFO_PARAMETERS=json.dumps(cfg.parameters),
        FIFO_EVIDENCE=str(report / "evidence.json"),
    )
    with (report / "simulation.log").open("w") as log:
        subprocess.run(
            ["vvp", "-m", plugin, "fifo.vvp"],
            cwd=work,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=deadline - time.monotonic(),
        )
    result["stage"] = "results"
    failed, history = read_results(report, cfg.test_module, cfg.seed)
    result.update(
        history=history,
        tests={"total": 1, "passed": int(not failed), "failed": int(failed)},
        status="functional_mismatch" if failed else "passed",
        exit_code=int(failed),
    )
    if failed:
        result["first_mismatch"] = history[-1]


def run(
    config: Path = CONFIG,
    reports: Path = REPORTS,
    *,
    mutation: Callable[[Path, Path], Path] | None = None,
) -> dict[str, Any]:
    start = time.monotonic()
    reports.mkdir(parents=True, exist_ok=True)
    report = Path(mkdtemp(prefix="fifo-", dir=reports.resolve()))
    result: dict[str, Any] = dict(
        run_id=report.name,
        design="fifo",
        test="smoke",
        exit_code=2,
        stage="configuration",
        report_dir=str(report),
    )
    try:
        cfg = load_config(config)
        result.update(
            config_sha256=digest(config),
            parameters=cfg.parameters,
            seed=cfg.seed,
            simulator=cfg.simulator,
            top_module=cfg.top_module,
            test_module=cfg.test_module,
            timeout_seconds=cfg.timeout_seconds,
            sources=[{"path": str(src), "sha256": digest(src)} for src in cfg.sources],
        )
        if mutation is not None:
            result["stage"] = "mutation"
            if cfg.parameters != {"DATA_WIDTH": 8, "DEPTH": 16}:
                raise ValueError("FIFO-001 requires DATA_WIDTH=8 and DEPTH=16")
            (source,) = cfg.sources
            mutant = mutation(source, report)
            result["reference_sources"] = result["sources"]
            result["sources"] = [{"path": str(mutant), "sha256": digest(mutant)}]
            cfg = replace(cfg, sources=(mutant,))
        result["stage"] = "tools"
        result["versions"] = dict(
            python=platform.python_version(),
            cocotb=version("cocotb"),
            iverilog=tool_version("iverilog", "-V"),
            vvp=tool_version("vvp", "-V"),
        )
        if not all(result["versions"].values()):
            raise ResultError("missing_tool", "Cannot query iverilog or vvp")
        with TemporaryDirectory(dir=report) as temp:
            simulate(cfg, Path(temp), report, result)
    except ResultError as exc:
        result.update(status=exc.status, error=str(exc))
    except ValueError as exc:
        result.update(status="configuration_error", error=str(exc))
    except subprocess.TimeoutExpired as exc:
        result.update(status="timeout", error=str(exc))
    except subprocess.CalledProcessError as exc:
        status = "compilation_error" if result["stage"] == "compile" else "simulator_failure"
        result.update(status=status, error=str(exc))
    except (OSError, ImportError) as exc:
        result.update(status="infrastructure_error", exit_code=2, error=str(exc))

    result["elapsed_seconds"] = round(time.monotonic() - start, 4)
    result["artifacts"] = sorted(p.name for p in report.iterdir() if p.is_file())
    (report / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"fifo.smoke {result['status']} (exit {result['exit_code']}) | {report}/result.json")
    if "error" in result:
        print(result["error"])
    else:
        print(f"seed={cfg.seed} {cfg.parameters}")
        for row in result["history"]:
            print(
                f"  cycle {row['cycle']} @ {row['time_ns']} ns "
                f"{row['inputs']} -> {row['actual']}"
            )
            for name in row["mismatched_signals"]:
                print(
                    f"    {name}: expected {row['expected'][name]},"
                    f" actual {row['actual'][name]}"
                )
    return result


if __name__ == "__main__":
    try:
        sys.exit(run()["exit_code"])
    except OSError as exc:
        print(f"Could not save verification evidence: {exc}", file=sys.stderr)
        sys.exit(2)
