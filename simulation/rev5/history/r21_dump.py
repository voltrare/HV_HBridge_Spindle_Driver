import os, numpy as np
z = np.load(os.environ['TEMP'] + r'\hv_r20\z_jam_50\z.npz'); t, y, b = z['t'], z['y'], z['bus']
print('range us', t[0]*1e6, t[-1]*1e6, 'peak', y.max(), 'points', len(t))
m = (t > -45e-6) & (t < 60e-6); W = np.arange(-45e-6, 60e-6, .25e-6)
rows = []
for u in W:
    s = (t >= u) & (t < u + .25e-6); h = y[s] if s.any() else np.array([np.interp(u + .125e-6, t, y)])
    rows.append('%.3f,%.1f,%.1f,%.1f' % (u * 1e6 + .125, h.min(), h.max(), np.interp(u + .125e-6, t, b)))
print('WIDE ' + ';'.join(rows))
f = (t > -120e-9) & (t < 300e-9); print('FINE ' + ';'.join('%.2f,%.1f,%.1f' % (a * 1e9, c, d) for a, c, d in zip(t[f], y[f], b[f])))
