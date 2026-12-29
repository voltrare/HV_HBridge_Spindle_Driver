import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s2, n1, n3, r8
n3.K['rev_real'] = dict(n3.K['reverse_direct'], J=1e-4, dur=40)
n3.K['rev_real_top'] = dict(n3.K['reverse_direct'], J=1e-4, dur=40, w0=1480.)
if os.environ.get('OLD'): n1.fpga = n3.fpga = s2.f0; n3.K['rev_old'] = n3.K['rev_real_top']
if __name__ == '__main__':
    from concurrent.futures import ProcessPoolExecutor, as_completed
    J = [('rev_old', 2.0), ('rev_old', 3.5)] if os.environ.get('OLD') else [('rev_real', 3.5), ('rev_real_top', 3.5), ('rev_real_top', 2.0)]
    with ProcessPoolExecutor(4, max_tasks_per_child=1) as ex:
        fs = {ex.submit(n3.go, x): x for x in J}
        for f in as_completed(fs):
            try: print(('OLD RULE ' if os.environ.get('OLD') else '') + n3.show(f.result()), flush=True)
            except Exception as e: print('FAIL', fs[f], repr(e)[-300:], flush=True)
    print('ALL DONE')
