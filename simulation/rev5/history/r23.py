# can the snubbers / damper resistors go? repeat with worse stray inductance, low-ESR capacitors, legs apart
import os, sys, re, pathlib, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r20, r8, r22, numpy as np
r5 = r20.r5; sub = r22.sub; V0 = r22.VAR
PL = V0['both_plain']; NS = V0['no_snubber']; D2 = V0['damper_2x4R7']
VAR = {'now': [], 'plain': PL, 'nosnub': NS, 'plain+nosnub': PL + NS, 'damp2': D2, 'damp2+nosnub': D2 + NS}
split = [(r'^V_IQ2 hv_bus q2_d 0', 'L_HB hv_bus hv_b 20n\nR_HB_ hv_bus hv_b 100\nV_IQ2 hv_b q2_d 0'), (r'^(R38\s+)hv_bus', r'\1hv_b'), (r'^(R40\s+)hv_bus', r'\1hv_b'),
         (r'^C27 .*$', 'C27 c27_2 0 250n ic=99.40\nL_C28 hv_b c28_1 8n\nR_C28 c28_1 c28_2 0.03\nC28 c28_2 0 250n ic=99.40')]
hiL = [(r'^(L_C27 .*) \S+$', r'\1 20n'), (r'^(L_BUS .*) \S+$', r'\1 100n'), (r'^(L_BD1 .*) \S+$', r'\1 25n'), (r'^(L_BD2 .*) \S+$', r'\1 25n')]
esr = [(r'^(R_C25 .*) \S+$', r'\1 0.04'), (r'^(R_C26 .*) \S+$', r'\1 0.04'), (r'^(L_BUS .*) \S+$', r'\1 100n')]
CON = {'normal': split, 'highL': [split[0], split[1], split[2], (split[3][0], split[3][1].replace('8n', '20n'))] + hiL, 'lowESR': split + esr}
def go(x):
    vn, cn, k = x; c = dict(r20.K[k], R=3.5, step=30, dur=dict(full_load=1, jam=5, ssv=2).get(k, 1)); c['w0'] = (95 - (3.6 if k == 'jam' else 6.4) * 3.5) / .0628
    s, a = r20.deck(c)
    for p, q in CON[cn] + VAR[vn]:
        if q.startswith('R38 hv_bus'): q = q.replace('hv_bus', 'hv_b')
        if q.startswith('R40 hv_bus'): q = q.replace('hv_bus', 'hv_b')
        s = sub(p, q, s)
    n = 'w_%s_%s_%s' % (vn.replace('+', '_'), cn, k); T = pathlib.Path(os.environ['TEMP']) / 'hv_r23' / n; T.mkdir(parents=True, exist_ok=True); s = s.replace('v(sn2_a)', 'v(sn2_a) v(q2_d)'); t0 = time.time()
    for q in r8.O:
        z = re.sub(r'^\.options .*$', '.options ' + q, s, flags=re.M) if q else s
        r = r5.mod(); r.TB_DIR = T; e = r.NgSpice()
        try: e.run_cir(n, z, expected_dur_ms=c['dur']); break
        except Exception as ex: e = None
    if e is None: return n + ' STALL'
    v = e.vec; t = v('time'); Z = t > .1e-3; t = t[Z]; g = lambda q: v(q)[Z]; hv, hb, p, m, drv = g('hv_bus'), g('q2_d'), g('m_plus_brg'), g('m_minus'), g('drv')
    V = [(hv - p).max(), (hb - m).max(), p.max(), m.max()]; gs = [g('g_q1') - p, g('g_q2') - m, g('g_q3'), g('g_q4')]
    lift = [float(gs[a_][gs[b_] > 9].max()) if (gs[b_] > 9).any() else 0 for a_, b_ in ((2, 0), (0, 2), (3, 1), (1, 3))]
    e1 = t[1:][np.diff((gs[0] > 6).astype(int)) > 0]; late = np.zeros(len(t), bool)
    for u in e1: late |= (t > u + 1.5e-6) & (t < u + 6e-6)
    b2 = np.zeros(len(t), bool)
    for u in e1: b2 |= (t > u + .25e-6) & (t < u + 1.5e-6)
    pp = lambda y, w: float(y[w].max() - y[w].min()) if w.any() else -1
    return '%-36s VDS %s V | local bus max %.0f/%.0f | wobble 0.25-1.5us %.1f/%.1f V, 1.5-6us %.1f/%.1f V | gate lift Q3 %.1f Q1 %.1f Q4 %.1f Q2 %.1f | %.0f s' % (n, ' '.join('%.0f' % q for q in V), hv.max(), hb.max(), pp(hv, b2), pp(hb, b2), pp(hv, late), pp(hb, late), *lift, time.time() - t0)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [(v, c, 'full_load') for v in VAR for c in CON] + [(v, c, 'jam') for v in ('now', 'plain+nosnub', 'damp2+nosnub', 'nosnub') for c in ('normal', 'highL')]
    with ProcessPoolExecutor(8) as ex:
        for f in as_completed([ex.submit(go, x) for x in J]):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', repr(e), flush=True)
    print('ALL DONE')
