# Self-contained brake board: 2 x 56 V zener -> gate driver input (its own hysteresis), no FPGA signal.
# Driver board: own over-voltage cut-off, 2 x 68 V zener -> 6N137 -> OC_N line. Dampers 4 x 4.7 ohm.
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r10
from r10 import r7, r8
from concurrent.futures import ProcessPoolExecutor, as_completed
base = r8.f
GONE = 'V_ONE S_HD C_HD R_HD B_BRK R_ofbrk C_ofbrk R_PS C_PS B_NB S_PS XCHk R_PDk C_PDk XU5'.split()
def f(s, a, o=None):
    s, n = re.subn(r'^(R3[78]\s+\S+ \S+) \S+', r'\1 1.175', base(s, a, o), flags=re.M); assert n == 2
    for g in GONE:
        s, n = re.subn(r'^%s\s.*$' % g, '* -', s, flags=re.M); assert n == 1, (g, n)
    s, n = re.subn(r'^(D_OV[12] \S+ \S+) D_Z56V', r'\1 D_Z68V', s, flags=re.M); assert n == 2
    new = 'V_PS0 ps 0 0\nS_OVX oc_n 0 bit 0 SW_OVX\n.MODEL SW_OVX SW(VT=0.5 VH=0.1 RON=60 ROFF=100MEG)\n'
    new += 'R_B1 vb_bus bz1 2.2k\nD_B1 bz2 bz1 D_Z56V\nD_B2 bin bz2 D_Z56V\nR_B2 bin 0 1k\nR_B3 bin 0 10k\nC_B1 bin 0 100n\nD_B3 0 bin D_Z5V1\n'
    new += 'R_B4 v15 v5b 1k\nD_B4 0 v5b D_Z5V1\nC_B2 v5b 0 100n ic=5\n.MODEL D_Z5V1 D(Is=1n Rs=5 N=1.2 Bv=5.1 Ibv=5m)\n'
    new += 'XU5 v5b bin 0 0 0 g_q5 q5_out v15 1ED3122MU12H\n'
    return s.replace('.options', new + '.options', 1)
SRC = r7.src.replace("return o + ' '", "bd = v('bin'); q = v('g_q5') > 7; o += ' | brake input max %.2f V, brake on %.0f %% of time, %d switch-ons, cut-off bit %s | snubber %.2f %.2f W, damper group %.2f W' % (bd.max(), 100 * np.trapezoid(q.astype(float), tm) / (tm[-1] - tm[0]), int(((~q[:-1]) & q[1:]).sum()), bool((v('bit') > .5).any()), heat(tm, (hv - v('sn1_a'))**2 / 4.7), heat(tm, (hv - v('sn2_a'))**2 / 4.7), heat(tm, (hv - v('bd1_a'))**2 / 1.175)); return o + ' '")
def go(k):
    r8.f = f; r7.ns['heat'] = r10.heat; exec(SRC.replace("'hv_r7'", "'hv_r12'"), r7.ns); return r8.go(k)
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, k) for k in (sys.argv[1:] or ('rev100', 'rev105', 'rev48', 'rev24', 'rev100_lowL', 'brake_100_10', 'cable_off', 'no_resistor', 'jam_full', 'run105', 'heat30k', 'jump', 'short1u', 'cap5nF'))]): print(x.result(), flush=True)
    print('ALL DONE')
