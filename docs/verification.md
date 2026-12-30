# Reproducing the synchronous FIFO smoke test

After [setup](setup.md), run these commands from the repository root.
Make selects the project environment even in a fresh shell.

```sh
make smoke
make mutation-smoke
make smoke
```

The middle command already runs a clean baseline and clean recheck. The last
command is an independent reproduction. Each invocation prints report paths.
`make check` includes clean FIFO verification and the independent inverter
probe. Mutation scoring remains a separate command.

## From configuration to a sampled edge

1. [Configuration loading](../scripts/fifo_config.py) resolves sources and
   the test directory relative to [design.yaml](../designs/fifo/design.yaml).
   The [runner](../scripts/run_smoke.py) creates a new directory for each
   run. Icarus compiles SystemVerilog with `-g2012`, the selected top and
   parameter overrides. A command file supplies a 1 ns / 1 ps timescale.
2. The runner loads cocotb into vvp using the project interpreter. It passes
   the test module, seed and parameters. The [testbench](../designs/fifo/tb/test_fifo.py)
   checks the elaborated parameters before constructing an independent deque model.
3. The clock starts low. All request and data inputs have known values before
   the first rising edge. That edge samples synchronous reset at 5 ns. There
   is no preliminary clock edge. The clock period is 10 ns.
4. After each `RisingEdge`, `ReadOnly` waits for nonblocking assignments and
   the combinational flags to settle. The model advances exactly once per
   sampled edge. The next drive waits for `FallingEdge` so it occurs in a
   writable phase with half a cycle of setup time.
5. The [trace and scoreboard](../designs/fifo/tb/scoreboard.py) have separate
   roles. The test compares the model to the fixed specification row first.
   A disagreement invalidates the test. The scoreboard then compares all four
   sampled outputs to the model. X and Z remain visible as bit strings and
   fail comparison, including on the reset edge. The first differing edge
   ends the test. Its history includes the inputs and outputs up to that point.

## Recorded clean run

Run `fifo-x9t5epfe` passed one cocotb test with seed 42, DATA_WIDTH 8 and
DEPTH 16. These are the sampled values from Icarus 12.0 and cocotb 2.1.0.

| Cycle | ns | Request | rd_data (hex) | count | empty | full |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 5 | Reset | 00 | 0 | 1 | 0 |
| 2 | 15 | Write A5 and read | 00 | 1 | 0 | 0 |
| 3 | 25 | Write 3C and read | A5 | 1 | 0 | 0 |
| 4 | 35 | Read | 3C | 0 | 1 | 0 |
| 5 | 45 | Read while empty | 3C | 0 | 1 | 0 |

## FIFO-001

The [definition](../benchmarks/mutations/FIFO-001.json) saves the stimulus,
one exact source substitution and the expected first divergence. The
[wrapper](../scripts/mutation_smoke.py) requires a clean pass, checks the
stimulus against the smoke trace and requires exactly one matching case arm.
It creates a new source file inside the mutant report directory. Adding
`2'b11` to the increment arm counts a simultaneous enqueue and dequeue as
a net gain of one. Cycle 2 only accepts a write because the FIFO starts
empty. Cycle 3 is the first time both operations succeed.

The faulty run `fifo-pw1o2fod` compiled and produced this excerpt from
`result.json` at 25 ns. The read value 165 is hexadecimal A5.

```json
{
  "status": "functional_mismatch",
  "exit_code": 1,
  "first_mismatch": {
    "cycle": 3,
    "time_ns": 25.0,
    "inputs": {"rst_n": true, "wr_en": true, "rd_en": true, "wr_data": 60},
    "expected": {"rd_data": 165, "count": 1, "empty": false, "full": false},
    "actual": {"rd_data": 165, "count": 2, "empty": 0, "full": 0},
    "mismatched_signals": ["count"]
  }
}
```

The clean recheck `fifo-3lwag_j4` passed. Reference SHA-256 before and after
was `df19e7d28aa0f351342e111e30db697930cadd4dc6c098f869b72df8d8a54d3b`.
The wrapper returns 0 only for this exact count divergence between clean
passes with unchanged reference and configuration digests. A different
functional outcome fails scoring. An infrastructure error blocks scoring.

## Evidence and exit codes

Look in `reports/<run_id>/`. Each run gets fresh paths. Reports are local,
ignored by Git and kept after temporary compilation products are removed.

| Artifact | Contents |
| --- | --- |
| compile.log, simulation.log | Raw combined stdout and stderr of each tool that ran |
| results.xml | cocotb verdict, test identity, random seed and timing |
| evidence.json | Per-cycle input, expectation, observation and differing signals |
| result.json | Run and source identity, SHA-256, tools, settings, timing, stage, verdict, history and first mismatch or error |
| sync_fifo.sv, mutation.json | Mutant copy and scoring summary linking the three run IDs, only in the mutant directory |

For script-level exit codes, use `.venv/bin/python -m scripts.run_smoke`
or `.venv/bin/python -m scripts.mutation_smoke`. GNU Make maps failed
recipes to its own nonzero status. Consult result.json for the exact verdict.

- **0** means all five cycles matched and the XML records one passing smoke test.
- **1** means a functional RTL mismatch corroborated by XML and history.
- **2** means configuration or infrastructure failure. Inspect `stage`,
  `status`, `error` and available logs. Status distinguishes configuration,
  missing tools, compilation, simulation, timeout, missing or malformed
  results and zero executed tests. An unrelated assertion cannot score a hit.

## Limits

This deterministic trace exercises reset, empty and partially occupied
transactions. It never fills the FIFO or wraps its pointers. The smoke data
requires at least eight bits. FIFO-001 scoring uses one source and the default
8 × 16 configuration. The substitution deliberately fails if its source
anchor changes. The XML checker expects the locked cocotb version's format.
Compilation and simulation share the configured time budget. Version probes
and cocotb configuration queries have separate subprocess limits.
These tests do not establish equivalence or measure coverage of other faults.
