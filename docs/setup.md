# Development setup

Use a terminal at the repository root. Installation of system packages is
separate from project setup. No credentials or shell startup edits are needed.

## macOS

With Xcode Command Line Tools and Homebrew installed, run

```sh
brew install uv icarus-verilog verilator
```

If Git or Make is missing, run `xcode-select --install` first.
The old GTKWave app is incompatible with recent macOS releases. See the
[GTKWave macOS guide](https://gtkwave.github.io/gtkwave/install/mac.html).
The community formula currently builds a development snapshot only. If that
tradeoff is acceptable, the optional command is
`brew install --HEAD randomplum/gtkwave/gtkwave`. Skip it for a stable-only setup.

## Ubuntu 24.04 or newer

```sh
sudo apt update
sudo apt install git build-essential iverilog verilator pipx
pipx install uv
export PATH="$HOME/.local/bin:$PATH"
```

The export applies to the current terminal. Repeat it if uv is missing in
a new session. For optional waveform viewing, run `sudo apt install gtkwave`.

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
- **No waveform viewer** — GTKWave is optional. Headless validation works
  without a GUI. A stale Homebrew receipt alone does not verify installation.
