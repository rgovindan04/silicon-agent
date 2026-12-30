# Architecture and scope

## Directed and smoke verification

The [verification workflows](verification.md) use one [runner](../scripts/fifo_runner.py).
The Make targets select an experiment. A full regression nests seven isolated
configuration runs under one report directory. Each compiles once and runs
23 reset-first cocotb tests in a single vvp process.

```text
design.yaml + matrix entry ─┬─ Verilator lint (directed)
                           ├─ Icarus build → vvp + cocotb → results.xml
                           └─ test vectors → driver → DUT → sampled outputs
                                         └→ deque model → scoreboard
                                                    ↓
                                         ordered cycle evidence
                                                    ↓
                        XML + replay validation + optional VCD check
                                                    ↓
                            coverage per configuration → matrix report
```

The testbench sends shared input vectors to both implementations and checks
all four public outputs. Smoke also checks explicit specification expectations.
The Python runner checks test names, seed, counters, timing and every recorded
transaction. It replays the same model to detect evidence corruption. Model
correctness is tested separately with specification examples. Coverage uses
only checked, settled interface observations. No test reads internal pointers.

[Result validation](../src/siliconagent/verification/results.py) and
[waveform inspection](../src/siliconagent/verification/waveforms.py) live
in the package. The scenario plan and coverage definitions remain with the
FIFO. The regression coordinator aggregates configuration-qualified counts.
A focused test replay reports its partial coverage separately from the full gate.

The runner validates the XML and cycle history together. The mutation
wrapper evaluates three independent runs and records its own decision in
mutation.json. A detected mutation keeps its failing verification verdict.
The separate inverter probe checks only the simulator bridge.

## v0.1 — Reproducible verification

The CLI will select a design. Configuration will resolve paths relative to
design.yaml and supply identical parameters to lint, simulation and the model.
Tool wrappers will run Verilator and Icarus. The verification pipeline will
classify outcomes and reporting will save logs and structured evidence.

The [FIFO model](../designs/fifo/tb/model.py) stores words in a Python deque.
Its length gives occupancy, so a pointer or counter bug in RTL has no direct
counterpart in the model. Instantiate one model per simulated FIFO with the
same width and depth. Call `step` once per rising edge with the sampled inputs.
Compare the returned snapshot to the settled RTL outputs. Begin with reset.

```python
from designs.fifo.tb.model import FifoModel

fifo = FifoModel(data_width=8, depth=16)
fifo.step(rst_n=False)
fifo.step(wr_en=True, rd_en=True, wr_data=0xA5)
expected = fifo.step(wr_en=True, rd_en=True, wr_data=0x3C)
assert (expected.rd_data, expected.count) == (0xA5, 1)
```

## v0.2 — Bounded debugging

The agent will propose RTL patches in an isolated copy. Independent tests
will evaluate changes, with hidden cases reserved for final scoring. Keep
original files intact and require human review. Compare single attempts with
iterative repair under a documented budget.
