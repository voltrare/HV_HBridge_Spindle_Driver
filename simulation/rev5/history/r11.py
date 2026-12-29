# r10 with four 4.7 ohm 1206 in parallel per damper leg (1.175 ohm)
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r10
from r10 import r7, r8
from concurrent.futures import ProcessPoolExecutor, as_completed
base = r8.f
def f(s, a, o=None):
    s, n = re.subn(r'^(R3[78]\s+\S+ \S+) \S+', r'\1 1.175', base(s, a, o), flags=re.M); assert n == 2; return s
SRC = r7.src.replace("return o + ' '", "o += ' | worst 1 ms heat: snubber %.2f %.2f W, damper group of 4: %.3f %.3f W' % (heat(tm, (hv - v('sn1_a'))**2 / 4.7), heat(tm, (hv - v('sn2_a'))**2 / 4.7), heat(tm, (hv - v('bd1_a'))**2 / 1.175), heat(tm, (hv - v('bd2_a'))**2 / 1.175)); return o + ' '")
def go(k):
    r8.f = f; r7.ns['heat'] = r10.heat; exec(SRC.replace("'hv_r7'", "'hv_r11'"), r7.ns); return r8.go(k)
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, k) for k in ('heat30k', 'run105', 'jam_full', 'jump', 'rev100', 'rev100_lowL', 'short1u', 'cable_off')]): print(x.result(), flush=True)
    print('ALL DONE')
