"""VCD values are sampled after all changes in a timestamp."""

import json
from pathlib import Path

import pytest

from siliconagent.verification.results import ResultError
from siliconagent.verification.waveforms import validate_vcd

TRACE = """$timescale
1ps
$end
$var wire 1 ! clk $end
$var wire 1 " rst_n $end
$var reg 8 # rd_data $end
$enddefinitions $end
#0
0!
0"
b0 #
#5000
1!
bx #
"""


@pytest.mark.parametrize("directed", [True, False])
def test_waveform_evidence(tmp_path: Path, directed: bool) -> None:
    row = {"time_ns": 5, "inputs": {"rst_n": False}, "actual": {"rd_data": "XXXXXXXX"}}
    if directed:
        (tmp_path / "cycles.jsonl").write_text(json.dumps(row) + "\n")
    else:
        (tmp_path / "evidence.json").write_text(json.dumps({"history": [row]}))
    path = tmp_path / "trace.vcd"
    path.write_text(TRACE)
    validate_vcd(tmp_path, directed=directed)
    for bad in [
        "",
        TRACE.replace("5000", "4999"),
        TRACE.replace("bx", "b0"),
        TRACE.replace("rd_data", "other"),
        TRACE + "#10000\n0!\n#15000\n1!\n",
    ]:
        path.write_text(bad)
        with pytest.raises(ResultError):
            validate_vcd(tmp_path, directed=directed)
