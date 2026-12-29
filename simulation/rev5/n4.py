import json, os, pathlib, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import n1
D = {p.parent.name: json.load(open(p)) for p in (pathlib.Path(os.environ['TEMP']) / 'hv_n1').glob('*/o.json')}
hot = [k for k in D if k.startswith(('idle', 'full', 'ssv', 'start', 'jam', 'coast'))]; print(len(D), 'runs; heat from', hot)
out = {}
for r in n1.ALL:
    q = {}
    for k, d in D.items():
        for m, x in d['stress'].get(r, dict()).items():
            if m == 'P' and k not in hot and r[0] in 'RQD' : 
                if x > q.get('Pany', (-1,))[0]: q['Pany'] = (x, k)
                continue
            f = (lambda a, b: a < b) if 'min' in m or m == 'Isnk' else (lambda a, b: a > b)
            if m not in q or f(x, q[m][0]): q[m] = (x, k)
    out[r] = q
    print(r, n1.VAL[r], '; '.join('%s %.4g (%s)' % (m, x[0], x[1].replace('_3.5', '').replace('_3p5', '')) for m, x in q.items()))
s = D['short_100V_3p5']['stress']; print('short to 100 V', {q: round(s[q]['Ipk']) for q in ('Q1', 'Q2', 'Q3', 'Q4')})
s = D['full_load_3p5']['stress']; print('full load heat', {q: round(s[q]['P'], 3) for q in ('Q1', 'Q2', 'Q3', 'Q4', 'D20', 'R29', 'R30', 'D8', 'D9')}, 'caps rms', {q: round(s[q]['I'], 2) for q in ('C20', 'C21', 'C22', 'C23', 'C24', 'C25')}, 'U8 rms', round(s['U8']['I'], 2), {q: round(s[q]['I'], 2) for q in ('Q1', 'Q2', 'Q3', 'Q4')})
s = D['full_load_30k_3p5']['stress']; print('30 kHz heat', {q: round(s[q]['P'], 3) for q in ('Q1', 'Q2', 'Q3', 'Q4', 'D20', 'R29', 'R30')})
s = D['full_load_rev_3p5']['stress']; print('reverse heat', {q: round(s[q]['P'], 3) for q in ('Q1', 'Q2', 'Q3', 'Q4', 'D20', 'R29', 'R30')})
json.dump(out, open(pathlib.Path(os.environ['TEMP']) / 'hv_n1' / 'stress.json', 'w'))

