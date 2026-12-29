# one board, no brake board: sensor in the motor wire, over-current switches off only Q1/Q2, over-voltage (and heartbeat) everything
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r14, r12
from r12 import r7
import numpy as np
f12 = r12.f; CASE = ['']
DUTY = {'brake': '(time<0.3m ? 0.9 : -1)', 'drop40': '(time<0.3m ? 0.9 : 0.4)', 'brake_rel': '(time<0.3m ? 0.9 : (time<2.6m ? -1 : 0.9))'}
def sub(p, q, s, k=1):
    s, n = re.subn(p, lambda m: q if isinstance(q, str) else q(m), s, flags=re.M); assert n == k, (p, n); return s
def f(s, a, o=None):
    s = f12(s, a, o)
    s = sub(r'^V_PS0 ps 0 0$', 'B_OCL oclr 0 V = 0.5*(1+tanh((1.4-V(oc_n))/0.1))\nR_OCL oclr ocl 1k\nC_OCL ocl 0 20p\nV_ONE1 one1 0 1\nS_HLD one1 ps ocl 0 SW_HLD\n.MODEL SW_HLD SW(VT=0.5 VH=0.1 RON=100 ROFF=100MEG)\nC_HLD ps 0 1n ic=0\nR_HLD ps 0 43.3k', s)
    tail = '*(1-0.5*(1+tanh((V(ps)-0.63)/0.02)))'
    for l in ('aL', 'bL'): s = sub(r'^B_%s .*$' % l, lambda m: (m[0].replace(tail, '') if tail in m[0] else 1 / 0), s)
    s = sub(r'^B_HZ .*$', 'B_HZ hzr 0 V = 5*V(bit)', s)
    for n in ('ah', 'bh'):
        s = sub(r'^XCH%s f%s ' % (n, n), 'R_oc%s f%s %si 2.2k\nC_oc%s %si 0 8p\nD_oc%s %si oc_n D_SS24\nXCH%s %si ' % ((n,) * 9), s)
    s = sub(r'^R29 .*$', 'R29   vcc5    voc_mid 11k', s)
    s = re.sub(r'^R_RX24 .*$', 'R_RX24 rx_1 rx_2 1e6', s, flags=re.M)
    s = sub(r'^L_CBL .*$', 'L_CBL vb_bus cbl1 20n', s); s = sub(r'^R_CB2 .*$', 'R_CB2 cbl1 cbl2 0.002', s)
    s = sub(r'^(C46 .*ic=)\S+', lambda m: m[1] + '0.4135', s)
    k = CASE[0][3:]
    if k in DUTY: s = sub(r'tanh\(\(0\.900 - V\(tri\)\)/0\.01\)', 'tanh((%s - V(tri))/0.01)' % DUTY[k], s)
    return s
r12.f = f
M = dict(r7.r5.B, Ra=3.4, La=1.8e-3, Ke=0.0628, J=1e-4, w0=1257.0); S = dict(M, scenario='steady_fwd', duty_steady=0.9, t_step_ns=40)
K = {'drive6A': dict(S, w0=1110.0, dur_ms=2.5), 'jam': dict(S, w0=0.0, J=1.0, dur_ms=2.0), 'brake': dict(S, dur_ms=8.0), 'brake_rel': dict(S, dur_ms=5.0), 'drop40': dict(S, dur_ms=14.0),
     'rev_low': dict(M, scenario='fwd_to_rev', w0=150.0, J=2e-5, dur_ms=9.0), 'rev': dict(M, scenario='fwd_to_rev', dur_ms=8.0), 'short1u': dict(M, scenario='short_mplus', short_mode='mplus_gnd', L_short=1e-6, w0=1000.0, dur_ms=.5, t_step_ns=30), 'short5u': dict(M, scenario='short_mplus', short_mode='mplus_gnd', L_short=5e-6, w0=1000.0, dur_ms=.5, t_step_ns=30)}
def go(k):
    CASE[0] = 'n1_' + k; r7.K['n1_' + k] = (dict(K[k]), None)
    if k.startswith('short'): r7.K['short_n1_' + k] = r7.K['n1_' + k]
    name = 'short_n1_' + k if k.startswith('short') else 'n1_' + k
    out = r12.go(name)
    if 'STALL' in out or 'ERROR' in out: return k + ' ' + out[:500]
    d = np.load(os.path.join(os.environ['TEMP'], 'hv_r12', name, 'w.npz')); t = d['t']; i = d['i']; oc = d['oc'] < 1.4; g = d['g']; L = [out.split(' | brake at end')[0].split(' | brake input')[0]]
    L.append('   current %.1f to %.1f A, OC trips %d, OC low %.0f %% of time, rpm %.0f -> %.0f, bus max %.1f end %.1f, cut-off %s, gates at end %s' % (i.min(), i.max(), int((np.diff(oc.astype(int)) > 0).sum()), 100 * np.trapezoid(oc.astype(float), t) / (t[-1] - t[0]), d['w'][0] * 9.549, d['w'][-1] * 9.549, d['bus'].max(), d['bus'][-1], bool((d['bit'] > .5).any()), np.round(g[:, -1], 0)))
    for x in np.linspace(t[0], t[-1], 9): j = np.searchsorted(t, x).clip(0, len(t) - 1); L.append('     %.2f ms: i %.1f A, %.0f rpm, bus %.1f V, Q3 gate %.0f, Q4 gate %.0f, OC %.1f' % (t[j] * 1e3, i[j], d['w'][j] * 9.549, d['bus'][j], g[2][j], g[3][j], d['oc'][j]))
    return '\n'.join(L)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, k) for k in (sys.argv[1:] or list(K))]): print(x.result(), flush=True)
    print('ALL DONE')
