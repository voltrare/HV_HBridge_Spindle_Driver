# r8 plus: voltage really across the ceramic capacitors, width of the bridge spike, and damper/gate variants
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r7, r8
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed
src = r7.src.replace("return o + ' '", "o += ' | caps C27 %.0f C36 %.0f C37 %.0f V, bridge above 180 V for %.0f ns' % (v('c27_2').max(), v('bd1_b').max(), v('bd2_b').max(), 1e9 * np.diff(tm, append=tm[-1])[hv > 180].sum()); return o + ' '")
VAR = {'base': [], 'rg47': [(r'^(R1[5678]\s+\S+ \S+) .*$', r'\1 47')], 'damp1u': [(r'^(C36\s+\S+ \S+) \S+', r'\1 500n'), (r'^(C37\s+\S+ \S+) \S+', r'\1 500n')],
       'damp1u_1r2': [(r'^(C36\s+\S+ \S+) \S+', r'\1 500n'), (r'^(C37\s+\S+ \S+) \S+', r'\1 500n'), (r'^(R3[78]\s+\S+ \S+) \S+', r'\1 1.175')]}
def go(j):
    k, var = j; f8 = r8.f
    def g(s, a, o=None):
        s = f8(s, a, o)
        for p, q in VAR[var]:
            s, n = re.subn(p, q, s, flags=re.M); assert n in (1, 2, 4), (p, n)
        return s
    exec(src.replace("'hv_r7'", "'hv_r9', '%s'" % var).replace("/ 'hv_r9', '%s'" % var, "/ 'hv_r9_%s'" % var), r7.ns)
    r8.f = g
    try: return '%-11s ' % var + r8.go(k)
    finally: r8.f = f8
if __name__ == '__main__':
    J = [(k, v) for v in VAR for k in ('rev100', 'jump', 'rev100_lowL', 'heat30k')]
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, j) for j in J]): print(x.result(), flush=True)
    print('ALL DONE')
