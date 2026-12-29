# SPICE circuit made straight from the KiCad netlist of the driver board: one element per real part, same names.
import os, sys, re, pathlib, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r5, r8
import numpy as np
NET = pathlib.Path(os.path.dirname(os.path.abspath(__file__))) / 'driver_now.net'
LIB0 = pathlib.Path(r5.LIB).read_text(encoding='utf-8')
def _lib(s):
    # driver output stage: lower impedance inside the model, same 6 ns, so that the solver's helper capacitor (cshunt) cannot switch it
    for a, b in (('R_SLW  n_drv0 n_drv 1k', 'R_SLW  n_drv0 n_drv 5'), ('C_SLW  n_drv  VEE2  6p', 'C_SLW  n_drv  VEE2  1200p'), ('R_CLPD n_clp0 n_clp 1k', 'R_CLPD n_clp0 n_clp 20'), ('C_CLPD n_clp  VEE2  50p', 'C_CLPD n_clp  VEE2  2500p'), ('R_CLPS CLAMP  n_clps 100', 'R_CLPS CLAMP  n_clps 20'), ('C_CLPS n_clps VEE2   5p', 'C_CLPS n_clps VEE2   25p')):
        assert s.count(a) == 1, a; s = s.replace(a, b)
    return s
LIBF = pathlib.Path(os.path.dirname(os.path.abspath(__file__))) / 'components_fixed.lib'
if not LIBF.exists() or LIBF.read_text(encoding='utf-8') != _lib(LIB0): LIBF.write_text(_lib(LIB0), encoding='utf-8')
LIB = LIBF.as_posix()
def read():
    t = NET.read_text(encoding='utf-8'); a = t.index('(components'); b = t.index('(nets')
    val = {r: v for r, v in re.findall(r'\(ref "(.*?)"\)\s*\(value "(.*?)"\)', t[a:b])}
    con = {}
    for n in re.split(r'\n\s*\(net\s*\n?', t[b:])[1:]:
        name = re.search(r'\(name "(.*?)"', n)[1].lstrip('/')
        for r, p in re.findall(r'\(node\s*\(ref "(.*?)"\)\s*\(pin "(.*?)"\)', n): con.setdefault(r, {})[p] = name
    return val, con
VAL, CON = read()
FIX = {'+5V': 'p5', '+15V': 'p15', '+3V3': 'p33', 'GND': '0', 'GNDPWR': '0'}
LEG = dict(Q1='hva', R29='hva', C20='hva', C22='hva', Q2='hvb', R30='hvb', C21='hvb', C23='hvb')
def nd(ref, pin):
    n = CON[ref][pin]
    if n.startswith('unconnected'): return 'nc_%s_%s' % (ref.lower(), pin)
    if n == 'HV': return LEG.get(ref, 'n_hv')
    return FIX.get(n) or 'n_' + re.sub(r'\W', '_', n.lower())
OHM = {'2.2k': 2200., '10k': 1e4, '33': 33., '100': 100., '4.7': 4.7, '4.7 2W': 4.7}
MODELS = '''.include "%s"
.MODEL D_B54 D(Is=1.2e-7 N=1.02 Rs=3 Cjo=10p Bv=30)
.MODEL D_LEDX D(Is=1e-16 N=1.8 Rs=5)
.SUBCKT OPTO A K GND VO
D1 A k1 D_LEDX
V_LED k1 K 0
C_IN A K 50p
B1 n1 GND V = 0.5*(1+tanh((I(V_LED)*1000-@ITH@)/0.1))
R1 n1 n2 1k
C1 n2 GND 60p
B2 VO GND I = V(VO,GND)*V(n2,GND)/30 + @LEAK@*tanh(V(VO,GND)/0.2)
.ENDS OPTO
.SUBCKT U7X A1 A2 A3 A4 B1 B2 B3 B4 DIR VCC GND
B_HZ h1 GND V = V(VCC,GND)*0.5*(1-tanh((V(DIR,GND)-1.4)/0.1))
R_HZ h1 hz 1k
C_HZ hz GND 22p
B_HA h2 GND V = V(VCC,GND)*0.5*(1+tanh((V(DIR,GND)-1.4)/0.1))
R_HA h2 ha 1k
C_HA ha GND 22p
XA1 A1 B1 hz VCC GND 74HCT245_CH
XA2 A2 B2 hz VCC GND 74HCT245_CH
XA3 A3 B3 hz VCC GND 74HCT245_CH
XA4 A4 B4 hz VCC GND 74HCT245_CH
XB1 B1 A1 ha VCC GND 74HCT245_CH
XB2 B2 A2 ha VCC GND 74HCT245_CH
XB3 B3 A3 ha VCC GND 74HCT245_CH
XB4 B4 A4 ha VCC GND 74HCT245_CH
.ENDS U7X
''' % LIB
USED = set()
def part(ref, ic, opt):
    """SPICE lines of one real part. V sources called vi_<ref> measure its current."""
    p = CON[ref]; v = VAL[ref]; r = ref.lower(); n = lambda k: nd(ref, str(k)); USED.add(ref)
    if ref[0] == 'R':
        return ['R%s %s %s %g' % (r, n(1), n(2), opt.get(ref, OHM[v]))]
    if ref[0] == 'C':
        x, y = n(1), n(2); net = p['1']; V0 = 'uic0'
        hv, f15, f5 = ic['hv'], ic['p15'], ic['p5']
        if v == '470uF/250V': return ['Vi_%s %s %s_i 0' % (r, x, r), 'C%s %s_i %s_e 470u ic=%g' % (r, r, r, hv), 'Re_%s %s_e %s 0.24' % (r, r, y)]
        if v == '0.47uF/250V': return ['Vi_%s %s %s_i 0' % (r, x, r), 'L%s %s_i %s_l 12n' % (r, r, r), 'Re_%s %s_l %s_e 0.02' % (r, r, r), 'C%s %s_e %s 250n ic=%g' % (r, r, y, hv)]
        if v == '4.7nF/630V': return ['L%s %s %s_l 12n' % (r, x, r), 'C%s %s_l %s 4.7n ic=0' % (r, r, y)]
        if v == '100uF/35V': return ['C%s %s %s_e 100u ic=%g' % (r, x, r, f15), 'Re_%s %s_e %s 0.4' % (r, r, y)]
        q = ic['boot'] if net.startswith('BOOT') else f15 if net == '+15V' else f5 if net == '+5V' else {'VOC': ic['voc'], 'HB_3': ic['hb'], 'HB_1': 0.}[net]
        cap = 100e-9 if v == '100nF' else {'+15V': 5e-6, '+5V': 8e-6, 'VOC': 1e-5}.get(net, 5e-6)
        if ref == 'C27': return ['C%s %s %s %g ic=0' % (r, x, y, cap)]
        return ['C%s %s %s_e %g ic=%g' % (r, x, r, cap, q), 'Re_%s %s_e %s 0.01' % (r, r, y)]
    if ref == 'D20': return ['Vi_d20 %s d20_a 0' % n(1), 'D20a d20_a %s D_MBR20200' % n(2), 'D20b d20_a %s D_MBR20200' % n(2)] if p['1'] == p['3'] else 1 / 0
    if ref == 'D14': return ['Vi_d14 %s d14_a 0' % n(2), 'Dd14 d14_a %s D_REDLED' % n(1), '.MODEL D_REDLED D(Is=1e-18 N=2 Rs=8)']
    if ref[0] == 'D':
        m = {'SS24': 'D_SS24', 'US1M': 'D_UF4007', 'BAT54WS': 'D_B54', '68V 0.5W': 'D_Z68V'}[v]
        return ['Vi_%s %s %s_a 0' % (r, n(2), r), 'D%s %s_a %s %s' % (r, r, n(1), m)]
    if ref[0] == 'Q': return ['Vi_%s %s %s_d 0' % (r, n(2), r), 'Lg_%s %s %s_g 55n' % (r, n(1), r), 'Rg_%s %s %s_g 250' % (r, n(1), r), 'X%s %s_g %s_d %s IPW60R018CFD7' % (r, r, r, n(3))]
    if v == '1ED3122MU12H': return ['X%s %s 1ED3122MU12H' % (r, ' '.join(n(k) for k in range(1, 9)))]
    if ref == 'U6': return ['X%s %s %s %s %s OPTO' % (r, n(2), n(3), n(5), n(6))]
    if ref == 'U7':
        assert (p['19'], p['10'], p['20']) == ('GND', 'GND', '+5V')
        return ['X%s %s %s %s %s %s U7X' % (r, ' '.join(n(k) for k in (2, 3, 4, 5)), ' '.join(n(k) for k in (18, 17, 16, 15)), n(1), n(20), n(10))]
    if ref == 'U8': return ['X%s %s %s %s %s %s %s TMCS1123A5A' % (r, n(1), n(2), n(7), n(9), n(8), n(3))]
    if ref[0] in 'JH': return []
    raise KeyError(ref)
ALL = sorted((q for q in VAL if q[0] not in "JH"), key=lambda q: (q[0], int(re.sub(r'\D', '', q))))
IC = dict(hv=99.4, p15=15., p5=5., boot=14.3, voc=.4135, hb=2.7)
def board(refs=None, ic=None, opt=None, ith=2.4, leak=2e-6, bv=None):
    ic = dict(IC, **(ic or {})); opt = opt or {}; L = [MODELS.replace('@ITH@', str(ith)).replace('@LEAK@', str(leak))]
    for q in (refs or ALL): L += part(q, ic, opt)
    s = '\n'.join(L) + '\n'
    if bv: s += '.MODEL D_ZT D(Is=1n Rs=2.0 N=1.2 Cjo=15p Bv=%g Ibv=1m)\n' % bv; s = re.sub(r' D_Z68V$', ' D_ZT', s, flags=re.M)
    return s
COPPER = 'L_bus n_hv hva 40n\nR_bus n_hv hva 50\nL_legs hva hvb 20n\nR_legs hva hvb 100\n'
G = lambda x, w: '0.5*(1+tanh((%s)/%s))' % (x, w)
def fpga(st, D, f=20e3, hb=None):
    """States 1 forward, 2 reverse, 3 full brake, 0 coast. Coast-style PWM, 0.36 us dead time, 2 us refresh pulse, 20 us hold after OC_N."""
    T = 1e6 / f; w = 1 - 2 / T; is_ = lambda k: '(abs(V(st)-%d)<0.5 ? 1 : 0)' % k
    s = 'V_tri tri 0 PULSE(0 1 0 %.4fu %.4fu 0.05u %.4fu)\nB_st st 0 V = %s\nR_st st 0 1k\nB_du du 0 V = %s\nR_du du 0 1k\n' % (T / 2 - .05, T / 2 - .05, T, st, D)
    s += 'B_ocl oclr 0 V = %s\nR_ocl oclr ocl 1k\nC_ocl ocl 0 20p\nV_one1 one1 0 1\nS_hld one1 ps ocl 0 SW_HLD\n.MODEL SW_HLD SW(VT=0.5 VH=0.1 RON=100 ROFF=100MEG)\nC_hld ps 0 1n ic=0\nR_hld ps 0 43.3k\n' % G('1.4-V(n_oc_n)', .1)
    for l, me, ot in (('a', 1, 2), ('b', 2, 1)):
        s += 'B_pw%s pw%s 0 V = 3.3*%s*%s\nR_dt%s pw%s dt%s 1k\nC_dt%s dt%s 0 330p\n' % (l, l, is_(me), G('V(du)-V(tri)', .01), l, l, l, l, l)
        s += 'B_%sh f%sh 0 V = 3.3*%s*%s*(1-%s)\n' % (l, l, G('V(pw%s)-1.65' % l, .1), G('V(dt%s)-2.2' % l, .05), G('V(ps)-0.63', .02))
        s += 'B_%sl f%sl 0 V = 3.3*%s*%s*(%s*%s+%s+%s)\n' % (l, l, G('1.65-V(pw%s)' % l, .1), G('1.1-V(dt%s)' % l, .05), is_(me), G('V(tri)-%.4f' % w, .003), is_(ot), is_(3))
        for k in 'hl': s += 'Ro_%s%s f%s%s n_%s%s 50\nCo_%s%s n_%s%s 0 30p\n' % ((l, k) * 5)
    s += 'B_hb fhb 0 V = %s\nRo_hb fhb n_hb 50\nCo_hb n_hb 0 30p\n' % (hb or '3.3*' + G('V(tri)-0.5', .02))
    return s + FPGA_IN
FPGA_IN = 'Ci_oc n_oc_n 0 40p\nD_e1 n_oc_n p33 D_FPGA_ESD\nD_e2 0 n_oc_n D_FPGA_ESD\nCi_rd n_ready 0 40p\nD_e3 n_ready p33 D_FPGA_ESD\nD_e4 0 n_ready D_FPGA_ESD\n'
def supply(hv='100', p15='15', p5='5', p33='3.3'):
    return ('V_sup vsup 0 %s\nR_sup vsup s1 0.05\nR_fuse s1 s2 0.017\nL_sup s2 s3 1u\nR_supd s2 s3 5\nVi_sup s3 n_hv_in 0\n' % hv
            + 'V_15 v15s 0 %s\nR_15 v15s v15a 0.1\nL_15 v15a v15b 0.5u\nR_15d v15a v15b 5\nVi_15 v15b p15 0\nV_5 v5s 0 %s\nR_5 v5s v5b 0.1\nVi_5 v5b p5 0\nV_33 v33s 0 %s\nR_33 v33s p33 0.1\n' % (p15, p5, p33))
# 2 m motor cable as 6 sections (0.5 uH/m, 100 pF/m) and 300 pF of motor winding capacitance
def cable(n=6, L=170e-9, C=35e-12, Cw=300e-12, i0=0.):
    o = 'Vi_mot n_m_plus ca0 0\n'
    for k in range(n): o += 'L_ca%d ca%d ca%d %g ic=@I0@\nR_ca%d ca%d ca%d 2k\nC_ca%d ca%d n_m_minus %g\n' % (k, k, k + 1, L, k, k, k + 1, k, k + 1, C)
    return o + 'R_cm ca%d mo1 0.01\nR_cr mox n_m_minus 0.02\nR_cw mo1 mow 20\nC_cw mow n_m_minus %g\n' % (n, Cw)
CABLE = cable()
def motor(R=3.5, w0=0., J=1e-4, T='0.025', lock=None, La=1.8e-3, Ke=.0628, i0=0.):
    s = CABLE + 'R_mot mo1 mo2 %g\nL_mot mo2 mo3 %g ic=%g\nB_emf mo3 mox V = %g*V(omega)\nC_J omega 0 %g ic=%g\nB_tem 0 omega I = %g*I(Vi_mot)\nB_load omega 0 I = (%s)*tanh(V(omega)/3)\n' % (R, La, i0, Ke, J, w0, Ke, T)
    s = s.replace('@I0@', '%g' % i0)
    if lock: s += 'B_lck lck 0 V = (time<%s ? 0 : 5)\nR_lck lck 0 1k\nS_lck omega 0 lck 0 SW_LCK\n.MODEL SW_LCK SW(VT=2.5 VH=0.2 RON=0.01 ROFF=1e9)\n' % lock
    return s
def run(name, body, dur_ms, step_ns=100, save='all', t0=0., tries=None):
    T = pathlib.Path(os.environ['TEMP']) / 'hv_n1' / name; T.mkdir(parents=True, exist_ok=True); err = ''
    for q in (tries or r8.O):
        s = '* %s\n%s.options %s\n.save %s\n.tran 50n %gm 0 %gn uic\n.end\n' % (name, body, q or 'reltol=3e-3 abstol=1e-9 vntol=1e-4 trtol=7 itl4=120 cshunt=1e-13 method=gear', save, dur_ms, step_ns)
        r = r5.mod(); r.TB_DIR = T; e = r.NgSpice()
        try:
            e.run_cir(name, s, expected_dur_ms=dur_ms); t = e.vec('time'); m = t >= t0
            return t[m], (lambda q_: e.vec(q_)[m])
        except Exception as ex: err = str(ex)[-400:]
    raise RuntimeError(name + ' ' + err)

