# all safe part cuts together, every motor operation (snubbers kept)
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r20, r22
V = r22.VAR; base = r20.deck
AL = [(r'^XCH%sl f%sl ' % (l, l), 'R_o%sl f%sl %sli 2.2k\nC_o%sl %sli 0 8p\nXCH%sl %sli ' % ((l,) * 7)) for l in 'ab']
def deck(c):
    s, a = base(c)
    for p, q in V['both_plain'] + V['new_logic'] + AL: s = r22.sub(p, q, s)
    return s, a
def go(x):
    k, R = x; r20.deck = deck; c = dict(r20.K[k])
    if k == 'slow_20': d = dict(t20={3.5: '140m', 2.0: '82m'}[R]); c['st'] = c['st'] % d; c['D'] = c['D'] % d
    r20.K['cut_' + k] = c; return r20.go(('cut_' + k, R))
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [(k, 3.5) for k in r20.K if k not in ('ssv_air', 'short_plus')] + [(k, 2.0) for k in ('stop', 'jam', 'full_load')]
    with ProcessPoolExecutor(8) as ex:
        for f in as_completed([ex.submit(go, x) for x in J]):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', repr(e), flush=True)
    print('ALL DONE')
