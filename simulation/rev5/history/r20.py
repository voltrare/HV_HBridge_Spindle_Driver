# every operation of the one-board motor driver, full switching circuit. FPGA with coast-style PWM, real heartbeat circuit.
import os, sys, re, time, pathlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r18, r8
from r12 import r7
import numpy as np
r5 = r7.r5; N = ['']
def sub(p, q, s, k=1):
    s, n = re.subn(p, lambda m: q if isinstance(q, str) else q(m), s, flags=re.M); assert n == k, (p, n); return s
G = lambda x, w: '0.5*(1+tanh((%s)/%s))' % (x, w)
# state(t): 1 forward, 2 reverse, 3 brake, 0 coast;  D(t): duty
def deck(c):
    a = dict(Va=100.0, Ra=c['R'] - .1, La=1.8e-3, Ke=0.0628, J=c.get('J', 1e-4), w0=c.get('w0', 0.0), scenario='steady_fwd', duty_steady=0.5, dur_ms=c['dur'], t_step_ns=c.get('step', 200))
    if c.get('short'): a.update(scenario='short_mplus', short_mode='mplus_gnd', L_short=1e-6)
    r = r5.mod(); s = r.build_rev4_circuit(**a); s = r18.f(s, a, None)
    st, D = c['st'], c['D']; s = s.replace('.options', 'B_ST st 0 V = %s\nR_ST st 0 1k\nB_DU du 0 V = %s\nR_DU du 0 1k\n.options' % (st, D), 1)
    is_ = lambda k: '(abs(V(st)-%d)<0.5 ? 1 : 0)' % k
    s = sub(r'^B_PWMA .*$', 'B_PWMA pwma_in 0 V = 3.3*%s*%s' % (is_(1), G('V(du)-V(tri)', .01)), s); s = sub(r'^V_PWMB .*$', 'B_PWMB pwmb_in 0 V = 3.3*%s*%s' % (is_(2), G('V(du)-V(tri)', .01)), s)
    win = G('V(tri)-0.96', .003)
    s = sub(r'^(B_aL .*)$', lambda m: m[1] + '*(%s*%s+%s+%s)' % (is_(1), win, is_(2), is_(3)), s); s = sub(r'^(B_bL .*)$', lambda m: m[1] + '*(%s*%s+%s+%s)' % (is_(2), win, is_(1), is_(3)), s)
    # heartbeat pump and READY; U6 pulls READY low
    s = sub(r'^S_OVX .*$', 'B_HB hb 0 V = %s\nR_HB hb hb1 58\nC_HB1 hb1 hb2 100n ic=0\nD_HB1 0 hb2 D_B54\nD_HB2 hb2 hb3 D_B54\nC_HB2 hb3 0 100n ic=2.7\nR_HB3 hb3 0 10k\nR_HB4 hb3 ready 4.7k\nC_HB4 ready 0 20p ic=2.7\nR_HB5 ready 0 1meg\nS_OVX ready 0 bit 0 SW_OVX\n.MODEL D_B54 D(Is=1.2e-7 N=1.02 Rs=3 Cjo=10p Bv=30)' % c.get('hb', '3.3*' + G('V(tri)-0.5', .02)), s)
    s = sub(r'^B_HZ .*$', 'B_HZ hzr 0 V = 5*(1-%s)' % G('V(ready)-1.4', .1), s)
    load = 'B_LOAD omega 0 I = (%s)*tanh(V(omega)/3)\n' % c.get('T', '0.025')
    if c.get('lock'): load += 'B_LCK lck 0 V = (time<%s ? 0 : 5)\nR_LCK lck 0 1k\nS_LCK omega 0 lck 0 SW_LCK\n.MODEL SW_LCK SW(VT=2.5 VH=0.2 RON=0.01 ROFF=1e9)\n' % c['lock']
    s = s.replace('.options', load + '.options', 1)
    if c.get('supply'): s = sub(r'^V_SUP .*$', 'V_SUP vsup 0 %s' % c['supply'], s)
    if c.get('short') == 'mm': s = sub(r'^R_SH .*$', 'R_SH sh_n2 m_minus 5m', s)
    if c.get('short') == 'hv': s = sub(r'^R_SH .*$', 'R_SH sh_n2 drv 5m', s)
    V = 'v(hv_bus) v(m_plus_brg) v(m_minus) v(g_q1) v(g_q2) v(g_q3) v(g_q4) v(boot_a) v(boot_b) v(drv) v(omega) v(oc_n) v(ready) v(st) v(du) v(sn1_a) v(sn2_a) i(v_imot) i(v_if1) i(v_iq1) i(v_iq2) i(v_iq3) i(v_iq4)'
    return s.replace('.tran', '.save %s\n.tran' % V, 1), a
F = lambda *p: '(' + ''.join('time<%s ? %s : ' % (t, v) for t, v in p[:-1]) + '%s' % p[-1] + ')' * 1 if len(p) == 1 else '(' + ''.join('(time<%s ? %s : ' % (t, v) for t, v in p[:-1]) + '%s' % p[-1] + ')' * len(p)
K = {
 'start_ramp': dict(J=1e-5, dur=60, st='1', D='min(0.95, time/0.05*0.95)'),
 'start_jump': dict(J=1e-5, dur=60, st='1', D='0.95'),
 'idle': dict(w0=1490., dur=8, st='1', D='0.95'),
 'full_load': dict(w0=1185., dur=10, st='1', D='0.95', T='0.377'),
 'ssv_cut': dict(J=2e-6, w0=1400., dur=90, st='1', D='0.855+0.095*cos(6.28319*25*time)', T='0.12'),
 'ssv_air': dict(J=2e-6, w0=1450., dur=90, st='1', D='0.855+0.095*cos(6.28319*25*time)'),
 'coast_restart': dict(w0=1257., dur=52, st=F(('0.5m', '1'), ('42m', '0'), '1'), D=F(('0.5m', '0.85'), ('42m', '-1'), '0.95')),
 'slow_20': dict(w0=1257., dur=170, st=F(('0.3m', '1'), ('%(t20)s', '3'), ('%(t20)s+0.5m', '0'), '1'), D=F(('0.3m', '0.9'), ('%(t20)s+0.5m', '-1'), '0.2')),
 'stop': dict(w0=1257., dur=250, step=1000, st=F(('0.3m', '1'), '3'), D=F(('0.3m', '0.9'), '-1')),
 'estop': dict(w0=1257., dur=60, step=1000, st=F(('0.3m', '1'), '3'), D=F(('0.3m', '0.9'), '-1'), supply='PWL(0 100 0.3m 100 0.4m 0 1 0)'),
 'reverse': dict(J=1e-5, w0=1257., dur=95, st=F(('0.3m', '1'), ('35m', '3'), ('35.5m', '0'), '2'), D=F(('0.3m', '0.9'), ('35.5m', '-1'), 'min(0.95, (time-0.0355)/0.05*0.95)')),
 'reverse_direct': dict(J=1e-5, w0=1257., dur=80, st=F(('0.3m', '1'), '2'), D='0.95'),
 'jam': dict(w0=1185., dur=60, st=F(('54m', '1'), '0'), D=F(('54m', '0.95'), '-1'), T='0.2', lock='4m'),
 'short_gnd': dict(w0=1185., dur=1, step=30, st='1', D='0.95', short='gnd'), 'short_wires': dict(w0=1185., dur=1, step=30, st='1', D='0.95', short='mm'), 'short_plus': dict(w0=1185., dur=1, step=30, st='1', D='0.95', short='hv'),
 'fpga_freeze': dict(w0=1000., dur=8, st='1', D=F(('2m', '0.8'), '2'), hb='(time<2m ? 3.3*%s : 3.3)' % G('V(tri)-0.5', .02)),
 'brake_pulses': dict(w0=1565., dur=45, st='(time-0.5m*floor(time/0.5m)<0.25m ? 3 : 0)', D='-1'),
}
def go(x):
    k, R = x; c = dict(K[k], R=R); c['w0'] = (95 - (3.6 if c.get('T') == '0.2' else 6.4 if c.get('T') else 6) * R) / .0628 if c.get('w0') == 1185. else c.get('w0', 0.); n = '%s_%s' % (k, str(R).replace('.', 'p')); t20 = {3.5: '140m', 2.0: '82m'}[R]
    if k == 'slow_20': c['st'] = c['st'] % dict(t20=t20); c['D'] = c['D'] % dict(t20=t20); c['dur'] = 170 if R > 3 else 112
    try: s, a = deck(c)
    except Exception as e: return n + ' BUILD ' + repr(e)
    T = pathlib.Path(os.environ['TEMP']) / 'hv_r20' / n; T.mkdir(parents=True, exist_ok=True); err = ''; t0 = time.time()
    for q in r8.O:
        z = re.sub(r'^\.options .*$', '.options ' + q, s, flags=re.M) if q else s
        r = r5.mod(); r.TB_DIR = T; e = r.NgSpice()
        try: e.run_cir(n, z, expected_dur_ms=c['dur']); break
        except Exception as ex: err = str(ex)[-300:].replace('\n', ' '); e = None
    if e is None: return '%s STALL %s' % (n, err)
    v = e.vec; t = v('time'); hv, p, m = v('hv_bus'), v('m_plus_brg'), v('m_minus'); i = v('v_imot#branch'); w = v('omega') * 9.5493; g = [v('g_q1') - p, v('g_q2') - m, v('g_q3'), v('g_q4')]; oc = v('oc_n') < 1.4; rd = v('ready')
    Z = t > .1e-3; t, hv, p, m, i, w, oc, rd = (y[Z] for y in (t, hv, p, m, i, w, oc, rd)); g = [y[Z] for y in g]; e_vec = e.vec; v = lambda q: e_vec(q)[Z]; k0 = t > 0; vds = max((hv - p)[k0].max(), p[k0].max(), (hv - m)[k0].max(), m[k0].max()); dt = np.diff(t, append=t[-1]); ov = [float((((g[x] > 4.5) & (g[y] > 4.5)) * dt).sum() * 1e9) for x, y in ((0, 2), (1, 3))]
    av = lambda y, lo=0: np.trapezoid(y[t >= lo], t[t >= lo]) / (t[-1] - max(lo, t[0])); ba, bb = v('boot_a') - p, v('boot_b') - m; iq = [abs(v('v_iq%d#branch' % j)).max() for j in (1, 2, 3, 4)]; cl = lambda y: float(np.max(np.convolve(y, np.ones(1), 'same')))
    sn = [float(max(np.diff(np.interp(np.arange(t[0], t[-1], .5e-3), t, np.concatenate([[0], np.cumsum(np.diff(t) * ((hv - v(q))[1:]**2) / 4.7)]))) / .5e-3) if t[-1] > 1.2e-3 else 0) for q in ('sn1_a', 'sn2_a')]
    np.savez_compressed(T / 'o.npz', t=t[::4], i=i[::4], w=w[::4], bus=v('drv')[::4], oc=v('oc_n')[::4], rd=rd[::4], q3=v('v_iq3#branch')[::4], q4=v('v_iq4#branch')[::4], ba=ba[::4], sup=v('v_if1#branch')[::4], st=v('st')[::4], g1=g[0][::4], g3=g[2][::4])
    # supply current averaged over 1 ms
    E = np.concatenate([[0], np.cumsum(np.diff(t) * v('v_if1#branch')[1:])]); u = np.arange(t[0], t[-1] - 1e-3, 1e-4); sup = max((np.interp(u + 1e-3, t, E) - np.interp(u, t, E)) / 1e-3) if len(u) else av(v('v_if1#branch'))
    return ('%s | i %.1f..%.1f A, end %.1f | rpm %.0f -> %.0f (min %.0f max %.0f) | bus %.1f..%.1f V | trips %d | VDS %.0f V | overlap %.0f/%.0f ns | Q peaks %s A | boot A %.1f..%.1f end %.1f, B min %.1f | READY min %.2f | supply 1ms max %.1f A avg %.1f | snubber %.2f %.2f W | %d points %.0f s'
            % (n, i.min(), i.max(), i[-1], w[0], w[-1], w.min(), w.max(), v('drv')[k0].min(), v('drv').max(), int((np.diff(oc.astype(int)) > 0).sum()), vds, *ov, ' '.join('%.0f' % q for q in iq), ba.min(), ba.max(), ba[-1], bb.min(), rd.min(), sup, av(v('v_if1#branch')), *sn, len(t), time.time() - t0))
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    ks = [x for x in sys.argv[1:] if x[0].isalpha()] or list(K); Rs = [float(x) for x in sys.argv[1:] if not x[0].isalpha()] or [3.5]
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, (k, R)) for k in ks for R in Rs]):
            try: print(x.result(), flush=True)
            except Exception as e: print('FAIL', repr(e), flush=True)
    print('ALL DONE')
