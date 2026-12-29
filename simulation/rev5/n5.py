# motor wire touching +100 V: today, with a faster FPGA rule, and with a second sensor in the M- wire
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n1, n3, numpy as np
from n1 import run
def go(x):
    k, wire, rule, two, L = x; c, s, save = n3.body('short_100V' if wire else k, 3.5)
    def sub(a, b, cnt=None):
        nonlocal s; s, n = re.subn(a, b, s, flags=re.M); assert n == cnt if cnt else n >= 1, (a, n)
    if rule:   # OC_N low while driving: FPGA drops all four lines for the 20 us hold. In the full brake state the low sides stay on.
        for l in 'ab': sub(r'^(B_%sl f%sl 0 V = .*)\+(\(abs\(V\(st\)-%d\)<0\.5 \? 1 : 0\))\+(\(abs\(V\(st\)-3\)<0\.5 \? 1 : 0\))\)$' % (l, l, 2 if l == 'a' else 1), lambda m: m[1].replace('*((abs', '*((1-%s)*((abs' % n1.G('V(ps)-0.63', .02), 1) + '+' + m[2] + ')+' + m[3] + ')', 1)
    m_ = 'n_m_minus'
    if two:
        m_ = 'n_mt'; i = s.index('Vi_mot n_m_plus'); s = s[:i] + s[i:].replace('n_m_minus', 'n_mt') + 'Xu9 n_m_minus n_mt n_oc_n n_voc p5 0 TMCS1123A5A\nR_u9 n_mt n_m_minus 1k\n'
    if wire: sub(r'^S_sh n_m_plus ', 'S_sh %s ' % ('n_m_plus' if wire == 'M+' else m_), 1); sub(r'^L_sh sh1 sh2 1u', 'L_sh sh1 sh2 %gu' % L, 1)
    s = s.replace('time<4m ? 0 : 5', 'time<0.2m ? 0 : 5'); dur = 1. if wire else dict(jam=6., full_load=2.).get(k, c['dur']); tag = 's5_%s_%s_%d_%d_%g' % (k, (wire or 'no').replace('+', 'p').replace('-', 'm'), rule, two, L)
    t, v = run(tag, s, dur, 30 if wire else 100, save + ' i(l_mot)' + (' i(l_sh)' if wire else ''), .1e-3)
    q = [v('vi_q%d#branch' % j) for j in (1, 2, 3, 4)]; V = [v('hva') - v('n_brg_a'), v('hvb') - v('n_m_minus'), v('n_brg_a'), v('n_m_minus')]; oc = v('n_oc_n') < 1.4; T = t[-1] - t[0]; bus = v('n_hv'); i = v('l_mot#branch')
    late = t > (.36e-3 if wire else .1e-3)
    return '%-9s wire to 100V: %-4s all-off rule %d, second sensor %d, wire %.1f uH | MOSFET peak Q1..Q4 %s A | heat %s W | VDS %s V | trips %d | winding %.2f..%.2f A | bus %.1f..%.1f' % (k, wire, rule, two, L, ' '.join('%.0f' % abs(y).max() for y in q), ' '.join('%.1f' % (np.trapezoid((a * b)[late], t[late]) / (t[-1] - t[late][0])) for a, b in zip(q, V)), ' '.join('%.0f' % y.max() for y in V), (np.diff(oc.astype(int)) > 0).sum(), i.min(), i.max(), bus.min(), bus.max())
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [('w', 'M+', 0, 0, 1.), ('w', 'M+', 1, 0, 1.), ('w', 'M+', 1, 0, .3), ('w', 'M-', 0, 0, 1.), ('w', 'M-', 1, 0, 1.), ('w', 'M-', 1, 1, 1.), ('w', 'M-', 1, 1, .3), ('w', 'M+', 1, 1, 1.), ('jam', None, 0, 0, 1.), ('jam', None, 1, 1, 1.), ('full_load', None, 1, 1, 1.), ('stop_from_top', None, 1, 1, 1.)]
    with ProcessPoolExecutor(8) as ex:
        fs = {ex.submit(go, x): x for x in J}
        for f in as_completed(fs):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', fs[f], repr(e)[-400:], flush=True)
    print('ALL DONE')
