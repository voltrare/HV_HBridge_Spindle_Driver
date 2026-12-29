# Check before ordering: are the files in fab/Rev5_JLCPCB_Gerbers.zip the same as the board, and do the parts under the board fit?
# run from the top folder with KiCad's Python: python rev5/layout_scripts/order_check.py
import os, re, subprocess, zipfile, tempfile, itertools, math, sys, pcbnew
CLI = os.path.join(os.path.dirname(sys.executable), 'kicad-cli.exe' if os.name == 'nt' else 'kicad-cli'); PCB = 'rev5/driver_board/driver_board.kicad_pcb'; bad = []
T = tempfile.mkdtemp()
def run(*a): return (lambda p: p.stdout + p.stderr)(subprocess.run([CLI, *a], capture_output=True, text=True))
for a in (('sch', 'erc', '--severity-all', '-o', T + '/erc.txt', PCB.replace('_pcb', '_sch')), ('pcb', 'drc', '--schematic-parity', '--severity-all', '-o', T + '/drc.txt', PCB)):
    o = [l for l in run(*a).splitlines() if l.startswith('Found')]; print(a[1].upper(), '|'.join(o)); bad += [l for l in o if not l.startswith('Found 0')] if o else [a[1] + ' did not run']
run('pcb', 'export', 'gerbers', '--no-protel-ext', '--layers', 'F.Cu,B.Cu,F.Silkscreen,B.Silkscreen,F.Mask,B.Mask,F.Paste,B.Paste,Edge.Cuts', '-o', T, PCB); run('pcb', 'export', 'drill', '--excellon-separate-th', '-o', T + '/', PCB)
def lines(s):   # drawn strokes of a text layer as 0.1 mm cells
    c = set(); x = y = 0.
    for l in s.splitlines():
        m = re.match(r'(?:G0?1)?(?:X(-?\d+))?(?:Y(-?\d+))?D0([123])\*', l)
        if not m: continue
        X = int(m[1]) / 1e6 if m[1] else x; Y = int(m[2]) / 1e6 if m[2] else y
        if m[3] == '1':
            n = int(math.hypot(X - x, Y - y) / .05) + 1; c |= {(round((x + (X - x) * k / n) * 10), round((y + (Y - y) * k / n) * 10)) for k in range(n + 1)}
        x, y = X, Y
    return c
geo = lambda s: [l for l in s.splitlines() if not re.match(r'%T|G04|;', l)]
z = zipfile.ZipFile('rev5/fab/Rev5_JLCPCB_Gerbers.zip')
for i in z.namelist():
    n = os.path.basename(i)
    if n.endswith('.gbrjob'): continue
    a, b = z.read(i).decode(), open(os.path.join(T, n), encoding='utf-8').read(); same = geo(a) == geo(b) or ('Silk' in n and lines(a) == lines(b))
    print('%-34s %s' % (n, 'same as the board' if same else 'DIFFERENT')); bad += [] if same else [n]
b = pcbnew.LoadBoard(PCB); cl = {str(n): i.GetNetClassName() for n, i in b.GetNetsByName().items() if str(n)}
logic = [n for n, c in cl.items() if c.startswith('LOGIC')]; print('nets on the FPGA side: %d, other classes: %d, without a class: %d' % (len(logic), len(set(cl.values())) - 1, sum(c.startswith('Default') for c in cl.values())))
if len(logic) < 25 or any(c.startswith('Default') for c in cl.values()): bad.append('net classes are missing, so the 8 mm isolation rule checks nothing')
F = {f.GetReference(): f for f in b.GetFootprints()}; body = {}
for r in ('Q1', 'Q2', 'Q3', 'Q4', 'D20'):   # bodies under the board, largest size from the datasheets, from the screw hole
    h = [p for p in F[r].Pads() if p.GetNumber() == ''][0].GetPosition(); x, y = h.x / 1e6, h.y / 1e6
    body[r] = (x - 13.2, y - 5.3, x + 3.3, y + 5.3) if r == 'D20' else (x - 8.07, y - 15.6, x + 8.07, y + 6.2)
for f in F.values():
    for p in f.Pads():
        if p.GetDrillSize().x and f.GetReference() not in body:
            x, y = p.GetPosition().x / 1e6, p.GetPosition().y / 1e6
            for k, (l, t, r, d) in body.items():
                g = max(l - x, x - r, t - y, y - d) - p.GetSize().x / 2e6
                if g < 0: bad.append('pin %s.%s sits over the body of %s' % (f.GetReference(), p.GetNumber(), k))
for (k, p), (l, q) in itertools.combinations(body.items(), 2):
    g = max(p[0] - q[2], q[0] - p[2], p[1] - q[3], q[1] - p[3])
    if g < 3: print('gap between %s and %s: %.1f mm' % (k, l, g))
    if g < 0: bad.append('%s and %s overlap' % (k, l))
print('screw holes:', ', '.join('%s %.1f mm' % (r, p.GetDrillSize().x / 1e6) for r in body for p in F[r].Pads() if p.GetNumber() == ''))
e = b.GetBoardEdgesBoundingBox(); print('board about %.1f x %.1f mm, %d layers, %.1f mm thick' % (e.GetWidth() / 1e6, e.GetHeight() / 1e6, b.GetCopperLayerCount(), b.GetDesignSettings().GetBoardThickness() / 1e6))
print('PROBLEMS: %s' % bad if bad else 'ALL GOOD')
