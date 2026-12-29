# new J1 / OC_N pull-up / LED: section tests and a jam, from the new netlist
import os, sys, re
T = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, T)
import n1, numpy as np
p0 = n1.part
def part(ref, ic, opt):
    if ref == 'D14': n1.USED.add(ref); return ['Vi_d14 %s d14_a 0' % n1.nd(ref, '2'), 'Dd14 d14_a %s D_REDLED' % n1.nd(ref, '1'), '.MODEL D_REDLED D(Is=1e-18 N=2 Rs=8)']
    return p0(ref, ic, opt)
n1.part = part
import n2, n3
if __name__ == '__main__':
    src = open(os.path.join(T, 'n2.py'), encoding='utf-8-sig').read()
    src = src.replace("'D10', 'D11', 'R13'", "'D10', 'D11', 'R13', 'R47', 'R48'").replace("'C3', 'C4', 'R13']", "'C3', 'C4', 'R13', 'R47', 'R48']").replace("'R42', 'R43']", "'R42', 'R43', 'D14', 'R46']")
    ns = {'__name__': 'x', '__file__': os.path.join(T, 'n2.py')}; exec(src, ns)
    for k in ('buffer', 'current_limit'): print(ns['go'](k), flush=True)
    B = ['U8', 'R13', 'R47', 'R48', 'D10', 'D11', 'R1', 'R3']
    for v5 in (4.75, 5., 5.25):
        s = n1.board(B, ic=dict(p5=v5)) + 'V_5 p5 0 %g\nV_33 p33 0 3.3\nV_v n_voc 0 0.41\nR_m n_m_plus 0 1\nI_m 0 n_brg_a PWL(0 0 20u 0 20.1u 9 40u 9 40.1u 0 1 0)\nV_ah n_ah 0 0\nV_bh n_bh 0 0\n' % v5 + n1.FPGA_IN
        t, v = n1.run('ocn_%g' % v5, s, .08, 10); y = v('n_oc_n'); a = t[(t > 40.2e-6) & (y > 2.0)][0]; print('5 V supply %.2f V: OC_N high %.2f V, low %.3f V, back above 2.0 V %.0f ns after the current is gone' % (v5, y[t < 19e-6][-1], y[(t > 35e-6) & (t < 39e-6)].max(), (a - 40.1e-6) * 1e9))
    s = n1.board(['C24', 'C25', 'R40', 'R41', 'R42', 'R43', 'D14', 'R46'], ic=dict(hv=100.)) + 'R_x n_hv 0 1g\n'
    t, v = n1.run('bleed_led', s, 180e3, 2e7, tries=['reltol=1e-4']); h = v('n_hv'); i = v('vi_d14#branch') * 1e3
    print('LED: ' + ', '.join('%d s %.0f V %.2f mA' % (q, np.interp(q, t, h), np.interp(q, t, i)) for q in (1, 10, 30, 45, 60, 90, 120, 180)) + '; below 30 V after %.0f s, LED %.2f V' % (t[np.argmax(h < 30)], v('n_bl_4')[t > 1][0]))
    print(n3.show(n3.go(('full_load', 3.5)))); print(n3.show(n3.go(('short_gnd', 3.5))))
