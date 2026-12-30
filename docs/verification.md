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
   The [runner](../scripts/fifo_runner.py) creates a new directory for each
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

## Smoke limits

This deterministic trace exercises reset, empty and partially occupied
transactions. It never fills the FIFO or wraps its pointers. The smoke data
requires at least eight bits. FIFO-001 scoring uses one source and the default
8 × 16 configuration. The substitution deliberately fails if its source
anchor changes. The XML checker expects the locked cocotb version's format.
Compilation and simulation share the configured time budget. Version probes
and cocotb configuration queries have separate subprocess limits.
These tests do not establish equivalence or measure coverage of other faults.

## Directed regression

Run these from the repository root. Make supplies the local Python environment.

```sh
make regression
make regression CONFIG=8x3
make regression CONFIG=8x3 TEST=simultaneous_full
make regression TEST=ordered_reads
make regression WAVES=1
```

`CONFIG` is width × depth written with a lowercase x and must select a matrix
entry. `TEST` selects a named case. Unknown selections fail. A test replay
checks every output but reports partial coverage without enforcing complete
suite coverage. A whole configuration must meet all applicable bins.
`make check` retains the quick clean smoke test. Run the full directed matrix
and mutation check separately.

### Verification plan

The [23 deterministic cases](../designs/fifo/tb/directed.py) start with reset
and create their own model and clock. Only selected tests are registered.
Within a test, the first sampled edge is 5 ns after its XML start time.
Subsequent samples are 10 ns apart. The runner reconciles the last edge
with the XML stop time. The simulator may advance one precision step between
tests. Hardware values before a test's initial synchronous reset are ignored.

| Purpose | Names accepted by TEST |
| --- | --- |
| Startup, pending data, simultaneous requests and full reset | `startup_reset`, `reset_during_traffic`, `reset_with_both_requests`, `reset_while_full` |
| Ordering and capacity | `single_write_read`, `ordered_reads`, `fill_exact_capacity`, `drain_from_full` |
| Rejection and subsequent legal traffic | `rejected_writes_full`, `rejected_reads_empty` |
| Pre-edge request acceptance | `simultaneous_empty`, `simultaneous_partial`, `simultaneous_full`, `consecutive_simultaneous` |
| Registered read output | `hold_during_idle`, `hold_during_writes` |
| Repeated memory traversals | `write_wraparound`, `read_wraparound`, `interleaved_wraparound` |
| Repeated transitions, ordering, lane patterns and crosses | `alternating_fill_drain`, `back_to_back_bursts`, `data_patterns`, `occupancy_request_cross` |

The generator masks data to the selected width. The one-bit stream breaks
the period-two pattern that could hide a depth-two ordering error. Walking
ones and zeros exercise every data lane. A rejected operation may corrupt a
later legal transfer, so rejection tests continue with further traffic.

### Measured matrix

For each entry the same parameters drive Verilator `-G`, Icarus `-P`, the
testbench, model, coverage and report. The testbench reads back the elaborated
parameters. Lint, build and simulation share the configured per-run deadline.
On Apple Silicon with Icarus 12.0, Verilator 5.054 and cocotb 2.1.0, all seven
lint runs passed. These are measured directed results, excluding smoke and mutation.

| Width × depth | Tests passed | Cycles | Request crosses | All applicable bins | Excluded |
| --- | ---: | ---: | ---: | ---: | ---: |
| 8 × 16 | 23 | 925 | 20/20 | 48/48 | 0 |
| 8 × 3 | 23 | 262 | 16/16 | 43/43 | 5 |
| 16 × 2 | 23 | 243 | 12/12 | 38/38 | 10 |
| 1 × 2 | 23 | 183 | 12/12 | 38/38 | 10 |
| 4 × 5 | 23 | 348 | 20/20 | 48/48 | 0 |
| 16 × 7 | 23 | 498 | 20/20 | 48/48 | 0 |
| 32 × 32 | 23 | 1,837 | 20/20 | 48/48 | 0 |
| Total | 161 | 4,296 | 120/120 | 311/311 | 25 |

### Coverage rules

[Coverage](../designs/fifo/tb/coverage.py) declares all applicable bins as
mandatory before sampling. Each configuration starts with zero hits. State
and traversal counters reset between tests. Only cycles that match the
scoreboard contribute. For a depth D the maximum plan has 48 bins.

| Group | Definition |
| --- | --- |
| Occupancy (5) | Previous settled count classified as 0, 1, interior 2 through D−2, D−1, D |
| Requests (4) and crosses (20) | Idle, write, read, both crossed with each applicable pre-edge category |
| Accepted (4) | Write only, read only, both, neither inferred from requests and previous capacity |
| Boundaries (4) | Overflow and underflow rejections, both requests when empty or full. A simultaneous boundary hit also counts its rejection. |
| Reset (4) | Known empty, nonempty below full, full, active requests. Startup has unknown prior occupancy. Other groups exclude reset edges. |
| Transitions (4) | Enter or leave empty and enter or leave full, comparing pre-edge and post-edge counts |
| Inferred traversals (3) | Complete blocks of 2D accepted writes, 2D accepted reads and 2D accepted pairs since the most recent reset |

At depth 3 no interior count exists. Exclude that bin and its four crosses.
At depth 2 exclude the same five plus near-full and its four crosses because
one word is already near-full. Reset classification uses any intermediate
occupancy. The aggregate sums hits of distinct configuration/bin pairs divided
by applicable pairs. It has 100% functional coverage with zero uncovered bins.
Traffic milestones infer wraparound exercise from accepted transactions.
They do not measure pointer values, RTL lines, branches, toggles or proof of
correctness. The model and replay share code. Directed inputs cover specific
sequences and cannot exclude every possible ordering defect.

### Reports and failure handling

`reports/regression-<id>/result.json` lists the matrix, scope, source digests,
versions, reproduction commands, elapsed times, named outcomes and per-bin
counts, exclusions and gaps. Each configuration has its own run directory
with `lint.log`, compilation and simulation logs, XML, `result.json` and
`cycles.jsonl`. One JSON line records each checked edge. The reader streams
records and keeps at most 16 recent transactions in each mismatch summary.
Full cycle files remain on disk even for passing runs. Storage grows with
cycle count. The finite stimulus plan is materialized in memory.

The Python coordinator returns 0 for success, 1 for `functional_mismatch`
or `coverage_gap`, and 2 for infrastructure errors including incomplete
matrices, missing tests, skips, contradictory XML and invalid evidence.
A failed configuration cannot be hidden by another configuration's coverage.
For partial infrastructure results inspect individual runs before interpreting
counts. The aggregate percentage is withheld if a configuration is invalid.

## Inspect FIFO-001 in Surfer

```sh
make smoke WAVES=1
make mutation-smoke WAVES=1
make regression WAVES=1
```

The default is off. A temporary second simulation root uses `$dumpvars` and
`$dumpfile` to capture VCD without editing the DUT. No GUI launches during
verification. The report's `waveform` field is relative to its `report_dir`.
The VCD checker streams Icarus changes in 1 ps units and compares every rising
edge, input and settled output with the transaction log. A missing, empty or
inconsistent trace fails validation. This parser targets the Icarus FIFO trace
format, not arbitrary VCD dialects. Git ignores the generated files.

Use the directory containing the printed `mutation.json` path for the faulty
trace. Open it manually with `surfer reports/<mutant-id>/trace.vcd`, replacing
the placeholder with the printed directory name. Select `sync_fifo` and add
`clk`, `rst_n`, `wr_en`, `rd_en`, `wr_data`, `rd_data`, `count`, `empty` and
`full`. Optional internal `take_read` and `take_write` aid manual inspection.
At 15 ns the empty FIFO accepts only A5. Just before 25 ns both requests
are accepted with one stored word. At 25 ns the registered output becomes
A5 while 3C enters. The mutant count jumps to 2. Compare the linked baseline
at the same time, where count stays at 1. The failing trace ends at that edge.
