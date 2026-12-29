# FPGA-controlled variant: 1x 74HCT245 (DIR = over-current kill, OE = thermal loop), 6N137 bus-high bit, no comparator/logic chips
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r5
from concurrent.futures import ProcessPoolExecutor
base = getattr(r5, '_base', r5.rev5); r5._base = base
GONE = ('B_OV R_OV C_OV S_OV XU7_1 XU7_2 XU7_3 XU7_4 D_A D_B D_C R1 R2 R3 R5 R6 R7 R25 R26 R27 R36 D21 C35 R9 R10 R11 R12 D6 D7 D8 D9 C6 C7 C8 C9 V_ENN R_J6 R34 R35 '
        'R41 V_ITL XU11 R42 R43 R44 C42 R52 R45 R46 R47 R48 C43 R49 R50 XU12A XU12B R51 R53 R54 D22 D23 XU13 XU1 XU2 XU3 XU4').split()
def f(s, a, opened=None):
    s = base(s, a, opened)
    for g in GONE: s = re.sub(r'^%s\s.*$' % g, '* -', s, flags=re.M)
    ch = lambda n, i, o: 'R_S%s %s %s_a 1k\nR_I%s %s_a %s_i 25\nS_%s bf_%s %s hz 0 SW_OEX\nB_BF%s bfr_%s 0 V = 2.5*(1+tanh((V(%s_a)-1.4)/0.15))\nR_BF%s bfr_%s bf_%s 1k\nC_BF%s bf_%s 0 1p\nR_PD%s %s 0 2.2k\nC_PD%s %s 0 20p\n' % (n, i, o, n, o, o, n, n, o, n, n, o, n, n, n, n, n, n, o, n, o)
    ch = lambda n, i, o: ('XCH%s %s %s hz vcc5 0 74HCT245_CH\nR_PD%s %s 0 2.2k\nC_PD%s %s 0 20p\n' % (n, i, o, n, o, n, o))
    g = lambda x, t, w: '0.5*(1+tanh((%s-%s)/%s))' % (x, t, w)
    run = '(1-%s)' % g('V(ps)', 0.63, 0.02)
    new = 'R_LP vcc5 lp 10k\nR_J6 lp 0 %s\n' % ('100MEG' if a.get('j6_open') else '10m')
    new += 'B_HZ hzr 0 V = 5*(1-%s*%s)\nR_HZ hzr hz 1k\nC_HZ hz 0 22p\n' % (g('V(oc_n)', 1.4, 0.1), g('1.4', 'V(lp)', 0.1))
    for p, q in (('a', 'pwma_in'), ('b', 'pwmb_in')):  # FPGA: dead time ~0.36 us each way, both off while paused
        new += 'R_DT%s %s dt%s 1k\nC_DT%s dt%s 0 330p\nR_DL%s %s 0 100k\n' % (p, q, p, p, p, p, q)
        new += 'B_%sH f%sh 0 V = 3.3*%s*%s*%s\n' % (p, p, g('V(%s)' % q, 1.65, 0.1), g('V(dt%s)' % p, 2.2, 0.05), run)
        new += 'B_%sL f%sl 0 V = 3.3*%s*%s*%s\n' % (p, p, g('1.65', 'V(%s)' % q, 0.1), g('1.1', 'V(dt%s)' % p, 0.05), run)
        new += ch(p + 'h', 'f%sh' % p, 'd%sh' % p) + ch(p + 'l', 'f%sl' % p, 'd%sl' % p)
    # crossed inputs = free hardware interlock
    new += 'XU1 vcc5 dah dal 0 m_plus_brg g_q1 out_q1 boot_a 1ED3122MU12H\nXU3 vcc5 dal dah 0 0 g_q3 out_q3 v15 1ED3122MU12H\n'
    new += 'XU2 vcc5 dbh dbl 0 m_minus g_q2 out_q2 boot_b 1ED3122MU12H\nXU4 vcc5 dbl dbh 0 0 g_q4 out_q4 v15 1ED3122MU12H\n'
    # 6N137 "bus too high" bit on the driver board: 2 x 56 V zener + 2.2k
    new += 'R_OV1 drv ovz1 2.2k\nD_OV1 ovz2 ovz1 D_Z56V\nD_OV2 ovz3 ovz2 D_Z56V\nD_LED ovz3 ovl D_LEDX\nV_LED ovl 0 0\n.MODEL D_Z56V D(Is=1n Rs=2.0 N=1.2 Cjo=15p Bv=56.0 Ibv=1m)\n.MODEL D_LEDX D(Is=1e-16 N=1.8 Rs=5)\n'
    new += 'B_BIT bitr 0 V = %s\nR_BIT bitr bit 1k\nC_BIT bit 0 1n\n' % g('I(V_LED)*1000', 3.5, 0.2)
    # FPGA brake: on while bit is high, held 100 us after it clears; pause PWM if bit stays high > 200 us
    new += 'V_ONE one 0 1\nS_HD one hold bit 0 SW_BIT\nC_HD hold 0 1n\nR_HD hold 0 100k\nB_BRK fbrk 0 V = 3.3*%s\n' % g('V(hold)', 0.37, 0.02)
    new += 'R_PS bit ps 200k\nC_PS ps 0 1n\nB_NB nbit 0 V = 1-V(bit)\nS_PS ps 0 nbit 0 SW_BIT\n.MODEL SW_BIT SW(VT=0.5 VH=0.1 RON=100 ROFF=100MEG)\n'
    new += ch('k', 'fbrk', 'dbk') + 'XU5 vcc5 dbk 0 0 0 g_q5 q5_out v15 1ED3122MU12H\n'
    s = s.replace('.options', new + '.options', 1)
    if a.get('Va') and opened == 'x': pass
    return s
def f2(s, a, o=None):
    norb = a.pop('_norb', False) if isinstance(a, dict) else False
    return f(s, a, o)
r5.rev5 = f
B, S = r5.B, r5.S
r5.K.pop('va_open', None)
r5.K['rev105'] = (dict(B, Va=105.0), None)
r5.K['brake_100_10'] = (dict(B, scenario='100_to_10', J=1e-3, dur_ms=9.0), None)
one = r5.one
def go(k): r5.rev5 = f; return r5.one(k)
if __name__ == '__main__':
    with ProcessPoolExecutor(8) as ex:
        for x in ex.map(go, sys.argv[1:] or list(r5.K)): print(x, flush=True)
    print('ALL DONE')
