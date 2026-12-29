# double checks: finer time step, no spike filter in the hard cases, worse layout, hot-plug with a soft start, jam current without cable spikes
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import d2, n1, n3, numpy as np
from n1 import run
low = [(r'^(L_bus .*) \S+$', r'\1 100n'), (r'^(L_legs .*) \S+$', r'\1 40n'), (r'^(Lc2[0123] .*) \S+$', r'\1 25n')]
nosn = d2.drop('c18', 'c19') + [(r'^R(r29|r30) .*$', '*')]
def go(x):
    tag, k, ed, step, dur = x; c, s, save = n3.body(k, 3.5)
    for a, b in ed: s, n = re.subn(a, b, s, flags=re.M | re.I); assert n >= 1, a
    s = s.replace('time<4m ? 0 : 5', 'time<0.2m ? 0 : 5'); t, v = run('d3_' + re.sub(r'\W', '', tag) + k, s, dur, step, save + ' i(l_mot)', .1e-3)
    b, m = v('n_brg_a'), v('n_m_minus'); g = [v('n_g1') - b, v('n_g2') - m, v('n_g3'), v('n_g4')]; q1 = (v('hva') - b) * v('vi_q1#branch'); T = t[-1] - t[0]
    lift = [float(g[a][g[p] > 9].max()) if (g[p] > 9).any() else 0 for a, p in ((0, 2), (2, 0), (1, 3), (3, 1))]; oc = v('n_oc_n') < 1.4
    return '%-26s %-10s VDS %s V | lift %s V | bridge bus %.0f/%.0f V | Q1 heat %.2f W | winding current %.2f..%.2f A | trips %d | %d pts' % (tag, k, ' '.join('%.0f' % y.max() for y in (v('hva') - b, v('hvb') - m, b, m)), ' '.join('%.2f' % q for q in lift), v('hva').max(), v('hvb').max(), np.trapezoid(q1, t) / T, v('l_mot#branch').min(), v('l_mot#branch').max(), (np.diff(oc.astype(int)) > 0).sum(), len(t))
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [('step 100 ns', 'full_load', [], 100, 1.5), ('step 20 ns', 'full_load', [], 20, 1.5), ('step 5 ns', 'full_load', [], 5, .6), ('jam', 'jam', [], 100, 7), ('worse layout', 'jam', low, 100, 7), ('worse layout, no filter', 'jam', low + nosn, 100, 7), ('no filter', 'brake_pulses', nosn, 200, 45), ('no filter', 'ssv_cut', nosn, 200, 30), ('no filter', 'reverse_direct', nosn, 200, 20)]
    with ProcessPoolExecutor(8) as ex:
        for f in as_completed([ex.submit(go, x) for x in J]):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', repr(e)[-300:], flush=True)
    B = ['D20', 'C24', 'C25', 'R40', 'R41', 'R42', 'R43']
    for R in (10., 20.):
        s = n1.board(B, ic=dict(hv=0.)) + 'C_ps x0 0 2200u ic=100\nV_ps v0 0 100\nR_ps v0 x0 5\nR_e x0 x1 %g\nL_e x1 x2 2u\nV_c c 0 PWL(0 0 10u 0 10.1u 5 1 5)\nS_k x2 n_hv_in c 0 SWK\n.MODEL SWK SW(VT=2.5 VH=0.1 RON=5m ROFF=100MEG)\n' % (.08 + R)
        t, v = run('ntc%g' % R, s, 100, 5000); i = v('vi_d20#branch'); print('sudden 100 V through a %g ohm inrush limiter (NTC, resistance kept constant): peak %.1f A, bus 95 V after %.0f ms, energy in it %.1f J' % (R, i.max(), t[np.argmax(v('n_hv') > 95)] * 1e3, np.trapezoid(i**2 * R, t)))
    print('ALL DONE')
