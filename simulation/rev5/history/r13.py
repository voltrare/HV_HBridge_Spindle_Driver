# does the brake switch off again once the motor has slowed down?
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import r12
from r12 import r7
from concurrent.futures import ProcessPoolExecutor
r7.K['stop'] = (dict(r7.r5.B, scenario='100_to_10', J=5e-6, dur_ms=9.0), None)
r7.K['stop105'] = (dict(r7.r5.B, Va=105.0, scenario='100_to_10', J=5e-6, dur_ms=9.0), None)
r12.SRC = r12.SRC.replace("o += ' | brake input", "o += ' | brake at end %s, bus at end %.1f V, switch-offs %d' % ('ON' if q[-1] else 'off', v('vb_bus')[-1], int((q[:-1] & ~q[1:]).sum())); o += ' | brake input")
if __name__ == '__main__':
    with ProcessPoolExecutor(2) as ex:
        for x in ex.map(r12.go, ['stop', 'stop105']): print(x, flush=True)
    print('ALL DONE')
