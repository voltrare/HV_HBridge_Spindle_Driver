# HV-HB100-10A-R3 — 100 V / 10 A Galvanically Isolated Bidirectional H-Bridge CNC Spindle Driver (Rev 3.0 · Dual-Purpose 1 oz / DIY)

> **Printable PDF Datasheet:** [docs/HV_HBridge_Spindle_Driver_Datasheet_Rev3.pdf](docs/HV_HBridge_Spindle_Driver_Datasheet_Rev3.pdf) · **HTML Version:** [docs/HV_HBridge_Spindle_Driver_Datasheet_Rev3.html](docs/HV_HBridge_Spindle_Driver_Datasheet_Rev3.html) · **DIY Etching Pack:** [fab/diy_plotter/README.md](fab/diy_plotter/README.md)

## 1. Key Features
- **Power Stage (5-MOSFET):** 4× full H-bridge (`Q1–Q4`) + 1× low-side active braking chopper (`Q5`) using Infineon `IPW60R018CFD7` (`600 V`, `18 mΩ max`, `101 A`, CoolMOS™ CFD7, `TO-247-3`).
- **1 oz Copper Qualified (Voronoi Organic Busbars):** Synthesized `28` circular-filleted Voronoi space-filling HV copper shapes (`2,429 mm²` `F.Cu` + `3,586 mm²` `B.Cu` = `6,015 mm²` HV copper, `1,816 mm²` `GNDPWR`; `10–25 mm` effective busbars; laminated `F.Cu /HV_100V` over `B.Cu GNDPWR`) plus `3` pill-shaped inset `F.Mask`/`B.Mask` solder-tinning strips — runs `10 A` reliably on standard low-cost **`1 oz (35 µm)`** JLCPCB boards without needing a `2 oz` upgrade.
- **Dual-Purpose Home Pen-Plotter / DIY Etchable & Edge-Safe:** Hard **`≥ 0.60 mm` (`23.6 mil`)** minimum trace width everywhere (zero neck-downs), **`0` sharp `90°` corners** (`218` native KiCad tangent `PCB_ARC` curves on parallel `0°/45°/90°` buses + curved teardrops on `186/186` non-SOIC pads & `101/101` vias), `101` enlarged DIY-drillable vias (`90× 1.5/0.8 mm` signal & `11× 2.0/1.0 mm` HV, down `34%` from Rev 2's `153`), matched `63.2–73.5 mm` straight gate drops, `28/28` flush THT pins verified for non-PTH `B.Cu` continuity, and strict board-edge & M3 screw-head safety margins (**`≥ 2.10 mm`** logic edges, **`≥ 3.05 mm`** 100 V L/R edges, **`≥ 2.90 mm`** bottom heatsink edge, circular `RULE_AREA` keepouts `Ø 6.1 mm` on `H1/H2` & `Ø 7.1 mm` on `H3/H4`).
- **Reinforced Galvanic Isolation:** 5× Infineon `1ED3122MU12H` isolated gate drivers (`5.7 kVrms` UL 1577, `10 A` source / `9 A` sink, `3 A` Active Miller Clamp @ `2.0 V`) across an uninterrupted **8.85 mm** copper-free PCB barrier (`Y = 27.58–36.43 mm`).
- **3.3 V FPGA & 5 V Controller Ready:** Dual `74HCT245D` (`SOIC-20W`) level-shifting / enable-gating buffers with a **3.00 V** FPGA-safe idle pull-up divider (`R7 10k / R28 15k`, `< 0.001 µA` back-feed into 3.3 V I/O).
- **Hardware Shoot-Through Prevention & Half-Bridge Decoupling:** Cross-coupled `IN+`/`IN-` driver lockout (`PWM_A = PWM_B = 1` forces all 4 H-bridge MOSFETs OFF), asymmetric hardware RC/diode dead-time (**487 ns** HS / **1,071 ns** LS), and `C27`/`C28` (`100 nF / 250 V` film) placed symmetrically `2.7 mm` from Half-Bridge A (`Q1/Q3`) and Half-Bridge B (`Q2/Q4`) midpoints.
- **Active Regenerative Braking:** Independent low-side chopper (`Q5`) driving an external `RX24 20 Ω / 100 W` aluminum wirewound resistor with `D19` (`MBR20200CT` `200 V / 20 A` dual Schottky) flyback clamping.
- **Verified Production Baseline (Rev 3, `dev2`):** **0** KiCad DRC errors / **0** warnings / **0** unconnected items (`--severity-all`, including `2.0 mm` copper-to-edge DRC rule & `H1–H4` rule areas), **11/11** automated Dual-Purpose & safety audit checks passed, and **7/7** `ngspice-46` pre-fabrication simulations passed (unchanged schematic & 93-part BOM).

---

## 2. Quick Specifications Summary

| Specification | Value | Notes |
|---|---|---|
| **Nominal DC Bus Voltage (`J2`)** | **100 V DC** (`24–120 V` rec., `150 V` abs max) | Limited by `D19` (`200 V`); `C25–C28` = `250 V`; MOSFETs = `600 V` |
| **Motor Output Current (`J3`)** | **6 A nominal / 8 A cont. / 10 A peak** | Limited by `F1` (`10 A / 500 V DC` ceramic fuse); `1 oz` Voronoi busbars `10–25 mm` wide |
| **Rated Spindle Power** | **500 W** nominal (`800 W` max @ 100 V) | ~99.6% H-bridge efficiency (`~1.8 W` total loss @ 6 A / 20 kHz) |
| **PWM Frequency & Duty Limit** | **20 kHz** (`10–40 kHz`), **≤ 95% max duty** | Never hold `100%` static DC (bootstrap refresh required) |
| **Active Braking (`J4`, `RX24 20 Ω`)** | **5 A @ 100 V** (`500 W` peak / **≤ 20% PWM** cont.) | Keeps `RX24` within `100 W` steady rating (`≤ 50%` OK `< 2 s`) |
| **Gate-Drive Supply (`J5`)** | **15 V DC** (`12–17 V`, ≥ 0.5–1.0 A isolated) | `1ED3122` UVLO: `10.0 V` ON / `8.0 V` OFF |
| **Logic Supply (`J1.1`)** | **5.0 V DC** (`4.5–5.5 V`, `< 15 mA`) | Isolated from `GNDPWR`; power from FPGA board 5 V rail |
| **Galvanic Isolation** | **5.7 kVrms** / **8.85 mm** PCB gap | Uninterrupted copper-free channel (`Y = 27.58–36.43 mm`) |
| **PCB Dimensions & Stackup** | **100.0 × 100.0 × 1.6 mm**, 2-layer **1 oz Cu** | Dual-Purpose: `$2` JLCPCB `1 oz` OR home pen-plotter / toner-transfer DIY (`≥ 0.60 mm` traces, `101` vias, `≥ 3.05 mm` HV edge margin) |

---

## 3. Connector Pinouts

### `J1` — Isolated Logic Control (`JST-XH B6B-XH-A`, 6-Pin, 2.50 mm)
| Pin | Signal | Direction | Details |
|---:|---|---|---|
| 1 | `+5V` | Power In | `4.5–5.5 V DC` (`< 15 mA`); **do not** connect to 3.3 V rail |
| 2 | `PWM_A_IN` | Input | Forward PWM (`3.3 V / 5 V`), `100 Ω` series + `10 kΩ` pull-down |
| 3 | `PWM_B_IN` | Input | Reverse PWM (`3.3 V / 5 V`), `100 Ω` series + `10 kΩ` pull-down |
| 4 | `EN_N_IN` | Input | Active-LOW Enable (`~EN`): `0 V` = ON, HIGH/float = Coast OFF (`3.00 V` FPGA-safe idle) |
| 5 | `BRK_IN` | Input | Active-HIGH Brake (`3.3 V / 5 V`), works independently of `~EN`, `10 kΩ` pull-down |
| 6 | `GND` | Ground | Logic reference ground (isolated `8.85 mm` from `GNDPWR`) |

### Power Terminals (`J2`–`J5`, HV `GNDPWR` Domain)
| Connector | Package | Pin 1 | Pin 2 |
|---|---|---|---|
| **`J2`** (`HV_100V_IN`) | `MKDS 3/2-5.08` (5.08 mm) | `+100 V DC` In (to `F1` 10 A fuse) | `GNDPWR` |
| **`J3`** (`MOTOR_OUT`) | `MKDS 3/2-5.08` (5.08 mm) | `M+` (Half-Bridge A) | `M-` (Half-Bridge B) |
| **`J4`** (`BRAKE_RES_20R`) | `MKDS 3/2-5.08` (5.08 mm) | `HV_100V` (Fused bus `+`) | `BRK_SW` (`Q5` Drain / `D19` Anode) |
| **`J5`** (`DRV_15V_IN`) | `PT 1,5/2-5.0-H` (5.00 mm) | `+15 V DC` Gate Supply | `GNDPWR` |

---

## 4. Control Logic Truth Table

| `~EN` (`J1.4`) | `PWM_A` (`J1.2`) | `PWM_B` (`J1.3`) | `BRAKE` (`J1.5`) | Active MOSFETs | Mode |
|---|---|---|---|---|---|
| **1 / Float** | X | X | 0 | **None (ALL OFF)** | Fail-Safe Coast (FPGA boot / cable unplugged) |
| **1 / Float** | X | X | **1** | **Q5 ON** (`Q1–Q4` OFF) | Independent Active Braking |
| **0** | **PWM** (≤95%) | 0 | 0 | `Q1 + Q4` (on) / `Q3 + Q4` (off) | **Forward** |
| **0** | 0 | **PWM** (≤95%) | 0 | `Q2 + Q3` (on) / `Q3 + Q4` (off) | **Reverse** |
| **0** | 0 | 0 | 0 | `Q3 + Q4` ON | **Freewheel + Bootstrap Refresh** |
| **0** | **1** | **1** | 0 | **None (ALL OFF)** | **Hardware Shoot-Through Lockout** |

---

## 5. Verified Electrical & Switching Characteristics (`ngspice-46`, 20 kHz)

| Parameter | Measured | Limit / Margin |
|---|---|---|
| Unplugged / Boot `~EN` Voltage & FPGA Back-Feed | `3.000 V` / `0.001 µA` | Strictly `< 3.3 V` FPGA I/O max |
| Hardware Dead-Time (`Q3→Q1` / `Q1→Q3`) | `487 ns` / `1,071 ns` | `0` simultaneous gate overlap @ `100 V / 10 A` |
| Gate-Source Swing (`L_gate = 55 nH`, `15 Ω \|\| SS24`) | `-2.04 V` to `+14.98 V` | Well within `±20 V` `V_GS(max)` |
| Off-State Active Miller Clamp Bump (`100 V / 30 ns`) | `1.05 V` | `<< 3.5 V` MOSFET `V_th` |
| `SS24` Turn-Off Peak / `R15–R19` Avg Power | `2.82 A` / `29.0 mW` | Rated `50 A` surge / `250 mW` (1206) |
| Bootstrap Cold Pre-Charge / Min @ 95% Duty | `60.8 µs` (`2.89 A`) / `13.96 V` | `+5.96 V` above `8.0 V` UVLO OFF |
| H-Bridge Loss (`Q1–Q4`) & Bus Ripple | `1.8 W` (`6 A`) / `3.4 W` (`10 A`), `1.95 Vpp` | Shared heatsink `≤ 4 °C/W` |
| Bulk Cap RMS Ripple (`C25/C26`, worst-case cut) | `1.82 A RMS` per cap | Use `105°C` low-ESR caps rated `≥ 2.5 A RMS` |
| Brake Peak `V_DS` (`Q5` with `D19` vs without) | `109.3 V` vs `621.4 V`! | `D19` (`200 V`) eliminates avalanche spike |
| Worst-Case `110 V` / `12.3 kRPM` Regen Stress | Bus `114.2 V`, FET `271 V/600 V`, `D19` `113 V/200 V` | Soft-start required (`14.5 A` vs `70 A` stall) |

---

## 6. Dual-Purpose Fabrication Options (`fab/`)
1. **Low-Cost JLCPCB `1 oz` (`$2` Tier):** Upload [fab/HV_HBridge_Spindle_Driver_JLCPCB_Gerbers.zip](fab/HV_HBridge_Spindle_Driver_JLCPCB_Gerbers.zip) with standard `1.6 mm`, `2-layer`, `1 oz (35 µm)` copper, HASL. Optionally tin the `3` exposed pill-shaped gold mask strips on `/HV_100V` and `GNDPWR` for additional peak-current margin.
2. **Home Pen-Plotter / Toner-Transfer DIY:** Use the 1:1 artwork in [fab/diy_plotter/](fab/diy_plotter/README.md) (`F_Cu_direct_plot.svg` & `B_Cu_direct_plot_mirrored.svg` for direct resist-pen plotting, or `F_Cu_toner_mirrored.pdf` & `B_Cu_toner_unmirrored.pdf` for laser toner transfer). Drill `0.8 mm` (`90` signal vias) and `1.0 mm` (`11` HV vias), wire-stitch both sides, and lightly tin the Voronoi HV busbars.

## 7. Mandatory Safety, Assembly & Bring-Up Rules
1. **Insulate all 5 MOSFET tabs on the shared heatsink:** Mandatory **TO-247 Sil-Pads + M3 insulating shoulder bushings** (`Q1/Q2 = +100 V`, `Q3 = M+`, `Q4 = M-`, `Q5 = BRK_SW`). Verify `> 10 MΩ` tab-to-heatsink before power-up.
2. **Mounting hardware (`H3`/`H4`):** Use **M3 nylon standoffs/screws** on the two bottom mounting holes (`(4, 86.5)` & `(96, 86.5)`).
3. **Critical parts:** Never omit `D19` (`MBR20200CT`) or `C27/C28` (`2× 100 nF / 250 V` film caps); use a **DC-rated `10 A / 500 V DC` ceramic fuse** in `F1`; leave `D2–D5` unpopulated for 3.3 V FPGA control.
4. **FPGA firmware rules:** Implement a **soft-start ramp** from `0 RPM`, cap motor PWM at **`≤ 95%`**, and cap continuous `BRAKE` PWM at **`≤ 20%`**.
5. **Staged bring-up:** Cold continuity checks → `5 V` logic only → `5 V + 15 V` gate drive → `12–24 V` current-limited test → `100 V` spindle bring-up.
