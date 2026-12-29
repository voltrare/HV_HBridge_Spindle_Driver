# Would a capacitor catch the MOSFET spike? Full load, 2 ohm motor, wiring of the real board, one bridge leg.
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
def probe(tag, rg=None, sub=(), add='', dur=.26, step=2):
    import real_layout, n1, n3, numpy as np
    b0 = n1.board; n3.board = lambda **k: b0(opt=dict.fromkeys(('R19', 'R20', 'R21', 'R22'), float(rg)), **k)
    c, s, save = n3.body('full_load', 2.0)
    for a, b in sub: assert a in s, a; s = s.replace(a, b)
    t, v = n1.run('cap_' + tag, s + add, dur, step, save, .1e-3)
    d = {k: v('x%s.di' % k) - v('x%s.si' % k) for k in ('q1', 'q3')}; dt = np.diff(t, append=t[-1]); T = t[-1] - t[0]
    w = sum(float((d[k] * v('vi_%s#branch' % k) * dt).sum() / T) for k in d)
    return '%-28s spike on Q3 chip %3.0f V, at the capacitors %3.0f V, Q1 + Q3 %.1f W' % (tag, d['q3'].max(), v('hva').max(), w)
SN = 'C_ad q3_d q3_z 4.7n ic=0\nR_ad q3_z q3_s 4.7\n'; BIG = (('250n ic', '2500n ic'),)
CASES = {'33ohm': dict(rg=33), '33ohm_10x_capacitors': dict(rg=33, sub=BIG), '33ohm_perfect_capacitors': dict(rg=33, sub=BIG + ((' 17.5n', ' 0.5n'),)), '33ohm_capacitor_on_legs': dict(rg=33, add='C_ad q3_d q3_s 4.7n ic=0\n'), '33ohm_snubber_on_legs': dict(rg=33, add=SN),
         '100ohm': dict(rg=100), '100ohm_10x_capacitors': dict(rg=100, sub=BIG), '100ohm_snubber_on_legs': dict(rg=100, add=SN)}
def one(k): return probe(k, **CASES[k])
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(8, max_tasks_per_child=1) as ex:
        for r in ex.map(one, CASES): print(r, flush=True)
