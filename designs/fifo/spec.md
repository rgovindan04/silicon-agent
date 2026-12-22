# FIFO contract

Use a single rising-edge clock. Support integer `DATA_WIDTH >= 1` and `DEPTH >= 2`, including non-power-of-two depths. Default to 8 bits and 16 entries. Wrap each pointer after index `DEPTH - 1`.

| Port | Direction | Width in bits | Meaning |
| --- | --- | --- | --- |
| `clk` | Input | 1 | Rising-edge clock |
| `rst_n` | Input | 1 | Synchronous active-low reset |
| `wr_en`, `rd_en` | Input | 1 each | Requests sampled at the active edge |
| `wr_data` | Input | DATA_WIDTH | Value to enqueue |
| `rd_data` | Output | DATA_WIDTH | Registered value of the last accepted read |
| `count` | Output | $clog2(DEPTH + 1) | Occupancy from zero through DEPTH |
| `empty`, `full` | Output | 1 each | Assert exactly when count equals zero or DEPTH, respectively |

Reset overrides both requests and clears both pointers, count and read output. After reset, empty is high and full is low. Stored bits need no reset because unread entries are invalidated.

Use occupancy **before the edge** to decide which operations are accepted.

```text
take_read  = rd_en && (count > 0)
take_write = wr_en && (count < DEPTH)
next_count = count + take_write - take_read
```

An accepted read removes the oldest entry. Otherwise the read output holds. An accepted write appends the input. Only accepted operations advance their respective pointers. Flags reflect the updated count after the edge.

| Both requests asserted | Accepted operations | New occupancy |
| --- | --- | --- |
| Empty | Write only, with no bypass to the output | 1 |
| Partially occupied | Read oldest entry and append new entry | Unchanged |
| Full | Read only, discarding the write request | DEPTH − 1 |

## Smoke test

All data values below are hexadecimal. Check the outputs after each rising edge once signal updates settle. A dash denotes ignored write data.

| Cycle | rst_n | wr_en | wr_data | rd_en | rd_data | count | empty | full |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0 | 0 | — | 0 | 00 | 0 | 1 | 0 |
| 2 | 1 | 1 | A5 | 1 | 00 | 1 | 0 | 0 |
| 3 | 1 | 1 | 3C | 1 | A5 | 1 | 0 | 0 |
| 4 | 1 | 0 | — | 1 | 3C | 0 | 1 | 0 |
| 5 | 1 | 0 | — | 1 | 3C | 0 | 1 | 0 |

Cycle 3 is the key check. A faulty counter may report two entries even though the output data is correct. Report the first divergence so the agent can distinguish the original defect from later symptoms.

