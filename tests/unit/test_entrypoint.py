"""Check the temporary module entry point as a user would invoke it."""

import subprocess
import sys


def test_unimplemented_cli() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "siliconagent"], capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 2
    assert "CLI is not implemented" in result.stderr
    assert not result.stdout
