# Rev 4 SPICE Verification Results (ngspice-46, Calibrated CoolMOS CFD7)

*All tests evaluated against quantitative PASS/FAIL limits (zero hard-coded PASS). R45 = 49.9 kΩ, R46 = 49.9 kΩ (99.8 kΩ total).*

## 1. Snubber & Ringing Comparison (100 V & 120 V Regen Ceiling, fwd->rev, J=1e-4, 20 kHz)
*Limits: `V_bus@D19 < 200 V`, `D19 VR < 200 V`, `V_hv(Q1/Q2) < 200 V`, `V_DS(Q1-Q4) < 500 V`.*

| Configuration | V_bus@D19 pk | D19 VR pk | V_hv(Q1/Q2) pk | V_DS(Q1-Q4) pk | M+ min (neg) | \|I_mot\|_pk | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Old list (15R, D17/18, 10R/2.2nF) @100V | 122.2 V | 122.8 V | 248.3 V | 330.3 V | -107.3 V | 9.80 A | **FAIL (baseline)** |
| Rev 4 (33R, no D17/18, 4.7R/4.7nF+0.47uF/1R) @100V | 121.3 V | 123.2 V | 170.3 V | 229.8 V | -39.9 V | 9.80 A | **PASS** |
| Old list @120V bus (regen ceiling) | 141.8 V | 145.5 V | 273.9 V | 350.8 V | -103.5 V | 9.81 A | **FAIL (baseline)** |
| Rev 4 @120V bus (regen ceiling) | 141.1 V | 143.1 V | 192.6 V | 243.7 V | -35.3 V | 9.81 A | **PASS** |

## 2. Normal-Running Brake-Off Verification (24, 48, 100, 105 V, 20 kHz Steady Drive)
*Limits: `max |I_brake| < 10 mA`, `max Q5 V_gs < 0.5 V`, `min(VA_REF - VB_SNS) > 0.10 V`, `min(VA_REF - V_FLOOR) > 0.10 V`.*

| Supply Va | Load (I_mot avg) | Vb_max | VA_REF (min) | VB_SNS (max) | Q5 V_gs (max) | \|I_brake\| (max) | Status |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 24 V | 3.46 A | 23.62 V | 1.302 V | 0.933 V | 0.004 V | **5.302 mA** | **PASS** |
| 48 V | 3.45 A | 47.62 V | 2.389 V | 1.880 V | 0.018 V | **4.684 mA** | **PASS** |
| 100 V | 3.00 A | 99.63 V | 4.744 V | 3.935 V | 0.020 V | **2.525 mA** | **PASS** |
| 105 V | 3.09 A | 104.63 V | 4.971 V | 4.132 V | 0.020 V | **2.424 mA** | **PASS** |

## 3. Snubber Resistor Heating & MOSFET Power Losses (30 kHz & 20 kHz, Rev 4)
*Limits: `P(R39/R40) < 3.0 W` (PR03), `P(R37/R38) < 2.0 W` (PR02), `V_hv_pk < 200 V`, `V_DS_pk < 500 V`.*

| Operating Point | P(R39 4.7R) | P(R40 4.7R) | P(R37 1R) | P(R38 1R) | P_MOSFET (Q1-Q4) | V_hv_pk | V_DS_pk | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 100V steady ~6A @ 30kHz | **0.54 W** | 0.04 W | 0.08 W | 0.08 W | **5.86 W** | 141.6 V | 194.2 V | **PASS** |
| 100V steady ~10A @ 30kHz | **0.61 W** | 0.05 W | 0.10 W | 0.10 W | **7.37 W** | 143.0 V | 202.3 V | **PASS** |
| 100V regen (120V) @ 30kHz | **0.40 W** | 0.01 W | 0.06 W | 0.06 W | **12.28 W** | 154.9 V | 187.7 V | **PASS** |
| 100V steady ~6A @ 20kHz | **0.37 W** | 0.03 W | 0.06 W | 0.06 W | **4.01 W** | 141.5 V | 194.3 V | **PASS** |
| 100V steady ~10A @ 20kHz | **0.41 W** | 0.03 W | 0.07 W | 0.07 W | **5.40 W** | 143.1 V | 201.2 V | **PASS** |

## 4. Motor Range Corners (24/48/72/100 V, Min Inductance, J = 1e-5 to 1e-3, 20 kHz)
*Limits: `|I_mot|_pk <= I_lim + 1.5 A`, `Vb_max (SPICE & Full Stop) < 160 V` (`< 200 V` D19/D20), `V_DS_pk < 500 V`.*

| Corner (Va, L_min, R, J, Limit) | Scenario | \|I_mot\|_pk | Vb_max (SPICE) | I_brk pk (SPICE) | V_DS_pk | Vb_max (Full Stop) | E_RX24 | t_stop | Status |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 24V, 0.12mH, 0.15R, J=1e-5, 10A | fwd_to_rev | **10.01 A** | 40.9 V | 2.04 A | 104.2 V | 53.9 V | 7.4 J | 83 ms | **PASS** |
| 24V, 0.12mH, 0.15R, J=1e-3, 10A | fwd_to_rev | **10.03 A** | 43.2 V | 2.15 A | 112.8 V | 63.9 V | 767.3 J | 8254 ms | **PASS** |
| 48V, 0.25mH, 0.35R, J=1e-4, 10A | fwd_to_rev | **9.99 A** | 68.4 V | 3.41 A | 176.3 V | 82.7 V | 70.8 J | 413 ms | **PASS** |
| 72V, 0.38mH, 0.70R, J=1e-4, 10A | fwd_to_rev | **9.97 A** | 91.8 V | 4.58 A | 205.5 V | 98.7 V | 66.4 J | 276 ms | **PASS** |
| 100V, 0.50mH, 0.80R, J=1e-5, 10A | fwd_to_rev | **9.96 A** | 121.6 V | 6.03 A | 230.6 V | 120.5 V | 5.6 J | 22 ms | **PASS** |
| 100V, 0.50mH, 0.80R, J=1e-3, 10A | fwd_to_rev | **9.98 A** | 122.3 V | 6.06 A | 231.3 V | 122.0 V | 758.7 J | 2148 ms | **PASS** |
| 100V, 1.80mH, 1.20R, J=1e-4, 10A | 10_to_100 | **9.76 A** | 105.6 V | 0.01 A | 187.6 V | — | — | — | **PASS** |
| 100V, 1.80mH, 1.20R, J=1e-4, 5A | fwd_to_rev | **4.86 A** | 117.3 V | 0.00 A | 217.1 V | 120.4 V | 76.5 J | 511 ms | **PASS** |
| 100V, 0.50mH, 0.80R, jam 30%, 10A | jam_30 | **9.84 A** | 101.2 V | 0.01 A | 212.0 V | — | — | — | **PASS** |

## 5. Motor Cable Capacitance False-OC Trip Check (100 V, 30 kHz, 33R Gate + Rev 4 Snubbers)
| Cable C (M+ to M- / shield) | Steady Load | OC Filter (R33/C32) | I_sense pk (TMCS) | False OC_n Trip? |
| :--- | :---: | :---: | :---: | :---: |
| 0.5 nF (+0.2 nF shld) | ~1.1 A | None (0R / DNP) | 5.57 A | **NO (CLEAN)** |
| 2.0 nF (+1.0 nF shld) | ~1.2 A | None (0R / DNP) | 9.93 A | **NO (CLEAN)** |
| 5.0 nF (+2.5 nF shld) | ~1.2 A | None (0R / DNP) | 16.16 A | **NO (CLEAN)** |
| 10.0 nF (+5.0 nF shld) | ~1.1 A | None (0R / DNP) | 22.86 A | **YES (TRIP)** |
| 5.0 nF (+2.5 nF shld) | ~3.2 A | None (0R / DNP) | 18.57 A | **NO (CLEAN)** |
| 10.0 nF (+5.0 nF shld) | ~2.7 A | None (0R / DNP) | 24.44 A | **YES (TRIP)** |
| 10.0 nF (+5.0 nF shld) | ~1.5 A | 100R + 1nF (100ns) | 23.10 A | **YES (TRIP)** |
| 10.0 nF (+5.0 nF shld) | ~2.2 A | 470R + 1nF (470ns) | 26.60 A | **YES (TRIP)** |

## 6. Fault & Fail-Safe Verification (Quantitative Pass/Fail Limits)
*Limits:*
- *Short `M+ -> GNDPWR`: `OC_n` trips (`< 1.0 V`), `Q1` actually shuts off within `2 us` of trip (`I_Q1 < 0.5 A`), `I_Q1_pk < 150 A` (`I_DM = 240 A`), `V_DS_pk < 500 V`, `Vb_max < 200 V`.*
- *`Va` divider OPEN (`12 ms`): Idle `Q5 V_gs < 0.5 V` & `I_brk < 10 mA`; Regen MUST reach backup Zener (`Vb_max >= 139 V`), fire `Q5` (`V_gs >= 10 V`, `I_brk >= 5 A`), and clamp safely (`Vb_max <= 155 V`, `V_DS_pk < 500 V`).*
- *`J6` NC Thermal OPEN + `15 V` @ `13.5 V`: `2.70 V <= V(~EN_BUF) <= 3.30 V`, all MOSFET `V_gs(Q1-Q5) < 0.5 V`, `I_brk < 10 mA`, `2.45 V <= V(TL431) <= 2.55 V`, `I_k(TL431) >= 1.20 mA`.*

| Test | Key Measured Metrics | Verdict |
| :--- | :--- | :---: |
| Short M+ -> GNDPWR (5uH cable) | I_short(TMCS)=19.4 A, I_Q1_pk=55.9 A, V_DS_pk=115.6 V, Vb_max=100.8 V, OC_trip=True, Q1_off<2us=True | **PASS** |
| Short M+ -> GNDPWR (1uH terminal) | I_short(TMCS)=47.9 A, I_Q1_pk=55.1 A, V_DS_pk=148.3 V, Vb_max=101.1 V, OC_trip=True, Q1_off<2us=True | **PASS** |
| Va divider OPEN (12 ms, 100V idle -> regen) | Idle: Q5_Vgs=0.01 V, I_brk=3.04 mA; Regen: Vb_max=141.1 V, Q5_Vgs=15.0 V, I_brk=7.00 A, V_DS_pk=243.7 V | **PASS** |
| J6 NC Thermal OPEN + 15V rail @ 13.5V | V(~EN_BUF)=3.00 V, max Vgs(Q1-Q5)=0.00 V, I_brk=0.00 mA; TL431 V=2.500 V, I_k=1.57 mA | **PASS** |

## 7. Power-Up (C46), 5 V Loss & Dead-Time Tolerance
*Limits: power-up `|I_mot| <= 11.5 A` and `<= 5 A` in the first 5 ms, `Q5 V_gs < 0.5 V`; 5 V loss: all `V_gs < 0.5 V` within 0.1 ms and `Vb < 160 V`; dead time: zero Q1/Q3 overlap, gaps `>= 200 ns`.*

| Test | Key Measured Metrics | Verdict |
| :--- | :--- | :---: |
| 5 V power-up in 2 ms, C46 empty, PWM already on | I_mot pk=3.44 A (0-5 ms), 9.39 A (0-30 ms), VOC(30 ms)=0.575 V, Q5_Vgs=0.04 V | **PASS** |
| 5 V lost while running | max Vgs(Q1-Q5) after loss=0.00 V, Vb_max=100.0 V, I_mot at 3 ms=0.05 A | **PASS** |
| Dead time, nominal | Q3 off -> Q1 on=503 ns, Q1 off -> Q3 on=1048 ns, overlap=False | **PASS** |
| Dead time, worst case R -1%, C -5% | Q3 off -> Q1 on=476 ns, Q1 off -> Q3 on=986 ns, overlap=False | **PASS** |

## Summary
*Solver retries (time step only, same circuit and limits): rev4_corner_0: max step x0.7; rev4_corner_3: max step x0.7*

**ALL QUANTITATIVE CHECKS PASSED (0 failures).**
