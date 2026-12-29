# switching spikes: bare H-bridge (no snubbers, dampers or ceramic bus capacitors) against the Rev 5 circuit
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r14, r12
from r12 import r7
import numpy as np
f12 = r12.f
MODE = ['rev5']
def f(s, a, o=None):
    s = f12(s, a, o); m = MODE[0]
    if m.startswith('raw'):
        for c in ('C38', 'C39', 'C36', 'C37', 'C27'):
            s, n = re.subn(r'^(%s\s+\S+\s+\S+\s+)\S+' % c, r'\g<1>1p', s, flags=re.M); assert n == 1, (c, n)
    if m.endswith('150'):
        s, n = re.subn(r'^L_BUS drv hv_bus 40n', 'L_BUS drv hv_bus 150n', s, flags=re.M); assert n == 1, n
    return s
r12.f = f
S = dict(r7.r5.S, w0=560.0, dur_ms=1.6)
def go(m):
    MODE[0] = m; r7.K['sp_' + m] = (dict(S), None); out = r12.go('sp_' + m)
    d = np.load(os.path.join(os.environ['TEMP'], 'hv_r12', 'sp_' + m, 'w.npz')); t = d['t'] * 1e6; hv, p, q, i = d['hv'], d['p'], d['q'], abs(d['i'])
    L = [out[:420], '%s: motor current %.1f to %.1f A' % (m, i.min(), i.max())]; k = (i > 6.5) & (i < 7.5)
    for n, v in (('Q1 VDS', hv - p), ('Q3 VDS', p), ('bridge bus', hv)):
        L.append('  %s: max %.0f V at any current, max %.0f V at 6.5-7.5 A, min %.0f V' % (n, v.max(), v[k].max() if k.any() else -1, v.min()))
    # window of the highest Q3 VDS spike at about 7 A
    j = np.where(k)[0][np.argmax(np.maximum(p, hv - p)[k])]; which = 'Q3' if p[j] >= hv[j] - p[j] else 'Q1'; v = p if which == 'Q3' else hv - p
    g = np.arange(t[j] - .15, t[j] + .6, .003); L.append('W %s %s t0=%.3f %s' % (m, which, t[j], ' '.join('%d' % round(x) for x in np.interp(g, t, v))))
    return '\n'.join(L)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(4) as ex:
        for x in as_completed([ex.submit(go, m) for m in (sys.argv[1:] or ['rev5', 'raw', 'rev5_150', 'raw_150'])]): print(x.result(), flush=True)
    print('ALL DONE')
