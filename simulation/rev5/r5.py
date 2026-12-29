import importlib.util, os, re, sys, pathlib, numpy as np
from concurrent.futures import ProcessPoolExecutor
R = pathlib.Path(os.getcwd()); LIB = (R / 'simulation/models/components.lib').as_posix()
def mod():
    sp = importlib.util.spec_from_file_location('r', R / 'simulation/run_sim_rev4.py'); r = importlib.util.module_from_spec(sp); sp.loader.exec_module(r); return r
def sub(p, q, s, k=1):
    s, n = re.subn(p, lambda m: q, s, flags=re.M); assert n == k, (p, n); return s
def rev5(s, a, opened=None):
    Va = a['Va']; vo = a.get('va_open', False)
    s = sub(r'^\.include .*$', '.include "%s"' % LIB, s)
    ic = re.search(r'^C25 .*ic=(\S+)', s, re.M)[1]
    # bulk split over the two boards, 0.3 uH / 10 mohm cable
    s = sub(r'^C25 .*$', 'C25   vb_bus c25_e 470u ic=%s' % ic, s); s = sub(r'^R_C25.*$', 'R_C25 c25_e 0 0.24', s)
    n = 'L_CBL vb_bus cbl1 0.3u\nR_CBL vb_bus cbl1 100\nR_CB2 cbl1 cbl2 0.01\n'
    n += ('V_OPN opn 0 PWL(0 5 %gm 5 %gm 0 50m 0)\nS_CBL cbl2 drv opn 0 SW_CBL\n.MODEL SW_CBL SW(VT=2.5 VH=0.2 RON=1m ROFF=100MEG)\n' % (opened, opened + .02)) if opened else 'R_CB3 cbl2 drv 1m\n'
    s = sub(r'^L_BUS .*$', n + 'C26   drv c26_e 470u ic=%s\nR_C26 c26_e 0 0.24\nL_BUS drv hv_bus 40n\nR_BUS drv hv_bus 50' % ic, s); s = sub(r'^R_BUS vb_bus.*$', '* moved', s)
    # ceramic bus capacitors, 0.47 uF taken as 0.25 uF each under DC bias; dampers 2 x 4.7R parallel
    s = sub(r'^C27 .*$', 'C27   c27_2  0     500n ic=%s' % ic, s)
    for r_, c_, x in (('R37', 'C36', 'bd1'), ('R38', 'C37', 'bd2')):
        s = sub(r'^%s .*$' % r_, '%s   hv_bus %s_a 2.35' % (r_, x), s); s = sub(r'^%s .*$' % c_, '%s %s_b 0 250n ic=%s' % (c_, x, ic), s)
    # logic: one 74HCT245 + BAT54 clamps, EN active high
    for p in (r'^XU9_\d .*$', r'^XU10_\d .*$'): s = re.sub(p, '* removed', s, flags=re.M)
    s = sub(r'^V_ENN .*$', 'V_ENN en_n_ext 0 3.3', s)
    for q in ('R1  pwma_in pwma_buf 2.2k', 'R2  pwmb_in pwmb_buf 2.2k', 'R3  en_n_in en_n_buf 2.2k', 'R7  0 en_n_buf 10k'): s = sub(r'^%s\s.*$' % q.split()[0], q, s)
    s = sub(r'^R28 en_n_buf.*$', '* removed', s)
    s = sub(r'^R34 .*$', 'XU7_4 oc_n oc_ok 0 vcc5 0 74HCT245_CH\nD_A pwma_buf oc_ok D_BAT54\nD_B pwmb_buf oc_ok D_BAT54\nD_C en_n_buf oc_ok D_BAT54\n.MODEL D_BAT54 D(Is=2e-7 N=1.04 Rs=2.5 Cjo=10p Tt=5n Bv=30 Ibv=10u)\nR34 oc_ok j1_flt 10k', s); s = sub(r'^R35 .*$', 'R35 j1_flt 0 14.7k', s)
    s = sub(r'^XU7_1 pwma_g', 'XU7_1 pwma_buf', s); s = sub(r'^XU7_2 pwmb_g', 'XU7_2 pwmb_buf', s); s = sub(r'^XU7_3 en_g', 'XU7_3 en_n_buf', s)
    s = sub(r'^C35 .*$', 'C35 en_5v 0 680p', s)
    s = sub(r'^R29 .*$', 'R29   vcc5    voc_mid 7.37k', s)
    # brake detector from common values
    k = Va * 4.7 / 98.7; g = (0 if vo else Va / 94.) + 2.5 / 47; G_ = (0 if vo else 1 / 94.) + 1 / 47 + 1 / 6.17
    for q in ('R41 v15 vref_2v5 4.7k', 'R42 vb_bus vb_mid 47k', 'R43 vb_mid vb_sns 47k', 'R44 vb_sns 0 4.7k', 'C42 vb_sns 0 680p ic=%.4f' % k, 'R46 va_mid va_ref 47k', 'R47 vref_2v5 va_ref 47k', 'R48 va_ref 0 6.17k',
              'C43 va_ref 0 680p ic=%.4f' % (g / G_), 'R49 vref_2v5 v_floor 12.2k', 'R54 vb_bus z_mid1 2.2k'): s = sub(r'^%s\s.*$' % q.split()[0], q, s)
    if not vo: s = sub(r'^R45 .*$', 'R45 hv_va va_mid 47k', s)
    # spare 1ED3122 drives Q5
    s = sub(r'^XU13 .*$', 'XU13 v15 drv5_in 0 0 0 g_q5 q5_out v15 1ED3122MU12H', s); s = sub(r'^R55 .*$', 'R55 q5_out g_q5 16.5', s); s = sub(r'^R56 .*$', 'D56 g_q5 q5_out D_SS24', s)
    # driver-board over-voltage cut-off through 6N137 (2 x 68 V zener + 3.2k)
    s = sub(r'^\.options', 'B_OV ovx 0 V = 5/(1+exp(-(V(drv)-153)/0.5))\nR_OV ovx ovd 1k\nC_OV ovd 0 1n\nS_OV oc_n 0 ovd 0 SW_OV\n.MODEL SW_OV SW(VT=2.5 VH=1.5 RON=60 ROFF=100MEG)\n.options', s)
    return s
B = dict(Va=100.0, Ra=1.2, La=1.8e-3, Ke=0.07, J=1e-4, w0=1340.0, scenario='fwd_to_rev', dur_ms=4.0)
S = dict(B, scenario='steady_fwd', dur_ms=2.0, t_step_ns=40)
K = {'rev100': (B, None), 'rev24': (dict(B, Va=24.0, Ra=.15, La=.12e-3, Ke=.0175, J=1e-3, dur_ms=5.0), None), 'rev48': (dict(B, Va=48.0, Ra=.35, La=.25e-3, Ke=.035, dur_ms=4.0), None), 'rev100_lowL': (dict(B, Ra=.8, La=.5e-3, J=1e-3, dur_ms=5.0), None),
     'run24': (dict(S, Va=24.0, Ra=.15, La=.12e-3, Ke=.0175, w0=750.0), None), 'run105': (dict(S, Va=105.0, w0=800.0), None), 'heat30k': (dict(S, w0=680.0, f_khz=30), None),
     'jam': (dict(B, scenario='jam_30', w0=0.0, Ra=.8, La=.5e-3, dur_ms=2.5), None), 'jump': (dict(B, scenario='10_to_100', w0=100.0, dur_ms=3.0), None),
     'short5u': (dict(B, scenario='short_mplus', short_mode='mplus_gnd', L_short=5e-6, w0=700.0, dur_ms=.5, t_step_ns=30), None), 'short1u': (dict(B, scenario='short_mplus', short_mode='mplus_gnd', L_short=1e-6, w0=700.0, dur_ms=.5, t_step_ns=30), None),
     'cable_off': (dict(B, scenario='100_to_10', J=1e-3, dur_ms=9.0), 1.0), 'va_open': (dict(B, scenario='100_to_10', va_open=True, J=1e-3, dur_ms=8.0), None), 'j6open': (dict(S, j6_open=True, w0=700.0, dur_ms=.5), None), 'cap5nF': (dict(S, f_khz=30, w0=720.0, c_cable=5e-9, dur_ms=1.0, t_step_ns=25), None)}
def one(k):
    try:
        r = mod(); T = pathlib.Path(os.environ['TEMP']) / 'hv_r5' / k; T.mkdir(parents=True, exist_ok=True); r.TB_DIR = T; a, op = K[k]
        c = r.build_rev4_circuit(**a); c = rev5(c, a, op); e = r.NgSpice(); e.run_cir(k, c, expected_dur_ms=a['dur_ms'])
        t = e.vec('time'); m = t > (.05e-3 if a['dur_ms'] < 1 else .1e-3); v = lambda n: e.vec(n)[m]; hv, p, q = v('hv_bus'), v('m_plus_brg'), v('m_minus'); tm = t[m]
        g1, g2, g3, g4 = v('g_q1') - p, v('g_q2') - q, v('g_q3'), v('g_q4'); av = lambda x: np.trapezoid(x, tm) / (tm[-1] - tm[0])
        o = '%-12s motor %5.2f A | bus brake %5.1f driver %5.1f bridge %5.1f V | VDS %5.1f | Q5 gate %4.1f V, brake %5.3f A | OC min %.2f V | Q1/Q3 both on %s, Q2/Q4 %s' % (k, abs(v('v_imot#branch')).max(), v('vb_bus').max(), v('drv').max(), hv.max(), max((hv - p).max(), p.max(), (hv - q).max(), q.max()), v('g_q5').max(), v('v_irx#branch').max(), v('oc_n').min(), bool(np.any((g1 > 3.5) & (g3 > 3.5))), bool(np.any((g2 > 3.5) & (g4 > 3.5))))
        if k in ('heat30k', 'run105'): o += ' | P snubber %.2f %.2f W, dampers %.2f %.2f W' % (av((hv - v('sn1_a'))**2 / 4.7), av((hv - v('sn2_a'))**2 / 4.7), av((hv - v('bd1_a'))**2 / 2.35), av((hv - v('bd2_a'))**2 / 2.35))
        if k.startswith('short'):
            i1 = v('v_iq1#branch'); oc = v('oc_n'); s_ = tm > .205e-3; trip = tm[s_][np.argmax(oc[s_] < 1)]; w = (tm >= trip) & (tm <= trip + 2e-6); off = tm[w][np.argmax(abs(i1[w]) < .5)]
            o += ' | short peak %.1f A, Q1 peak %.1f A, Q1 off %.0f ns after trip' % (abs(v('v.xu8.v_sns#branch')).max(), i1.max(), (off - trip) * 1e9)
        if k == 'j6open': o += ' | max gates %.2f V' % max(x.max() for x in (g1, g2, g3, g4))
        if k == 'cable_off': o += ' | driver bus at end %.1f V' % v('drv')[-1]
        return o + ' ' + str(e.retries)
    except Exception as x: return '%-12s ERROR %s' % (k, str(x)[:260].replace('\n', ' '))
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in ex.map(one, sys.argv[1:] or list(K)): print(x, flush=True)
    print('ALL DONE')
