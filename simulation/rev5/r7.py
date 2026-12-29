# r6 with solver-friendlier FPGA pins, several solver settings, and a measured gate overlap time
import inspect, os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r5, r6
from concurrent.futures import ProcessPoolExecutor
CS = ['2e-12']
def f(s, a, opened=None):
    s = r6.f(s, a, opened)
    # FPGA pins: 50 ohm + 10 pF, OC_N input with clamp diodes and 20 pF
    for n in ('fah', 'fal', 'fbh', 'fbl', 'fbrk'):
        s, k = re.subn(r'^(B_\S+) %s 0 V' % n, r'\1 %s_r 0 V' % n, s, flags=re.M); assert k == 1, n
        s = s.replace('.options', 'R_o%s %s_r %s 50\nC_o%s %s 0 10p\n.options' % (n, n, n, n, n), 1)
    s = s.replace('.options', 'C_ocw oc_n 0 20p\nD_oc1 0 oc_n D_FPGA_ESD\nD_oc2 oc_n vcc5 D_FPGA_ESD\n.options', 1)
    return s.replace('cshunt=1e-13', 'cshunt=' + CS[0])
src = inspect.getsource(r5.one)
src = src.replace("bool(np.any((g1 > 3.5) & (g3 > 3.5)))", "ov(tm, g1, g3)").replace("bool(np.any((g2 > 3.5) & (g4 > 3.5)))", "ov(tm, g2, g4)").replace('both on %s, Q2/Q4 %s', 'overlap %s, Q2/Q4 %s').replace("'hv_r5'", "'hv_r7'")
src = src.replace("return o + ' '", "o += ' | bus end %.1f' % v('drv')[-1]; np.savez_compressed(T / 'w.npz', t=tm, i=v('v_imot#branch'), w=v('omega'), bus=v('drv'), bb=v('vb_bus'), br=v('v_irx#branch'), bit=v('bit'), oc=v('oc_n'), g=np.array([g1, g2, g3, g4]));  return o + ' '")
def ov(t, a, b):
    m = (a > 3.5) & (b > 3.5)
    if not m.any(): return '0'
    dt = __import__('numpy').diff(t, append=t[-1]); i = int(m.argmax())
    return '%.0f ns in total, first at %.3f us (%.1f / %.1f V)' % (dt[m].sum() * 1e9, t[i] * 1e6, a[i], b[i])
ns = dict(r5.__dict__); ns.update(rev5=f, ov=ov); exec(src, ns)
K = r5.K
K['no_resistor'] = (dict(r5.B, scenario='100_to_10', J=1e-3, dur_ms=9.0), None)
def go(k):
    if k == 'no_resistor':
        old = ns['rev5']; ns['rev5'] = lambda s, a, o=None: re.sub(r'^R_RX24 .*$', 'R_RX24 rx_1 rx_2 1e6', f(s, a, o), flags=re.M)
    a, op = K[k]; out = ''
    for cs, st in (('2e-12', None), ('5e-12', 100), ('1e-12', 60), ('1e-11', 40)):
        CS[0] = cs; b = dict(a); 
        if st: b['t_step_ns'] = st
        ns['K'] = dict(K); ns['K'][k] = (b, op); out = ns['one'](k)
        if 'ERROR' not in out: return out + (' cshunt ' + cs)
    return out
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in ex.map(go, sys.argv[1:] or list(K)): print(x, flush=True)
    print('ALL DONE')
