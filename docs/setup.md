# Development setup

Use a terminal at the repository root. Installation of system packages is
separate from project setup. No credentials or shell startup edits are needed.

## macOS

With Xcode Command Line Tools and Homebrew installed, run

```sh
brew install uv icarus-verilog verilator
```

If Git or Make is missing, run `xcode-select --install` first.

## Ubuntu 24.04 or newer

```sh
sudo apt update
sudo apt install git build-essential iverilog verilator pipx
pipx install uv
export PATH="$HOME/.local/bin:$PATH"
```

The export applies to the current terminal. Repeat it if uv is missing in
a new session. For optional waveform viewing, run `sudo apt install gtkwave`.

## Optional editor and waveform tools

Open the repository root in VS Code. The shared workspace settings select
`.venv`, run pytest discovery under `tests/`, format Python with Ruff on save
and associate `.sv` and `.svh` with SystemVerilog. If VS Code remembers a
different interpreter, use **Python: Select Interpreter** to choose `.venv`.

The preferred optional viewer is Surfer. Check the standalone executable with
`surfer --version` or `make doctor`. The Apple Silicon development machine
already has Surfer 0.5.0. No installation is required there. Neither command
opens a waveform. Missing viewers never block the tests. You can also use the
[Surfer extension for VS Code](https://marketplace.visualstudio.com/items?itemName=surfer-project.surfer).
Open a saved VCD with `surfer path/to/trace.vcd` or use the extension.
See [the FIFO-001 walkthrough](verification.md#inspect-fifo-001-in-surfer).
The workspace recommends extensions without installing them. Waveform files
remain visible in the Explorer but are excluded from text searches.

## Both platforms

```sh
make setup
source .venv/bin/activate
make doctor
make toolchain-test
make check
deactivate
```

Activation is optional for Make. The package supports Python 3.11+.
The .python-version file selects 3.11 for development. uv can download
that interpreter if needed. Use `uv python install 3.11` to provision it
explicitly. The project uses uv.lock for exact resolved dependencies.
Setup uses `--inexact` to preserve unrelated packages already in .venv.
For an exact sync in a dedicated environment, use `uv sync --locked`,
which removes extras. The legacy requirements file is for pip compatibility.

Doctor lists required and optional dependencies. The toolchain test compiles
a temporary inverter, runs Verilator lint and loads cocotb into vvp. Both
possible inputs are tested. A missing, empty, failed or skipped test report
fails the check. Temporary files are removed on exit, including on exceptions.
Saved reports, waveforms and benchmark inputs are outside cleanup scope.

## Troubleshooting

- **Missing tool** — Run `command -v uv make iverilog vvp verilator`.
  Install the missing package above and restart the terminal if necessary.
- **Stale lock** — After an intentional dependency edit, run `uv lock`,
  inspect the diff and run `make setup`. Otherwise restore matching project
  metadata and lockfile from the same revision.
- **Simulator cannot load Python** — Activate .venv and compare
  `python -V`, `cocotb-config --libpython` and `uname -m`. Use a native
  interpreter and simulator for the same architecture. Run `make toolchain-test`
  again and inspect the first loader error before the XML diagnostic.
- **No waveform viewer** — Headless validation needs neither viewer.
  Doctor probes Surfer and GTKWave executables separately from VS Code extensions.
