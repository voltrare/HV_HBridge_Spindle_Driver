# section by section tests (only the real parts of that section, plus sources)
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n1, numpy as np
from n1 import board, run, G
cross = lambda t, y, L, up=True: (lambda k: t[k[0] + 1] if len(k) else np.nan)(np.nonzero((np.diff((y > L).astype(int)) > 0) if up else (np.diff((y > L).astype(int)) < 0))[0])
C = {}
def case(f): C[f.__name__] = f; return f
HBP = ['R16', 'C27', 'D12', 'D13', 'C28', 'R39', 'R44']
def hb(f, v=3.3, leak=2e-6, stop=None, stuck=0., dur=12., ic=0.):
    drive = '%g*%s' % (v, G('V(tri)-0.5', .02)); drive = '(time<%gm ? %s : %g)' % (stop, drive, stuck) if stop else drive
    s = board(HBP + ['U6'], ic=dict(hb=ic), leak=leak) + 'R_nl n_ov_led 0 1k\nV_tri tri 0 PULSE(0 1 0 %gu %gu 0.05u %gu)\nB_hb fhb 0 V = %s\nRo_hb fhb n_hb 50\nCi n_ready 0 50p\nR_in n_ready 0 1meg\n' % (5e5 / f - .05, 5e5 / f - .05, 1e6 / f, drive)
    return run('hb_%g_%g_%g_%s_%g' % (f, v, leak * 1e6, stop, stuck), s, dur, 500)
@case
def heartbeat():
    o = []
    for f in (1e3, 2e3, 5e3, 1e4, 2e4, 3e4):
        t, v = hb(f); r = v('n_ready'); w = t > 9e-3; o.append('  HB %5.0f Hz: READY %.2f..%.2f V, first above 2.0 V after %.2f ms' % (f, r[w].min(), r[w].max(), cross(t, r, 2.0) * 1e3))
    t, v = hb(2e4, v=3.135, leak=100e-6); r = v('n_ready'); o.append('  worst case (3.3 V supply 5 %% low, U6 leaks 100 uA): READY %.2f V' % r[t > 9e-3].min())
    for k in (0., 3.3):
        t, v = hb(2e4, stop=6., stuck=k); r = v('n_ready'); o.append('  FPGA stuck %s at 6 ms: READY below 1.4 V after %.2f ms, end %.2f V' % ('low' if k == 0 else 'high', (cross(t[t > 6e-3], r[t > 6e-3], 1.4, False) - 6e-3) * 1e3, r[-1]))
    return o
@case
def buffer():
    B = ['R1', 'R2', 'R3', 'R4', 'R9', 'R10', 'R11', 'R12', 'U7', 'D10', 'D11', 'R13', 'C1', 'C2', 'U1', 'U3', 'U2', 'U4', 'C6', 'C7', 'C8', 'C9']
    st = 'V_5 p5 0 5\nV_33 p33 0 3.3\nV_15 p15 0 15\nR_bg n_brg_a 0 1\nR_bm n_m_minus 0 1\nV_ba n_boot_a 0 15\nV_bb n_boot_b 0 15\n' + ''.join('R_g%d n_g%d 0 10k\nR_o%d n_o%d n_g%d 33\n' % ((i,) * 5) for i in (1, 2, 3, 4)) + n1.FPGA_IN
    pin = lambda n, w: 'V_%s f%s 0 %s\nRo_%s f%s n_%s 50\nCo_%s n_%s 0 30p\n' % (n, n, w, n, n, n, n, n); o = []
    s = board(B) + st + 'V_rd n_ready 0 2.66\n' + pin('ah', 'PULSE(0 3.3 2u 2n 2n 5u 100u)') + pin('al', '0') + pin('bh', '0') + pin('bl', 'PULSE(0 3.3 2u 2n 2n 5u 100u)')
    t, v = run('buf1', s, .02, 2); a, b, g1, g4 = v('n_ah'), v('n_d_ah'), v('n_o1'), v('n_o4')
    o.append('  AH to D_AH delay %.0f ns on, %.0f ns off; D_AH high %.2f V low %.2f V; to driver output %.0f / %.0f ns' % ((cross(t, b, 2.5) - 2e-6) * 1e9, (cross(t, b, 1.1, False) - 7.002e-6) * 1e9, b.max(), b[t > 9e-6].max(), (cross(t, g1, 7) - 2e-6) * 1e9, (cross(t, g1, 7, False) - 7.002e-6) * 1e9))
    s = board(B) + st + 'V_rd n_ready 0 2.66\nB_oc n_oc_n 0 I = V(n_oc_n)*(time>4u ? 1/15 : 0)\n' + pin('ah', '3.3') + pin('al', '0') + pin('bh', '0') + pin('bl', '3.3')
    t, v = run('buf2', s, .02, 2); b, ai = v('n_d_ah'), v('n_ah_i'); o.append('  current limit trips while FPGA still says AH on: AH_I %.2f V, D_AH %.2f V, Q1 driver off after %.0f ns; BL side stays %.2f V' % (ai[-1], b[-1], (cross(t[t > 4e-6], v('n_o1')[t > 4e-6], 7, False) - 4e-6) * 1e9, v('n_d_bl')[-1]))
    s = board(B) + st + 'V_rd n_ready 0 PWL(0 2.66 4u 2.66 5u 0 1 0)\n' + pin('ah', '3.3') + pin('al', '0') + pin('bh', '0') + pin('bl', '3.3')
    t, v = run('buf3', s, .02, 2); o.append('  READY low with AH and BL still high: all four D lines at most %.2f V, drivers at most %.2f V, FPGA pin then gives %.2f mA' % (max(v('n_d_' + q)[-1] for q in ('ah', 'al', 'bh', 'bl')), max(v('n_o%d' % q)[-1] for q in (1, 2, 3, 4)), (3.3 - v('n_ah')[-1]) / 50 * 1e3))
    s = board(B) + st + 'R_rd n_ready 0 10k\n'
    t, v = run('buf4', s, .02, 5); o.append('  FPGA cable unplugged: A pins at most %.2f V, drivers at most %.2f V' % (max(v('n_%s_i' % q)[-1] for q in ('ah', 'al', 'bh', 'bl')), max(v('n_o%d' % q)[-1] for q in (1, 2, 3, 4))))
    s = board(B) + st + 'V_rd n_ready 0 2.66\n' + ''.join(pin(q, '3.3') for q in ('ah', 'al', 'bh', 'bl'))
    t, v = run('buf5', s, .02, 5); o.append('  FPGA mistake, all four lines high: highest driver output %.2f V (crossed inputs)' % max(v('n_o%d' % q)[-1] for q in (1, 2, 3, 4)))
    return o
@case
def current_limit():
    B = ['U8', 'R14', 'R15', 'R17', 'R45', 'C3', 'C4', 'R13']; o = []
    for tag, v5, opt in (('normal', 5., {}), ('5 V supply 5 % low', 4.75, {}), ('5 V supply 5 % high', 5.25, {}), ('resistors 1 % worst low', 5., dict(R14=10100., R15=2222., R17=2178., R45=2178.)), ('resistors 1 % worst high', 5., dict(R14=9900., R15=2178., R17=2222., R45=2222.))):
        q = []
        for sg in (1, -1):
            s = board(B, ic=dict(voc=.4135 * v5 / 5, p5=v5), opt=opt) + 'V_5 p5 0 %g\nV_33 p33 0 3.3\nI_m 0 n_brg_a PWL(0 0 10m %g 20m 0)\nR_m n_m_plus 0 1\n' % (v5, 10 * sg) + n1.FPGA_IN
            t, v = run('lim_%s_%d' % (tag[:9].replace(' ', '').replace('%', ''), sg), s, 20, 2000); oc = v('n_oc_n'); i = np.interp(t, [0, 10e-3, 20e-3], [0, 10, 0]); a, b = cross(t, oc, 1.4, False), cross(t[t > 10e-3], oc[t > 10e-3], 1.4); q += ['%+.2f A (back below %.2f A)' % (sg * np.interp(a, t, i), np.interp(b, t, i))]
        o.append('  %-26s trips at %s, %s' % (tag, *q))
    s = board(B) + 'V_5 p5 0 5\nV_33 p33 0 3.3\nI_m 0 n_brg_a PWL(0 5 10u 5 10.05u 12 1 12)\nR_m n_m_plus 0 1\n' + n1.FPGA_IN
    t, v = run('lim_step', s, .03, 5); o.append('  step 5 A to 12 A: OC_N low after %.0f ns, OC_N level %.3f V' % ((cross(t, v('n_oc_n'), 1.4, False) - 10e-6) * 1e9, v('n_oc_n')[-1]))
    s = board(B, ic=dict(voc=0., p5=0.)) + 'V_5 p5 0 PWL(0 0 1m 5 1 5)\nV_33 p33 0 3.3\nR_b n_brg_a 0 1\nR_m n_m_plus 0 1\n'
    t, v = run('lim_up', s, 60, 5000); y = v('n_voc'); o.append('  power-up: limit starts low and reaches 95 %% after %.0f ms, VOC %.4f V' % (cross(t, y, .95 * y[-1]) * 1e3, y[-1]))
    return o
@case
def over_voltage():
    B = ['R18', 'D2', 'D3', 'U6']; o = []
    for tag, bv, ith in (('normal', 68, 2.4), ('Zeners 5 % low', 64.6, 2.4), ('Zeners 5 % high', 71.4, 2.4), ('Zeners 5 % high and least sensitive U6', 71.4, 5.0)):
        s = board(B, ith=ith, bv=bv) + 'V_hv n_hv 0 PWL(0 90 40m 190)\nV_hb hb3 0 2.75\nR_r hb3 n_ready 2.2k\nCi n_ready 0 50p\n'
        t, v = run('ov_%g_%g' % (bv, ith), s, 40, 5000); hv = v('n_hv'); r = v('n_ready'); i = (hv - v('n_ov_1')) / 2200; a = cross(t, r, 1.4, False); at = lambda V: np.interp(V, hv, i) * 1e3
        o.append('  %-40s cuts off at %.1f V; LED %.2f mA at 105 V, %.2f mA at 150 V; at 150 V R18 %.0f mW, each Zener %.0f mW' % (tag, np.interp(a, t, hv), at(105), at(150), at(150)**2 * 2.2, at(150) * bv))
    s = board(B) + 'V_hv n_hv 0 PWL(0 100 10u 100 10.1u 155 1 155)\nV_hb hb3 0 2.75\nR_r hb3 n_ready 2.2k\nCi n_ready 0 50p\n'
    t, v = run('ov_step', s, .05, 20); o.append('  bus steps to 155 V: READY low after %.2f us, level %.2f V' % ((cross(t, v('n_ready'), 1.4, False) - 10e-6) * 1e6, v('n_ready')[-1]))
    return o
@case
def supply_input():
    B = ['D20', 'C24', 'C25', 'R40', 'R41', 'R42', 'R43', 'D14', 'R46']; o = []
    s = board(B, ic=dict(hv=0.)) + 'V_l s0 0 100\nB_cc s0 x1 I = 6*tanh(V(s0,x1)/0.5)\nR_f x1 n_hv_in 0.03\nC_ps x1 0 10u ic=0\n'
    t, v = run('sup_cc', s, 40, 5000); hv = v('n_hv'); i = v('vi_d20#branch'); o.append('  supply switched on (6 A limit): bus at 95 V after %.0f ms, D20 peak %.1f A, D20 heat while charging %.1f W' % (cross(t, hv, 95) * 1e3, i[t > 1e-4].max(), ((v('n_hv_in') - hv) * i).max()))
    for tag, Rw, Lw in (('1 m cable', .06, 1.2e-6), ('3 m cable', .12, 3.5e-6)):
        s = board(B, ic=dict(hv=0.)) + 'C_ps x0 0 2200u ic=100\nV_ps v0 0 100\nR_ps v0 x0 5\nR_e x0 x1 %g\nL_e x1 x2 %g\nV_c c 0 PWL(0 0 10u 0 10.1u 5 1 5)\nS_k x2 n_hv_in c 0 SWK\n.MODEL SWK SW(VT=2.5 VH=0.1 RON=5m ROFF=100MEG)\n' % (Rw + .03, Lw)
        t, v = run('sup_hot_' + tag[0], s, 5, 200); i = v('vi_d20#branch'); hv = v('n_hv'); o.append('  100 V switched on suddenly by a contactor or plug (%s): peak %.0f A, %.0f A2s, bus peak %.0f V' % (tag, i.max(), np.trapezoid(i**2, t), hv.max()))
    s = board(B, ic=dict(hv=100.)) + 'R_x n_hv_in 0 1k\n'
    t, v = run('sup_bleed', s, 120e3, 2e7, tries=['reltol=1e-4']); hv = v('n_hv'); o.append('  power off: bus %.0f V after 10 s, below 60 V after %.0f s, below 30 V after %.0f s; each bleeder %.0f mW, back current through D20 %.1f uA' % (np.interp(10, t, hv), cross(t, hv, 60, False), cross(t, hv, 30, False), 1e3 * 25**2 / 1e4, abs(v('vi_d20#branch')[t > .1]).max() * 1e6))
    return o
def go(k):
    try: return '%s\n%s' % (k, '\n'.join(C[k]()))
    except Exception as e: return k + ' FAIL ' + repr(e)[:900]
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(6) as ex:
        for f in as_completed([ex.submit(go, k) for k in (sys.argv[1:] or C)]): print(f.result(), flush=True)
    print('ALL DONE')
