# fewer parts: what do the dampers and the snubber really do? same circuit as r20
import os, sys, re, pathlib, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r20, r8, numpy as np
r5 = r20.r5
def sub(p, q, s):
    s, n = re.subn(p, q, s, flags=re.M); assert n == 1, (p, n); return s
VAR = {
 'now': [],
 'no_damper': [(r'^R37 .*$', 'R37 hv_bus bd1_a 1e6'), (r'^R38 .*$', 'R38 hv_bus bd2_a 1e6')],
 'damper_2x4R7': [(r'^(R37\s+\S+ \S+) \S+', r'\1 2.35'), (r'^(R38\s+\S+ \S+) \S+', r'\1 2.35')],
 'damper_1x4R7': [(r'^(R37\s+\S+ \S+) \S+', r'\1 4.7'), (r'^(R38\s+\S+ \S+) \S+', r'\1 4.7')],
 'one_damper': [(r'^R38 .*$', 'R38 hv_bus bd2_a 1e6')],
 'no_snubber': [(r'^R39 .*$', 'R39 hv_bus sn1_a 1e6'), (r'^R40 .*$', 'R40 hv_bus sn2_a 1e6')],
 'both_plain': [(r'^R37 .*$', 'R37 hv_bus bd1_a 0.02'), (r'^R38 .*$', 'R38 hv_bus bd2_a 0.02')],
 'no_snub_no_damp': [(r'^R37 .*$', 'R37 hv_bus bd1_a 1e6'), (r'^R38 .*$', 'R38 hv_bus bd2_a 1e6'), (r'^R39 .*$', 'R39 hv_bus sn1_a 1e6'), (r'^R40 .*$', 'R40 hv_bus sn2_a 1e6')],
 'new_logic': [(r'^R29 .*$', 'R29 vcc5 voc_mid 12.2k'), (r'^R31 .*$', 'R31 voc_pin 0 1.1k'), (r'^(C46 .*ic=)\S+', r'\g<1>0.4135'), (r'^(R32\s+\S+\s+\S+)\s+\S+', r'\1 10k'), (r'^(R_HB4 hb3 ready) .*$', r'\1 2.2k')],
}
def go(x):
    vn, k = x; c = dict(r20.K[k], R=3.5, step=30, dur=dict(full_load=1, jam=6, fpga_freeze=6, full_long=3).get(k, 1)); c['w0'] = 1000. if k == 'fpga_freeze' else (95 - (3.6 if k == 'jam' else 6.4) * 3.5) / .0628
    s, a = r20.deck(c)
    for p, q in VAR[vn]: s = sub(p, q, s)
    n = 'v_%s_%s' % (vn, k); T = pathlib.Path(os.environ['TEMP']) / 'hv_r22' / n; T.mkdir(parents=True, exist_ok=True); s = s.replace('v(sn2_a)', 'v(sn2_a) v(bd1_a) v(bd2_a) v(bd1_b) v(bd2_b) v(sn1_b)'); t0 = time.time()
    for q in r8.O:
        z = re.sub(r'^\.options .*$', '.options ' + q, s, flags=re.M) if q else s
        r = r5.mod(); r.TB_DIR = T; e = r.NgSpice()
        try: e.run_cir(n, z, expected_dur_ms=c['dur']); break
        except Exception as ex: e = None
    if e is None: return n + ' STALL'
    v = e.vec; t = v('time'); Z = t > .1e-3; t = t[Z]; g = lambda q: v(q)[Z]; dt = np.diff(t, append=t[-1]); P = lambda y: float((y * dt).sum() / (t[-1] - t[0]))
    hv, p, m = g('hv_bus'), g('m_plus_brg'), g('m_minus'); V = [(hv - p).max(), (hv - m).max(), p.max(), m.max()]
    val = lambda nm, d: (lambda q: float(q[-1]) if q else d)(re.findall(r'^%s\s+\S+\s+\S+\s+(\S+)' % nm, s, re.M))
    R1, R2, S1, S2 = val('R37', 1), val('R38', 1), val('R39', 1), val('R40', 1); i1 = (hv - g('bd1_a')) / R1; i2 = (hv - g('bd2_a')) / R2; s1 = (hv - g('sn1_a')) / S1; s2 = (hv - g('sn2_a')) / S2
    oc = g('oc_n') < 1.4; gs = [g('g_q1') - p, g('g_q2') - m, g('g_q3'), g('g_q4')]; ring = hv[(t > .2e-3)]
    # worst false gate lift on a MOSFET that should be off: highest gate while its driver partner is on
    lift = [float(gs[a_][gs[b_] > 9].max()) if (gs[b_] > 9).any() else 0 for a_, b_ in ((2, 0), (0, 2), (3, 1), (1, 3))]
    return '%-30s VDS Q1..Q4 %s V | local bus %.0f..%.0f V | damper %.2f %.2f W peak %.0f %.0f A | snubber %.2f %.2f W peak %.0f %.0f A | gate lift Q3 %.1f Q1 %.1f Q4 %.1f Q2 %.1f | trips %d | i max %.2f | READY %.2f..%.2f end | cap bus max %.0f | %.0f s' % (
        n, ' '.join('%.0f' % q for q in V), ring.min(), ring.max(), P(i1**2 * R1), P(i2**2 * R2), abs(i1).max(), abs(i2).max(), P(s1**2 * S1), P(s2**2 * S2), abs(s1).max(), abs(s2).max(), *lift, int((np.diff(oc.astype(int)) > 0).sum()), abs(g('v_imot#branch')).max(), g('ready').min(), g('ready')[-1], g('drv').max(), time.time() - t0)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [(v, 'full_load') for v in VAR] + [(v, 'jam') for v in ('now', 'no_damper', 'damper_1x4R7', 'one_damper', 'new_logic')] + [('new_logic', 'fpga_freeze'), ('now', 'fpga_freeze')]
    with ProcessPoolExecutor(8) as ex:
        for f in as_completed([ex.submit(go, x) for x in J]):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', repr(e), flush=True)
    print('ALL DONE')
