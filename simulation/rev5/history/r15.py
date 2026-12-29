# r12/r13 cases with one FPGA rule added: after OC_N goes low all four outputs stay off for 20 us
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r14
from r14 import r12
f12 = r12.f
def f(s, a, o=None):
    s = f12(s, a, o)
    new = 'B_OCL oclr 0 V = 0.5*(1+tanh((1.4-V(oc_n))/0.1))\nR_OCL oclr ocl 1k\nC_OCL ocl 0 20p\nV_ONE1 one1 0 1\nS_HLD one1 ps ocl 0 SW_HLD\n.MODEL SW_HLD SW(VT=0.5 VH=0.1 RON=100 ROFF=100MEG)\nC_HLD ps 0 1n ic=0\nR_HLD ps 0 43.3k\n'
    s, n = re.subn(r'^V_PS0 ps 0 0$', lambda m: new, s, flags=re.M); assert n == 1, n
    return s
r12.f = f
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(7) as ex:
        for x in as_completed([ex.submit(r14.rep, k) for k in (sys.argv[1:] or ['stop', 'stop105', 'jam_full', 'rev100', 'rev100_lowL', 'rev24', 'rev48'])]):
            L = x.result().split('\n'); print(L[0]); W = [float(re.search(r': (\S+) W', l)[1]) for l in L[1:]]; T = [int(re.search(r'trips (\d+)', l)[1]) for l in L[1:]]; print('   worst half-ms snubber %.2f W, worst trips per half ms %d' % (max(W), max(T)), flush=True)
    print('ALL DONE')
