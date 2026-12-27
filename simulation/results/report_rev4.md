# Rev 4 SPICE Verification Results (ngspice-46, Calibrated CoolMOS CFD7)

## 1. Snubber & Ringing Comparison (100 V & 121 V Regen fwd->rev, J=1e-4, 20 kHz, Target: D19/Bus < 200 V)
| Configuration | V_bus@D19 pk | D19 VR pk | V_hv(Q1/Q2) pk | V_DS(Q1-Q4) pk | M+ min (neg) | \|I_mot\|_pk | Status |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| Old list (15R, D17/18, 10R/2.2nF) @100V | 107.2 V | 107.1 V | 229.1 V | 311.6 V | -107.8 V | 10.07 A | HIGH RINGING |
| Rev 4 (33R, no D17/18, 4.7R/4.7nF+0.47uF/1R) @100V | 106.2 V | 106.1 V | 152.9 V | 219.0 V | -43.0 V | 10.07 A | PASS (<200V) |
| Old list @120V bus (regen ceiling) | 122.5 V | 122.3 V | 250.9 V | 331.1 V | -105.3 V | 10.08 A | HIGH RINGING |
| Rev 4 @120V bus (regen ceiling) | 121.4 V | 121.3 V | 170.8 V | 228.8 V | -37.2 V | 10.08 A | PASS (<200V) |

## 2. Snubber Resistor Heating & MOSFET Power Losses (30 kHz & 20 kHz, Rev 4)
| Operating Point | P(R39 4.7R Q1) | P(R40 4.7R Q2) | P(R37 1R) | P(R38 1R) | P_MOSFET (Q1-Q4) | V_hv_pk | V_DS_pk |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 100V steady ~6A @ 30kHz | **0.53 W** | 0.04 W | 0.08 W | 0.08 W | **5.77 W** | 140.5 V | 193.9 V |
| 100V steady ~10A @ 30kHz | **0.61 W** | 0.05 W | 0.10 W | 0.10 W | **7.26 W** | 142.5 V | 201.3 V |
| 100V regen (121V) @ 30kHz | **0.28 W** | 0.01 W | 0.05 W | 0.05 W | **12.89 W** | 137.8 V | 177.7 V |
| 100V steady ~6A @ 20kHz | **0.37 W** | 0.03 W | 0.06 W | 0.06 W | **3.95 W** | 140.9 V | 193.6 V |
| 100V steady ~10A @ 20kHz | **0.41 W** | 0.03 W | 0.07 W | 0.07 W | **5.30 W** | 142.7 V | 201.2 V |

## 3. Motor Range Corners (24/48/72/100 V, Min Inductance, J = 1e-5 to 1e-3, 20 kHz)
| Corner (Va, L_min, R, Ke, J, Limit) | Scenario | \|I_mot\|_pk | Vb_max (SPICE) | V_DS_pk | Vb_max (Full Stop) | E_RX24 (Full Stop) | t_stop |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| 24V, 0.12mH, 0.15R, J=1e-5, 10A | fwd_to_rev | **10.26 A** | 35.5 V | 82.7 V | 53.9 V | 7.4 J | 83 ms |
| 24V, 0.12mH, 0.15R, J=1e-3, 10A | fwd_to_rev | **10.25 A** | 37.2 V | 86.8 V | 63.9 V | 767.3 J | 8254 ms |
| 48V, 0.25mH, 0.35R, J=1e-4, 10A | fwd_to_rev | **10.23 A** | 60.2 V | 157.4 V | 82.7 V | 70.8 J | 413 ms |
| 72V, 0.38mH, 0.70R, J=1e-4, 10A | fwd_to_rev | **10.22 A** | 81.3 V | 190.9 V | 98.7 V | 66.4 J | 276 ms |
| 100V, 0.50mH, 0.80R, J=1e-5, 10A | fwd_to_rev | **10.24 A** | 104.5 V | 215.4 V | 120.5 V | 5.6 J | 22 ms |
| 100V, 0.50mH, 0.80R, J=1e-3, 10A | fwd_to_rev | **10.24 A** | 106.2 V | 219.6 V | 122.0 V | 758.7 J | 2148 ms |
| 100V, 1.80mH, 1.20R, J=1e-4, 10A | 10_to_100 | **10.04 A** | 100.6 V | 166.9 V | — | — | — |
| 100V, 1.80mH, 1.20R, J=1e-4, 5A | fwd_to_rev | **5.10 A** | 99.6 V | 203.1 V | 120.4 V | 76.5 J | 511 ms |
| 100V, 0.50mH, 0.80R, jam 30%, 10A | jam_30 | **10.11 A** | 100.1 V | 211.1 V | — | — | — |

## 4. Motor Cable Capacitance False-OC Trip Check (100 V, 30 kHz, 33R Gate + Rev 4 Snubbers)
| Cable C (M+ to M- / shield) | Steady Load | OC Filter (R33/C32) | I_sense pk (TMCS) | False OC_n Trip? |
| :--- | :---: | :---: | :---: | :---: |
| 0.5 nF (+0.2 nF shld) | ~1.1 A | None (0R / DNP) | 5.48 A | **NO (CLEAN)** |
| 2.0 nF (+1.0 nF shld) | ~1.1 A | None (0R / DNP) | 9.77 A | **NO (CLEAN)** |
| 5.0 nF (+2.5 nF shld) | ~1.1 A | None (0R / DNP) | 16.04 A | **NO (CLEAN)** |
| 10.0 nF (+5.0 nF shld) | ~1.0 A | None (0R / DNP) | 22.72 A | **YES (TRIP)** |
| 5.0 nF (+2.5 nF shld) | ~3.2 A | None (0R / DNP) | 18.48 A | **NO (CLEAN)** |
| 10.0 nF (+5.0 nF shld) | ~2.8 A | None (0R / DNP) | 24.42 A | **YES (TRIP)** |
| 10.0 nF (+5.0 nF shld) | ~1.5 A | 100R + 1nF (100ns) | 23.05 A | **YES (TRIP)** |
| 10.0 nF (+5.0 nF shld) | ~2.3 A | 470R + 1nF (470ns) | 26.69 A | **YES (TRIP)** |

## 5. Fault & Fail-Safe Verification (Short Circuit, Va-Open, J6 Thermal Open, TL431 @ 13.5 V)
| Test | Key Measured Metrics | Verdict |
| :--- | :--- | :---: |
| Short M+ -> GNDPWR (5uH cable) | I_short(TMCS)=19.8 A, I_Q1_pk=55.2 A, V_DS_pk=116.6 V, Vb_max=100.0 V, OC_trip=True | **PASS** |
| Short M+ -> GNDPWR (1uH terminal) | I_short(TMCS)=48.0 A, I_Q1_pk=55.1 A, V_DS_pk=149.2 V, Vb_max=100.4 V, OC_trip=True | **PASS** |
| Va divider OPEN (100V idle -> regen) | Idle Q5_Vgs=0.01 V (I_brk=0.0031 A -> OFF); Regen Vb_max=135.8 V (I_brk=0.01 A) | **PASS** |
| J6 NC Thermal OPEN + 15V rail @ 13.5V | V(~EN_BUF)=3.00 V, max Vgs(Q1/Q3)=0.00 V (ALL OFF); TL431 V=2.500 V, I_k=1.54 mA (>1 mA!) | **PASS** |
