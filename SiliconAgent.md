# SiliconAgent — ASIC verification and autonomous RTL debugging

**Status** · Project specification, pre-implementation  
**First target** · A parameterized synchronous FIFO in SystemVerilog

SiliconAgent is a Python command-line tool for investigating RTL failures. It runs lint and simulation, collects evidence, and gives an AI agent a limited set of tools to diagnose a bug and propose a patch. A separate verification pipeline decides whether the patch passes. The engineer reviews the diff and evidence before adopting the change.

The central experiment asks whether access to simulation feedback helps a model repair more RTL defects than it can repair in a single attempt. Start with a small design where every cycle can be checked independently. Extend the same workflow to a signed multiply-accumulate unit and a systolic array.

## 1. First two releases

| Release | What the engineer can do | Acceptance criteria |
| --- | --- | --- |
| v0.1 · Verification | Run one command against a configured design and reproduce a failure by seed | Clean FIFO passes lint and all required tests. At least five distinct faulty variants compile and fail a functional check. Each failure produces a report. No API key is needed. |
| v0.2 · Debugging | Ask one agent to investigate a failing variant and return a proposed RTL diff | Demonstrate a repair that passes independent tests, a rejected patch and an exhausted attempt budget. Preserve the original files and report every outcome. |

Defer automatic test generation, multi-agent coordination, synthesis optimization and physical design until the repair benchmark is reproducible.

## 2. First implementation task

Build the smallest runnable example before adding a CLI.

1. Create the Python environment, dependency manifest, Git ignore rules and a short setup guide. Record the versions of Python, cocotb, Icarus Verilog and Verilator.
2. Put the FIFO contract from section 3 in `designs/fifo/spec.md`. Keep that file authoritative for the RTL, testbench and agent.
3. Write `designs/fifo/rtl/sync_fifo.sv` and an independent Python queue model in `designs/fifo/tb/model.py`.
4. Implement the trace below in `designs/fifo/tb/test_fifo.py`. Add a cocotb runner and expose it through `make smoke`.
5. In a disposable copy, make the count increment when both operations are accepted. Confirm the checker identifies cycle 3. Restore the clean version and rerun.

**Done when** a fresh checkout can run the passing smoke test and reproduce the intentional failure using documented commands. Save the failing input sequence as the first benchmark case.

## 3. FIFO contract

Use a single rising-edge clock. Support integer `DATA_WIDTH >= 1` and `DEPTH >= 2`, including non-power-of-two depths. Default to 8 bits and 16 entries. Wrap each pointer after index `DEPTH - 1`.

| Port | Direction | Width in bits | Meaning |
| --- | --- | --- | --- |
| `clk` | Input | 1 | Rising-edge clock |
| `rst_n` | Input | 1 | Synchronous active-low reset |
| `wr_en`, `rd_en` | Input | 1 each | Requests sampled at the active edge |
| `wr_data` | Input | DATA_WIDTH | Value to enqueue |
| `rd_data` | Output | DATA_WIDTH | Registered value of the last accepted read |
| `count` | Output | $clog2(DEPTH + 1) | Occupancy from zero through DEPTH |
| `empty`, `full` | Output | 1 each | Assert exactly when count equals zero or DEPTH, respectively |

Reset overrides both requests and clears both pointers, count and read output. After reset, empty is high and full is low. Stored bits need no reset because unread entries are invalidated.

Use occupancy **before the edge** to decide which operations are accepted.

```text
take_read  = rd_en && (count > 0)
take_write = wr_en && (count < DEPTH)
next_count = count + take_write - take_read
```

An accepted read removes the oldest entry. Otherwise the read output holds. An accepted write appends the input. Only accepted operations advance their respective pointers. Flags reflect the updated count after the edge.

| Both requests asserted | Accepted operations | New occupancy |
| --- | --- | --- |
| Empty | Write only, with no bypass to the output | 1 |
| Partially occupied | Read oldest entry and append new entry | Unchanged |
| Full | Read only, discarding the write request | DEPTH − 1 |

### Smoke test

All data values below are hexadecimal. Check the outputs after each rising edge once signal updates settle. A dash denotes ignored write data.

| Cycle | rst_n | wr_en | wr_data | rd_en | rd_data | count | empty | full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | 0 | — | 0 | 00 | 0 | 1 | 0 |
| 2 | 1 | 1 | A5 | 1 | 00 | 1 | 0 | 0 |
| 3 | 1 | 1 | 3C | 1 | A5 | 1 | 0 | 0 |
| 4 | 1 | 0 | — | 1 | 3C | 0 | 1 | 0 |
| 5 | 1 | 0 | — | 1 | 3C | 0 | 1 | 0 |

Cycle 3 is the key check. A faulty counter may report two entries even though the output data is correct. Report the first divergence so the agent can distinguish the original defect from later symptoms.

## 4. Verification pipeline

Use Python 3.11+, PyYAML for configuration, pytest for the framework, Verilator for lint, and Icarus Verilog with cocotb for simulation. Use a Python deque to model transactions independently of RTL pointers. Drive inputs before the rising edge and sample outputs after updates settle.

### Proposed command interface

```bash
python -m siliconagent lint --design fifo
python -m siliconagent simulate --design fifo --seed 42
python -m siliconagent verify --design fifo --seed 42
python -m siliconagent debug --design fifo --case FIFO-001 --max-attempts 5
```

The first three commands belong to v0.1. The last belongs to v0.2. Resolve the design name to `designs/fifo/design.yaml`. Paths inside the configuration are relative to its directory.

```yaml
top_module: sync_fifo
sources: [rtl/sync_fifo.sv]
specification: spec.md
parameters: {DATA_WIDTH: 8, DEPTH: 16}
test_directory: tb
test_module: test_fifo
simulator: icarus
seed: 42
timeout_seconds: 60
```

Use the same parameter overrides for lint, simulation and the reference model. CLI overrides take precedence over YAML defaults. Put the CLI and pipeline in `siliconagent/`, tool wrappers in `siliconagent/tools/`, agent logic in `siliconagent/agents/`, and framework tests in `tests/`.

### Required regression

- Check reset at startup and during traffic, including reset with both requests asserted.
- Check a single write and read, fill and drain, rejected overflow and underflow, and all three simultaneous cases.
- Exercise repeated pointer wraparound and verify FIFO ordering, output hold behavior, count and flags every cycle.
- Run 10,000 randomized cycles per configuration using a recorded seed. Include width/depth pairs (8, 16), (8, 3) and (16, 2). Reserve additional seeds and configurations for independent evaluation.

### Results and failure handling

Write `reports/<run_id>/result.json` plus raw logs, test XML and optional failure waveforms. Record the design, source revision or digest, parameters, tool versions, seed, elapsed time, stage status, test totals and artifact paths. For each mismatch capture the test, cycle, inputs, expected and actual outputs, and recent transaction history.

Return exit code 0 for success, 1 for a design failure and 2 for a configuration or infrastructure error. Missing tools, timeouts, missing or malformed reports, and zero executed tests cannot produce a pass. Unit-test these conditions. Stop before requesting an AI repair if the infrastructure failed.

## 5. Autonomous repair protocol

1. Reproduce the failure in an isolated copy. Provide the agent with the specification, faulty RTL, visible diagnostics and a bounded window of signal history.
2. Let the agent request relevant signals, inspect source, run approved checks or propose a unified diff. Require a root-cause hypothesis, evidence and expected effect with each patch.
3. Validate the diff against an allowlist of RTL files. Reject changes to tests, configuration, specifications, tool flags and reference models. Keep golden RTL, mutation definitions, Git history, credentials and hidden tests outside the agent workspace.
4. Run fixed tool commands under time and resource limits. Count each proposed patch against the attempt limit, including invalid patches. Discard regressions and return visible failure evidence for another attempt.
5. Run the full visible regression on every valid patch, including the last allowed attempt. Once it passes, evaluate the candidate once against held-out cases without feeding those results back into the agent.
6. Save the proposed diff, tool calls, evidence, test results, attempt count, elapsed time and model usage. Leave the original checkout unchanged. Require human review before merging.

Default to five patch attempts. Configure a wall-clock and API spending limit before enabling model calls. Stop on success, failed independent evaluation, exhausted budget or infrastructure error. Label simulation results as regression outcomes. Claim equivalence only when a separate proof succeeds under documented assumptions.

## 6. Benchmark design

Keep one defect per variant in `benchmarks/mutations/`. Confirm that the clean reference passes and each scored fault produces a reproducible functional mismatch. Record undetected mutations separately.

| Case | Injected defect | Targeted observation |
| --- | --- | --- |
| FIFO-001 | Increment count when both operations succeed | Smoke trace cycle 3 |
| FIFO-002 | Assert full one entry early | Final legal write |
| FIFO-003 | Advance read pointer on an empty read | First later valid read |
| FIFO-004 | Wrap write pointer one entry early | Fill and drain with distinct data |
| FIFO-005 | Preserve occupancy across reset | Reset with pending entries |

Compare a single model response with an iterative agent using the same model, initial evidence, cases and scoring tests. Record actual usage for each approach. Report repairs passing held-out tests divided by eligible cases, visible passes that fail hidden tests, attempts, time and cost per successful repair. Publish failures alongside successes. Keep infrastructure errors separate.

## 7. Expansion after v0.2

- Add an arbiter and a signed MAC to test control logic, signed arithmetic and pipeline alignment.
- Evaluate generated tests by measuring which known defects they detect. Keep the trusted suite independent.
- Use the existing systolic array and NumPy model for an ASIC optimization study. Compare mapped area and timing with Yosys and OpenSTA using identical libraries, corners, constraints, latency and throughput. Document switching activity assumptions before reporting power.
- Add physical implementation and specialized agents only after establishing a measured single-agent baseline.
