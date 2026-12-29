# r7 without the OC clamp diodes; realistic stray parts on the brake switch; several solver settings
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r7
from concurrent.futures import ProcessPoolExecutor, as_completed
OPT = ['']
f7 = r7.f
def f(s, a, o=None):
    r7.CS[0] = '1e-13'
    s = f7(s, a, o)
    s = re.sub(r'^D_oc[12] .*$', '* -', s, flags=re.M)
    s = re.sub(r'^C_ocw .*$', 'C_ocw oc_n 0 20p ic=5', s, flags=re.M)
    s, k = re.subn(r'^XQ5\s+g_q5\s+brk_sw', 'LG5 g_q5 g_q5_p 55n\nRG5 g_q5 g_q5_p 250\nR_LRX rx_2 brk_sw 1k\nXQ5 g_q5_p brk_sw', s, flags=re.M); assert k == 1
    if a.get('_norb'): s = re.sub(r'^R_RX24 .*$', 'R_RX24 rx_1 rx_2 1e6', s, flags=re.M)
    if OPT[0]: s, k = re.subn(r'^\.options .*$', '.options ' + OPT[0], s, flags=re.M); assert k == 1
    return s
O = ['', 'reltol=5e-3 abstol=1e-8 vntol=1e-3 trtol=7 itl4=300 cshunt=1e-13 method=gear', 'reltol=3e-3 abstol=1e-8 vntol=1e-3 trtol=5 itl4=300 cshunt=3e-13 method=gear', 'reltol=2e-3 abstol=1e-8 vntol=1e-3 trtol=7 itl4=500 cshunt=1e-13 method=gear maxord=2', 'reltol=5e-3 abstol=1e-7 vntol=1e-3 trtol=7 itl4=300 cshunt=1e-12 gmin=1e-11 method=gear']
def go(k):
    a, op = r7.K[k]; out = ''; err = []
    if k == 'no_resistor': a = dict(a, _norb=True)
    def fx(s, b, o=None): return f(s, dict(b, _norb=(k == 'no_resistor')), o)
    a = {x: y for x, y in a.items() if x != '_norb'}
    r7.ns['rev5'] = fx
    for i, q in enumerate(O):
        OPT[0] = q; r7.ns['K'] = dict(r7.K); r7.ns['K'][k] = (a, op); out = r7.ns['one'](k)
        if 'ERROR' not in out: return out + ' solver set %d' % i
        err.append(re.search(r'time = (\S+?),', out)[1] if 'time = ' in out else out[:120])
    return '%-12s STALL at %s' % (k, err)
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, k) for k in (sys.argv[1:] or list(r7.K))]): print(x.result(), flush=True)
    print('ALL DONE')
