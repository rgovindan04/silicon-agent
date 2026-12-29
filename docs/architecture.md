# Architecture and scope

Python unit tests cover the FIFO model and development checks. The inverter probe
uses a fresh temporary directory and checks the simulator's XML for one
passing test. It imports no FIFO files. The package under src is reserved
for the following roadmap from [SiliconAgent.md](../SiliconAgent.md).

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
