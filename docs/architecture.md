# Architecture and scope

Today the only executable paths are development checks. The inverter probe
uses a fresh temporary directory and checks the simulator's XML for one
passing test. It imports no FIFO files. The package under src is reserved
for the following roadmap from [SiliconAgent.md](../SiliconAgent.md).

## v0.1 — Reproducible verification

The CLI will select a design. Configuration will resolve paths relative to
design.yaml and supply identical parameters to lint, simulation and the model.
Tool wrappers will run Verilator and Icarus. The verification pipeline will
classify outcomes and reporting will save logs and structured evidence.

The FIFO's independent queue model will track transactions. Reusing RTL
pointer logic in the model could reproduce a pointer bug on both sides of
the comparison. Start with the [five-cycle trace](../designs/fifo/spec.md),
then add seeded regression and controlled defects.

## v0.2 — Bounded debugging

The agent will propose RTL patches in an isolated copy. Independent tests
will evaluate changes, with hidden cases reserved for final scoring. Keep
original files intact and require human review. Compare single attempts with
iterative repair under a documented budget.
