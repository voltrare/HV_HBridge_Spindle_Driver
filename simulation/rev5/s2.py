# every operation again: current netlist, FPGA rule from the sheet (OC_N low while driving = all four lines low for 20 us)
import os, sys, re
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import n1, n3
p0, f0 = n1.part, n1.fpga
def part(ref, ic, opt):
    if ref == 'D14': n1.USED.add(ref); return ['Vi_d14 %s d14_a 0' % n1.nd(ref, '2'), 'Dd14 d14_a %s D_REDLED' % n1.nd(ref, '1'), '.MODEL D_REDLED D(Is=1e-18 N=2 Rs=8)']
    return p0(ref, ic, opt)
def fpga(st, D, f=20e3, hb=None):
    s = f0(st, D, f, hb)
    for l in 'ab':
        s, n = re.subn(r'^(B_%sl f%sl 0 V = .*)\+(\(abs\(V\(st\)-%d\)<0\.5 \? 1 : 0\))\+(\(abs\(V\(st\)-3\)<0\.5 \? 1 : 0\))\)$' % (l, l, 2 if l == 'a' else 1), lambda m: m[1].replace('*((abs', '*((1-%s)*((abs' % n1.G('V(ps)-0.63', .02), 1) + '+' + m[2] + ')+' + m[3] + ')', s, flags=re.M); assert n == 1
    return s
n1.part = part; n1.fpga = n3.fpga = fpga
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [(k, 3.5) for k in n3.K] + [(k, 2.0) for k in ('full_load', 'stop_from_top', 'jam', 'short_wires')]
    print('parts in the netlist: %d' % len([q for q in n1.VAL if q[0] != 'H']), flush=True)
    with ProcessPoolExecutor(7, max_tasks_per_child=1) as ex:
        fs = {ex.submit(n3.go, x): x for x in J}
        for f in as_completed(fs):
            try: print(n3.show(f.result()), flush=True)
            except Exception as e: print('FAIL', fs[f], repr(e)[-400:], flush=True)
    print('ALL DONE')
