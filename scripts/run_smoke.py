"""Run the original five-cycle trace with the shared FIFO runner."""

import sys

from scripts.fifo_runner import CONFIG as CONFIG
from scripts.fifo_runner import ROOT as ROOT
from scripts.fifo_runner import run as run

if __name__ == "__main__":
    try:
        sys.exit(run()["exit_code"])
    except OSError as exc:
        print(f"Could not save verification evidence: {exc}", file=sys.stderr)
        sys.exit(2)
