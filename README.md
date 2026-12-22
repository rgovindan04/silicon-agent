# SiliconAgent

SiliconAgent is an open-source project exploring whether simulation feedback
helps an AI agent repair more RTL defects than a single attempt. The goal is to
reproduce failures, gather cycle-level evidence and evaluate proposed changes
with independent tests before human review.

## Status

Phase 0 developer tooling is complete. The [FIFO contract](designs/fifo/spec.md) and
configuration define the first design. The only simulated hardware is a
temporary inverter used to check the toolchain. FIFO RTL, verification,
the CLI and automated repair are planned. Until the CLI is implemented,
`python -m siliconagent` prints a diagnostic and exits with code 2.
No API key is needed.

## Getting started

Install Git, GNU Make, uv, Icarus Verilog and Verilator using the
[macOS and Ubuntu instructions](docs/setup.md). From the repository root run

```sh
make setup
make doctor
make check
```

uv selects Python 3.11 and installs the package in editable mode. Python source
changes take effect without reinstalling. PyYAML and cocotb are runtime
dependencies. pytest, Ruff, mypy and PyYAML type stubs support development.
GTKWave and Surfer are optional waveform viewers.

| Command | Purpose |
| --- | --- |
| `make help` | List commands |
| `make setup` | Synchronize dependencies from uv.lock |
| `make doctor` | Show versions and flag missing tools |
| `make toolchain-test` | Lint, compile and simulate an isolated inverter |
| `make test` | Run Python infrastructure tests |
| `make lint` / `make format` | Check style / apply formatting |
| `make typecheck` | Run strict mypy |
| `make check` | Run doctor, lint, type checks, pytest and the toolchain test |
| `make clean` | Remove generated project bytecode. Simulation builds self-clean. |

## Repository map

| Directory | Contents |
| --- | --- |
| src/siliconagent | Package layout for the future CLI, configuration, verification, tools, reporting and agent |
| designs/fifo | Contract, defaults and reserved RTL and testbench files |
| benchmarks | Reserved for controlled mutations and references |
| scripts | Environment checks, isolated probe and cleanup |
| tests | Python unit tests and space for integration tests |
| docs | Setup, architecture and first lab |
| reports | Local verification evidence, ignored by Git |
| .github/workflows | Reserved for continuous integration |

## Roadmap

1. Build the synchronous FIFO and independent queue model. Reproduce the
   five-cycle trace and detect the first deliberate counter defect.
2. **v0.1** — Add lint, seeded regressions, reports and five faulty variants.
3. **v0.2** — Evaluate bounded repair attempts with visible and held-out tests.

See [SiliconAgent.md](SiliconAgent.md), [architecture](docs/architecture.md)
and [contributing](CONTRIBUTING.md).
