# Pre-Fabrication SPICE Simulation Suite (Rev 2)

Self-contained `ngspice` verification suite for the **100V / 10A H-Bridge CNC Spindle Driver (Rev 2)** using KiCad 10's bundled `ngspice.dll` (zero external software installs required).

## How to Run Locally

```powershell
& "C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\bin\python.exe" "C:\Users\VoltRare\HV_HBridge_Spindle_Driver\simulation\run_sim.py"
```

## What It Verifies

| Testbench | Circuit Checked | Output Plot |
|---|---|---|
| `tb1_logic_interlock.cir` | 3.3V FPGA `~EN` 3.0V divider (`R7`/`R28`), `U6`/`U7` (`74HCT245D`), boot fail-safe, `A=B=1` lockout, independent `BRAKE` | `results/tb1_logic_interlock.png` |
| `tb2_deadtime_shootthrough.cir` | Hardware RC/diode dead-time (`1k \|\| 1N4148 + 680pF`) & shoot-through at 100V / 10A | `results/tb2_deadtime_shootthrough.png` |
| `tb3_gate_ringing_clamp.cir` | Gate ringing with Rev 2 `L_gate=55nH` vs pre-audit `180nH`, Active Miller Clamp, `SS24` turn-off pulse, `15Ω` resistor power | `results/tb3_gate_ringing_clamp.png` |
| `tb4_bootstrap_uvlo.cir` | Cold-start pre-charge, `R13(4.7Ω)`/`UF4007` surge, `50%/95%/96%` duty droop vs `1ED3122` 8V/10V UVLO | `results/tb4_bootstrap_uvlo.png` |
| `tb5_hbridge_spindle_drive.cir` | Full 4-MOSFET 500W bidirectional spindle drive (FWD → Freewheel → REV), bus ripple & thermal loss | `results/tb5_hbridge_spindle_drive.png` |
| `tb6_active_braking.cir` | `Q5` active braking chopper, `D19` (`MBR20200CT`) flyback clamping vs no-D19 spike, `RX24 20Ω` power vs duty cycle | `results/tb6_active_braking.png` |
| `tb7_worstcase_motor.cir` | Coupled electromechanical 12kRPM spindle on worst-case `110V` bus (`R_a=1.2Ω`): soft-start vs stall, `10A` cut `C25/C26` ripple, & real regen braking | `results/tb7_worstcase_motor.png` |

Full PASS/FAIL scorecard is written to `results/report.md`, and an interactive plain-English visual guide is at `results/dashboard.html`.
