import importlib.util, os, re, sys, pathlib, numpy as np
R = pathlib.Path(os.getcwd()); T = pathlib.Path(os.environ['TEMP']) / 'hv_split' / sys.argv[1]; T.mkdir(parents=True, exist_ok=True)
sp = importlib.util.spec_from_file_location('r', R / 'simulation/run_sim_rev4.py'); r = importlib.util.module_from_spec(sp); sp.loader.exec_module(r)
r.TB_DIR = T
LIB = (R / 'simulation/models/components.lib').as_posix()
def sub(p, q, s):
    s, n = re.subn(p, lambda m: q, s, flags=re.M); assert n == 1, (p, n); return s
def split(s, L, opened=None, ov=False):
    s = re.sub(r'(?m)^\.include .*$', lambda m: '.include "%s"' % LIB, s)
    if L is None: return s
    ic = re.search(r'^C25 .*ic=(\S+)', s, re.M)[1]
    s = sub(r'^C25 .*$', 'C25   vb_bus c25_e 470u ic=%s' % ic, s); s = sub(r'^R_C25.*$', 'R_C25 c25_e 0 0.24', s)
    new = 'L_CBL vb_bus cbl1 %g\nR_CBL vb_bus cbl1 100\nR_CB2 cbl1 cbl2 0.01\n' % L
    if opened: new += 'V_OPN opn 0 PWL(0 5 %gm 5 %gm 0 50m 0)\nS_CBL cbl2 drv opn 0 SW_CBL\n.MODEL SW_CBL SW(VT=2.5 VH=0.2 RON=1m ROFF=100MEG)\n' % (opened, opened + .02)
    else: new += 'R_CB3 cbl2 drv 1m\n'
    new += 'C26   drv c26_e 470u ic=%s\nR_C26 c26_e 0 0.24\nL_BUS drv hv_bus 40n\nR_BUS drv hv_bus 50' % ic
    s = sub(r'^L_BUS .*$', new, s); s = sub(r'^R_BUS vb_bus.*$', '* moved', s)
    if ov: s = sub(r'^\.options', 'B_OV ovx 0 V = 5/(1+exp(-(V(drv)-155)/0.5))\nR_OV ovx ovd 1k\nC_OV ovd 0 20n\nS_OV oc_n 0 ovd 0 SW_OV\n.MODEL SW_OV SW(VT=2.5 VH=1.5 RON=200 ROFF=100MEG)\n.options', s)
    return s
A = dict(Va=100.0, Ra=1.2, La=1.8e-3, Ke=0.07, J=1e-4, w0=1340.0, scenario='fwd_to_rev', dur_ms=4.0)
O = dict(A, scenario='100_to_10', J=1e-3, dur_ms=9.0)
C = {'one': (A, None, None, False), 'two03': (A, .3e-6, None, False), 'two10': (A, 1e-6, None, False), 'steady': (dict(A, scenario='steady_fwd', w0=680.0, dur_ms=2.0), .3e-6, None, False),
     'open_noprot': (O, .3e-6, 1.0, False), 'open_prot': (O, .3e-6, 1.0, True)}
k = sys.argv[1]; a, L, op, ov = C[k]
e = r.NgSpice(); e.run_cir(k, split(r.build_rev4_circuit(**a), L, op, ov), expected_dur_ms=a['dur_ms'])
t = e.vec('time'); m = t > .05e-3; v = lambda n: e.vec(n)[m]; drv = v('drv') if L else v('vb_bus')
ripple = ''
if k == 'steady':
    q = e.vec('l_cbl#branch')[m]; ripple = 'cable current avg %.2f A, min %.2f max %.2f' % (np.trapezoid(q, t[m]) / (t[m][-1] - t[m][0]), q.min(), q.max())
print('%-12s brake-side bus max %.1f V | driver-side bus max %.1f V, end %.1f V | bridge max %.1f V | motor %.2f A | brake current %.2f A %s %s' % (k, v('vb_bus').max(), drv.max(), drv[-1], v('hv_bus').max(), abs(v('v_imot#branch')).max(), v('v_irx#branch').max(), ripple, e.retries))
