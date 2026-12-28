# HV-HB100-10A-R4 — 24–100 V / 10 A Galvanically Isolated H-Bridge CNC Spindle Driver (Rev 4.0)

> **Status:** Rev 4.0 **Schematic, BOM, SPICE and PCB layout complete** (`HV_HBridge_Spindle_Driver.kicad_pcb` is now the Rev 4 board; not yet built or tested in hardware).
> **Schematic PDF:** [fab/HV_HBridge_Spindle_Driver_Schematic_Rev4.pdf](fab/HV_HBridge_Spindle_Driver_Schematic_Rev4.pdf) · **BOM CSV:** [fab/HV_HBridge_Spindle_Driver_BOM_Rev4.csv](fab/HV_HBridge_Spindle_Driver_BOM_Rev4.csv) · **SPICE Report:** [simulation/results/report_rev4.md](simulation/results/report_rev4.md)

---

## 1. Key Features
- **Closed-Loop Hardware Current Limit (`10 A` / `5 A`):** Isolated Hall sensor `U8` (`TI TMCS1123A5AQDVGR`, `150 mV/A`, `2.7 A` internal hysteresis) in series with `M+` across the galvanic isolation barrier. Jumper `JP1` selects **`10.0 A`** (closed, `VOC = 0.597 V`) or **`5.0 A`** (open, fail-safe, `VOC = 0.299 V`); `C46` (`10 µF`) at `U8` pin 9 filters `VOC` against switching noise. Survives instantaneous PWM jumps (`10→100%`, `100→10%`, `fwd↔rev`), locked-rotor jams, and `M+ → GNDPWR` shorts with **no FPGA ramping required**.
- **Active-Drive Interlock (`74HCT00` + `74HCT08` pre-`74HCT245`):** `U9` (`74HCT00D`) + `U10` (`74HCT08D`) gate `PWM_A`, `PWM_B`, and `EN_G` with `EN_OK = EN_HI & OC_N_FLT` **before** `U7` (`74HCT245D`, `~OE` tied LOW for active low-impedance drive, `~210 ns` OC turn-off). `R36 (470 Ω) || D21 + C35 (220 pF)` prevents low-side re-enable races; `R34 (10 kΩ) / R35 (15 kΩ)` reports `FAULT` to `J1.5` at `3.0 V` (`≤ 0.44 mA` max back-feed into an unpowered 3.3 V FPGA; `D5` DNP).
- **Automatic Supply-Tracking HV-Side Brake (`+15 V / GNDPWR`):** Series Schottky blocking diode `D20` (`MBR20200CT`, both legs paralleled, dedicated `≤ 4 °C/W` heatsink) separates supply `Va` from DC-link `Vb`. `U11` (`TL431AIDBZR`, `R41 = 6.8 kΩ`), `U12` (`LM2903B` dual comparator), and `U13` (`1EDN8511BXUSA1`, `8 V` UVLO) automatically fire `Q5` into the external `RX24 20 Ω / 100 W` brake resistor at **`Vb_on ≈ 1.147 × Va + 5.73 V`** (`~120.4 V` at `100 V` supply, `~1.5 V` hysteresis), with a wire-AND open-`Va` cutoff (`Va < 14.7 V` disables comparator) and a `2 × 68 V` (`1N5266B`) backup overvoltage clamp (`~141 V`).
- **Tamed CoolMOS™ CFD7 Switching Stage (`Q1–Q5`):** 5× Infineon `IPW60R018CFD7XKSA1` (`600 V`, `18 mΩ max`, `TO-247-3`) driven by 4× isolated `1ED3122MU12HXUMA1` (`U1–U4`, `5.7 kVrms`, Active Miller Clamp; `U5` removed) + `U13` (`1EDN8511B` for `Q5`). `D17/D18` removed; `R15–R18 = 33 Ω || SS24`; per-half-bridge `4.7 Ω / 3 W` (`Vishay PR03`) + `4.7 nF / 630 V` (`WIMA FKP1`) switch snubbers and `0.47 µF / 250 V` (`WIMA MKS4`) + `1.0 Ω / 2 W` (`Vishay PR02`) bus dampers keep `V_hv < 200 V` and `D19` reverse voltage `< 145 V`.
- **Series Thermal Stop (`J6`):** NC bimetal thermal switch (`KSD9700-90C-NC`) wired in **series** with `~EN` so overheat, broken wire, or unplugged header immediately stops the H-bridge.
- **3.3 V FPGA / 5 V Controller Interface:** Single `6-pin JST-XH` header (`J1`) needs only `PWM_A`, `PWM_B`, and `~EN` (plus `FAULT` status output). `D2–D5` and `C32` are unpopulated (`DNP`).

---

## 2. Electrical & Thermal Specifications

| Specification | Value | Notes |
|---|---|---|
| **DC Bus Supply (`J2`, `Va`)** | **24–100 V DC** (`105 V` max steady) | **Isolated supply required (`GNDPWR` NOT earthed)** |
| **Motor Output Current (`J3`)** | **6 A nominal / 10 A limit** (`5 A` w/ `JP1` open) | `TMCS1123A5A` hardware limit (`2.7 A` hysteresis) + `F1` `10 A / 500 V DC` fuse |
| **Rated Spindle Power** | **500 W** nominal @ `100 V` | `~99.3%` bridge eff. @ `20 kHz` / `~99.0%` @ `30 kHz` (`6 A`) |
| **Motor Inductance & Inertia** | `L ≥ 0.12 mH @24V`, `0.25 mH @48V`, `0.50 mH @100V` | Verified for `J = 10⁻⁵ .. 10⁻³ kg·m²` |
| **PWM Frequency & Max Duty** | **20–30 kHz**, **≤ 95% @ 20 kHz** (`≤ 92% @ 30 kHz`) | Bootstrap refresh required; no static 100% DC |
| **Auto-Brake Threshold (`Vb_on`)** | **`≈ 1.147 × Va + 5.73 V`** (`~1.5 V` hyst.) | `~33.3 V` @ 24 V · `~60.8 V` @ 48 V · `~120.4 V` @ 100 V · `~141 V` backup clamp |
| **Gate-Drive Supply (`J5`)** | **15 V DC** (`13.5–16.5 V`, ≥ 0.5 A isolated) | `1ED3122` UVLO `10/8 V`; `1EDN8511B` UVLO `8/7 V`; `TL431` `1.57 mA` @ `13.5 V` |
| **Logic Supply (`J1.1`)** | **5.0 V DC** (`4.5–5.5 V`, `< 30 mA`) | Isolated from `GNDPWR`; do not connect to 3.3 V |
| **H-Bridge Loss (`Q1–Q4`, CoolMOS CFD7)** | `4.01 W` (`6 A`) / `5.40 W` (`10 A`) @ `20 kHz` | `5.86 W` (`6 A`) / `7.37 W` (`10 A`) @ `30 kHz` (shared heatsink `≤ 2.5 °C/W`) |
| **Blocking Diode Loss (`D20`, `MBR20200CT`)** | `~4–5 W` (`6 A`) / `~8–10 W` (`10 A`) | Both legs paralleled; dedicated `≤ 4 °C/W` clip-on heatsink |
| **Snubber Resistor Dissipation (`30 kHz`)** | `R39/R40`: **`0.54–0.61 W`** (`PR03 3 W`) | `1.41 W` hard-switched `CV²f` ceiling; `R37/R38 (PR02 2 W)`: `0.08–0.10 W` |
| **Motor Cable Capacitance Limit** | **Clean up to `5 nF`** (`+2.5 nF` shield, ~15–20 m) | `≥ 10 nF` cables false-trip `OC_n`; fit external `10–22 µH` output choke |
| **Galvanic Isolation** | **5.7 kVrms** (`U1–U4`), **5 kVrms** (`U8`) | Target `≥ 8 mm` copper-free PCB barrier in Rev 4 layout (`U8` pad-to-pad gap is `8.1 mm`) |
| **Rev 4 PCB** | **140 × 100 × 1.6 mm**, 2-layer **2 oz Cu** (JLCPCB) | Plated vias required (not for home etching); logic-to-power gap `8.1 mm` minimum; D20 on left edge, `Q1–Q5` on bottom edge for heatsinks |

---

## 3. Connector & Jumper Pinouts

### `J1` — Isolated FPGA / Controller Interface (`JST-XH B6B-XH-A`, 6-Pin, 2.50 mm)
| Pin | Signal | Direction | Details |
|---:|---|---|---|
| 1 | `+5V` | Power In | `4.5–5.5 V DC` (`< 30 mA`); `D1` (`SMAJ5.0A`) ESD clamp |
| 2 | `PWM_A_IN` | Input | Forward PWM (`3.3 V / 5 V`), `100 Ω` + `10 kΩ` pull-down (`D2` DNP) |
| 3 | `PWM_B_IN` | Input | Reverse PWM (`3.3 V / 5 V`), `100 Ω` + `10 kΩ` pull-down (`D3` DNP) |
| 4 | `EN_N_EXT` | Input | Active-LOW Enable (`~EN`), routed in **series** through `J6` (`3.00 V` idle pull-up; `D4` DNP) |
| 5 | `FAULT_OUT` | Output | Active-LOW overcurrent fault (`0 V` = OC tripped, `3.0 V` = OK via `10k/15k`; `D5` DNP) |
| 6 | `GND` | Ground | Logic ground (galvanically isolated from `GNDPWR`) |

### `J6` & `JP1` — Thermal Stop & Current Limit Selection
| Ref | Package | Function |
|---|---|---|
| **`J6`** (`THERM_SW_NC`) | `JST-XH B2B-XH-A` (2-Pin) | NC bimetal switch on `RX24` in **series** with `~EN` (Pin 1 = `EN_N_EXT`, Pin 2 = `EN_N_IN`). Fit jumper link if unused. |
| **`JP1`** (`ILIM_10A/5A`) | `1×2` `2.54 mm` Header + Shunt | **Closed = `10 A`** limit (`R29 = 7.32 kΩ` / `R31 = 1.00 kΩ`); **Open = `5 A`** limit (`+R30 = 8.25 kΩ`). |

### Power Terminals (`J2`–`J5`, HV `GNDPWR` Domain)
| Connector | Package | Pin 1 | Pin 2 |
|---|---|---|---|
| **`J2`** (`HV_100V_IN`) | `Phoenix MKDS 3/2-5.08` | `+24..100 V DC` In (to `F1` `10 A / 500 V DC` fuse) | `GNDPWR` (isolated) |
| **`J3`** (`MOTOR_OUT`) | `Phoenix MKDS 3/2-5.08` | `M+` (post-`U8` `TMCS1123A5A`) | `M-` (Half-Bridge B) |
| **`J4`** (`BRAKE_RES_20R`) | `Phoenix MKDS 3/2-5.08` | `HV_100V` (`Vb` post-`D20`) | `BRK_SW` (`Q5` Drain / `D19` Anode) |
| **`J5`** (`DRV_15V_IN`) | `Phoenix PT 1,5/2-5.0-H` | `+15 V DC` (`13.5–16.5 V`) | `GNDPWR` |

---

## 4. Control Logic Truth Table

| `~EN` (`J1.4` + `J6`) | `OC_n` (`U8`) | `PWM_A` | `PWM_B` | `Q1–Q4` State | `J1.5` (`FAULT`) | Mode |
|---|---|---|---|---|---|---|
| **1 / Float / `J6` Open** | X | X | X | **ALL OFF** | Tracks `OC_n` | Fail-Safe Coast / Thermal Stop |
| X | **0** (`\|I\| ≥ I_lim`) | X | X | **ALL OFF** (hyst. reset `I_lim − 2.7 A`) | **`0 V` (LOW)** | Hardware Overcurrent Chop |
| **0** | **1** | **PWM** | 0 | `Q1+Q4` (on) / `Q3+Q4` (off) | `3.0 V` (HIGH) | **Forward** |
| **0** | **1** | 0 | **PWM** | `Q2+Q3` (on) / `Q3+Q4` (off) | `3.0 V` (HIGH) | **Reverse** |
| **0** | **1** | 0 | 0 | `Q3+Q4` ON | `3.0 V` (HIGH) | **Freewheel + Bootstrap Refresh** |
| **0** | **1** | **1** | **1** | **ALL OFF** | `3.0 V` (HIGH) | **Hardware Shoot-Through Lockout** |

*Active braking (`Q5`) is completely autonomous on the HV side (`Vb ≥ 1.147 × Va + 5.73 V`, backup clamp `~141 V`) and operates independently of `~EN` and `OC_n`.*

---

## 5. Verified SPICE Results Summary (`ngspice-46`, 38 Runs incl. `C46` — All Quantitative Checks Passed)

*(Full tables and limits in [simulation/results/report_rev4.md](simulation/results/report_rev4.md).)*

| Verification Check | Measured Rev 4 Result | Limit / Margin | Status |
|---|---|---|---|
| **Snubber Ringing @ `100 V` Regen (`20 kHz`)** | `Vb = 121.3 V`, `D19 VR = 123.2 V`, `V_hv = 170.3 V`, `V_DS = 229.8 V` | Bus & `D19 < 200 V`, `V_DS < 500 V` | **PASS** |
| **Snubber Ringing @ `120 V` Ceiling (`20 kHz`)** | `Vb = 141.1 V`, `D19 VR = 143.1 V`, `V_hv = 192.6 V`, `V_DS = 243.7 V` | Bus & `D19 < 200 V`, `V_DS < 500 V` | **PASS** |
| **Normal-Run Brake-Off (`24, 48, 100, 105 V`)** | `Q5 V_gs ≤ 0.020 V`, `\|I_brake\| ≤ 5.3 mA` AC (`0 mA` DC) | `< 10 mA`, `V_gs < 0.5 V` | **PASS** |
| **Snubber Heating (`100 V`, `30 kHz`, `6–10 A`)** | `R39 = 0.54–0.61 W`, `R37/R38 = 0.08–0.10 W`, `P_FET = 5.86–7.37 W` | `PR03 < 3 W`, `PR02 < 2 W` | **PASS** |
| **Motor Range Corners (`24–100 V`, `J = 10⁻⁵..10⁻³`)** | `\|I_mot\| ≤ 10.03 A` (`10 A`), `4.86 A` (`5 A`), `Vb ≤ 122.3 V` | `≤ I_lim + 1.5 A`, `Vb < 160 V` | **PASS** |
| **Cable Capacitance False-`OC_n` (`100 V`, `30 kHz`)** | Clean `0.5–5.0 nF`; trips at `10 nF` (`+5 nF` shield) | `≤ 5 nF` (~15–20 m cable) clean | **Verified** |
| **Short `M+ → GNDPWR` (`5 µH` & `1 µH`)** | `I_short = 19.4 / 47.9 A`, `I_Q1 ≤ 55.9 A`, `V_DS ≤ 148 V`, `Q1` off `< 2 µs` | `I_Q1 < 150 A`, `V_DS < 500 V` | **PASS** |
| **`Va` Divider Open (`12 ms`, idle → regen)** | Idle: `V_gs = 0.01 V`, `I_brk = 3.0 mA`; Regen: **`141.1 V`**, `V_gs = 15.0 V`, `I_brk = 7.00 A` | Idle OFF; backup clamps `139–155 V` | **PASS** |
| **`J6` Open + `15 V` @ `13.5 V`** | `~EN = 3.00 V`, `Q1–Q5 V_gs = 0.00 V`, `TL431 = 2.500 V` (`1.57 mA`) | `2.7–3.3 V`, `< 0.5 V`, `I_k ≥ 1.2 mA` | **PASS** |
| **`5 V` Power-Up (`C46` empty, PWM already on)** | `I_mot ≤ 3.44 A` (first `5 ms`), `≤ 9.39 A` after; `Q5` stays off | `≤ 5 A` / `≤ 11.5 A` | **PASS** |
| **`5 V` Lost While Running** | All `V_gs = 0.00 V`, `Vb ≤ 100.0 V` | `< 0.5 V`, `< 160 V` | **PASS** |
| **Dead Time (RC worst case −1 % / −5 %)** | Gaps `476 ns` / `986 ns`, no `Q1/Q3` overlap | `≥ 200 ns` | **PASS** |

---

## 6. Mandatory Safety & System Integration Rules
1. **External `100 V` PSU / Contactor Thermal Trip REQUIRED:** `J6` stops the H-bridge via `~EN`, but **cannot** stop a failed-short braking MOSFET `Q5` (`100 V / 20 Ω = 5 A / 500 W`, which will NOT blow the `10 A` `F1` fuse). Mount a second thermal cutout (or contactor/PSU-disable interlock) on the `RX24` brake resistor to cut the `100 V` supply on over-temperature.
2. **Isolated `100 V` Supply Only:** Single-phase `M+` current sensing (`U8`) assumes an **isolated `24–100 V` DC bus** with `GNDPWR` floating relative to earth (a short from `M-` to earth would bypass `U8` if `GNDPWR` were earthed).
3. **Heatsink Isolation:** Fit **TO-247 Sil-Pads + M3 insulating shoulder bushings** on all 5 MOSFETs (`Q1–Q5`) on the shared heatsink (`> 10 MΩ` check before power-up). Give `D20` (`ITO-220AB`) its own `≤ 4 °C/W` clip-on heatsink (both outer legs paralleled).
4. **Critical Components & DNP Parts:** Install a **500 V DC rated `10 A` ceramic fuse** (`Littelfuse 0505010.MX500P`) in `F1`. Leave **`D2–D5` and `C32` unpopulated (`DNP`)**.
5. **PWM Duty Limit:** Keep motor PWM **`≤ 95%` at 20 kHz** (`≤ 92%` at 30 kHz) to maintain high-side bootstrap charge.
6. **Wait After Switch-Off:** `C25/C26` can stay charged after the supply is unplugged (`100 V → 50 V` takes `~70 s`, `→ 10 V` takes `~4 min`). Wait `5 min` and **measure `HV_100V` to `GNDPWR`** before touching the board.
