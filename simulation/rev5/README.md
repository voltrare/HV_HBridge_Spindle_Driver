# Rev 5 SPICE tests

The circuit is built from the KiCad netlist (`driver_now.net`), so it holds the same parts and connections as the schematic.

Run from the top folder of the repository with KiCad's Python:

```
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" -B -X utf8 -u simulation\rev5\s2.py
```

| File | What it does | Result |
|---|---|---|
| `s2.py` | 29 motor operations: start, full load, brake, reverse, jam, shorts, lost supplies | `results_all_operations.txt` |
| `s4.py` | the 9 hardest cases with the loop inductance of the real layout | `results_real_layout.txt` |
| `n2.py` | each section of the board on its own | `results_sections.txt` |
| `s3.py` | reversing without braking first | |
| `n1.py` | makes the SPICE circuit from the netlist (used by the others) | |
| `n3.py` | the list of operations and the stress of every part (used by the others) | |
| `n4.py`, `n5.py` | table of part stress, extra cases | |
| `r5.py` to `r8.py` | older helpers that `n1.py` still uses | |
| `components_fixed.lib` | part models. A helper capacitor that falsely switched the gate driver model was fixed | |
| `history/` | earlier experiments that led to this design. Kept as a record, some need older files and no longer run | |

After a schematic change, export the netlist again:

```
kicad-cli sch export netlist -o simulation\rev5\driver_now.net rev5\driver_board\driver_board.kicad_sch
```

Reading a result line: `i` motor current, `bus` the 100 V rail, `at bridge` the highest spike at the MOSFETs, `both on` time with both MOSFETs of a leg on (must be 0), `lift` false gate voltage (must stay well under 3 V), `trips` how often the current limit acted.

These are models. The motor inductance and rotor inertia are guesses, and nothing here replaces a test on the real board.
