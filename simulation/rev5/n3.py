# whole board from the netlist, every operation, stress of every part
import os, sys, re, json, time, pathlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n1, numpy as np
from n1 import board, run, fpga, supply, motor, COPPER, nd, CON, VAL, ALL, OHM, G
F = lambda *p: '(' + ''.join('(time<%s ? %s : ' % (t, v) for t, v in p[:-1]) + '%s' % p[-1] + ')' * len(p)
W = lambda i, R: (95 - i * R) / .0628
K = {
 'idle': dict(w0=1488., dur=4, st='1', D='0.95'),
 'full_load': dict(w='6.05', dur=5, st='1', D='0.95', T='0.377', step=100, i0=5.6),
 'full_load_30k': dict(w='6.05', dur=4, st='1', D='0.95', T='0.377', step=100, f=30e3, i0=5.6),
 'full_load_rev': dict(w='-6.05', dur=4, st='2', D='0.95', T='0.377', step=100, i0=-5.6),
 'start_ramp': dict(J=1e-5, dur=60, st='1', D='min(0.95, time/0.05*0.95)'),
 'start_jump': dict(J=1e-5, dur=60, st='1', D='0.95'),
 'ssv_cut': dict(J=2e-6, w0=1400., dur=60, st='1', D='0.855+0.095*cos(6.28319*25*time)', T='0.12'),
 'coast_restart': dict(w0=1257., dur=52, st=F(('0.5m', '1'), ('42m', '0'), '1'), D=F(('0.5m', '0.85'), ('42m', '-1'), '0.95')),
 'slow_20': dict(w0=1257., dur=150, st=F(('0.3m', '1'), ('%(t20)s', '3'), ('%(t20)s+0.5m', '0'), '1'), D=F(('0.3m', '0.9'), ('%(t20)s+0.5m', '-1'), '0.2')),
 'stop_from_top': dict(w0=1480., dur=60, st=F(('0.3m', '1'), '3'), D=F(('0.3m', '0.95'), '-1')),
 'estop': dict(w0=1257., dur=60, step=500, st=F(('0.3m', '1'), '3'), D=F(('0.3m', '0.9'), '-1'), hv='PWL(0 100 0.3m 100 0.4m 0 1 0)'),
 'reverse': dict(J=1e-5, w0=1257., dur=95, st=F(('0.3m', '1'), ('35m', '3'), ('35.5m', '0'), '2'), D=F(('0.3m', '0.9'), ('35.5m', '-1'), 'min(0.95, (time-0.0355)/0.05*0.95)')),
 'reverse_direct': dict(J=1e-5, w0=1257., dur=60, st=F(('0.3m', '1'), '2'), D='0.95'),
 'jam': dict(w='3.6', dur=60, st=F(('54m', '1'), '0'), D=F(('54m', '0.95'), '-1'), T='0.2', lock='4m'),
 'short_gnd': dict(w='6', dur=1, step=30, st='1', D='0.95', sh='0'), 'short_wires': dict(w='6', dur=1, step=30, st='1', D='0.95', sh='n_m_minus'), 'short_100V': dict(w='6', dur=1, step=30, st='1', D='0.95', sh='n_hv'),
 'fpga_freeze': dict(w0=1000., dur=8, st='1', D=F(('2m', '0.8'), '2'), hb='(time<2m ? 3.3*%s : 3.3)' % G('V(tri)-0.5', .02)),
 'brake_pulses': dict(w0=1565., dur=45, st='(time-0.5m*floor(time/0.5m)<0.25m ? 3 : 0)', D='-1'),
 'lose_15V': dict(w='6.05', dur=12, st='1', D='0.95', T='0.377', i0=5.6, p15='PWL(0 15 1m 15 2m 0 1 0)', r15=1),
 'lose_5V': dict(w='6.05', dur=8, st='1', D='0.95', T='0.377', i0=5.6, p5='PWL(0 5 1m 5 2m 0 1 0)', p33='PWL(0 3.3 1.5m 3.3 2m 0 1 0)', v33=1),
 'power_up': dict(dur=30, off=1, st=F(('22m', '0'), '1'), D=F(('22m', '-1'), 'min(0.95,(time-0.022)*20)'), hv='PWL(0 0 6m 0 20m 100 1 100)', p15='PWL(0 0 3m 0 5m 15 1 15)', p5='PWL(0 0 1m 5 1 5)', p33='PWL(0 0 1m 3.3 1 3.3)', v33=1, J=1e-5),
 '100V_first': dict(dur=3, off=1, nofpga=1, hv='PWL(0 0 0.1m 0 0.15m 100 1 100)', p15='0', p5='0', p33='0'),
 '100V_and_15V_no_logic': dict(dur=5, off=1, nofpga=1, hv='PWL(0 0 2m 0 2.05m 100 1 100)', p15='PWL(0 0 1m 15 1 15)', p5='0', p33='0'),
 'fpga_unplugged': dict(w0=1000., dur=4, nofpga=1, ic=dict(hb=0.)),
}
RAT = {'2.2k': (200, .25), '10k': (200, .25), '33': (200, .25), '100': (200, .25), '4.7': (200, .25), '4.7 2W': (500, 2.)}
def body(k, R):
    c = dict(K[k]); ic = dict(c.get('ic', {}))
    if c.get('off'): ic = dict(hv=0., p15=0., p5=0., boot=0., voc=0., hb=0.)
    w0 = c.get('w0', 0.) if 'w' not in c else (1 if float(c['w']) > 0 else -1) * W(abs(float(c['w'])), R)
    if k == 'slow_20':
        d = dict(t20={3.5: '140m', 2.0: '82m'}[R]); c['st'] %= d; c['D'] %= d; c['dur'] = 150 if R > 3 else 92
    s = board(ic=ic) + COPPER + supply(c.get('hv', '100'), c.get('p15', '15'), c.get('p5', '5'), c.get('p33', '3.3')) + motor(R, w0, c.get('J', 1e-4), c.get('T', '0.025'), c.get('lock'), i0=c.get('i0', 0.))
    if c.get('nofpga'): s += n1.FPGA_IN
    else:
        q = fpga(c['st'], c['D'], c.get('f', 20e3), c.get('hb'))
        if c.get('v33'): q = q.replace('V = 3.3*', 'V = V(p33)*')
        s += q
    if c.get('sh'): s += 'S_sh n_m_plus sh1 shc 0 SWS\nL_sh sh1 sh2 1u\nR_sh sh2 %s 20m\nV_shc shc 0 PWL(0 0 0.35m 0 0.3501m 5 1 5)\n.MODEL SWS SW(VT=2.5 VH=0.2 RON=5m ROFF=100MEG)\n' % c['sh']
    nodes = sorted({nd(r, p) for r in ALL for p in CON[r] if not CON[r][p].startswith('unconnected')} - {'0'}) + ['omega']
    cur = re.findall(r'^(Vi_\w+) ', s, re.M | re.I)
    return c, s, ' '.join('v(%s)' % n for n in nodes) + ' ' + ' '.join('i(%s)' % q for q in cur)
def go(x):
    k, R = x; t00 = time.time(); c, s, save = body(k, R); name = '%s_%s' % (k, str(R).replace('.', 'p')); t0 = 0. if c.get('off') else .1e-3
    t, v = run(name, s, c['dur'], c.get('step', 200), save, t0); dt = np.diff(t, append=t[-1]); T = t[-1] - t[0]
    av = lambda y: float((y * dt).sum() / T); rms = lambda y: av(y * y)**.5; vn = lambda n: 0. * t if n == '0' else v(n); cu = lambda n: v('vi_%s#branch' % n); vp = lambda r, p: vn(nd(r, p))
    st = {}
    for r in ALL:
        a = VAL[r]
        if r[0] == 'R': y = vp(r, '1') - vp(r, '2'); st[r] = dict(V=float(abs(y).max()), P=av(y * y) / OHM[a], Ppk=float((y * y).max() / OHM[a]))
        elif r[0] == 'C':
            y = vp(r, '1') - vp(r, '2'); st[r] = dict(V=float(y.max()), Vmin=float(y.min()))
            if a in ('470uF/250V', '0.47uF/250V'): st[r]['I'] = rms(cu(r.lower()) - av(cu(r.lower())))
        elif r == 'D20': y = vp(r, '1') - vp(r, '2'); i = cu('d20'); st[r] = dict(V=float((-y).max()), Iav=av(i), Ipk=float(i.max()), P=av(y * i))
        elif r[0] == 'D': y = vp(r, '2') - vp(r, '1'); i = cu(r.lower()); st[r] = dict(V=float((-y).max()), Iav=av(i), Ipk=float(abs(i).max()), P=av(y * i))
        elif r[0] == 'Q': y = vp(r, '2') - vp(r, '3'); g = vp(r, '1') - vp(r, '3'); i = cu(r.lower()); st[r] = dict(V=float(y.max()), Ipk=float(abs(i).max()), I=rms(i), P=av(y * i), Vg=float(g.max()), Vgmin=float(g.min()))
        elif r in ('U1', 'U2', 'U3', 'U4'):
            n = r[1]; io = (vn('n_o' + n) - vn('n_g' + n)) / OHM[VAL['R%d' % (18 + int(n))]] - cu('d%d' % (3 + int(n))); y = vp(r, '8') - vp(r, '5'); st[r] = dict(V=float(y.max()), Vmin=float(y.min()), Isrc=float(io.max()), Isnk=float(io.min()))
        elif r == 'U8': i = cu('mot'); st[r] = dict(Ipk=float(abs(i).max()), I=rms(i))
        elif r == 'U6': i = cu('r18') if 0 else (vn('n_hv') - vn('n_ov_1')) / 2200; st[r] = dict(Iled=float(i.max() * 1e3))
    gs = {q: vp(q, '1') - vp(q, '3') for q in ('Q1', 'Q2', 'Q3', 'Q4')}; ov = [float(((gs[a] > 4) & (gs[b] > 4)) @ dt * 1e9) for a, b in (('Q1', 'Q3'), ('Q2', 'Q4'))]
    lift = [float(gs[a][gs[b] > 9].max()) if (gs[b] > 9).any() else 0. for a, b in (('Q1', 'Q3'), ('Q3', 'Q1'), ('Q2', 'Q4'), ('Q4', 'Q2'))]
    i = cu('mot'); w = v('omega') * 9.5493; oc = v('n_oc_n') < 1.4; hv = v('n_hv'); sp = cu('sup'); u = np.arange(t[0], t[-1] - 1e-3, 1e-4); E = np.concatenate([[0], np.cumsum(np.diff(t) * sp[1:])]); s1 = float(((np.interp(u + 1e-3, t, E) - np.interp(u, t, E)) / 1e-3).max()) if len(u) else av(sp)
    info = dict(case=k, R=R, imax=float(i.max()), imin=float(i.min()), iend=float(i[-1]), rpm0=float(w[0]), rpm=float(w[-1]), rpmmin=float(w.min()), rpmmax=float(w.max()), busmin=float(hv.min()), busmax=float(hv.max()), hvb=float(max(v('hva').max(), v('hvb').max())), trips=int((np.diff(oc.astype(int)) > 0).sum()), overlap=ov, lift=lift, ready=float(v('n_ready').min()), readyend=float(v('n_ready')[-1]), gend=[float(gs[q][-1]) for q in gs], gmax=[float(gs[q].max()) for q in gs], sup=s1, pin=av(sp * v('n_hv_in')), pout=av((v('n_m_plus') - v('n_m_minus')) * i), p15=av(cu('15') * v('p15')), sec=time.time() - t00, n=len(t))
    out = pathlib.Path(os.environ['TEMP']) / 'hv_n1' / name; json.dump(dict(info=info, stress=st), open(out / 'o.json', 'w'))
    m = slice(None, None, max(1, len(t) // 60000)); np.savez_compressed(out / 'w.npz', t=t[m], i=i[m], w=w[m], bus=hv[m], g=np.array([gs[q][m] for q in gs]), ready=v('n_ready')[m], oc=v('n_oc_n')[m])
    return info
def show(o): return '%s_%s | i %.1f..%.1f end %.1f A | rpm %.0f -> %.0f | bus %.1f..%.1f V, at bridge %.0f V | trips %d | both on %.0f/%.0f ns | lift %s V | gates max %s end %s | READY %.2f..end %.2f | supply %.1f A | in %.0f W out %.0f W 15V %.2f W | %d pts %.0f s' % (o['case'], o['R'], o['imin'], o['imax'], o['iend'], o['rpm0'], o['rpm'], o['busmin'], o['busmax'], o['hvb'], o['trips'], *o['overlap'], ' '.join('%.1f' % q for q in o['lift']), ' '.join('%.1f' % q for q in o['gmax']), ' '.join('%.1f' % q for q in o['gend']), o['ready'], o['readyend'], o['sup'], o['pin'], o['pout'], o['p15'], o['n'], o['sec'])
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    ks = [a for a in sys.argv[1:] if a in K] or list(K); TWO = ('full_load', 'stop_from_top', 'reverse_direct', 'jam', 'start_jump', 'slow_20', 'short_wires')
    J = [(k, 3.5) for k in ks] + [(k, 2.0) for k in ks if k in TWO and 'only35' not in sys.argv]
    print('%d real parts in the circuit' % (len(VAL) - 4 - 4), flush=True)
    with ProcessPoolExecutor(int(os.environ.get('NP', 8)), max_tasks_per_child=1) as ex:
        fs = {ex.submit(go, x): x for x in J}
        for f in as_completed(fs):
            try: print(show(f.result()), flush=True)
            except Exception as e: print('FAIL', fs[f], repr(e)[-500:], flush=True)
    print('ALL DONE')
