# zoom on the highest drain-source voltage of each MOSFET; same circuit as r20
import os, sys, re, pathlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r20, r8, numpy as np
r5 = r20.r5
def go(x):
    k, step, dur = x; c = dict(r20.K[k], R=3.5, step=step, dur=dur)
    if c.get('w0') == 1185.: c['w0'] = (95 - (3.6 if c.get('T') == '0.2' else 6.4 if c.get('T') else 6) * 3.5) / .0628
    s, a = r20.deck(c); n = 'z_%s_%d' % (k, step); T = pathlib.Path(os.environ['TEMP']) / 'hv_r20' / n; T.mkdir(parents=True, exist_ok=True)
    for q in r8.O:
        z = re.sub(r'^\.options .*$', '.options ' + q, s, flags=re.M) if q else s
        r = r5.mod(); r.TB_DIR = T; e = r.NgSpice()
        try: e.run_cir(n, z, expected_dur_ms=dur); break
        except Exception as ex: e = None
    if e is None: return n + ' STALL'
    v = e.vec; t = v('time'); Z = t > .1e-3; t = t[Z]; g = lambda q: v(q)[Z]
    hv, p, m, bus, i, oc = g('hv_bus'), g('m_plus_brg'), g('m_minus'), g('drv'), g('v_imot#branch'), g('oc_n')
    V = dict(Q1=hv - p, Q2=hv - m, Q3=p, Q4=m); out = [n + ' trips %d' % (np.diff((oc < 1.4).astype(int)) > 0).sum()]
    for q, y in V.items():
        j = y.argmax(); over = lambda L: float((np.diff(t, append=t[-1]) * (y > L)).sum() * 1e9)
        a_, b_ = j, j
        while a_ > 0 and y[a_ - 1] > 120: a_ -= 1
        while b_ < len(y) - 1 and y[b_ + 1] > 120: b_ += 1
        out.append('  %s max %.1f V at %.4f us, motor %.2f A, bus cap %.1f V, that spike above 120 V for %.1f ns, total above 120 V %.0f ns in %.1f ms' % (q, y[j], t[j] * 1e6, i[j], bus[j], (t[b_] - t[a_]) * 1e9, over(120), dur - .1))
    q = max(V, key=lambda q: V[q].max()); y = V[q]; j = y.argmax(); w = (t > t[j] - 60e-6) & (t < t[j] + 60e-6)
    fine = np.abs(t - t[j]) < 1e-6
    np.savez_compressed(T / 'z.npz', t=t[w] - t[j], y=y[w], bus=bus[w]); d = np.stack([(t[fine] - t[j]) * 1e9, y[fine], bus[fine]])
    if len(sys.argv) > 1 and k == sys.argv[1]:
        W = np.arange(-60e-6, 60e-6, .25e-6); hi = [y[(t >= t[j] + u) & (t < t[j] + u + .25e-6)] for u in W]
        out.append('WIDE ' + q + ' ' + ';'.join('%.2f,%.1f,%.1f' % (u * 1e6, h.min() if len(h) else np.interp(t[j] + u, t, y), h.max() if len(h) else np.interp(t[j] + u, t, y)) for u, h in zip(W, hi)))
        out.append('FINE ' + ';'.join('%.1f,%.1f,%.1f' % tuple(r_) for r_ in d.T))
    return '\n'.join(out)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(6) as ex:
        for f in as_completed([ex.submit(go, x) for x in (('full_load', 200, 2), ('full_load', 20, 1), ('full_load', 5, .4), ('idle', 20, 1), ('jam', 50, 6), ('reverse_direct', 50, 3))]):
            try: print(f.result(), flush=True)
            except Exception as e: print('FAIL', repr(e), flush=True)
    print('ALL DONE')
