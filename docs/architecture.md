# Architecture and scope

The permanent [FIFO smoke workflow](verification.md) lives in scripts and
designs/fifo/tb. It runs independently of the planned production CLI.

```text
design.yaml → runner → iverilog → vvp + cocotb
                                       │
             contract inputs ──┬───────┴─→ RTL outputs
                               └→ model → expected outputs ← contract check
                                      │
                              scoreboard → evidence.json
                      cocotb → results.xml
                               both → result.json
```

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
