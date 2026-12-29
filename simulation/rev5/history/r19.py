# r18 (one-board circuit) with a 2 ohm motor
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import r18
import numpy as np
S = dict(r18.S, Ra=2.0); M = dict(r18.M, Ra=2.0)
r18.DUTY.update(brake_rel='(time<0.3m ? 0.9 : (time<3.3m ? -1 : 0.9))', full='(time<0.3m ? 0.9 : -1)', brake15='(time<0.3m ? 0.9 : -1)', rel15='(time<0.3m ? 0.9 : (time<3.3m ? -1 : -1))')
r18.K = {'drive': dict(S, w0=1250.0, dur_ms=3.0), 'jam': dict(S, w0=0.0, J=1.0, dur_ms=2.0), 'start': dict(S, w0=0.0, dur_ms=8.0), 'brake': dict(S, dur_ms=8.0), 'brake15': dict(S, w0=1565.0, dur_ms=8.0),
         'brake_rel': dict(S, dur_ms=6.0), 'rev': dict(M, scenario='fwd_to_rev', dur_ms=8.0), 'short1u': dict(M, scenario='short_mplus', short_mode='mplus_gnd', L_short=1e-6, w0=1000.0, dur_ms=.5, t_step_ns=30),
         'full': dict(S, dur_ms=180.0, t_step_ns=1000)}
def go(k):
    out = r18.go(k).split('\n')[:2]; n = 'short_n1_' + k if k.startswith('short') else 'n1_' + k; p = os.path.join(os.environ['TEMP'], 'hv_r12', n, 'w.npz')
    if k in ('full', 'brake_rel') and len(out) > 1:
        d = np.load(p); t = d['t']; e = t[-1]; g = np.r_[np.linspace(t[0], .012, 60), np.linspace(.013, e, 70)] if e > .02 else np.linspace(t[0], e, 110)
        for q, v, s in (('t_ms', t, 1e3), ('i', d['i'], 1), ('rpm', d['w'], 9.5493), ('bus', d['bus'], 1)): out.append('CSV %s %s %s' % (k, q, ' '.join('%.2f' % (x * s) if q in ('t_ms', 'i') else '%.1f' % (x * s) for x in np.interp(g, t, v))))
    return '\n'.join(out)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    with ProcessPoolExecutor(8) as ex:
        for x in as_completed([ex.submit(go, k) for k in (sys.argv[1:] or list(r18.K))]): print(x.result(), flush=True)
    print('ALL DONE')
