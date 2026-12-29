# Every motor operation with the wiring values of the finished board, voltages measured on the MOSFET chips.
#   python simulation/rev5/real_layout.py            all operations, motor 2 ohm and 3.5 ohm
#   python simulation/rev5/real_layout.py 2.0 jam    chosen motor resistance and operations
#   set RGON=33                                      the same with other gate resistors R19-R22
#   set WIRING=perfect                               the schematic alone: no copper and no MOSFET legs, only the inside of the parts
# Inductance: PyPEEC on the copper of driver_board.kicad_pcb plus the bent MOSFET legs (30 MHz). Resistance: DC solve at 60 C, 35 um copper.
import os, sys, json
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import s2, n1, n3
# the 2.1 ohm gate resistor inside the MOSFET as its own part, so that the voltage on the real gate can be measured
P = os.path.join(H, 'components_chip.lib').replace('\\', '/'); s_ = open(n1.LIB, encoding='utf-8').read()
for a, b in (('M1  Di Gi Si M_IPW60R018CFD7', 'RGI Gi Gx 2.1\nM1  Di Gx Si M_IPW60R018CFD7'), ('+ Rg=2.1 Vto=4.0', '+ Rg=1m Vto=4.0')):
    assert s_.count(a) == 1, a; s_ = s_.replace(a, b)
if not os.path.exists(P) or open(P, encoding='utf-8').read() != s_: open(P, 'w', encoding='utf-8').write(s_)
assert n1.LIB in n1.MODELS; n1.MODELS = n1.MODELS.replace(n1.LIB, P)
LEG = 4.0      # nH, one bent MOSFET leg (drain or source) between board and body
LG = {'Q1': 26.5, 'Q2': 27.6, 'Q3': 26.4, 'Q4': 24.3}   # nH, gate loop without the shared source leg
CL = 17.5      # nH per bridge capacitor, two in parallel = 8.76 nH loop of the board
q0, nd0 = n1.part, n1.nd
def part(ref, ic, opt):
    v = n1.VAL[ref]; o = q0(ref, ic, opt); r = ref.lower()
    if v == '0.47uF/250V': o = [x.replace(' 12n', ' %gn' % CL) for x in o]
    if v == '470uF/250V': o = [o[0].replace('%s_i 0' % r, '%s_j 0' % r), 'Lb_%s %s_j %s_i 15n' % (r, r, r), 'Rb_%s %s_j %s_i 20' % (r, r, r)] + o[1:]
    if ref[0] == 'Q':
        d, g, s = nd0(ref, '2'), nd0(ref, '1'), nd0(ref, '3')
        o = ['Vi_%s %s %s_dl 0' % (r, d, r), 'Ld_%s %s_dl %s_d %gn' % (r, r, r, LEG), 'Rd_%s %s_dl %s_d 60' % (r, r, r),
             'Ls_%s %s_s %s %gn' % (r, r, s, LEG), 'Rs_%s %s_s %s 60' % (r, r, s),
             'Lg_%s %s %s_g %gn' % (r, g, r, LG[ref]), 'Rg_%s %s %s_g 250' % (r, g, r), 'X%s %s_g %s_d %s_s IPW60R018CFD7' % (r, r, r, r)]
    return o
def perfect(ref, ic, opt):
    v = n1.VAL[ref]; o = q0(ref, ic, opt)
    if v in ('0.47uF/250V', '4.7nF/630V'): o = [x.replace(' 12n', ' 1.2n') for x in o]
    if ref[0] == 'Q': o = [x.replace(' 55n', ' 1n') for x in o]
    return o
PERFECT = os.environ.get('WIRING') == 'perfect'
n1.part = perfect if PERFECT else part
# big capacitors to the two half bridges: shared part, then own part. Resistance is plus side + return side.
# C_x: copper overlap, plus 50 pF from each low-side MOSFET back to the earthed plate
n1.COPPER = n3.COPPER = '''L_bus n_hv hvx 1.92n
R_bus n_hv hvx 50
R_ba hvx hvx_a 2.85m
L_ba hvx_a hva 6.8n
R_bad hvx_a hva 50
R_bb hvx hvx_b 5.26m
L_bb hvx_b hvb 10.3n
R_bbd hvx_b hvb 50
C_x1 n_brg_a 0 51.4p
C_x2 n_brg_a hva 2.1p
C_x3 n_m_minus 0 53p
C_x4 n_m_minus hvb 5.5p
C_x5 n_brg_a n_m_minus 2.7p
'''
if PERFECT: n1.COPPER = n3.COPPER = 'L_bus n_hv hva 1n\nR_bus n_hv hva 50\nL_legs hva hvb 1n\nR_legs hva hvb 100\n'
else:
    n1.CABLE = n1.CABLE.replace('R_cm ca6 mo1 0.01', 'R_cm ca6 mo1 0.0263')   # + 16.3 mohm of motor-path copper
    assert '0.0263' in n1.CABLE
def nd(ref, pin): return ('x%s.%s' % (ref.lower(), ('x', 'gx', 'di', 'si')[int(pin)])) if ref[0] == 'Q' else nd0(ref, pin)
n3.nd = nd
if os.environ.get('RGON'):
    b0 = n1.board; n3.board = lambda **k: b0(opt=dict.fromkeys(('R19', 'R20', 'R21', 'R22'), float(os.environ['RGON'])), **k)
for c_ in n3.K.values(): c_['step'] = min(c_.get('step', 200), 50)
g0 = n3.go; Q = ('Q1', 'Q2', 'Q3', 'Q4'); C = ('C20', 'C21', 'C22', 'C23')
def go(x):
    o = g0(x); p = os.path.join(os.environ['TEMP'], 'hv_n1', '%s_%s' % (x[0], str(x[1]).replace('.', 'p')), 'o.json'); o['stress'] = json.load(open(p))['stress']; return o
def line(o):
    s = o['stress']; t = lambda n, r, k, f='%.0f': '%s %s' % (n, ' '.join(f % s[q][k] for q in r))
    return ' | '.join([n3.show(o), t('chip Vds', Q, 'V'), t('bridge capacitors', C, 'V'), t('MOSFET W', Q, 'P', '%.1f'), t('R29 R30 W', ('R29', 'R30'), 'P', '%.2f')])
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    ks = [a for a in sys.argv[1:] if a in n3.K] or list(n3.K); rs = [float(a) for a in sys.argv[1:] if a not in n3.K] or [2.0, 3.5]
    J = [(k, R) for R in rs for k in ks]; bad = 0
    print('R19 = %s ohm, motor %s ohm, %s, %d runs' % (os.environ.get('RGON') or n1.VAL['R19'], rs, 'perfect wiring (schematic alone)' if PERFECT else 'wiring of the finished board', len(J)), flush=True)
    with ProcessPoolExecutor(int(os.environ.get('NP', 8)), max_tasks_per_child=1) as ex:
        fs = {ex.submit(go, x): x for x in J}
        for f in as_completed(fs):
            try: print(line(f.result()), flush=True)
            except Exception as e: bad += 1; print('FAIL', fs[f], repr(e)[-300:], flush=True)
    print('ALL DONE, %d of %d runs finished' % (len(J) - bad, len(J)))
