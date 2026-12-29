# r8 plus heat in the snubber and damper resistors, worst 1 ms window, also with long jam chopping
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r7, r8
import numpy as np
from concurrent.futures import ProcessPoolExecutor, as_completed
def heat(tm, p, w=1e-3):
    e = np.concatenate([[0], np.cumsum(np.diff(tm) * (p[1:] + p[:-1]) / 2)]); T = tm[-1] - tm[0]; w = min(w, T)
    s = np.linspace(tm[0], tm[-1] - w, 200); return max(np.interp(s + w, tm, e) - np.interp(s, tm, e)) / w
src = r7.src.replace("return o + ' '", "o = k + ' | worst 1 ms heat: snubber %.2f %.2f W, damper pair %.3f %.3f W, damper peak %.0f V' % (heat(tm, (hv - v('sn1_a'))**2 / 4.7), heat(tm, (hv - v('sn2_a'))**2 / 4.7), heat(tm, (hv - v('bd1_a'))**2 / 2.35), heat(tm, (hv - v('bd2_a'))**2 / 2.35), abs(hv - v('bd1_a')).max()); return o + ' '")
B, S = r7.r5.B, r7.r5.S
r7.K['jam_full'] = (dict(B, scenario='steady_fwd', duty_steady=0.92, w0=0.0, J=1.0, Ra=.8, La=.5e-3, dur_ms=3.0), None)
r7.K['run30k_95'] = (dict(S, w0=800.0, f_khz=30, Va=105.0), None)
def go(k):
    r7.ns['heat'] = heat; exec(src.replace("'hv_r7'", "'hv_r10'"), r7.ns); return r8.go(k)
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, k) for k in ('heat30k', 'run30k_95', 'run105', 'jam', 'jam_full', 'jump', 'rev100', 'rev100_lowL', 'brake_100_10')]): print(x.result(), flush=True)
    print('ALL DONE')
