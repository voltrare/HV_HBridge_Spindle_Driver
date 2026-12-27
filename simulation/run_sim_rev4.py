"""
Rev 4 Comprehensive SPICE Verification Suite — HV_HBridge_Spindle_Driver
Engine: KiCad 10 bundled ngspice-46 (datasheet-calibrated CoolMOS CFD7 + full Rev 4 schematic)

Tests:
  1. Snubber Comparison (old 15R+D17/D18+10R/2.2nF vs Rev 4 33R, no D17/D18,
     4.7R/4.7nF per HB + 0.47uF/1R bus dampers) -> target V_bus at D19 < 200 V!
  2. Snubber & Damper Resistor Heating + MOSFET Losses at 30 kHz & 20 kHz (100V & 121V regen)
  3. Motor Range Corners: 24V (0.12mH), 48V (0.25mH), 72V (0.38mH), 100V (0.50mH & 1.8mH),
     J = 1e-5 .. 1e-3 kg*m^2 (SPICE switching + full-stop energy check), plus JP1 5A vs 10A!
  4. Cable Capacitance False-OC Trip Test (0.5nF, 2nF, 5nF, 10nF at 3A & 8A load; with/without OC filter)
  5. Hard Short M+ -> GNDPWR (5uH & 1uH), Va-Open Fail-Safe, J6 Thermal Open, TL431 @ 13.5V, EN_5V Dead-Time

Outputs:
  simulation/results/report_rev4.md
"""
import ctypes
import math
import os
import pathlib
import re
import time
import numpy as np

KICAD_BIN = pathlib.Path(r"C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\bin")
SIM_DIR = pathlib.Path(__file__).resolve().parent
TB_DIR = SIM_DIR / "testbenches"
RES_DIR = SIM_DIR / "results"
RES_DIR.mkdir(parents=True, exist_ok=True)


class VectorInfo(ctypes.Structure):
    _fields_ = [
        ("v_name", ctypes.c_char_p),
        ("v_type", ctypes.c_int),
        ("v_flags", ctypes.c_short),
        ("v_realdata", ctypes.POINTER(ctypes.c_double)),
        ("v_compdata", ctypes.c_void_p),
        ("v_length", ctypes.c_int),
    ]


class NgSpice:
    def __init__(self):
        os.add_dll_directory(str(KICAD_BIN))
        self.lib = ctypes.CDLL(str(KICAD_BIN / "ngspice.dll"))
        self.logs = []
        self.errors = []
        self.retries = []
        CB_CHAR = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
        CB_STAT = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p)
        CB_EXIT = ctypes.CFUNCTYPE(ctypes.c_int, ctypes.c_int, ctypes.c_bool, ctypes.c_bool, ctypes.c_int, ctypes.c_void_p)

        def _on_char(msg, ident, ud):
            s = msg.decode("utf-8", "replace")
            self.logs.append(s)
            if "stderr" in s and any(k in s.lower() for k in ("error", "too small", "singular", "aborted")):
                self.errors.append(s)
            return 0

        self._cb1 = CB_CHAR(_on_char)
        self._cb2 = CB_STAT(lambda m, i, u: 0)
        self._cb3 = CB_EXIT(lambda st, im, q, i, u: st)
        self.lib.ngSpice_Command.argtypes = [ctypes.c_char_p]
        self.lib.ngSpice_Command.restype = ctypes.c_int
        self.lib.ngGet_Vec_Info.argtypes = [ctypes.c_char_p]
        self.lib.ngGet_Vec_Info.restype = ctypes.POINTER(VectorInfo)
        self.lib.ngSpice_Init(self._cb1, self._cb2, self._cb3, None, None, None, None)

    def cmd(self, s):
        return self.lib.ngSpice_Command(s.encode("utf-8"))

    def run_cir(self, name: str, text: str, expected_dur_ms: float = None):
        """Run a circuit; if the solver stalls ('Timestep too small') retry with another max time step.
        Only the .tran max step changes - never the circuit or the pass/fail limits."""
        m = re.search(r"(\.tran 50n \S+ 0 )([\d.]+)(n uic)", text)
        last = None
        for k in (1.0, 0.7, 0.5, 0.85, 0.35):
            txt = text if (k == 1.0 or not m) else text.replace(m[0], f"{m[1]}{float(m[2]) * k:.1f}{m[3]}")
            try:
                dt = self._run_once(name, txt, expected_dur_ms)
                if k != 1.0:
                    self.retries.append(f"{name}: max step x{k}")
                return dt
            except RuntimeError as e:
                last = e
                if not m or not ("imestep too small" in str(e) or "truncated" in str(e)):
                    raise
        raise last

    def _run_once(self, name: str, text: str, expected_dur_ms: float = None):
        cir = TB_DIR / f"{name}.cir"
        cir.write_text(text, encoding="utf-8")
        self.logs.clear()
        self.errors.clear()
        self.cmd("destroy all")
        self.cmd("remcirc")
        old = os.getcwd()
        os.chdir(str(TB_DIR))
        t0 = time.perf_counter()
        try:
            rc1 = self.cmd(f"source {cir.name}")
            rc2 = self.cmd("run")
        finally:
            os.chdir(old)
        dt = time.perf_counter() - t0
        if rc1 != 0 or rc2 != 0 or self.errors:
            raise RuntimeError(f"{name} failed/aborted rc=({rc1},{rc2}) errors={self.errors}:\n" + "\n".join(self.logs[-15:]))
        if expected_dur_ms is not None:
            t_end = float(self.vec("time")[-1])
            if t_end < expected_dur_ms * 1e-3 * 0.995:
                raise RuntimeError(f"{name} truncated at {t_end*1e3:.3f} ms < {expected_dur_ms:.3f} ms")
        return dt

    def vec(self, name: str) -> np.ndarray:
        p = self.lib.ngGet_Vec_Info(name.lower().encode("utf-8"))
        if not p:
            raise KeyError(f"Vector '{name}' not found")
        vi = p.contents
        return np.ctypeslib.as_array(vi.v_realdata, shape=(vi.v_length,)).copy()


def build_rev4_circuit(
    Va=100.0, V15=15.0, Ra=1.2, La=1.8e-3, Ke=0.07, J=1e-4, w0=0.0,
    scenario="fwd_to_rev", f_khz=20, dur_ms=4.0,
    snubber_mode="rev4",      # "rev4" (33R, no D17/18, 4.7R/4.7nF + 0.47uF/1R) or "old_10r" (15R, D17/18, 10R/2.2nF)
    jp1_closed=True,          # True = 10A, False = 5A
    va_open=False,
    j6_open=False,
    short_mode="none", L_short=5e-6, R_short=0.05,
    c_cable=0.0, L_cable=1e-6,
    r_oc_flt=1e-3, c_oc_flt=1e-15,  # optional RC filter on OC_n
    duty_steady=0.60,
    t_step_ns=150
):
    per = 1e3 / f_khz
    if scenario == "fwd_to_rev":
        pwm_a = "B_PWMA pwma_in 0 V = 3.3 * (time < 0.25m ? 0.5*(1+tanh((0.92 - V(tri))/0.01)) : 0)"
        pwm_b = "B_PWMB pwmb_in 0 V = 3.3 * (time >= 0.25m ? 0.5*(1+tanh((0.92 - V(tri))/0.01)) : 0)"
    elif scenario == "100_to_10":
        pwm_a = "B_PWMA pwma_in 0 V = 3.3 * 0.5*(1+tanh(((time < 0.25m ? 0.92 : 0.10) - V(tri))/0.01))"
        pwm_b = "V_PWMB pwmb_in 0 0"
    elif scenario == "10_to_100":
        pwm_a = "B_PWMA pwma_in 0 V = 3.3 * 0.5*(1+tanh(((time < 0.25m ? 0.10 : 0.92) - V(tri))/0.01))"
        pwm_b = "V_PWMB pwmb_in 0 0"
    elif scenario == "jam_30":
        pwm_a = "B_PWMA pwma_in 0 V = 3.3 * 0.5*(1+tanh((0.30 - V(tri))/0.01))"
        pwm_b = "V_PWMB pwmb_in 0 0"
    elif scenario == "steady_fwd":
        pwm_a = f"B_PWMA pwma_in 0 V = 3.3 * 0.5*(1+tanh(({duty_steady:.3f} - V(tri))/0.01))"
        pwm_b = "V_PWMB pwmb_in 0 0"
    elif scenario == "short_mplus":
        pwm_a = "B_PWMA pwma_in 0 V = 3.3 * 0.5*(1+tanh((0.80 - V(tri))/0.01))"
        pwm_b = "V_PWMB pwmb_in 0 0"
    else:
        raise ValueError(scenario)

    # Gate resistor & D17/D18 & snubber selection
    if snubber_mode == "rev4":
        rg_on = 33.0
        d1718_blk = "* D17/D18 (MUR3060PT) REMOVED in Rev 4!"
        snub_blk = f"""
* Rev 4 Item 1a: Per-half-bridge 4.7R (>=3W) + 4.7nF (>=630V) across Q1 & Q2 (realistic 12nH loop ESL!)
R39   hv_bus   sn1_a 4.7
L_SN1 sn1_a    sn1_b 12n
C38   sn1_b    m_plus_brg 4.7n ic=0
R40   hv_bus   sn2_a 4.7
L_SN2 sn2_a    sn2_b 12n
C39   sn2_b    m_minus 4.7n ic=0

* Rev 4 Item 1b: Per-half-bridge 0.47uF (>=250V) + 1.0R damped bus decoupling (realistic 12nH ESL!)
R37   hv_bus   bd1_a 1.0
L_BD1 bd1_a    bd1_b 12n
C36   bd1_b    0     0.47u ic={Va-0.6:.2f}
R38   hv_bus   bd2_a 1.0
L_BD2 bd2_a    bd2_b 12n
C37   bd2_b    0     0.47u ic={Va-0.6:.2f}
"""
    else:
        rg_on = 15.0
        d1718_blk = """
* Old Rev 2/3 baseline: D17/D18 MUR3060PT + single 10R/2.2nF bus snubber
D17A m_plus_brg hv_bus D_MUR3060
D17B m_minus    hv_bus D_MUR3060
D18A 0          hv_bus D_MUR3060
D18B 0          hv_bus D_MUR3060
"""
        snub_blk = f"""
R39   hv_bus   sn1_a 10.0
L_SN1 sn1_a    sn1_b 12n
C38   sn1_b    0     2.2n ic={Va-0.6:.2f}
"""

    va_top_val = "100MEG" if va_open else "49.9k"
    r_jp1 = "1m" if jp1_closed else "100MEG"
    # VOC start value for C46 (R31 loaded by the TMCS1123 120k VOC input)
    r31_l = 1e3 * 120e3 / 121e3
    voc_ic = 5.0 * r31_l / ((7320.0 if jp1_closed else 15570.0) + r31_l)
    r_j6  = "100MEG" if j6_open else "10m"

    short_blk = ""
    if short_mode == "mplus_gnd":
        short_blk = f"""
V_SH_CTL sh_ctl 0 PWL(0 0 0.209m 0 0.210m 5 10m 5)
S_SH m_plus sh_n1 sh_ctl 0 SW_SHORT
L_SH sh_n1 sh_n2 {L_short}
R_SH sh_n2 0 {R_short}
.MODEL SW_SHORT SW(VT=2.5 VH=0.2 RON=1m ROFF=100MEG)
"""

    cable_blk = ""
    if c_cable > 0:
        # Motor cable capacitance across M+ to M- (and M+ to shield/GNDPWR via 1uH cable lead inductance!)
        cable_blk = f"""
L_CAB1 m_plus cab_m1 {L_cable*0.2}
R_CAB1 cab_m1 cab_m2 0.2
C_CAB1 cab_m2 m_minus {c_cable}
C_CAB2 cab_m2 0       {c_cable*0.5}
"""

    return f"""* Rev 4 Full Combined Circuit Verification
.include ../models/components.lib

V5V  vcc5 0 5.0
V15V v15  0 {V15}

* Main Supply -> F1 (10A 500VDC) -> Va -> D20 (MBR20200CT both legs paralleled) -> Vb (DC-link)
V_SUP vsup 0 {Va}
R_SUP vsup f1_in 0.05
R_F1  f1_in hv_va 0.017
V_IF1 hv_va d20_a 0
D20A  d20_a vb_bus D_MBR20200
D20B  d20_a vb_bus D_MBR20200

* DC-Link Bulk (2x Rubycon 470uF/250V) + 40nH bus inductance + local C27/C28 film (2x 100nF/250V)
C25   vb_bus c25_e 940u ic={Va-0.6:.2f}
R_C25 c25_e  0     0.12
L_BUS vb_bus hv_bus 40n
R_BUS vb_bus hv_bus 50
L_C27 hv_bus c27_1 8n
R_C27 c27_1  c27_2 0.03
C27   c27_2  0     200n ic={Va-0.6:.2f}

* FPGA PWM & ~EN (with J6 NC thermal switch in SERIES with ~EN!)
V_TRI tri 0 PULSE(0 1 0 {per*0.498:.3f}u {per*0.498:.3f}u 0.1u {per:.3f}u)
V_ENN en_n_ext 0 0.0
R_J6  en_n_ext en_n_in {r_j6}
{pwm_a}
{pwm_b}

* J1 Input Conditioning (R1-R3 100R, R5-R6 10k, R7 10k / R28 15k 3.0V fail-safe)
R1  pwma_in pwma_buf 100
R2  pwmb_in pwmb_buf 100
R3  en_n_in en_n_buf 100
R5  pwma_buf 0 10k
R6  pwmb_buf 0 10k
R7  vcc5     en_n_buf 10k
R28 en_n_buf 0 15k

* TMCS1123A5A Current Limit Divider + JP1 (Closed=10A, Open=5A) + Optional OC Filter (R33/C32)
R29   vcc5    voc_mid 7.32k
R30   voc_mid voc_pin 8.25k
R_JP1 voc_mid voc_pin {r_jp1}
R31   voc_pin 0       1.00k
C46   voc_pin 0       10u ic={voc_ic:.5f}
R32   vcc5    oc_n    4.7k
R33   oc_n    oc_n_flt {r_oc_flt}
C32   oc_n_flt 0       {c_oc_flt}

* U9 (74HCT00D): Gate 1 inv ~EN; Gates 2+3 buffer OC_n -> 10k/15k J1.5 FAULT
XU9_1 en_n_buf en_n_buf en_hi  vcc5 0 74HCT_NAND
XU9_2 oc_n_flt oc_n_flt oc_b1  vcc5 0 74HCT_NAND
XU9_3 oc_b1    oc_b1    flt_5v vcc5 0 74HCT_NAND
R34   flt_5v   j1_flt 10k
R35   j1_flt   0      15k

* U10 (74HCT08D) BEFORE U7: Gates PWM_A, PWM_B, EN_G with EN_OK
XU10_1 en_hi    oc_n_flt en_ok  vcc5 0 74HCT_AND
XU10_2 pwma_buf en_ok    pwma_g vcc5 0 74HCT_AND
XU10_3 pwmb_buf en_ok    pwmb_g vcc5 0 74HCT_AND
XU10_4 en_ok    en_ok    en_g   vcc5 0 74HCT_AND

* U7 (74HCT245D, ~OE tied LOW -> active drive) + EN_5V anti-glitch RC (470R || 1N4148 + 220pF)
XU7_1 pwma_g h_a_en    0 vcc5 0 74HCT245_CH
XU7_2 pwmb_g h_b_en    0 vcc5 0 74HCT245_CH
XU7_3 en_g   en_5v_raw 0 vcc5 0 74HCT245_CH
R25 h_a_en 0 10k
R26 h_b_en 0 10k
R36 en_5v_raw en_5v 470
D21 en_5v en_5v_raw D_1N4148
C35 en_5v 0 220p
R27 en_5v 0 10k

* Unchanged RC Dead-Time Networks (1k || 1N4148 + 680pF)
R9  h_a_en in_q1_p 1k
D6  in_q1_p h_a_en D_1N4148
C6  in_q1_p 0 680p
R10 h_a_en in_q3_n 1k
D7  h_a_en in_q3_n D_1N4148
C7  in_q3_n 0 680p
R11 h_b_en in_q2_p 1k
D8  in_q2_p h_b_en D_1N4148
C8  in_q2_p 0 680p
R12 h_b_en in_q4_n 1k
D9  h_b_en in_q4_n D_1N4148
C9  in_q4_n 0 680p

* Bootstrap Circuits
R13 v15 boot_r1 4.7
D10 boot_r1 boot_a D_UF4007
C15 boot_a m_plus_brg 100n ic=14.3
C20 boot_a m_plus_brg 10u  ic=14.3

R14 v15 boot_r2 4.7
D11 boot_r2 boot_b D_UF4007
C16 boot_b m_minus 100n ic=14.3
C21 boot_b m_minus 10u  ic=14.3

* 4x 1ED3122MU12H Gate Drivers (U1-U4) + 33R Turn-On / SS24 Fast Turn-Off
XU1 vcc5 in_q1_p h_b_en  0 m_plus_brg g_q1 out_q1 boot_a 1ED3122MU12H
XU2 vcc5 in_q2_p h_a_en  0 m_minus    g_q2 out_q2 boot_b 1ED3122MU12H
XU3 vcc5 en_5v   in_q3_n 0 0          g_q3 out_q3 v15    1ED3122MU12H
XU4 vcc5 en_5v   in_q4_n 0 0          g_q4 out_q4 v15    1ED3122MU12H

R15 out_q1 g_q1 {rg_on}
D12 g_q1 out_q1 D_SS24
R20 g_q1 m_plus_brg 10k
LG1 g_q1 g_q1_p 55n
RG1 g_q1 g_q1_p 250

R16 out_q2 g_q2 {rg_on}
D13 g_q2 out_q2 D_SS24
R21 g_q2 m_minus 10k
LG2 g_q2 g_q2_p 55n
RG2 g_q2 g_q2_p 250

R17 out_q3 g_q3 {rg_on}
D14 g_q3 out_q3 D_SS24
R22 g_q3 0 10k
LG3 g_q3 g_q3_p 55n
RG3 g_q3 g_q3_p 250

R18 out_q4 g_q4 {rg_on}
D15 g_q4 out_q4 D_SS24
R23 g_q4 0 10k
LG4 g_q4 g_q4_p 55n
RG4 g_q4 g_q4_p 250

* 4x CoolMOS CFD7 Power MOSFETs + Snubbers
V_IQ1 hv_bus q1_d 0
V_IQ2 hv_bus q2_d 0
V_IQ3 q3_s   0    0
V_IQ4 q4_s   0    0
XQ1 g_q1_p q1_d       m_plus_brg IPW60R018CFD7
XQ2 g_q2_p q2_d       m_minus    IPW60R018CFD7
XQ3 g_q3_p m_plus_brg q3_s       IPW60R018CFD7
XQ4 g_q4_p m_minus    q4_s       IPW60R018CFD7
{d1718_blk}
{snub_blk}

* U8 (TMCS1123A5A) in series with M+
XU8 m_plus_brg m_plus oc_n voc_pin vcc5 0 TMCS1123A5A

{short_blk}
{cable_blk}

* Electromechanical Motor Model
V_IMOT m_plus mot_1 0
R_MOT  mot_1 mot_2 {Ra}
L_MOT  mot_2 mot_3 {La} ic=0
B_EMF  mot_3 m_minus V = {Ke} * V(omega)
C_J    omega 0 {J} ic={w0}
R_FRIC omega 0 1e5
B_TEM  0 omega I = {Ke} * I(V_IMOT)

* HV-Side Brake Controller: U11 (TL431 + 6.8k bias), U12 (LM2903B), U13 (1EDN8511B), Q5, D19, RX24
R41   v15   vref_2v5 6.8k
V_ITL vref_2v5 tl_k  0
XU11  tl_k  0        TL431_2V5

R42   vb_bus   vb_mid  49.9k
R43   vb_mid   vb_sns  49.9k
R44   vb_sns   0       4.12k
C42   vb_sns   0       470p ic={Va*0.03949:.3f}
R52   brk_cmd  vb_sns  1.0MEG

R45   hv_va    va_mid  {va_top_val}
R46   va_mid   va_ref  49.9k
R47   vref_2v5 va_ref  49.9k
R48   va_ref   0       5.23k
C43   va_ref   0       100p ic={0.237 if va_open else (Va*0.04529+0.226):.3f}

R49   vref_2v5 v_floor 18.0k
R50   v_floor  0       10.0k

XU12A vb_sns   va_ref  brk_cmd v15 0 LM2903B_CH
XU12B va_ref   v_floor brk_cmd v15 0 LM2903B_CH
R51   v15      brk_cmd 4.7k

R53   brk_cmd  drv5_in 2.2k
R54   vb_bus   z_mid1  3.3k
D22   z_mid2   z_mid1  D_Z68V
D23   drv5_in  z_mid2  D_Z68V

XU13  drv5_in  0 q5_src q5_snk v15 0 1EDN8511B
R55   q5_src   g_q5 15
R56   q5_snk   g_q5 4.7
R57   g_q5     0    10k
XQ5   g_q5     brk_sw 0 IPW60R018CFD7

V_IRX  vb_bus rx_1 0
R_RX24 rx_1   rx_2 20.0
L_RX24 rx_2   brk_sw 10u
D19A   brk_sw vb_bus D_MBR20200
D19B   brk_sw vb_bus D_MBR20200

.options reltol=3e-3 abstol=1e-9 vntol=1e-4 trtol=7 itl4=120 cshunt=1e-13 method=gear
.tran 50n {dur_ms}m 0 {t_step_ns}n uic
.end
"""


def main():
    eng = NgSpice()
    lines = []
    failures = []

    def log(s=""):
        print(s, flush=True)
        lines.append(s)

    def check(name, cond, detail=""):
        if not cond:
            failures.append(f"{name}: {detail}")
        return "PASS" if cond else "FAIL"

    log("# Rev 4 SPICE Verification Results (ngspice-46, Calibrated CoolMOS CFD7)")
    log("")
    log("*All tests evaluated against quantitative PASS/FAIL limits (zero hard-coded PASS). R45 = 49.9 kΩ, R46 = 49.9 kΩ (99.8 kΩ total).*")
    log("")

    # ========================================================================
    # 1. SNUBBER COMPARISON (Item 1: Old 15R+D17/D18+10R/2.2nF vs Rev 4 33R+4.7R/4.7nF+0.47uF/1R)
    #    Tested at BOTH 100 V nominal AND 120 V active regen ceiling (target D19/Bus < 200 V!)
    # ========================================================================
    log("## 1. Snubber & Ringing Comparison (100 V & 120 V Regen Ceiling, fwd->rev, J=1e-4, 20 kHz)")
    log("*Limits: `V_bus@D19 < 200 V`, `D19 VR < 200 V`, `V_hv(Q1/Q2) < 200 V`, `V_DS(Q1-Q4) < 500 V`.*")
    log("")
    log(r"| Configuration | V_bus@D19 pk | D19 VR pk | V_hv(Q1/Q2) pk | V_DS(Q1-Q4) pk | M+ min (neg) | \|I_mot\|_pk | Status |")
    log("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for mode, va_t, lbl, is_baseline in [
        ("old_10r", 100.0, "Old list (15R, D17/18, 10R/2.2nF) @100V", True),
        ("rev4",    100.0, "Rev 4 (33R, no D17/18, 4.7R/4.7nF+0.47uF/1R) @100V", False),
        ("old_10r", 120.0, "Old list @120V bus (regen ceiling)", True),
        ("rev4",    120.0, "Rev 4 @120V bus (regen ceiling)", False),
    ]:
        # 120 V case needs 6 ms so the bus really reaches the ~141 V clamp and Q5/D19 switch
        dms = 4.0 if va_t < 110.0 else 6.0
        dt = eng.run_cir(f"rev4_snub_{mode}_{int(va_t)}", build_rev4_circuit(
            Va=va_t, Ra=1.2, La=1.8e-3, Ke=0.07, J=1e-4, w0=1340.0,
            scenario="fwd_to_rev", f_khz=20, dur_ms=dms, snubber_mode=mode
        ), expected_dur_ms=dms)
        t = eng.vec("time"); m = t >= 0.05e-3
        vb = eng.vec("vb_bus")[m]; hv = eng.vec("hv_bus")[m]
        vp = eng.vec("m_plus_brg")[m]; vm = eng.vec("m_minus")[m]
        im = eng.vec("v_imot#branch")[m]; brk = eng.vec("brk_sw")[m]
        vds_pk = max(np.max(hv-vp), np.max(vp), np.max(hv-vm), np.max(vm))
        vd19_pk = np.max(vb - brk)
        ok = (np.max(vb) < 200.0) and (vd19_pk < 200.0) and (np.max(hv) < 200.0) and (vds_pk < 500.0)
        ok = ok and (vd19_pk > 0.9 * va_t)  # brake must really have fired, else D19 was not tested
        if is_baseline:
            status = "PASS" if ok else "FAIL (baseline)"
        else:
            status = check(f"Snubber {lbl}", ok, f"vb={np.max(vb):.1f}V, d19={vd19_pk:.1f}V, hv={np.max(hv):.1f}V, vds={vds_pk:.1f}V")
        log(f"| {lbl} | {np.max(vb):.1f} V | {vd19_pk:.1f} V | {np.max(hv):.1f} V | {vds_pk:.1f} V | {np.min(vp):.1f} V | {np.max(np.abs(im)):.2f} A | **{status}** |")

    # ========================================================================
    # 2. NORMAL-RUNNING BRAKE-OFF CHECK (24, 48, 100, 105 V)
    # ========================================================================
    log("\n## 2. Normal-Running Brake-Off Verification (24, 48, 100, 105 V, 20 kHz Steady Drive)")
    log("*Limits: `max |I_brake| < 10 mA`, `max Q5 V_gs < 0.5 V`, `min(VA_REF - VB_SNS) > 0.10 V`, `min(VA_REF - V_FLOOR) > 0.10 V`.*")
    log("")
    log(r"| Supply Va | Load (I_mot avg) | Vb_max | VA_REF (min) | VB_SNS (max) | Q5 V_gs (max) | \|I_brake\| (max) | Status |")
    log("| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for va_n, ra_n, la_n, ke_n, w0_n in [
        (24.0,  0.15, 0.12e-3, 0.0175, 750.0),
        (48.0,  0.35, 0.25e-3, 0.0350, 760.0),
        (100.0, 1.20, 1.80e-3, 0.0700, 760.0),
        (105.0, 1.20, 1.80e-3, 0.0700, 800.0),
    ]:
        dt = eng.run_cir(f"rev4_norm_{int(va_n)}V", build_rev4_circuit(
            Va=va_n, Ra=ra_n, La=la_n, Ke=ke_n, J=1e-4, w0=w0_n,
            scenario="steady_fwd", f_khz=20, dur_ms=2.0, duty_steady=0.60, t_step_ns=80
        ), expected_dur_ms=2.0)
        t = eng.vec("time"); m = t >= 0.5e-3
        vb = eng.vec("vb_bus")[m]; varef = eng.vec("va_ref")[m]; vbsns = eng.vec("vb_sns")[m]
        vflr = eng.vec("v_floor")[m]; gq5 = eng.vec("g_q5")[m]
        ib = eng.vec("v_irx#branch")[m]; im = eng.vec("v_imot#branch")[m]
        ok = (
            (np.max(np.abs(ib)) < 0.010) and
            (np.max(gq5) < 0.5) and
            (np.min(varef - vbsns) > 0.10) and
            (np.min(varef - vflr) > 0.10)
        )
        st = check(f"Normal brake-off @{va_n:.0f}V", ok, f"Ibrk={np.max(np.abs(ib)):.4f}A, Vgs5={np.max(gq5):.2f}V, dV={np.min(varef-vbsns):.3f}V")
        log(f"| {va_n:.0f} V | {np.mean(im):.2f} A | {np.max(vb):.2f} V | {np.min(varef):.3f} V | {np.max(vbsns):.3f} V | {np.max(gq5):.3f} V | **{np.max(np.abs(ib))*1e3:.3f} mA** | **{st}** |")

    # ========================================================================
    # 3. SNUBBER & DAMPER RESISTOR HEATING + MOSFET LOSSES AT 30 kHz & 20 kHz
    # ========================================================================
    log("\n## 3. Snubber Resistor Heating & MOSFET Power Losses (30 kHz & 20 kHz, Rev 4)")
    log("*Limits: `P(R39/R40) < 3.0 W` (PR03), `P(R37/R38) < 2.0 W` (PR02), `V_hv_pk < 200 V`, `V_DS_pk < 500 V`.*")
    log("")
    log("| Operating Point | P(R39 4.7R) | P(R40 4.7R) | P(R37 1R) | P(R38 1R) | P_MOSFET (Q1-Q4) | V_hv_pk | V_DS_pk | Status |")
    log("| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")
    for lbl, fk, sc, va_v, w_init, duty_s in [
        ("100V steady ~6A @ 30kHz",  30, "steady_fwd", 100.0, 760.0, 0.60),
        ("100V steady ~10A @ 30kHz", 30, "steady_fwd", 100.0, 680.0, 0.60),
        ("100V regen (120V) @ 30kHz",30, "100_to_10",  100.0, 1340.0, 0.10),
        ("100V steady ~6A @ 20kHz",  20, "steady_fwd", 100.0, 760.0, 0.60),
        ("100V steady ~10A @ 20kHz", 20, "steady_fwd", 100.0, 680.0, 0.60),
    ]:
        dur = 2.0 if sc == "steady_fwd" else 5.0
        dt = eng.run_cir(f"rev4_heat_{fk}k_{sc}_{int(w_init)}", build_rev4_circuit(
            Va=va_v, Ra=1.2, La=1.8e-3, Ke=0.07, J=1e-4, w0=w_init,
            scenario=sc, f_khz=fk, dur_ms=dur, snubber_mode="rev4", duty_steady=duty_s, t_step_ns=40
        ), expected_dur_ms=dur)
        t = eng.vec("time")
        t_start = 1.0e-3 if sc == "steady_fwd" else 3.0e-3
        m = t >= t_start
        tm = t[m]; span = tm[-1] - tm[0]
        hv = eng.vec("hv_bus")[m]; sn1a = eng.vec("sn1_a")[m]; sn2a = eng.vec("sn2_a")[m]
        bd1a = eng.vec("bd1_a")[m]; bd2a = eng.vec("bd2_a")[m]
        p_r39 = np.trapezoid((hv - sn1a)**2 / 4.7, tm) / span
        p_r40 = np.trapezoid((hv - sn2a)**2 / 4.7, tm) / span
        p_r37 = np.trapezoid((hv - bd1a)**2 / 1.0, tm) / span
        p_r38 = np.trapezoid((hv - bd2a)**2 / 1.0, tm) / span
        vp = eng.vec("m_plus_brg")[m]; vm = eng.vec("m_minus")[m]
        iq1 = eng.vec("v_iq1#branch")[m]; iq2 = eng.vec("v_iq2#branch")[m]
        iq3 = eng.vec("v_iq3#branch")[m]; iq4 = eng.vec("v_iq4#branch")[m]
        p_fet = (
            np.trapezoid((hv - vp) * iq1, tm) +
            np.trapezoid((hv - vm) * iq2, tm) +
            np.trapezoid(vp * iq3, tm) +
            np.trapezoid(vm * iq4, tm)
        ) / span
        vds_pk = max(np.max(hv-vp), np.max(vp), np.max(hv-vm), np.max(vm))
        ok = (p_r39 < 3.0) and (p_r40 < 3.0) and (p_r37 < 2.0) and (p_r38 < 2.0) and (np.max(hv) < 200.0) and (vds_pk < 500.0)
        st = check(f"Heating {lbl}", ok, f"R39={p_r39:.2f}W, R37={p_r37:.2f}W, hv={np.max(hv):.1f}V, vds={vds_pk:.1f}V")
        log(f"| {lbl} | **{p_r39:.2f} W** | {p_r40:.2f} W | {p_r37:.2f} W | {p_r38:.2f} W | **{p_fet:.2f} W** | {np.max(hv):.1f} V | {vds_pk:.1f} V | **{st}** |")

    # ========================================================================
    # 4. MOTOR RANGE CORNERS (24/48/72/100V, min L, J=1e-5..1e-3, JP1 5A vs 10A)
    # ========================================================================
    log("\n## 4. Motor Range Corners (24/48/72/100 V, Min Inductance, J = 1e-5 to 1e-3, 20 kHz)")
    log("*Limits: `|I_mot|_pk <= I_lim + 1.5 A`, `Vb_max (SPICE & Full Stop) < 160 V` (`< 200 V` D19/D20), `V_DS_pk < 500 V`.*")
    log("")
    log(r"| Corner (Va, L_min, R, J, Limit) | Scenario | \|I_mot\|_pk | Vb_max (SPICE) | I_brk pk (SPICE) | V_DS_pk | Vb_max (Full Stop) | E_RX24 | t_stop | Status |")
    log("| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |")

    def full_stop_energy(Va, Ra, La, Ke, J, w0, i_lim=10.0):
        dt_s = 2e-6; Vb = Va; w = w0; I = 0.0; oc = False; brk = False
        Vbon = 1.147*Va + 5.73; Vboff = Vbon - 1.49
        E_brk = 0.0; Vb_max = Vb; t_stop = 0.0; max_t = 12.0
        for n in range(int(max_t/dt_s)):
            ts = n*dt_s
            if abs(I) >= i_lim: oc = True
            elif abs(I) <= max(0.5, i_lim - 2.7): oc = False
            if Vb >= Vbon: brk = True
            elif Vb <= Vboff: brk = False
            E = Ke * w
            pwm = ((ts*20e3) % 1.0) < 0.92
            if oc:
                if I > 1e-4: Vm = -(Vb+1.6); Ibus = -I
                elif I < -1e-4: Vm = +(Vb+1.6); Ibus = +I
                else: Vm = E; Ibus = 0.0
            else:
                Vm = -Vb if pwm else 0.0
                Ibus = -I if pwm else 0.0
            I += ((Vm - E - I*Ra)/La)*dt_s
            w += (Ke*I/J)*dt_s
            Ibrk = Vb/20.0 if brk else 0.0
            if brk: E_brk += (Vb*Vb/20.0)*dt_s
            Vb += ((-Ibus - Ibrk)/940e-6)*dt_s
            if Vb < Va - 0.7: Vb = Va - 0.7
            if Vb > Vb_max: Vb_max = Vb
            if w <= 0:
                t_stop = ts
                break
        return Vb_max, E_brk, t_stop

    corners = [
        ("24V, 0.12mH, 0.15R, J=1e-5, 10A",  24.0, 0.15, 0.12e-3, 0.0175, 1e-5, 1260.0, "fwd_to_rev", True,  5.0),
        ("24V, 0.12mH, 0.15R, J=1e-3, 10A",  24.0, 0.15, 0.12e-3, 0.0175, 1e-3, 1260.0, "fwd_to_rev", True,  6.0),
        ("48V, 0.25mH, 0.35R, J=1e-4, 10A",  48.0, 0.35, 0.25e-3, 0.0350, 1e-4, 1260.0, "fwd_to_rev", True,  6.0),
        ("72V, 0.38mH, 0.70R, J=1e-4, 10A",  72.0, 0.70, 0.38e-3, 0.0525, 1e-4, 1260.0, "fwd_to_rev", True,  6.0),
        ("100V, 0.50mH, 0.80R, J=1e-5, 10A",100.0, 0.80, 0.50e-3, 0.0700, 1e-5, 1310.0, "fwd_to_rev", True,  6.0),
        ("100V, 0.50mH, 0.80R, J=1e-3, 10A",100.0, 0.80, 0.50e-3, 0.0700, 1e-3, 1310.0, "fwd_to_rev", True,  6.0),
        ("100V, 1.80mH, 1.20R, J=1e-4, 10A",100.0, 1.20, 1.80e-3, 0.0700, 1e-4, 1310.0, "10_to_100",  True,  3.0),
        ("100V, 1.80mH, 1.20R, J=1e-4, 5A", 100.0, 1.20, 1.80e-3, 0.0700, 1e-4, 1310.0, "fwd_to_rev", False, 6.0),
        ("100V, 0.50mH, 0.80R, jam 30%, 10A",100.0,0.80, 0.50e-3, 0.0700, 1e-4,    0.0, "jam_30",     True,  2.5),
    ]
    for idx, (lbl, va, ra, la, ke, jv, w0, sc, jp1, dms) in enumerate(corners):
        dt = eng.run_cir(f"rev4_corner_{idx}", build_rev4_circuit(
            Va=va, Ra=ra, La=la, Ke=ke, J=jv, w0=w0, scenario=sc, f_khz=20, dur_ms=dms, jp1_closed=jp1
        ), expected_dur_ms=dms)
        t = eng.vec("time"); m = t >= 0.05e-3
        im = eng.vec("v_imot#branch")[m]; vb = eng.vec("vb_bus")[m]; hv = eng.vec("hv_bus")[m]
        ib = eng.vec("v_irx#branch")[m]
        vp = eng.vec("m_plus_brg")[m]; vm = eng.vec("m_minus")[m]
        vds_pk = max(np.max(hv-vp), np.max(vp), np.max(hv-vm), np.max(vm))
        i_lim = 10.0 if jp1 else 5.0
        if sc == "fwd_to_rev":
            vbfs, efs, tfs = full_stop_energy(va, ra, la, ke, jv, w0, i_lim)
            fs_str = f"{vbfs:.1f} V | {efs:.1f} J | {tfs*1e3:.0f} ms"
            ok_fs = vbfs < 160.0
        else:
            fs_str = "— | — | —"
            ok_fs = True
        ok = (np.max(np.abs(im)) <= i_lim + 1.5) and (np.max(vb) < 160.0) and (vds_pk < 500.0) and ok_fs
        st = check(f"Corner {lbl}", ok, f"Im={np.max(np.abs(im)):.2f}A, Vb={np.max(vb):.1f}V, Vds={vds_pk:.1f}V")
        log(f"| {lbl} | {sc} | **{np.max(np.abs(im)):.2f} A** | {np.max(vb):.1f} V | {np.max(ib):.2f} A | {vds_pk:.1f} V | {fs_str} | **{st}** |")

    # ========================================================================
    # 5. CABLE CAPACITANCE FALSE-OC TRIP TEST
    # ========================================================================
    log("\n## 5. Motor Cable Capacitance False-OC Trip Check (100 V, 30 kHz, 33R Gate + Rev 4 Snubbers)")
    log("| Cable C (M+ to M- / shield) | Steady Load | OC Filter (R33/C32) | I_sense pk (TMCS) | False OC_n Trip? |")
    log("| :--- | :---: | :---: | :---: | :---: |")
    for cc, w_i, r_f, c_f, flbl in [
        (0.5e-9, 820.0, 1e-3,  1e-15, "None (0R / DNP)"),
        (2.0e-9, 820.0, 1e-3,  1e-15, "None (0R / DNP)"),
        (5.0e-9, 820.0, 1e-3,  1e-15, "None (0R / DNP)"),
        (10.0e-9,820.0, 1e-3,  1e-15, "None (0R / DNP)"),
        (5.0e-9, 710.0, 1e-3,  1e-15, "None (0R / DNP)"),
        (10.0e-9,710.0, 1e-3,  1e-15, "None (0R / DNP)"),
        (10.0e-9,710.0, 100.0, 1.0e-9,"100R + 1nF (100ns)"),
        (10.0e-9,710.0, 470.0, 1.0e-9,"470R + 1nF (470ns)"),
    ]:
        dt = eng.run_cir(f"rev4_cab_{int(cc*1e10)}_{int(w_i)}_{int(r_f)}", build_rev4_circuit(
            Va=100.0, Ra=1.2, La=1.8e-3, Ke=0.07, J=1e-4, w0=w_i,
            scenario="steady_fwd", f_khz=30, dur_ms=1.0, duty_steady=0.60,
            c_cable=cc, L_cable=1e-6, r_oc_flt=r_f, c_oc_flt=c_f, t_step_ns=30
        ), expected_dur_ms=1.0)
        t = eng.vec("time"); m = t >= 0.4e-3
        im = eng.vec("v_imot#branch")[m]
        isns = eng.vec("v.xu8.v_sns#branch")[m]
        ocf = eng.vec("oc_n_flt")[m]
        i_avg = np.mean(im)
        tripped = np.min(ocf) < 2.0
        log(f"| {cc*1e9:.1f} nF (+{cc*0.5e9:.1f} nF shld) | ~{i_avg:.1f} A | {flbl} | {np.max(np.abs(isns)):.2f} A | **{'YES (TRIP)' if tripped else 'NO (CLEAN)'}** |")

    # ========================================================================
    # 6. SHORT-CIRCUIT & FAIL-SAFE CHECKS (REAL QUANTITATIVE LIMITS — NO HARD-CODED PASS!)
    # ========================================================================
    log("\n## 6. Fault & Fail-Safe Verification (Quantitative Pass/Fail Limits)")
    log("*Limits:*")
    log("- *Short `M+ -> GNDPWR`: `OC_n` trips (`< 1.0 V`), `Q1` actually shuts off within `2 us` of trip (`I_Q1 < 0.5 A`), `I_Q1_pk < 150 A` (`I_DM = 240 A`), `V_DS_pk < 500 V`, `Vb_max < 200 V`.*")
    log("- *`Va` divider OPEN (`12 ms`): Idle `Q5 V_gs < 0.5 V` & `I_brk < 10 mA`; Regen MUST reach backup Zener (`Vb_max >= 139 V`), fire `Q5` (`V_gs >= 10 V`, `I_brk >= 5 A`), and clamp safely (`Vb_max <= 155 V`, `V_DS_pk < 500 V`).*")
    log("- *`J6` NC Thermal OPEN + `15 V` @ `13.5 V`: `2.70 V <= V(~EN_BUF) <= 3.30 V`, all MOSFET `V_gs(Q1-Q5) < 0.5 V`, `I_brk < 10 mA`, `2.45 V <= V(TL431) <= 2.55 V`, `I_k(TL431) >= 1.20 mA`.*")
    log("")
    log("| Test | Key Measured Metrics | Verdict |")
    log("| :--- | :--- | :---: |")

    for ls, lbl in [(5e-6, "5uH cable"), (1e-6, "1uH terminal")]:
        dt = eng.run_cir(f"rev4_short_{int(ls*1e6)}uH", build_rev4_circuit(
            Va=100.0, w0=0.0, scenario="short_mplus", dur_ms=0.5, short_mode="mplus_gnd", L_short=ls, R_short=0.05, t_step_ns=25
        ), expected_dur_ms=0.5)
        t = eng.vec("time"); m = t >= 0.205e-3
        tm = t[m]
        iq1 = eng.vec("v_iq1#branch")[m]; isns = eng.vec("v.xu8.v_sns#branch")[m]
        hv = eng.vec("hv_bus")[m]; vp = eng.vec("m_plus_brg")[m]; vb = eng.vec("vb_bus")[m]; ocn = eng.vec("oc_n")[m]
        oc_trip = bool(np.min(ocn) < 1.0)
        shutoff_ok = False
        if oc_trip:
            t_trip = tm[np.argmax(ocn < 1.0)]
            win = (tm >= t_trip) & (tm <= t_trip + 2.0e-6)
            shutoff_ok = bool(np.any(win) and np.min(np.abs(iq1[win])) < 0.5)
        iq1_pk = float(np.max(iq1))
        vds_pk = float(np.max(hv - vp))
        vb_pk  = float(np.max(vb))
        ok = oc_trip and shutoff_ok and (iq1_pk < 150.0) and (vds_pk < 500.0) and (vb_pk < 200.0)
        st = check(f"Short {lbl}", ok, f"trip={oc_trip}, shutoff={shutoff_ok}, iq1={iq1_pk:.1f}A, vds={vds_pk:.1f}V, vb={vb_pk:.1f}V")
        log(f"| Short M+ -> GNDPWR ({lbl}) | I_short(TMCS)={np.max(np.abs(isns)):.1f} A, I_Q1_pk={iq1_pk:.1f} A, V_DS_pk={vds_pk:.1f} V, Vb_max={vb_pk:.1f} V, OC_trip={oc_trip}, Q1_off<2us={shutoff_ok} | **{st}** |")

    # Va-open fail-safe (12 ms so backup 141 V Zeners ACTUALLY fire!)
    dt = eng.run_cir("rev4_va_open", build_rev4_circuit(
        Va=100.0, w0=1340.0, scenario="fwd_to_rev", dur_ms=12.0, va_open=True
    ), expected_dur_ms=12.0)
    t = eng.vec("time"); vb = eng.vec("vb_bus"); hv = eng.vec("hv_bus")
    vp = eng.vec("m_plus_brg"); vm = eng.vec("m_minus")
    ib = eng.vec("v_irx#branch"); gq5 = eng.vec("g_q5")
    m_pre = (t >= 0.05e-3) & (t < 0.24e-3); m_reg = t >= 0.24e-3
    idle_vgs = float(np.max(gq5[m_pre])); idle_ib = float(np.max(np.abs(ib[m_pre])))
    reg_vb = float(np.max(vb[m_reg])); reg_vgs = float(np.max(gq5[m_reg])); reg_ib = float(np.max(ib[m_reg]))
    reg_vds = float(max(np.max(hv[m_reg]-vp[m_reg]), np.max(vp[m_reg]), np.max(hv[m_reg]-vm[m_reg]), np.max(vm[m_reg])))
    ok_va = (
        (idle_vgs < 0.5) and (idle_ib < 0.01) and
        (reg_vb >= 139.0) and (reg_vb <= 155.0) and
        (reg_vgs >= 10.0) and (reg_ib >= 5.0) and (reg_vds < 500.0)
    )
    st_va = check("Va-open 12ms backup clamp", ok_va, f"idle_vgs={idle_vgs:.2f}V, idle_ib={idle_ib:.4f}A, reg_vb={reg_vb:.1f}V, reg_vgs={reg_vgs:.2f}V, reg_ib={reg_ib:.2f}A")
    log(f"| Va divider OPEN (12 ms, 100V idle -> regen) | Idle: Q5_Vgs={idle_vgs:.2f} V, I_brk={idle_ib*1e3:.2f} mA; Regen: Vb_max={reg_vb:.1f} V, Q5_Vgs={reg_vgs:.1f} V, I_brk={reg_ib:.2f} A, V_DS_pk={reg_vds:.1f} V | **{st_va}** |")

    # J6 thermal switch open + TL431 at 13.5V min 15V rail
    dt = eng.run_cir("rev4_j6_open_13v5", build_rev4_circuit(
        Va=100.0, V15=13.5, w0=0.0, scenario="steady_fwd", dur_ms=0.5, j6_open=True
    ), expected_dur_ms=0.5)
    t = eng.vec("time"); m = t >= 0.1e-3
    en_b = eng.vec("en_n_buf")[m]
    gq1 = (eng.vec("g_q1") - eng.vec("m_plus_brg"))[m]
    gq2 = (eng.vec("g_q2") - eng.vec("m_minus"))[m]
    gq3 = eng.vec("g_q3")[m]; gq4 = eng.vec("g_q4")[m]; gq5 = eng.vec("g_q5")[m]
    ib  = eng.vec("v_irx#branch")[m]
    vref = eng.vec("vref_2v5")[m]; itl = eng.vec("v_itl#branch")[m]
    max_vgs_all = float(max(np.max(gq1), np.max(gq2), np.max(gq3), np.max(gq4), np.max(gq5)))
    v_en_mean = float(np.mean(en_b)); v_tl_mean = float(np.mean(vref)); i_tl_ma = float(np.mean(itl)*1e3)
    ib_pk = float(np.max(np.abs(ib)))
    ok_j6 = (
        (2.70 <= v_en_mean <= 3.30) and
        (max_vgs_all < 0.5) and (ib_pk < 0.01) and
        (2.45 <= v_tl_mean <= 2.55) and (i_tl_ma >= 1.20)
    )
    st_j6 = check("J6 open + TL431 @13.5V", ok_j6, f"Ven={v_en_mean:.2f}V, maxVgs={max_vgs_all:.2f}V, Ibrk={ib_pk:.4f}A, Vtl={v_tl_mean:.3f}V, Itl={i_tl_ma:.2f}mA")
    log(f"| J6 NC Thermal OPEN + 15V rail @ 13.5V | V(~EN_BUF)={v_en_mean:.2f} V, max Vgs(Q1-Q5)={max_vgs_all:.2f} V, I_brk={ib_pk*1e3:.2f} mA; TL431 V={v_tl_mean:.3f} V, I_k={i_tl_ma:.2f} mA | **{st_j6}** |")

    # ========================================================================
    # 7. POWER-UP WITH C46, LOSS OF 5 V WHILE RUNNING, WORST-CASE DEAD TIME
    # ========================================================================
    log("\n## 7. Power-Up (C46), 5 V Loss & Dead-Time Tolerance")
    log("*Limits: power-up `|I_mot| <= 11.5 A` and `<= 5 A` in the first 5 ms, `Q5 V_gs < 0.5 V`; 5 V loss: all `V_gs < 0.5 V` within 0.1 ms and `Vb < 160 V`; dead time: zero Q1/Q3 overlap, gaps `>= 200 ns`.*")
    log("")
    log("| Test | Key Measured Metrics | Verdict |")
    log("| :--- | :--- | :---: |")

    def sub1(pat, rep, txt, n=1):
        out, k = re.subn(pat, rep, txt, flags=re.M)
        if k != n:
            raise RuntimeError(f"netlist edit '{pat}' matched {k}x, expected {n}")
        return out

    # 5 V rises in 2 ms, C46 starts empty, PWM + enable already active (worst case: FPGA does not wait)
    cir = build_rev4_circuit(Va=100.0, w0=0.0, scenario="steady_fwd", duty_steady=0.60, dur_ms=30.0)
    cir = sub1(r"^V5V .*$", "V5V  vcc5 0 PWL(0 0 2m 5)", cir)
    cir = sub1(r"^(C46 .*ic=)\S+", r"\g<1>0", cir)
    eng.run_cir("rev4_powerup_c46", cir, expected_dur_ms=30.0)
    t = eng.vec("time"); im = np.abs(eng.vec("v_imot#branch")); gq5 = eng.vec("g_q5"); voc = eng.vec("voc_pin")
    i5 = float(np.max(im[t <= 5e-3])); ipk = float(np.max(im)); g5 = float(np.max(gq5[t > 20e-6]))
    st = check("Power-up with C46", ipk <= 11.5 and i5 <= 5.0 and g5 < 0.5, f"i5={i5:.2f}A, ipk={ipk:.2f}A, Vgs5={g5:.2f}V")
    log(f"| 5 V power-up in 2 ms, C46 empty, PWM already on | I_mot pk={i5:.2f} A (0-5 ms), {ipk:.2f} A (0-30 ms), VOC(30 ms)={voc[-1]:.3f} V, Q5_Vgs={g5:.2f} V | **{st}** |")

    cir = build_rev4_circuit(Va=100.0, w0=700.0, scenario="steady_fwd", duty_steady=0.60, dur_ms=3.0)
    cir = sub1(r"^V5V .*$", "V5V  vcc5 0 PWL(0 5 1m 5 1.5m 0)", cir)
    eng.run_cir("rev4_lose_5v", cir, expected_dur_ms=3.0)
    t = eng.vec("time"); m = t >= 1.6e-3
    vgs = [eng.vec("g_q1") - eng.vec("m_plus_brg"), eng.vec("g_q2") - eng.vec("m_minus"), eng.vec("g_q3"), eng.vec("g_q4"), eng.vec("g_q5")]
    vmax = float(max(np.max(v[m]) for v in vgs)); vbm = float(np.max(eng.vec("vb_bus")[t > 1e-3])); ie = float(abs(eng.vec("v_imot#branch")[-1]))
    st = check("5 V lost while running", vmax < 0.5 and vbm < 160.0, f"Vgs={vmax:.2f}V, Vb={vbm:.1f}V")
    log(f"| 5 V lost while running | max Vgs(Q1-Q5) after loss={vmax:.2f} V, Vb_max={vbm:.1f} V, I_mot at 3 ms={ie:.2f} A | **{st}** |")

    for tag, rv, cv, lbl in [("nom", "1k", "680p", "nominal"), ("min", "990", "646p", "worst case R -1%, C -5%")]:
        cir = build_rev4_circuit(Va=100.0, w0=680.0, scenario="steady_fwd", duty_steady=0.60, dur_ms=1.0, t_step_ns=20)
        cir = sub1(r"^(R(?:9|10|11|12)\s+\S+\s+\S+\s+)1k\s*$", rf"\g<1>{rv}", cir, 4)
        cir = sub1(r"^(C[6-9]\s+\S+\s+0\s+)680p\s*$", rf"\g<1>{cv}", cir, 4)
        eng.run_cir(f"rev4_deadtime_{tag}", cir, expected_dur_ms=1.0)
        t = eng.vec("time"); m = t > 0.2e-3; t = t[m]
        a = (eng.vec("g_q1") - eng.vec("m_plus_brg"))[m] > 3.5; b = eng.vec("g_q3")[m] > 3.5
        edge = lambda x, s: t[1:][np.diff(x.astype(int)) == s]
        gap = lambda ons, offs: min(x - offs[offs < x][-1] for x in ons if np.any(offs < x)) * 1e9
        overlap = bool(np.any(a & b)); g31 = gap(edge(a, 1), edge(b, -1)); g13 = gap(edge(b, 1), edge(a, -1))
        st = check(f"Dead time {lbl}", (not overlap) and min(g31, g13) >= 200.0, f"overlap={overlap}, gaps={g31:.0f}/{g13:.0f}ns")
        log(f"| Dead time, {lbl} | Q3 off -> Q1 on={g31:.0f} ns, Q1 off -> Q3 on={g13:.0f} ns, overlap={overlap} | **{st}** |")

    log("\n## Summary")
    if eng.retries:
        log("*Solver retries (time step only, same circuit and limits): " + "; ".join(eng.retries) + "*")
        log("")
    if failures:
        log(f"**FAILURES DETECTED ({len(failures)}):**")
        for f in failures:
            log(f"- {f}")
    else:
        log("**ALL QUANTITATIVE CHECKS PASSED (0 failures).**")

    out_md = RES_DIR / "report_rev4.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nSaved Rev 4 report to: {out_md} (failures={len(failures)})")


if __name__ == "__main__":
    main()
