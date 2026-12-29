# HV H-bridge spindle driver, Rev 5

Isolated H-bridge that drives a 500 W, 100 V DC brushed CNC spindle in both directions from a 3.3 V FPGA.
One board, 92 x 96.5 mm, 2 layers, 1 oz copper.

Status (29 December 2026): schematic and layout finished, checked and simulated. **Not built or tested on real hardware yet.**

**Start with [rev5/README.md](rev5/README.md):** connectors, rules for the FPGA, limits and how to build it.

## To order the board

Upload `rev5/fab/Rev5_JLCPCB_Gerbers.zip`. It is the only order file on this branch. Print the board on paper at 100 % and try the real parts on it first.

## What is here

| Path | What it is |
|---|---|
| `rev5/` | KiCad projects, order files, parts lists, layout scripts |
| `simulation/rev5/` | SPICE tests, results and graphs |
| `simulation/models/`, `simulation/run_sim_rev4.py` | part models and the SPICE runner that the Rev 5 tests use |
| `scripts/` | script that draws the schematic, and the connection check |
| `HV_Spindle_Local.*` | symbols, footprints and 3D shapes used by both KiCad projects |

## Older boards

Rev 2, 3 and 4 are not on this branch any more. All their files are on the `rev4` branch. Do not order Rev 4 as it is: its supply terminal faces the inside of the board.
