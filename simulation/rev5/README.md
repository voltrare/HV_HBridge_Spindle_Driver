# Rev 5 SPICE tests

The circuit is built from the KiCad netlist (`driver_now.net`), so it holds the same parts and connections as the schematic.

Run from the top folder of the repository with KiCad's Python:

```
"%LOCALAPPDATA%\Programs\KiCad\10.0\bin\python.exe" -B -X utf8 -u simulation\rev5\s2.py
```

| File | What it does | Result |
|---|---|---|
| `s2.py` | 29 motor operations: start, full load, brake, reverse, jam, shorts, lost supplies | `results_all_operations.txt` |
| `real_layout.py` | **newest:** 25 operations at 2 ohm and 3.5 ohm, wiring values of the finished board with the MOSFET legs, voltages on the chip, R19 to R22 = 100 ohm | `results_real_layout_100ohm.txt` |
| `real_layout.py`, 4 check runs | the final board with 5.4 mm screw holes and the copper closer to them. The other results were made with the 7 mm holes, the difference is 1 to 3 % | `results_final_holes.txt` |
| `real_layout.py 1.5 1.0 ...` | the same for a motor of 1.5 ohm and 1 ohm, 5 operations. At 1 ohm the full brake reaches 75 A, close to the 80 A of U8 | `results_low_resistance.txt` |
| `real_layout.py` with `RGON=33` | the board before the change, 33 ohm gate resistors, 2 ohm motor | `results_real_layout_33ohm.txt` |
| `real_layout.py` with `RGON=33`, `WIRING=perfect` | the schematic alone, without copper and MOSFET legs, 2 ohm motor | `results_schematic_33ohm.txt` |
| `spike_vs_capacitor.py` | what lowers the MOSFET spike: more capacitors, a part on the legs, or a bigger gate resistor | `results_spike_vs_capacitor.txt` |
| `s4.py` | older: 9 cases with an estimated loop, without the MOSFET legs, R19 to R22 = 33 ohm. Its spikes are too low | `results_real_layout.txt` |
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

`real_layout.py` measures on the chip inside the MOSFET. There `both on` counts every moment with both gates above 4 V, about 25 ns per switching edge while the voltage swings. This is normal and its heat is included in `MOSFET W`. `chip Vds` must stay below 600 V and `bridge capacitors` below 250 V. The wiring values come from `../../rev5/layout_scripts/copper_values.py`.

`results_all_operations.txt`, `results_sections.txt` and the pictures in `graphs/` were made with 33 ohm gate resistors.

These are models. The motor inductance and rotor inertia are guesses, and nothing here replaces a test on the real board.
