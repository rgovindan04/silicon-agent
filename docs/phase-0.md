# Phase 0 lab notes

## Toolchain observed on Apple silicon

| Tool | Version | Role |
| --- | --- | --- |
| Python | 3.11.6 | Runs the local environment |
| PyYAML | 6.0.5 | Reads design settings |
| pytest | 9.2.0 | Checks the Python framework |
| Verilator | 5.054 | Lints RTL for potential problems |
| Icarus Verilog and vvp | 12.0 | Compile and run simulations |
| cocotb | 2.1.0 | Drives and observes simulator signals from Python |

The virtual environment isolates Python packages. The simulator and linter
are separate executables on PATH. The current dependency definitions are in
pyproject.toml and uv.lock. See [setup](setup.md) for current commands.

A temporary inverter passed lint and both input values in a cocotb simulation.
The embedded interpreter reported Python 3.11.9 while the shell reported
3.11.6. If investigating simulator issues, record both versions.

## First exercise — size the FIFO state

Read the [port table](../designs/fifo/spec.md). A pointer selects a storage
slot. The count records how many slots are occupied. For a depth of three,
a pointer represents 0 through 2 and count represents 0 through 3. Both fit
in two bits, but the pointer must explicitly wrap from 2 to 0.

1. Repeat this calculation at depth 16. How many bits does each need?
2. In [sync_fifo.sv](../designs/fifo/rtl/sync_fifo.sv), write just the
   parameterized module declaration, ports and closing `endmodule`.
   Use the contract for directions, widths and default values.
3. From the repository root, check the declaration with
   `iverilog -g2012 -tnull -s sync_fifo designs/fifo/rtl/sync_fifo.sv`.
   This checks that the module can be compiled without generating a simulation.

## Next milestones

- Implement synchronous reset and accepted operations. Decide acceptance
  from the occupancy immediately before each rising edge.
- Model the queue with a Python deque. Using a different representation
  reduces the chance of repeating a pointer bug in the checker.
- Add a cocotb runner and `make smoke` for the five contract cycles.
  In cycle 3, A5 leaves and 3C enters. Count must stay at one.
- In a disposable copy, deliberately increment count on simultaneous success.
  Confirm the first mismatch is cycle 3, save the inputs as FIFO-001 and
  rerun the clean design. This shows whether the checker detects a real defect.
