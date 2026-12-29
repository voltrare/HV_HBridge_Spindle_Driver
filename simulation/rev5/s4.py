# worst cases again with the loop inductance of the real layout (about 8.5 nH copper + capacitors, 9 nH used)
import os, sys, json
T = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, T)
import s2, n1, n3
q0 = n1.part
def part(ref, ic, opt):
    return [x.replace(' 12n', ' 18n') if n1.VAL[ref] == '0.47uF/250V' else x for x in q0(ref, ic, opt)]
n1.part = part
n3.K['rev_real'] = dict(n3.K['reverse_direct'], J=1e-4, dur=40)
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [('full_load', 3.5), ('full_load', 2.0), ('short_100V', 3.5), ('short_wires', 2.0), ('short_gnd', 3.5), ('stop_from_top', 2.0), ('rev_real', 3.5), ('brake_pulses', 3.5), ('jam', 2.0)]
    with ProcessPoolExecutor(7, max_tasks_per_child=1) as ex:
        fs = {ex.submit(n3.go, x): x for x in J}
        for f in as_completed(fs):
            try:
                o = f.result(); print(n3.show(o), flush=True)
                s = json.load(open(os.path.join(os.environ['TEMP'], 'hv_n1', '%s_%s' % (fs[f][0], str(fs[f][1]).replace('.', 'p')), 'o.json')))['stress']
                print('    Q', ' '.join('%.0fV' % s[q]['V'] for q in ('Q1', 'Q2', 'Q3', 'Q4')), '| C20-23', ' '.join('%.0fV' % s[c]['V'] for c in ('C20', 'C21', 'C22', 'C23')), '| D20 %.0fV %.2fW' % (s['D20']['V'], s['D20']['P']), '| R29 R30 %.2f %.2f W' % (s['R29']['P'], s['R30']['P']), flush=True)
            except Exception as e: print('FAIL', fs[f], repr(e)[-400:], flush=True)
    print('ALL DONE')
