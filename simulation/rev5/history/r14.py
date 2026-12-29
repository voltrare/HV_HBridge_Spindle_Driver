import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r12, r13
from r12 import r7
import numpy as np
OLD = "g=np.array([g1, g2, g3, g4]))"
assert OLD in r12.SRC
r12.SRC = r12.SRC.replace(OLD, "g=np.array([g1, g2, g3, g4]), hv=hv, p=p, q=q, s1=v('sn1_a'), s2=v('sn2_a'))")
def rep(k):
    out = r12.go(k)
    d = np.load(os.path.join(os.environ['TEMP'], 'hv_r12', k, 'w.npz')); t = d['t']; L = [out]
    for leg, s, n in ((0, 's1', 'p'), (1, 's2', 'q')):
        pw = (d['hv'] - d[s])**2 / 4.7; E = np.concatenate([[0], np.cumsum(np.diff(t) * (pw[1:] + pw[:-1]) / 2)])
        node = (d[n] > d['hv'] * .5).astype(int); ed = np.where(np.diff(node) != 0)[0]; te = t[ed + 1]
        # merge edges closer than 100 ns
        if len(te): te = te[np.concatenate([[True], np.diff(te) > 1e-7])]
        for a in np.arange(t[0], t[-1], .5e-3):
            b = min(a + .5e-3, t[-1]); P = (np.interp(b, t, E) - np.interp(a, t, E)) / (b - a); m = (t >= a) & (t < b); ne = int(((te >= a) & (te < b)).sum())
            gl = (d['g'][leg + 2][m] > 7).astype(int); gh = (d['g'][leg][m] > 7).astype(int)
            L.append('  leg%d %.2f-%.2f ms: %.2f W, node edges %d, cv2/2 per edge gives %.2f W, trips %d, low gate edges %d, high gate edges %d, i %.1f..%.1f, w %.0f, bus %.0f' % (leg, a * 1e3, b * 1e3, P, ne, ne * .5 * 4.7e-9 * d['bus'][m].mean()**2 / (b - a), int((np.diff((d['oc'][m] < 1.4).astype(int)) > 0).sum()), int(abs(np.diff(gl)).sum()), int(abs(np.diff(gh)).sum()), d['i'][m].min(), d['i'][m].max(), d['w'][m].mean(), d['bus'][m].mean()))
    return '\n'.join(L)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as ex:
        for x in ex.map(rep, sys.argv[1:] or ['stop', 'jam_full', 'heat30k']): print(x, flush=True)
    print('ALL DONE')
