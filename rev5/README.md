# Rev 5: one-board isolated H-bridge spindle driver

Drives a 500 W, 100 V DC, 6 A brushed CNC spindle in both directions from a 3.3 V FPGA.
One board, 92 x 96.5 mm, 2 layers, 1 oz copper. 93 fitted parts.

Status (29 December 2026): schematic and layout finished, **not built or tested on real hardware yet**.

## What is in this folder

| Path | What it is |
|---|---|
| `driver_board/` | KiCad 10 project of the motor driver (schematic, PCB, voltage rules) |
| `brake_board/` | Schematic of an optional brake board. Not needed for normal use, no layout |
| `fab/` | JLCPCB order file (`Rev5_JLCPCB_Gerbers.zip`), schematic PDFs, pictures, KiCad reports |
| `BOM_Rev5.csv`, `BUY_LIST_Rev5.csv` | Every part, and what still has to be bought |
| `layout_scripts/` | Scripts that placed and routed the board |
| `../simulation/rev5/` | SPICE scripts and results |
| `../scripts/build_sch_rev5.py`, `check_rev5.py` | Script that draws the schematic, and the connection check |

The `.kicad_sch` and `.kicad_pcb` files are the master. The scripts are kept as history.

## Connectors

| Name | Printed text | Pins |
|---|---|---|
| J1 | PMOD numbering, 2x6 male | 1 AH, 2 AL, 3 BH, 4 BL, 5 GND, 7 HB, 8 OC_N, 9 READY, 11 GND. 6, 10 and 12 not connected |
| J2 | SUPPLY IN | 1 +100 V (8 A fuse in the wire), 2 0 V, 3 +15 V |
| J3 | MOTOR OUT | 1 M+, 2 empty, 3 M- |
| J4 | BRAKE BOARD OUT / NOT FOR SUPPLY | 1 +100 V, 2 0 V, 3 +15 V. Do not solder. The holes are live |
| J5 | +5V GND | 1 +5 V (4.5 to 5.5 V, never above 6 V), 2 GND |

EBAZ4205 `DATA1` to J1: 5 to 1 (AH), 6 to 2 (AL), 7 to 3 (BH), 8 to 4 (BL), 9 to 7 (HB), 11 to 8 (OC_N), 13 to 9 (READY), 3 to 5 (GND), 4 to 11 (GND). `DATA1` pins 1 and 2 are power inputs, leave them open.

## Rules the FPGA must follow

1. HB: a square wave of 5 kHz or more. If it stops, the board turns everything off.
2. About 0.4 us dead time between high and low of one leg, 95 % PWM maximum.
3. Forward: AH = PWM, BL on, AL a 2 us pulse. Reverse: the same with A and B swapped.
4. OC_N low while driving: all four lines low for 20 us. In full brake keep AL + BL on.
5. Still tripping after 50 ms: stop.
6. Before reversing: full brake until the motor has stopped. The board has no speed sensor, so use a timer.

## Supplies

- 100 V 6 A and 15 V 1 A share their 0 V at J2 pin 2.
- 5 V for J5 and the FPGA is a separate supply. **Never join FPGA GND to the power 0 V.**
- An emergency stop cuts the AC side of the 100 V supply only. Keep 15 V and 5 V on so the motor can brake.

## Design decisions

- **One board, control in the FPGA.** Rev 4 did more in hardware. Rev 5 leaves PWM and dead time to the FPGA and keeps only protection on the board.
- **No brake resistor.** Full brake turns the energy into heat in the motor and the bus stays at 100 V.
- **Current limit in the motor wire (U8, TMCS1123).** About 6.9 A by calculation, 5.8 to 7.9 A with tolerances.
- **Over-voltage stop (D2 + D3 + U6).** Two 68 V Zeners in series, turns everything off at about 145 V.
- **D20** stops braking energy from going back into the 100 V supply.
- **MOSFETs and D20 lie flat under the board** and use the chassis as heatsink. The five 5.4 mm holes are for the Allen key. The M3 screws go into the MOSFETs before the board goes on. A 5 mm cap head also fits through the hole, a standard 5.5 mm head does not.
- **J3 stays 3-way** with the middle empty, so M+ and M- are far apart.
- **Gate resistors R19 to R22 are 100 ohm** (33 ohm before 29 December). They slow down the switch-on and cut the voltage spike inside the MOSFETs from about 460 V to about 180 V at full load, for about 0.4 W more heat. More or bigger capacitors do not do this: the spike is made by the MOSFET legs, behind the capacitors.
- **Snubbers R29/C18 and R30/C19** calm the ringing. Fit them.

## Checks done

| Check | Result |
|---|---|
| KiCad ERC and DRC, schematic against PCB | 0 errors, 0 unconnected |
| FPGA side to power side copper | 8.1 mm |
| Switching loop from the copper (PyPEEC) | 8.8 nH for the board, about 24.5 nH with the bent MOSFET legs |
| Motor path in the copper | about 23 mohm, about 6 C rise at 5 A and 22 C at 10 A |
| Order zip against the board (`fab/ORDER_CHECK.txt`) | same copper, mask, holes, edge and text |
| Pin numbers of U1 to U4, U8 and Q1 to Q4 against the makers' datasheets | match |
| SPICE, 29 motor operations | pass |
| SPICE, 25 operations at 2 ohm and 3.5 ohm with the wiring of the real board | pass, highest MOSFET spike 335 V (limit 600 V) |

Results are in `../simulation/rev5/`. Motor values used: 3.5 ohm (also 2 ohm), Ke 0.0628 V s/rad. The 1.8 mH and the rotor inertia of 1e-4 kg m2 are guesses.

## Known limits

- M- touching +100 V in forward, or 0 V in reverse, is not covered by the current sensor and can destroy a MOSFET.
- The 5 V and 15 V inputs have no protection against swapped wires or too much voltage.
- Reversing without braking first: the bus rises to about 150 V, the board switches off, and the spikes are the highest of all operations (335 V on the MOSFET, 185 V on the 250 V capacitors).
- The spike heights are estimates from models. Check them with an oscilloscope on the first board, at low voltage first.
- Connecting a live 100 V supply gives a very large current pulse into the capacitors. Switch the supply on at its AC side.

## Building it

1. Before ordering, print the board at 100 % and lay the real MOSFETs, D20, terminals and big capacitors on it.
2. 10 mm standoffs or longer, never shorter: the M3 cap heads (3 mm high) stay under the board, with about 1.7 mm of air above them. No thick washers. Chassis earthed. One silicone sheet of about 70 x 25 mm under all four MOSFETs (they sit only 0.3 mm apart, single pads would overlap), and a pad under D20 if its back is metal.
3. Screw the MOSFETs and D20 to the chassis loosely, put the board on, tighten the screws through the holes with the Allen key, then solder the legs. Keep the legs as short as you can: they make most of the voltage spike.
4. Cut the legs of the top parts short. The MOSFETs sit right below them.
5. First power-on at low voltage with a current limit.
6. After switching off, wait at least one minute before touching the board. The capacitors fall below 60 V after about 20 s and below 30 V after about 46 s (SPICE). The red LED D14 shows that they are still charged, but check with a meter.

## History

- **28 December 2026:** Rev 5 started as two boards (driver and brake). Simulations showed the brake resistor is not needed, so the driver became one board with the brake board as an option.
- **28 to 29 December:** parts reduced, FPGA connector changed to PMOD, 5 V moved to its own input, MOSFETs turned flat under the board.
- **29 December:** the full simulation was repeated with the "all lines off for 20 us" rule. M+ touching +100 V now survives (before about 160 A). The rule "brake before reversing" was added to the sheet.
- **29 December:** layout made. The three screw terminals first faced the inside of the board and were turned round.
- **29 December:** wiring values taken from the real copper and the MOSFET legs. The spike inside the MOSFETs was higher than the earlier runs showed, which left out the legs. R19 to R22 changed from 33 to 100 ohm. No track moved, so the Gerber files are the same.
- **29 December:** checked before ordering: zip against the board, pins against the datasheets, all 262 pins of the driver board against the planned circuit. No errors found.
- **29 December:** screw holes made smaller, from 7 to 5.4 mm, and the copper brought closer to them (1 mm from the hole edge), 186 mm2 more copper. The net classes are now stored as patterns, because KiCad deleted them when the schematic was opened, and then the 8 mm isolation rule no longer checked anything.

**Rev 4 warning:** Rev 4 and older are on the `rev4` branch, not here. The supply terminal of the Rev 4 PCB also faces the inside of the board, and its other large terminals use the same rotation. This is not fixed. Do not order Rev 4 as it is.
