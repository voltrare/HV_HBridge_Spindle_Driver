# How the Rev 5 board was placed and routed

Kept as a record. The master is `../driver_board/driver_board.kicad_pcb`: edit that in KiCad. Running these scripts again would overwrite later hand edits.

They ran in a Linux workspace, so the paths inside (`/r5/...`, `/opt/dv`) must be changed before they work elsewhere.

| File | Job |
|---|---|
| `place.py`, `logic.py` | position of every part |
| `plan.py` | voltage gaps, copper areas, via groups |
| `build.py` | makes the board from the netlist and checks for overlaps |
| `mkroute.py`, `route.cpp`, `route.out` | the router, its input maker and the tracks it found |
| `finish.py`, `dress.py`, `texts.py` | tracks, copper, KiCad rules, printed text |
| `order_check.py` | **run this before ordering:** KiCad checks, the order zip against the board, and room for the parts under the board. Result in `../fab/ORDER_CHECK.txt` |
| `drc.sh`, `iso.py` | KiCad check and a separate check of the isolation gap |
| `loop_inductance.py` | first estimate of the switching loop from the copper |
| `export_copper.py`, `copper_values.py` | resistance, inductance and heat of the finished copper (PyPEEC) |
| `fixfp.py`, `link.py`, `models.py` | flat MOSFET footprints and their simple 3D shapes |
| `schematic_checks.sh`, `all.sh` | run everything in order |

The final labels (SUPPLY IN, MOTOR OUT, BRAKE BOARD OUT, NOT FOR SUPPLY) were added directly to the board file and also written into `texts.py`.
