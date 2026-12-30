"""Shared FIFO simulation path for smoke, mutation and directed runs."""

import hashlib
import json
import os
import platform
import subprocess
import time
from collections.abc import Callable
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp
from typing import Any

from designs.fifo.tb.directed import directed_cases
from designs.fifo.tb.scoreboard import Inputs
from scripts.check_env import tool_version
from scripts.check_toolchain import icarus_bridge
from scripts.directed_results import read_directed
from scripts.fifo_config import FifoConfig, load_config, load_smoke_config
from scripts.smoke_results import ResultError, read_results
from siliconagent.verification.waveforms import validate_vcd

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "designs/fifo/design.yaml"
REPORTS = ROOT / "reports"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def simulate(
    cfg: FifoConfig,
    work: Path,
    report: Path,
    result: dict[str, Any],
    cases: dict[str, list[Inputs]],
    waves: bool,
) -> None:
    # A directive file sets precision without editing the synthesizable RTL.
    (work / "time.f").write_text("+timescale+1ns/1ps\n")
    overrides = [f"-P{cfg.top_module}.{key}={value}" for key, value in cfg.parameters.items()]
    deadline = time.monotonic() + cfg.timeout_seconds
    if cases:
        result["stage"] = "lint"
        with (report / "lint.log").open("w") as log:
            subprocess.run(
                [
                    "verilator",
                    "--lint-only",
                    "-Wall",
                    "--top-module",
                    cfg.top_module,
                    *(f"-G{k}={v}" for k, v in cfg.parameters.items()),
                    *cfg.sources,
                ],
                cwd=work,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=cfg.timeout_seconds,
            )
        result["lint"] = "passed"
    wave_args = []
    if waves:
        (work / "dump.sv").write_text(
            'module fifo_dump; initial begin $dumpfile("trace.vcd"); '
            f"$dumpvars(0, {cfg.top_module}); end endmodule\n"
        )
        wave_args = ["-s", "fifo_dump", "dump.sv"]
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
                *wave_args,
                *cfg.sources,
            ],
            cwd=work,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=deadline - time.monotonic(),
        )
    result["stage"] = "simulate"
    plugin, env = icarus_bridge()
    env["IVERILOG_DUMPER"] = "vcd"
    env.update(
        PYTHONPATH=os.pathsep.join([str(cfg.test_directory), str(ROOT)]),
        COCOTB_TOPLEVEL=cfg.top_module,
        COCOTB_TEST_MODULES=cfg.test_module,
        COCOTB_RESULTS_FILE=str(report / "results.xml"),
        COCOTB_RANDOM_SEED=str(cfg.seed),
        FIFO_PARAMETERS=json.dumps(cfg.parameters),
        FIFO_SUITE="directed" if cases else "smoke",
        FIFO_TESTS=json.dumps(list(cases)),
        FIFO_EVIDENCE=str(report / ("cycles.jsonl" if cases else "evidence.json")),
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
    if waves and (work / "trace.vcd").is_file():
        (work / "trace.vcd").replace(report / "trace.vcd")
        result["waveform"] = "trace.vcd"
    if cases:
        read_directed(cfg, report, cases, result)
    else:
        failed, history = read_results(report, cfg.test_module, cfg.seed)
        result.update(
            history=history,
            cycles=len(history),
            tests={"total": 1, "passed": int(not failed), "failed": int(failed)},
            status="functional_mismatch" if failed else "passed",
            exit_code=int(failed),
        )
        if failed:
            result["first_mismatch"] = history[-1]
    if waves:
        validate_vcd(report, directed=bool(cases))
        result["waveform_verified"] = True


def run(
    config: Path = CONFIG,
    reports: Path = REPORTS,
    *,
    geometry: tuple[int, int] | None = None,
    test: str | None = None,
    mutation: Callable[[Path, Path], Path] | None = None,
) -> dict[str, Any]:
    start = time.monotonic()
    reports.mkdir(parents=True, exist_ok=True)
    report = Path(mkdtemp(prefix="fifo-", dir=reports.resolve()))
    result: dict[str, Any] = dict(
        run_id=report.name,
        design="fifo",
        test="smoke" if geometry is None else "directed",
        exit_code=2,
        stage="configuration",
        report_dir=str(report),
    )
    try:
        if os.getenv("WAVES", "0") not in {"0", "1"}:
            raise ValueError("WAVES must be 0 or 1")
        waves = os.getenv("WAVES") == "1"
        result["waves"] = waves
        cases = {}
        if geometry is None:
            cfg = load_smoke_config(config)
            target = "mutation-smoke" if mutation else "smoke"
            result["reproduce"] = f"make {target}" + (" WAVES=1" if waves else "")
        else:
            width, depth = geometry
            cfg = replace(load_config(config), parameters={"DATA_WIDTH": width, "DEPTH": depth})
            cases = directed_cases(width, depth)
            command = f"make regression CONFIG={width}x{depth}" + (" WAVES=1" if waves else "")
            result.update(reproduce=command, coverage_required=test is None)
            if test:
                if test not in cases:
                    raise ValueError(f"Unknown directed test {test}")
                cases = {test: cases[test]}
                result["reproduce"] += f" TEST={test}"
            if not cases or any(not vectors for vectors in cases.values()):
                raise ValueError("Empty directed plan")
            result["planned_tests"] = list(cases)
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
        if cases:
            result["versions"]["verilator"] = tool_version("verilator", "--version")
        if not all(result["versions"].values()):
            raise ResultError("missing_tool", "Cannot query required tool version")
        with TemporaryDirectory(dir=report) as temp:
            simulate(cfg, Path(temp), report, result, cases, waves)
    except ResultError as exc:
        result.update(status=exc.status, exit_code=2, error=str(exc))
    except ValueError as exc:
        result.update(status="configuration_error", error=str(exc))
    except subprocess.TimeoutExpired as exc:
        result.update(status="timeout", error=str(exc))
    except subprocess.CalledProcessError as exc:
        status = {"compile": "compilation_error", "lint": "lint_error"}.get(
            result["stage"], "simulator_failure"
        )
        result.update(status=status, error=str(exc))
    except (OSError, ImportError) as exc:
        result.update(status="infrastructure_error", exit_code=2, error=str(exc))

    result["elapsed_seconds"] = round(time.monotonic() - start, 4)
    result["artifacts"] = sorted(p.name for p in report.iterdir() if p.is_file())
    (report / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    if geometry is not None:
        return result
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
