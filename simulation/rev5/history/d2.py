import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n1, n3, numpy as np
from n1 import run
drop = lambda *r: [(r'^(L|C|Re_|Vi_)%s .*$' % q, '*') for q in r]
def go(x):
    tag, k, ed, cs, bad = x; c, s, save = n3.body(k, 3.5)
    if bad: s = s.replace('components_fixed.lib"', 'BAD"').replace(n1.LIBF.parent.as_posix() + '/BAD', n1.r5.LIB)
    for a, b in ed:
        s, n = re.subn(a, b, s, flags=re.M | re.I); assert n >= 1, a
    save = ' '.join(q for q in save.split() if q[0] == 'v' or not any(('vi_' + r) in q.lower() for r in ('c22', 'c23', 'c20', 'c21'))) + ' v(xu8.n_flt)'
    dur = dict(full_load=2, jam=7).get(k, c['dur']); s = s.replace('time<4m ? 0 : 5', 'time<0.2m ? 0 : 5')
    try: t, v = run('d2_' + re.sub(r'\W','',tag) + k, s, dur, 50 if k == 'full_load' else 100, save, .1e-3, tries=cs)
    except Exception as e: return tag + ' ' + k + ' FAIL ' + str(e)[-200:]
    b, m = v('n_brg_a'), v('n_m_minus'); g = [v('n_g1') - b, v('n_g2') - m, v('n_g3'), v('n_g4')]; lift = [float(g[a][g[p] > 9].max()) if (g[p] > 9).any() else 0 for a, p in ((0, 2), (2, 0), (1, 3), (3, 1))]; oc = v('n_oc_n') < 1.4
    pk = [abs(v('vi_q%d#branch' % q)).max() for q in (1, 2, 3, 4)]
    return '%-22s %-9s VDS %s V | gate lift Q1 %.2f Q3 %.2f Q2 %.2f Q4 %.2f V | bridge bus %.0f/%.0f V | Q peak %s A | trips %d, motor max %.2f A, sensor sees %.2f A' % (tag, k, ' '.join('%.0f' % y.max() for y in (v('hva') - b, v('hvb') - m, b, m)), *lift, v('hva').max(), v('hvb').max(), ' '.join('%.0f' % q for q in pk), (np.diff(oc.astype(int)) > 0).sum(), v('vi_mot#branch').max(), v('xu8.n_flt').max())
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    import r8
    low = ['reltol=3e-3 abstol=1e-9 vntol=1e-4 trtol=7 itl4=200 cshunt=1e-14 method=gear'] + r8.O
    nosn = drop('c18', 'c19') + [(r'^R(r29|r30) .*$', '*')]; two = drop('c22', 'c23')
    J = []
    for k in ('full_load', 'jam'): J += [('now', k, [], None, 0), ('now, old driver model', k, [], None, 1), ('no spike filter', k, nosn, None, 0), ('only C20+C21', k, two, None, 0)]
    J += [('now, cshunt/10', 'full_load', [], low, 0), ('cable 5 m', 'full_load', [(r'^(L_ca\d .*) 1.7e-07 ', r'\1 4.2e-07 '), (r'^(C_ca\d .*) \S+$', r'\1 85p')], None, 0), ('winding 1 nF', 'full_load', [(r'^(C_cw .*) \S+$', r'\1 1n')], None, 0)]
    with ProcessPoolExecutor(8) as ex:
        for f in as_completed([ex.submit(go, x) for x in J]):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', repr(e)[-300:], flush=True)
    print('ALL DONE')

