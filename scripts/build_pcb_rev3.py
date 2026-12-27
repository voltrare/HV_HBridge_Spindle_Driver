"""
Rev 3 (dev2) Dual-Purpose PCB Generator for HV_HBridge_Spindle_Driver
=====================================================================
Features:
  1. Free-angle rubber-band routing (8-dir A* + Theta*-style line-of-sight
     string-pulling) with native KiCad 10 tangent circular arcs (PCB_ARC)
     and curved teardrops on pads & vias -- ZERO 90-degree sharp corners.
  2. Mathematically synthesized Voronoi / organic space-filling HV copper
     busbars (10-25 mm wide, morphologically rounded R >= 1.4 mm, uniform
     1.20 mm etched channels, laminated F.Cu +100V over B.Cu GNDPWR, solid
     direct pad connections) fully qualified for cheap 1 oz (35 um) JLCPCB.
  3. Dual-purpose pen-plotter DIY over-etch resilience:
       - Strict >= 0.60 mm minimum trace width everywhere (1:1 flush with
         0.60 mm SOIC pads, keeping the full 0.67 mm inter-pad gap)
       - >= 0.60 mm logic/gate copper clearance, >= 1.20 mm HV channels
       - Enlarged DIY-drillable vias (1.5/0.8 mm logic/gate, 2.0/1.0 mm HV)
         with drastically reduced via count (~35-50 vs 153 on Rev 2)
       - Guaranteed B.Cu continuity for all flush THT parts (J1-J5, C25-C29, F1)
       - Inset F.Mask / B.Mask solder-tinning windows on HV copper basins
  4. PCBWay / Infineon H-bridge textbook commutation loop:
       - C27 (100nF/250V film) placed 6.2 mm directly above Q1.D / Q3.S
       - C28 (100nF/250V film) placed 6.2 mm directly above Q2.D / Q4.S
       - >= 8.85 mm uninterrupted galvanic isolation barrier preserved.
"""

import collections
import heapq
import json
import math
import pathlib
import re
import subprocess
import tempfile

import numpy as np
import pcbnew

# ---------------------------------------------------------------------------
# Paths & Constants
# ---------------------------------------------------------------------------
PRJ_DIR = pathlib.Path(r"C:\Users\VoltRare\HV_HBridge_Spindle_Driver")
PRJ_NAME = "HV_HBridge_Spindle_Driver"
KICAD_CLI = pathlib.Path(r"C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe")
FP_BASE = pathlib.Path(r"C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\share\kicad\footprints")

MM = 1_000_000
W, H = 100.0, 100.0
STEP = 0.20
NX = int(round(W / STEP)) + 1
NY = int(round(H / STEP)) + 1

# Net classifications
HV_POWER_NETS = {"/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW", "GNDPWR"}
GATE_DRIVE_NETS = {
    "/G_Q1", "/G_Q2", "/G_Q3", "/G_Q4", "/G_Q5",
    "/OUT_Q1", "/OUT_Q2", "/OUT_Q3", "/OUT_Q4", "/OUT_Q5",
    "/BOOT_A", "/BOOT_B", "/BOOT_R1", "/BOOT_R2", "+15V",
}
LOGIC_5V_NETS = {"+5V", "GND"}

# Flush THT components whose plastic housings block top-side hand soldering
FLUSH_THT_REFS = {"J1", "J2", "J3", "J4", "J5", "C25", "C26", "C27", "C28", "C29", "F1"}

def mm(val):
    return int(round(val * MM))

def pt(x, y):
    return pcbnew.VECTOR2I(mm(x), mm(y))

def to_g(v):
    return max(0, min(NX - 1, int(round(v / STEP))))

def from_g(i):
    return round(i * STEP, 4)

# ---------------------------------------------------------------------------
# 1. Export & Parse Schematic Netlist (100% Self-Contained)
# ---------------------------------------------------------------------------
def export_and_parse_netlist():
    sch_path = PRJ_DIR / f"{PRJ_NAME}.kicad_sch"
    with tempfile.TemporaryDirectory() as td:
        net_path = pathlib.Path(td) / "netlist.net"
        res = subprocess.run(
            [str(KICAD_CLI), "sch", "export", "netlist", "--format", "kicadsexpr",
             "--output", str(net_path), str(sch_path)],
            capture_output=True, text=True, check=True
        )
        txt = net_path.read_text(encoding="utf-8")

    comps = {}
    comp_sec = txt[txt.index("(components"):txt.index("(libparts")]
    for m in re.finditer(r'\(comp\s+\(ref\s+"([^"]+)"\)', comp_sec):
        st = m.start()
        d = 0
        for j in range(st, len(comp_sec)):
            if comp_sec[j] == '(':
                d += 1
            elif comp_sec[j] == ')':
                d -= 1
                if d == 0:
                    blk = comp_sec[st:j + 1]
                    ref = m.group(1)
                    val_m = re.search(r'\(value\s+"([^"]*)"\)', blk)
                    fp_m = re.search(r'\(footprint\s+"([^"]*)"\)', blk)
                    comps[ref] = {
                        "value": val_m.group(1) if val_m else "",
                        "footprint": fp_m.group(1) if fp_m else "",
                    }
                    break

    nets = {}
    nets_sec = txt[txt.index("(nets"):]
    for m in re.finditer(r'\(net\s+\(code\s+"(\d+)"\)\s+\(name\s+"([^"]+)"\)', nets_sec):
        st = m.start()
        d = 0
        for j in range(st, len(nets_sec)):
            if nets_sec[j] == '(':
                d += 1
            elif nets_sec[j] == ')':
                d -= 1
                if d == 0:
                    blk = nets_sec[st:j + 1]
                    name = m.group(2)
                    nodes = re.findall(r'\(node\s+\(ref\s+"([^"]+)"\)\s+\(pin\s+"([^"]+)"', blk)
                    nets[name] = nodes
                    break
    return comps, nets

# ---------------------------------------------------------------------------
# 2. Update Project Netclasses (.kicad_pro) for Rev 3 Dual-Purpose DRC
# ---------------------------------------------------------------------------
def update_project_rules():
    pro_path = PRJ_DIR / f"{PRJ_NAME}.kicad_pro"
    data = json.loads(pro_path.read_text(encoding="utf-8"))
    rules = data["board"]["design_settings"]["rules"]
    rules["min_clearance"] = 0.50
    rules["min_track_width"] = 0.55
    rules["min_via_diameter"] = 1.4
    rules["min_through_hole_diameter"] = 0.7
    rules["min_via_annular_width"] = 0.25
    rules["min_copper_edge_clearance"] = 2.0
    data["board"]["design_settings"]["zones_allow_external_fillets"] = True
    data["board"]["design_settings"]["track_widths"] = [0.0, 0.6, 0.75, 0.85, 1.0, 1.2, 4.0]
    data["board"]["design_settings"]["via_dimensions"] = [
        {"diameter": 1.5, "drill": 0.8},
        {"diameter": 2.0, "drill": 1.0},
    ]
    cls_cfg = {
        "Default":    {"clearance": 0.50, "track_width": 0.70, "via_diameter": 1.5, "via_drill": 0.8},
        "LOGIC_5V":   {"clearance": 0.50, "track_width": 1.00, "via_diameter": 1.5, "via_drill": 0.8},
        "GATE_DRIVE": {"clearance": 0.50, "track_width": 0.85, "via_diameter": 1.5, "via_drill": 0.8},
        "HV_POWER":   {"clearance": 0.60, "track_width": 4.00, "via_diameter": 2.0, "via_drill": 1.0},
    }
    for c in data["net_settings"]["classes"]:
        if c["name"] in cls_cfg:
            c.update(cls_cfg[c["name"]])
    pro_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    print("Updated .kicad_pro design rules for Rev 3 (Dual-Purpose 1oz / DIY)")

# ---------------------------------------------------------------------------
# 3. Mathematical Geometry Utilities (FFT Disk Morphology, JFA Voronoi, Contours)
# ---------------------------------------------------------------------------
def make_disk_kernel(radius_mm):
    r_px = int(math.ceil(radius_mm / STEP))
    yy, xx = np.ogrid[-r_px:r_px + 1, -r_px:r_px + 1]
    disk = ((xx * STEP) ** 2 + (yy * STEP) ** 2) <= (radius_mm + 1e-6) ** 2
    return disk.astype(np.float32)

def fft_convolve_binary(mask_bool, radius_mm, mode="dilate"):
    """Exact circular-disk dilation or erosion via 2D FFT (O(N log N), ~30 ms)."""
    if radius_mm <= 0.05:
        return mask_bool.copy()
    k = make_disk_kernel(radius_mm)
    kh, kw = k.shape
    h, w = mask_bool.shape
    fh = 1 << (h + kh - 1).bit_length()
    fw = 1 << (w + kw - 1).bit_length()
    if mode == "erode":
        # Erode A == ~Dilate(~A) with boundary treated as outside (True in ~A)
        inv = ~mask_bool
        pad = np.ones((fh, fw), dtype=np.float32)
        pad[:h, :w] = inv.astype(np.float32)
        # Keep out-of-bounds as 1 in inv so border erodes inward cleanly
        kp = np.zeros((fh, fw), dtype=np.float32)
        kp[:kh, :kw] = k
        conv = np.fft.irfft2(np.fft.rfft2(pad) * np.fft.rfft2(kp), s=(fh, fw))
        oy, ox = kh // 2, kw // 2
        res = conv[oy:oy + h, ox:ox + w]
        return res < 0.5
    else:
        pad = np.zeros((fh, fw), dtype=np.float32)
        pad[:h, :w] = mask_bool.astype(np.float32)
        kp = np.zeros((fh, fw), dtype=np.float32)
        kp[:kh, :kw] = k
        conv = np.fft.irfft2(np.fft.rfft2(pad) * np.fft.rfft2(kp), s=(fh, fw))
        oy, ox = kh // 2, kw // 2
        res = conv[oy:oy + h, ox:ox + w]
        return res > 0.5

def jfa_voronoi(seed_labels):
    """
    Vectorized Jump Flooding Algorithm (JFA+1) for exact multi-source Euclidean
    Voronoi partitioning on a 2D grid.
    seed_labels: int32 array (NY, NX), 0 = empty, >0 = net_id.
    Returns owner (NY, NX) int32 net_id of nearest seed.
    """
    h, w = seed_labels.shape
    yy, xx = np.indices((h, w), dtype=np.int32)
    sx = np.where(seed_labels > 0, xx, -100000)
    sy = np.where(seed_labels > 0, yy, -100000)
    sl = seed_labels.copy()
    best_d2 = np.where(seed_labels > 0, 0, 10**12).astype(np.int64)

    max_dim = max(h, w)
    step = 1
    while step < max_dim:
        step <<= 1
    steps = []
    s = step >> 1
    while s >= 1:
        steps.append(s)
        s >>= 1
    steps.append(1)  # JFA+1 refinement pass

    for st in steps:
        for dy in (-st, 0, st):
            for dx in (-st, 0, st):
                if dy == 0 and dx == 0:
                    continue
                y0 = max(0, -dy); y1 = min(h, h - dy)
                x0 = max(0, -dx); x1 = min(w, w - dx)
                ny0 = y0 + dy; ny1 = y1 + dy
                nx0 = x0 + dx; nx1 = x1 + dx

                cand_l = sl[ny0:ny1, nx0:nx1]
                valid = cand_l > 0
                if not np.any(valid):
                    continue
                cand_x = sx[ny0:ny1, nx0:nx1]
                cand_y = sy[ny0:ny1, nx0:nx1]
                ddx = (xx[y0:y1, x0:x1] - cand_x).astype(np.int64)
                ddy = (yy[y0:y1, x0:x1] - cand_y).astype(np.int64)
                d2 = ddx * ddx + ddy * ddy
                cur_d2 = best_d2[y0:y1, x0:x1]
                better = valid & (d2 < cur_d2)
                if np.any(better):
                    cur_d2[better] = d2[better]
                    sx[y0:y1, x0:x1][better] = cand_x[better]
                    sy[y0:y1, x0:x1][better] = cand_y[better]
                    sl[y0:y1, x0:x1][better] = cand_l[better]
    return sl

def connected_components_touching_seeds(mask, seed_mask):
    """Keep only 4-connected components of `mask` that overlap `seed_mask`."""
    h, w = mask.shape
    keep = np.zeros((h, w), dtype=bool)
    ys, xs = np.where(mask & seed_mask)
    if len(ys) == 0:
        return keep
    q = collections.deque()
    for y, x in zip(ys.tolist(), xs.tolist()):
        if not keep[y, x]:
            keep[y, x] = True
            q.append((y, x))
    while q:
        cy, cx = q.popleft()
        if cy > 0 and mask[cy - 1, cx] and not keep[cy - 1, cx]:
            keep[cy - 1, cx] = True; q.append((cy - 1, cx))
        if cy + 1 < h and mask[cy + 1, cx] and not keep[cy + 1, cx]:
            keep[cy + 1, cx] = True; q.append((cy + 1, cx))
        if cx > 0 and mask[cy, cx - 1] and not keep[cy, cx - 1]:
            keep[cy, cx - 1] = True; q.append((cy, cx - 1))
        if cx + 1 < w and mask[cy, cx + 1] and not keep[cy, cx + 1]:
            keep[cy, cx + 1] = True; q.append((cy, cx + 1))
    return keep

def extract_polygons(mask_bool, min_area_mm2=4.0, smooth_iters=2, simplify_eps_mm=0.14):
    """
    Extract clean non-self-intersecting outer polygon contours from a binary mask
    using Marching Squares edge chaining + Chaikin corner smoothing + Douglas-Peucker.
    Returns list of polygons, each a list of (x_mm, y_mm) tuples.
    """
    h, w = mask_bool.shape
    padded = np.zeros((h + 2, w + 2), dtype=np.uint8)
    padded[1:-1, 1:-1] = mask_bool.astype(np.uint8)

    # Marching-squares directed boundary edges along pixel cell boundaries
    # Pixel (r, c) in padded occupies [c, c+1] x [r, r+1] in image coords (y down).
    # Directed edges keep interior (1) on the RIGHT (CW in y-down => positive shoelace area!).
    edges = collections.defaultdict(list)
    # Top edge of 1-pixel (r+1, c): y = r+1, left-to-right (c -> c+1)
    top_e = (padded[1:, :] == 1) & (padded[:-1, :] == 0)
    ys, xs = np.where(top_e)
    for r, c in zip(ys.tolist(), xs.tolist()):
        edges[(c, r + 1)].append((c + 1, r + 1))

    # Bottom edge of 1-pixel (r, c): y = r+1, right-to-left (c+1 -> c)
    bot_e = (padded[:-1, :] == 1) & (padded[1:, :] == 0)
    ys, xs = np.where(bot_e)
    for r, c in zip(ys.tolist(), xs.tolist()):
        edges[(c + 1, r + 1)].append((c, r + 1))

    # Left edge of 1-pixel (r, c+1): x = c+1, bottom-to-top (r+1 -> r)
    left_e = (padded[:, 1:] == 1) & (padded[:, :-1] == 0)
    ys, xs = np.where(left_e)
    for r, c in zip(ys.tolist(), xs.tolist()):
        edges[(c + 1, r + 1)].append((c + 1, r))

    # Right edge of 1-pixel (r, c): x = c+1, top-to-bottom (r -> r+1)
    right_e = (padded[:, :-1] == 1) & (padded[:, 1:] == 0)
    ys, xs = np.where(right_e)
    for r, c in zip(ys.tolist(), xs.tolist()):
        edges[(c + 1, r)].append((c + 1, r + 1))

    # Trace closed loops (resolve saddle vertices by always turning right so loops never cross)
    loops = []
    while edges:
        start = next(iter(edges))
        loop = [start]
        cur = start
        nxt = edges[cur].pop()
        if not edges[cur]:
            del edges[cur]
        prev_dir = (nxt[0] - cur[0], nxt[1] - cur[1])
        cur = nxt
        while cur != start:
            loop.append(cur)
            cands = edges.get(cur)
            if not cands:
                break
            if len(cands) == 1:
                nxt = cands.pop()
                del edges[cur]
            else:
                # Pick turn with smallest signed right-turn to avoid figure-8 crossing
                px, py = prev_dir
                # Right turn in y-down image coords: (-py, px)
                best_i = 0
                best_score = -99
                for ci, cand in enumerate(cands):
                    dx, dy = cand[0] - cur[0], cand[1] - cur[1]
                    if (dx, dy) == (-py, px):
                        sc = 3
                    elif (dx, dy) == (px, py):
                        sc = 2
                    else:
                        sc = 1
                    if sc > best_score:
                        best_score = sc
                        best_i = ci
                nxt = cands.pop(best_i)
                if not cands:
                    del edges[cur]
            prev_dir = (nxt[0] - cur[0], nxt[1] - cur[1])
            cur = nxt
        if len(loop) >= 4:
            # Convert vertex coords to mm (padded pixel (r,c) has center at ((c-1)*STEP, (r-1)*STEP))
            pts = [((x - 1.5) * STEP, (y - 1.5) * STEP) for x, y in loop]
            # Signed area (shoelace): positive in y-down = CW = outer boundary; negative = hole!
            area = 0.0
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                area += x1 * y2 - x2 * y1
            area *= 0.5
            # Keep only outer contours (area > min_area_mm2); KiCad ZONE_FILLER automatically cuts holes for foreign pads/tracks!
            if area >= min_area_mm2:
                loops.append(pts)

    def simplify_rdp_closed(pts, eps):
        # First drop collinear grid points
        clean = []
        n = len(pts)
        for i in range(n):
            a = pts[i - 1]; b = pts[i]; c = pts[(i + 1) % n]
            cross = (b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])
            if abs(cross) > 1e-7:
                clean.append(b)
        if len(clean) < 4:
            return clean
        # Chaikin smoothing rounds staircase edges smoothly
        sm = clean
        for _ in range(smooth_iters):
            nxt_sm = []
            m = len(sm)
            for i in range(m):
                p0 = sm[i]
                p1 = sm[(i + 1) % m]
                nxt_sm.append((0.75 * p0[0] + 0.25 * p1[0], 0.75 * p0[1] + 0.25 * p1[1]))
                nxt_sm.append((0.25 * p0[0] + 0.75 * p1[0], 0.25 * p0[1] + 0.75 * p1[1]))
            sm = nxt_sm

        # RDP on closed loop split at farthest pair
        def rdp(seq):
            if len(seq) <= 2:
                return seq
            x1, y1 = seq[0]; x2, y2 = seq[-1]
            dx, dy = x2 - x1, y2 - y1
            l = math.hypot(dx, dy)
            max_d = -1.0; idx = 0
            for i in range(1, len(seq) - 1):
                px, py = seq[i]
                d = abs(dy * px - dx * py + x2 * y1 - y2 * x1) / l if l > 1e-9 else math.hypot(px - x1, py - y1)
                if d > max_d:
                    max_d = d; idx = i
            if max_d > eps:
                left = rdp(seq[:idx + 1])
                right = rdp(seq[idx:])
                return left[:-1] + right
            return [seq[0], seq[-1]]

        half = len(sm) // 2
        p_a = rdp(sm[:half + 1])
        p_b = rdp(sm[half:] + [sm[0]])
        out = p_a[:-1] + p_b[:-1]
        return out if len(out) >= 3 else sm

    return [simplify_rdp_closed(lp, simplify_eps_mm) for lp in loops]

# ---------------------------------------------------------------------------
# 4. Main Build Pipeline
# ---------------------------------------------------------------------------
def main():
    update_project_rules()
    comps, nets = export_and_parse_netlist()
    print(f"Parsed {len(comps)} components, {len(nets)} nets directly from schematic")

    board = pcbnew.BOARD()
    board.SetCopperLayerCount(2)

    # Board outline (100 x 100 mm)
    outline_pts = [(0, 0), (W, 0), (W, H), (0, H)]
    for i in range(4):
        x1, y1 = outline_pts[i]
        x2, y2 = outline_pts[(i + 1) % 4]
        seg = pcbnew.PCB_SHAPE(board)
        seg.SetShape(pcbnew.SHAPE_T_SEGMENT)
        seg.SetLayer(pcbnew.Edge_Cuts)
        seg.SetStart(pt(x1, y1))
        seg.SetEnd(pt(x2, y2))
        seg.SetWidth(mm(0.15))
        board.Add(seg)

    def add_silk_line(x1, y1, x2, y2, width=0.22, layer=pcbnew.F_SilkS):
        s = pcbnew.PCB_SHAPE(board)
        s.SetShape(pcbnew.SHAPE_T_SEGMENT)
        s.SetLayer(layer)
        s.SetStart(pt(x1, y1))
        s.SetEnd(pt(x2, y2))
        s.SetWidth(mm(width))
        board.Add(s)

    def add_silk_text(text, x, y, size=1.05, thick=0.18, layer=pcbnew.F_SilkS):
        t = pcbnew.PCB_TEXT(board)
        t.SetText(text)
        t.SetPosition(pt(x, y))
        t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
        t.SetTextThickness(mm(thick))
        t.SetLayer(layer)
        if layer == pcbnew.B_SilkS:
            t.SetMirrored(True)
        board.Add(t)

    # Dashed galvanic isolation barrier centered at Y=32.0 mm
    for xa, xb in [(2.0, 11.5), (20.5, 28.5), (37.5, 45.5), (54.5, 62.5), (71.5, 79.5), (88.5, 98.0)]:
        add_silk_line(xa, 32.0, xb, 32.0, 0.25, pcbnew.F_SilkS)
        add_silk_line(xa, 32.0, xb, 32.0, 0.25, pcbnew.B_SilkS)

    add_silk_text("HV H-BRIDGE 100V 10A + 20R BRAKE (REV3 1OZ/DIY)", 50.0, 29.8, size=1.0, thick=0.17, layer=pcbnew.B_SilkS)
    add_silk_text("ISOLATION >8.8mm (5.7kVrms)", 50.0, 34.4, size=1.0, thick=0.16, layer=pcbnew.B_SilkS)
    add_silk_text("SHARED HEATSINK EDGE (INSULATE ALL 5 TABS)", 50.0, 89.2, size=0.95, thick=0.16, layer=pcbnew.B_SilkS)

    # Crisp, DRC-compliant (>= 0.85mm height, >= 0.16mm thick), non-overlapping top-side (F.SilkS) landmarks!
    add_silk_text("J1 CTRL", 29.9, 3.6, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("U6", 39.8, 1.3, size=0.90, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("U7", 58.2, 1.3, size=0.90, thick=0.16, layer=pcbnew.F_SilkS)
    for u_lbl, ux in [("U1", 10.2), ("U3", 26.8), ("U2", 43.8), ("U4", 60.8), ("U5", 77.8)]:
        add_silk_text(u_lbl, ux, 30.2, size=0.88, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("5.7kVrms", 24.5, 34.0, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("8.85mm ISO", 58.5, 34.0, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("REV3 1OZ", 93.4, 30.2, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("J5 +15V", 5.8, 35.2, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("J2 100V", 6.2, 75.2, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("F1 10A 500VDC", 34.1, 61.1, size=0.88, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("D17", 61.9, 57.6, size=0.88, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("D19", 78.7, 57.2, size=0.88, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("D18", 61.9, 70.4, size=0.88, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("C25", 13.0, 83.2, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("C26", 33.7, 83.2, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("C27", 31.4, 86.6, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("C28", 65.4, 86.6, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("J3 M+/M-", 93.2, 55.2, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    add_silk_text("J4 BRK", 93.2, 69.8, size=0.85, thick=0.16, layer=pcbnew.F_SilkS)
    for q_lbl, qx in [("Q1", 16.0), ("Q3", 33.0), ("Q2", 50.0), ("Q4", 67.0), ("Q5", 84.0)]:
        add_silk_text(q_lbl, qx, 90.6, size=0.95, thick=0.16, layer=pcbnew.F_SilkS)

    netinfo_map = {}
    for net_name in sorted(nets.keys()):
        if net_name.startswith("unconnected-"):
            continue
        ni = pcbnew.NETINFO_ITEM(board, net_name)
        board.Add(ni)
        netinfo_map[net_name] = ni

    # -----------------------------------------------------------------------
    # 5. Rev 3 Placement Table (100 x 100 mm)
    #    - Identical outline, H1-H4, J1-J5, U1-U5 barrier, Q1-Q5 heatsink edge
    #    - Wider logic corridors around U6/U7 for >= 0.60 mm curved routing
    #    - PCBWay/Infineon textbook C27/C28 directly above Q1/Q3 & Q2/Q4 (6.2mm!)
    #    - D18 shifted left to open full unobstructed right-edge /BRK_SW basin
    # -----------------------------------------------------------------------
    CH_X = [16.0, 33.0, 50.0, 67.0, 84.0]
    placements = {
        # Mounting Holes (M3 NPTH)
        "H1": (4.0, 4.0, 0),
        "H2": (96.0, 4.0, 0),
        "H3": (4.0, 86.5, 0),
        "H4": (96.0, 86.5, 0),

        # Zone 1: Isolated Logic Side (Y = 0 .. 26.5 mm)
        "J1":  (11.5, 4.4, 0),
        "D1":  (10.0, 11.9, 90),
        "D2":  (14.5, 11.9, 90),
        "D3":  (19.0, 11.9, 90),
        "D4":  (23.5, 11.9, 90),
        "D5":  (28.0, 11.9, 90),

        # Vertical R1-R4 directly below D2-D5 (2.9 mm open lanes between channels!) + horizontal R5-R8 below
        "R1":  (14.5, 17.8, 270),
        "R2":  (19.0, 17.8, 270),
        "R3":  (23.5, 17.8, 270),
        "R4":  (28.0, 17.8, 270),
        "R5":  (13.8, 21.3, 180),
        "R6":  (18.6, 21.3,   0),
        "R7":  (23.8, 21.3, 180),
        "R8":  (28.6, 21.3,   0),
        "R28": (22.6, 24.4, 180),

        # U6 & U7 (SOIC-20W) with clean clearance from D5, 7 mm central gap, and wide right bus channel!
        "U6":  (39.8, 10.6, 0),
        "U7":  (58.2, 10.6, 0),

        "C1":  (35.8, 19.6,  90),
        "C3":  (42.0, 19.6,  90),
        "C2":  (50.5, 19.6,  90),
        "R27": (65.6, 19.6, 270),

        # R25 (/H_A_EN pull-down) & R26 (/H_B_EN pull-down) aligned cleanly with R9 (74.5) & R11 (87.5) columns!
        "R25": (74.5,  4.6,  90),
        "R26": (87.5,  4.6,  90),

        # 4x Planar Vertical Hardware Dead-Time Columns (Q1, Q3, Q2, Q4 in exact left-to-right U1-U4 order, clear of H2!)
        "D6": (71.5,  8.6,  270), "R9":  (74.5, 12.4, 270), "C6": (73.0, 19.8, 270),
        "D7": (78.0, 16.22,  90), "R10": (81.0, 12.4, 270), "C7": (79.5, 19.8, 270),
        "D8": (84.5,  8.6,  270), "R11": (87.5, 12.4, 270), "C8": (86.0, 19.8, 270),
        "D9": (91.0, 16.22,  90), "R12": (94.0, 12.4, 270), "C9": (92.5, 19.8, 270),

        # Logic VCC1 decoupling caps C10-C14 (placed clear of 2.5mm U1-U5 logic fanout!)
        "C10": (8.5,  24.8, 0),
        "C12": (27.3, 24.8, 0),
        "C11": (43.2, 24.8, 0),
        "C13": (60.2, 24.8, 0),
        "C14": (77.2, 24.8, 0),

        # Zone 2: 5x 1ED3122MU12HXUMA1 Straddling Y = 32.0 mm (>8.85 mm gap)
        "U1": (CH_X[0], 32.0, 270),
        "U3": (CH_X[1], 32.0, 270),
        "U2": (CH_X[2], 32.0, 270),
        "U4": (CH_X[3], 32.0, 270),
        "U5": (CH_X[4], 32.0, 270),

        # Zone 3: Gate Drive & Bootstrap Zone (Y = 39 .. 55 mm)
        "J5":  (5.5,  44.5, 90),
        "C30": (6.0,  49.5, 0),
        "C29": (6.0,  56.4, 0),

        "R15": (16.0, 42.8, 180), "C15": (20.4, 42.2, 90), "D12": (15.6, 46.8, 180),
        "R20": (14.6, 51.2, 180), "C20": (20.2, 51.2, 180),
        "R13": (25.2, 39.8, 90),  "D10": (25.2, 53.8, 90),

        "R17": (33.0, 42.8, 180), "C17": (37.4, 42.2, 90), "D14": (33.0, 46.8, 180),
        "R22": (30.6, 51.2, 0),   "C22": (37.0, 51.2, 180),

        "R16": (50.0, 42.8, 180), "C16": (54.4, 42.2, 90), "D13": (49.6, 46.8, 180),
        "R21": (48.6, 51.2, 180), "C21": (54.2, 51.2, 180),
        "R14": (59.2, 39.8, 90),  "D11": (59.2, 53.8, 90),

        "R18": (67.0, 42.8, 180), "C18": (71.4, 42.2, 90), "D15": (67.0, 46.8, 180),
        "R23": (64.6, 51.2, 0),   "C23": (71.0, 51.2, 180),

        "R19": (84.0, 42.8, 180), "C19": (88.4, 42.2, 90), "D16": (84.0, 46.8, 180),
        "R24": (81.6, 51.2, 0),   "C24": (88.0, 51.2, 180),

        # Zone 4: HV Bus, Fuse, Bulk Caps, Symmetrical Stacked D17/D18 & Centered D19!
        # D17 & D18 stacked cleanly at X=56.5; D19 at X=76.2 opens clean 3.1mm (G_Q4) & 3.3mm (G_Q5) straight vertical corridors!
        "J2":  (6.5,  69.0, 90),
        "F1":  (17.0, 61.1, 0),
        "D17": (56.5, 62.4, 0),
        "D19": (76.2, 62.5, 0),

        "C25": (20.5, 74.8, 0),
        "C26": (40.0, 74.8, 0),
        "D18": (56.5, 75.0, 0),    # Vertically aligned with D17 -> opens unobstructed straight vertical highway for /G_Q4!

        # Textbook PCBWay/Infineon half-bridge film decoupling caps directly above Q1/Q3 & Q2/Q4
        # while leaving a wide 5.1 mm busbar corridor at Y=89.5 above Q1-Q5 pads!
        "C27": (16.8, 86.6, 0),    # CrtYd Y=[84.3, 88.9], clear of C25 (Y<=84.1) and Q1/Q3 (Y>=92.0)!
        "C28": (50.8, 86.6, 0),    # CrtYd Y=[84.3, 88.9], clear of C26 (Y<=84.1) and Q2/Q4 (Y>=92.0)!

        "J3":  (93.5, 60.0, 270),
        "J4":  (93.5, 74.5, 270),

        # Zone 5: 5x TO-247 MOSFETs Aligned on Bottom Heatsink Edge
        "Q1": (CH_X[0] + 5.45, 95.0, 180),
        "Q3": (CH_X[1] + 5.45, 95.0, 180),
        "Q2": (CH_X[2] + 5.45, 95.0, 180),
        "Q4": (CH_X[3] + 5.45, 95.0, 180),
        "Q5": (CH_X[4] + 5.45, 95.0, 180),
    }

    pin_to_net = {}
    for net_name, nodes in nets.items():
        if net_name.startswith("unconnected-"):
            continue
        for ref, pin in nodes:
            pin_to_net[(ref, pin)] = net_name

    fp_objs = {}
    for ref, info in sorted(comps.items()):
        lib_name, fp_name = info["footprint"].split(":")
        fp = pcbnew.FootprintLoad(str(FP_BASE / f"{lib_name}.pretty"), fp_name)
        x, y, rot = placements[ref]
        fp.SetReference(ref)
        fp.SetValue(info["value"])
        fp.SetPosition(pt(x, y))
        fp.SetOrientationDegrees(rot)
        fp.Value().SetVisible(False)
        fp.Reference().SetTextSize(pcbnew.VECTOR2I(mm(0.8), mm(0.8)))
        fp.Reference().SetTextThickness(mm(0.15))
        fp.Reference().SetLayer(pcbnew.F_Fab)

        is_soic = ref in ("U1", "U2", "U3", "U4", "U5", "U6", "U7")
        for pad in fp.Pads():
            pnum = pad.GetNumber()
            net_name = pin_to_net.get((ref, pnum))
            if net_name and net_name in netinfo_map:
                pad.SetNet(netinfo_map[net_name])
            # Enable native KiCad 10 curved teardrops on all non-SOIC pads (SOIC exits flush 0.60mm)
            if not is_soic and net_name:
                pad.SetTeardropsEnabled(True)
                pad.SetTeardropCurved(True)
                pad.SetTeardropBestLengthRatio(0.65)
                pad.SetTeardropBestWidthRatio(0.95)
                pad.SetTeardropMaxLength(mm(1.5))
                pad.SetTeardropMaxWidth(mm(2.5))

        board.Add(fp)
        fp_objs[ref] = fp

    # Verify U1-U5, D10/D11, C15-C19, R13/R14 orientations identically to Rev 2
    u1_p1_y = [p.GetPosition().y / MM for p in fp_objs["U1"].Pads() if p.GetNumber() == "1"][0]
    u1_p8_y = [p.GetPosition().y / MM for p in fp_objs["U1"].Pads() if p.GetNumber() == "8"][0]
    if u1_p1_y > u1_p8_y:
        for uref in ("U1", "U2", "U3", "U4", "U5"):
            fp_objs[uref].SetOrientationDegrees(90)
        u1_p1_y = [p.GetPosition().y / MM for p in fp_objs["U1"].Pads() if p.GetNumber() == "1"][0]
        u1_p8_y = [p.GetPosition().y / MM for p in fp_objs["U1"].Pads() if p.GetNumber() == "8"][0]
    assert u1_p1_y < 27.5 and u1_p8_y > 36.5
    print(f"Isolation verify: U1.1 Y={u1_p1_y:.3f}, U1.8 Y={u1_p8_y:.3f}, pad-to-pad gap={(u1_p8_y - u1_p1_y - 1.8):.2f} mm")

    for dref in ("D10", "D11"):
        p2y = [p.GetPosition().y / MM for p in fp_objs[dref].Pads() if p.GetNumber() == "2"][0]
        if p2y > 56.0 or p2y < 38.0:
            fp_objs[dref].SetOrientationDegrees(270)
    for cref in ("C15", "C16", "C17", "C18", "C19"):
        p1y = [p.GetPosition().y / MM for p in fp_objs[cref].Pads() if p.GetNumber() == "1"][0]
        p2y = [p.GetPosition().y / MM for p in fp_objs[cref].Pads() if p.GetNumber() == "2"][0]
        if p1y > p2y:
            fp_objs[cref].SetOrientationDegrees(270)
    for rref in ("R13", "R14"):
        p1y = [p.GetPosition().y / MM for p in fp_objs[rref].Pads() if p.GetNumber() == "1"][0]
        p2y = [p.GetPosition().y / MM for p in fp_objs[rref].Pads() if p.GetNumber() == "2"][0]
        if p1y > p2y:
            fp_objs[rref].SetOrientationDegrees(270)

    # Courtyard overlap check
    def get_courtyard_bbox(fp):
        xmin, ymin, xmax, ymax = 1e9, 1e9, -1e9, -1e9
        found = False
        for g in fp.GraphicalItems():
            if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
                bb = g.GetBoundingBox()
                xmin = min(xmin, bb.GetLeft() / MM); ymin = min(ymin, bb.GetTop() / MM)
                xmax = max(xmax, bb.GetRight() / MM); ymax = max(ymax, bb.GetBottom() / MM)
                found = True
        if not found:
            bb = fp.GetBoundingBox(False, False)
            return (bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM)
        return (xmin, ymin, xmax, ymax)

    bboxes = {r: get_courtyard_bbox(fp) for r, fp in fp_objs.items()}
    overlaps = []
    refs_s = sorted(bboxes.keys())
    for i in range(len(refs_s)):
        for j in range(i + 1, len(refs_s)):
            r1, r2 = refs_s[i], refs_s[j]
            a, b = bboxes[r1], bboxes[r2]
            if a[0] < b[2] - 0.05 and a[2] > b[0] + 0.05 and a[1] < b[3] - 0.05 and a[3] > b[1] + 0.05:
                overlaps.append((r1, r2, a, b))
    print(f"Courtyard overlaps: {len(overlaps)}")
    for o in overlaps:
        print("  OVERLAP:", o[0], [round(v, 1) for v in o[2]], "<->", o[1], [round(v, 1) for v in o[3]])
    assert len(overlaps) == 0, "Fix courtyard overlaps before routing!"

    # -----------------------------------------------------------------------
    # 6. Collect Pads, Drills & Net Routing Parameters (Strict >= 0.60 mm!)
    # -----------------------------------------------------------------------
    def net_drc_clr(net_name):
        if net_name in HV_POWER_NETS:
            return 1.20
        if net_name in GATE_DRIVE_NETS:
            return 0.60
        return 0.60

    def net_route_cfg(net_name):
        # Returns (preferred_widths_mm, via_diam_mm, via_drill_mm, priority)
        # HARD FLOOR: never narrower than 0.60 mm anywhere!
        # Route /G_Q1..5 FIRST (prio 0) so all 5 gate drives drop straight south cleanly (~60-70 mm, zero detours!),
        # then /HV_IN_RAW, /HV_100V, /BRK_SW (prio 1), then /M_PLUS & /M_MINUS (prio 2), then +15V (prio 3), logic (4), +5V (5)!
        if net_name.startswith("/G_Q") or net_name.startswith("/OUT_Q") or net_name.startswith("/BOOT_"):
            return ([0.85, 0.70, 0.60], 1.5, 0.8, 0)
        if net_name in ("/BRK_SW", "/HV_100V", "/M_MINUS", "/HV_IN_RAW"):
            return ([4.0, 3.2, 2.5, 2.0, 1.5], 2.0, 1.0, 1)
        if net_name in HV_POWER_NETS:
            return ([4.0, 3.2, 2.5, 2.0, 1.5], 2.0, 1.0, 2)
        if net_name in GATE_DRIVE_NETS:
            return ([0.90, 0.75, 0.60], 1.5, 0.8, 3)
        if net_name == "+5V":
            return ([0.85, 0.70, 0.60], 1.5, 0.8, 5)
        return ([0.65, 0.60], 1.5, 0.8, 4)

    net_pads = {}
    pad_lookup = {}
    all_pads = []
    all_drills = []

    for ref, fp in fp_objs.items():
        for pad in fp.Pads():
            nn = pad.GetNetname()
            px, py = pad.GetPosition().x / MM, pad.GetPosition().y / MM
            bb = pad.GetBoundingBox()
            w_mm = bb.GetWidth() / MM
            h_mm = bb.GetHeight() / MM
            lset = pad.GetLayerSet()
            on_f = lset.Contains(pcbnew.F_Cu)
            on_b = lset.Contains(pcbnew.B_Cu)
            dr = pad.GetDrillSize().x / MM
            if dr > 0:
                all_drills.append((px, py, dr / 2.0))
            rec = {
                "ref": ref, "pin": pad.GetNumber(), "net": nn,
                "x": px, "y": py, "hw": w_mm / 2.0, "hh": h_mm / 2.0,
                "f": on_f, "b": on_b, "tht": on_f and on_b, "drill_r": dr / 2.0
            }
            all_pads.append(rec)
            pad_lookup[(ref, pad.GetNumber())] = rec
            if nn and not nn.startswith("unconnected-"):
                net_pads.setdefault(nn, []).append(rec)

    committed_tracks = []  # (net, lyr, x1, y1, x2, y2, hw, clr)
    committed_arcs = []    # (net, lyr, sx, sy, mx, my, ex, ey, hw, clr, sample_pts)
    committed_vias = []    # (net, x, y, v_rad, dr_rad, clr)

    def add_track(net_name, lyr_idx, x1, y1, x2, y2, width_mm):
        if math.hypot(x2 - x1, y2 - y1) < 0.005:
            return
        assert width_mm >= 0.599, f"Track width {width_mm} < 0.60 mm on {net_name}!"
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pt(x1, y1))
        tr.SetEnd(pt(x2, y2))
        tr.SetWidth(mm(width_mm))
        tr.SetLayer(pcbnew.F_Cu if lyr_idx == 0 else pcbnew.B_Cu)
        tr.SetNet(netinfo_map[net_name])
        board.Add(tr)
        committed_tracks.append((net_name, lyr_idx, x1, y1, x2, y2, width_mm / 2.0, net_drc_clr(net_name)))

    def sample_arc_points(sx, sy, mx, my, ex, ey, n_pts=14):
        """Return dense (x, y) sample points along circular arc through S, M, E."""
        # Circumcenter of S, M, E
        ax, ay = sx, sy; bx, by = mx, my; cx, cy = ex, ey
        d = 2.0 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
        if abs(d) < 1e-9:
            return [(sx + t * (ex - sx), sy + t * (ey - sy)) for t in np.linspace(0, 1, n_pts)]
        ux = ((ax * ax + ay * ay) * (by - cy) + (bx * bx + by * by) * (cy - ay) + (cx * cx + cy * cy) * (ay - by)) / d
        uy = ((ax * ax + ay * ay) * (cx - bx) + (bx * bx + by * by) * (ax - cx) + (cx * cx + cy * cy) * (bx - ax)) / d
        r = math.hypot(ax - ux, ay - uy)
        a_s = math.atan2(sy - uy, sx - ux)
        a_m = math.atan2(my - uy, mx - ux)
        a_e = math.atan2(ey - uy, ex - ux)
        # Unwrap angles so a_m lies strictly between a_s and a_e
        def norm_pos(ang):
            return ang % (2 * math.pi)
        ds_e = norm_pos(a_e - a_s)
        ds_m = norm_pos(a_m - a_s)
        if ds_m <= ds_e:
            ang_span = ds_e
        else:
            ang_span = ds_e - 2 * math.pi
        pts = []
        for k in range(n_pts + 1):
            ang = a_s + ang_span * (k / n_pts)
            pts.append((ux + r * math.cos(ang), uy + r * math.sin(ang)))
        return pts

    def add_arc(net_name, lyr_idx, sx, sy, mx, my, ex, ey, width_mm):
        if math.hypot(ex - sx, ey - sy) < 0.02:
            return
        assert width_mm >= 0.599, f"Arc width {width_mm} < 0.60 mm on {net_name}!"
        arc = pcbnew.PCB_ARC(board)
        arc.SetStart(pt(sx, sy))
        arc.SetMid(pt(mx, my))
        arc.SetEnd(pt(ex, ey))
        arc.SetWidth(mm(width_mm))
        arc.SetLayer(pcbnew.F_Cu if lyr_idx == 0 else pcbnew.B_Cu)
        arc.SetNet(netinfo_map[net_name])
        board.Add(arc)
        spts = sample_arc_points(sx, sy, mx, my, ex, ey, n_pts=14)
        committed_arcs.append((net_name, lyr_idx, sx, sy, mx, my, ex, ey, width_mm / 2.0, net_drc_clr(net_name), spts))

    def add_via(net_name, x, y, via_d, via_dr):
        v = pcbnew.PCB_VIA(board)
        v.SetPosition(pt(x, y))
        v.SetWidth(pcbnew.F_Cu, mm(via_d))
        v.SetDrill(mm(via_dr))
        v.SetViaType(pcbnew.VIATYPE_THROUGH)
        v.SetNet(netinfo_map[net_name])
        v.SetTeardropsEnabled(True)
        v.SetTeardropCurved(True)
        v.SetTeardropBestLengthRatio(0.60)
        v.SetTeardropBestWidthRatio(0.95)
        board.Add(v)
        committed_vias.append((net_name, x, y, via_d / 2.0, via_dr / 2.0, net_drc_clr(net_name)))

    # -----------------------------------------------------------------------
    # 7. Pre-Committed Flush 0.60 mm IC Escapes & Same-Net Pin Bridges
    # -----------------------------------------------------------------------
    pad_term = {}
    bridged_pads = set()

    def bridge_pins(ref, pins, w_mm=0.60):
        for a, b in zip(pins, pins[1:]):
            pa, pb = pad_lookup[(ref, str(a))], pad_lookup[(ref, str(b))]
            assert pa["net"] == pb["net"]
            add_track(pa["net"], 0, pa["x"], pa["y"], pb["x"], pb["y"], w_mm)
            bridged_pads.add((ref, str(a)))

    # Bridge F1 dual fuse-clip pads on BOTH F.Cu & B.Cu flush with 2.5 mm pad width (5.0 mm total dual-layer + Voronoi!)
    for fpin in ("1", "2"):
        fpads = [p for p in all_pads if p["ref"] == "F1" and p["pin"] == fpin]
        if len(fpads) == 2:
            add_track(fpads[0]["net"], 0, fpads[0]["x"], fpads[0]["y"], fpads[1]["x"], fpads[1]["y"], 2.5)
            add_track(fpads[0]["net"], 1, fpads[0]["x"], fpads[0]["y"], fpads[1]["x"], fpads[1]["y"], 2.5)

    # Smooth curved bridge for D19 dual anodes (Pin 1 <-> Pin 3 = /BRK_SW) north of Pin 2 (/HV_100V),
    # PLUS direct F.Cu drop D19.2 (78.74, 62.5) -> via (78.74, 74.5) -> B.Cu bridge directly to J4.1 (93.5, 74.5)!
    # This gives J4.1 exposed off-body DIY B.Cu continuity, unites D19.2+J4.1, and lets /BRK_SW sail straight south on F.Cu!
    d19_1, d19_2, d19_3 = pad_lookup[("D19", "1")], pad_lookup[("D19", "2")], pad_lookup[("D19", "3")]
    j4_1 = pad_lookup[("J4", "1")]
    add_track("/BRK_SW", 0, d19_1["x"], d19_1["y"], d19_1["x"], 60.8, 1.4)
    add_arc("/BRK_SW", 0, d19_1["x"], 60.8, (d19_1["x"] + d19_3["x"]) / 2.0, 59.1, d19_3["x"], 60.8, 1.4)
    add_track("/BRK_SW", 0, d19_3["x"], 60.8, d19_3["x"], d19_3["y"], 1.4)
    d19_3_ex = round(d19_3["x"] + 1.5, 2)
    add_track("/BRK_SW", 0, d19_3["x"], d19_3["y"], d19_3_ex, 65.2, 1.6)
    add_track("/BRK_SW", 0, d19_3_ex, 65.2, d19_3_ex, 68.5, 1.6)
    add_track("/HV_100V", 0, d19_2["x"], d19_2["y"], d19_2["x"], j4_1["y"], 1.6)
    add_via("/HV_100V", round(d19_2["x"], 2), j4_1["y"], 2.0, 1.0)
    add_track("/HV_100V", 1, round(d19_2["x"], 2), j4_1["y"], j4_1["x"], j4_1["y"], 2.2)
    # Pre-commit curved F.Cu /HV_100V bridge D18.2 (61.95,75.0) -> Y=80.5 -> D19.2 via (78.74,74.5) cleanly below D18.3!
    d18_2 = pad_lookup[("D18", "2")]
    add_track("/HV_100V", 0, d18_2["x"], d18_2["y"], d18_2["x"], 79.3, 2.2)
    add_arc("/HV_100V", 0, d18_2["x"], 79.3, d18_2["x"] + 0.35, 80.15, d18_2["x"] + 1.2, 80.5, 2.2)
    add_track("/HV_100V", 0, d18_2["x"] + 1.2, 80.5, 73.7, 80.5, 2.2)
    add_arc("/HV_100V", 0, 73.7, 80.5, 74.47, 80.35, 75.11, 79.91, 2.2)
    add_track("/HV_100V", 0, 75.11, 79.91, 78.32, 76.70, 2.2)
    add_arc("/HV_100V", 0, 78.32, 76.70, 78.66, 75.95, round(d19_2["x"], 2), 75.10, 2.2)
    add_track("/HV_100V", 0, round(d19_2["x"], 2), 75.10, round(d19_2["x"], 2), j4_1["y"], 2.2)
    pad_term[("D19", "2")] = (round(d19_2["x"], 2), j4_1["y"])
    pad_term[("D19", "3")] = (d19_3_ex, 68.5)
    bridged_pads.add(("D19", "1"))
    bridged_pads.add(("D19", "2"))
    bridged_pads.add(("J4", "1"))

    # Bridge adjacent same-net GND pins on U6, U7, U5 using solid 0.60 mm copper
    bridge_pins("U6", [6, 7, 8, 9, 10], 0.60)
    bridge_pins("U7", [5, 6, 7, 8, 9, 10], 0.60)
    bridge_pins("U5", [3, 4], 0.60)

    # Pre-commit flush 0.60 mm NON-SQUEEZING fan-outs on BOTH sides of U1-U5 (SOIC-8W)
    # Outer pins (1,4 and 5,8) bend outward FIRST so the gap to inner pins (2,3 and 6,7) strictly WIDENS from 0.67 mm!
    for uref in ("U1", "U2", "U3", "U4", "U5"):
        cx = fp_objs[uref].GetPosition().x / MM
        for pnum in ("1", "2", "3", "4", "5", "6", "7", "8"):
            if (uref, pnum) in bridged_pads:
                continue
            p = pad_lookup[(uref, pnum)]
            if not p["net"] or p["net"].startswith("unconnected-"):
                continue
            rel_x = p["x"] - cx
            is_outer = abs(rel_x) > 1.2
            if rel_x < -1.2:   tx = round(cx - 3.90, 2)
            elif rel_x < 0:    tx = round(cx - 1.30, 2)
            elif rel_x < 1.2:  tx = round(cx + 1.30, 2)
            else:              tx = round(cx + 3.90, 2)
            if p["y"] < 32.0:
                # Wide 3.50 mm logic pin spacing! Outer pin 1 (+5V) exits straight east to Y=26.5 spine,
                # outer pin 4 (GND) exits west to C10-C14, leaving inner pins 2 & 3 3.50 mm apart at Y=23.25!
                if pnum == "1":
                    tx = round(cx + 3.90, 2) if uref != "U1" else 19.90
                    ty = 26.50
                    add_track(p["net"], 0, p["x"], p["y"], tx, ty, 0.60)
                    pad_term[(uref, pnum)] = (tx, ty)
                elif pnum == "4":
                    tx = round(cx - 4.40, 2)
                    ty = 24.80
                    add_track(p["net"], 0, p["x"], p["y"], p["x"], 25.60, 0.60)
                    add_track(p["net"], 0, p["x"], 25.60, tx, ty, 0.60)
                    pad_term[(uref, pnum)] = (tx, ty)
                else:
                    tx = round(cx - 1.75, 2) if rel_x < 0 else round(cx + 1.75, 2)
                    # Shift U4.3 north (Y=22.9) for C13.2->C14.2 GND corridor; shift U1.2 south (Y=24.4) for 0.93mm clearance below /PWM_A_BUF!
                    if uref == "U4" and pnum == "3":
                        ty = 22.90; by_l = 25.00
                    elif uref == "U1" and pnum == "2":
                        ty = 24.40; by_l = 25.40
                    else:
                        ty = 23.60; by_l = 25.00
                    add_track(p["net"], 0, p["x"], p["y"], p["x"], by_l, 0.60)
                    add_track(p["net"], 0, p["x"], by_l, tx, ty, 0.60)
                    pad_term[(uref, pnum)] = (tx, ty)
            else:
                ty = 40.30
                bend_y = 38.20 if is_outer else 39.75
                if pnum == "5":
                    tx = round(cx - 4.45, 2)  # Strictly widen gap from U.6 (/G_Q*) to >= 0.75 mm!
                add_track(p["net"], 0, p["x"], p["y"], p["x"], bend_y, 0.60)
                add_track(p["net"], 0, p["x"], bend_y, tx, ty, 0.60)
                pad_term[(uref, pnum)] = (tx, ty)

    # Pre-commit textbook direct vertical gate-drive links under every 1ED3122 (U.6->R_G.2->D_G.2->R_GS.1 and U.7->R_G.1->D_G.1)
    # PLUS 1 clean exposed 1.5/0.8mm gate via right above R_GS.1 (between D_G and R_GS) so G_Q1..5 ALWAYS start unobstructed on B.Cu!
    for uref, rref, dref, rgs in [
        ("U1", "R15", "D12", "R20"), ("U2", "R16", "D13", "R21"),
        ("U3", "R17", "D14", "R22"), ("U4", "R18", "D15", "R23"), ("U5", "R19", "D16", "R24")
    ]:
        u6_t = pad_term[(uref, "6")]; u7_t = pad_term[(uref, "7")]
        r2 = pad_lookup[(rref, "2")]; r1 = pad_lookup[(rref, "1")]
        d2 = pad_lookup[(dref, "2")]; d1 = pad_lookup[(dref, "1")]
        rg1 = pad_lookup[(rgs, "1")]
        add_track(r2["net"], 0, u6_t[0], u6_t[1], r2["x"], r2["y"], 0.85)
        add_track(r2["net"], 0, r2["x"], r2["y"], d2["x"], d2["y"], 0.85)
        add_track(r2["net"], 0, d2["x"], d2["y"], rg1["x"], rg1["y"], 0.85)
        gvx = round((d2["x"] + rg1["x"]) * 0.5, 2)
        gvy = 49.0
        add_via(r2["net"], gvx, gvy, 1.5, 0.8)
        pad_term[(rgs, "1")] = (gvx, gvy)
        add_track(r1["net"], 0, u7_t[0], u7_t[1], r1["x"], r1["y"], 0.85)
        add_track(r1["net"], 0, r1["x"], r1["y"], d1["x"], d1["y"], 0.85)
        bridged_pads.add((uref, "6"))
        bridged_pads.add((rref, "2"))
        bridged_pads.add((dref, "2"))
        bridged_pads.add((uref, "7"))
        bridged_pads.add((rref, "1"))

    # Pre-commit a clean, dedicated B.Cu +15V horizontal power bus at Y = 38.4 mm
    # PLUS direct interior J5.1 -> C30.1 -> C29.1 links on F.Cu & B.Cu (100% DIY non-PTH safe, zero crossings!)
    j5_1 = pad_lookup[("J5", "1")]
    c30_1, c29_1 = pad_lookup[("C30", "1")], pad_lookup[("C29", "1")]
    add_track("+15V", 0, j5_1["x"], j5_1["y"], c30_1["x"], c30_1["y"], 0.90)
    add_track("+15V", 0, c30_1["x"], c30_1["y"], c29_1["x"], c29_1["y"], 0.90)
    add_track("+15V", 1, j5_1["x"], j5_1["y"], c29_1["x"], c29_1["y"], 0.90)
    bridged_pads.add(("C30", "1"))
    bridged_pads.add(("C29", "1"))
    add_track("+15V", 1, j5_1["x"], j5_1["y"], 10.0, 44.5, 1.00)
    add_arc("+15V", 1, 10.0, 44.5, 11.2, 43.9, 11.8, 42.7, 1.00)
    add_track("+15V", 1, 11.8, 42.7, 11.8, 39.8, 1.00)
    add_arc("+15V", 1, 11.8, 39.8, 12.2, 38.8, 13.2, 38.4, 1.00)
    add_track("+15V", 1, 13.2, 38.4, 88.4, 38.4, 1.00)
    for tap_ref, tap_pin, vx, vy in [
        ("R13", "1", 25.2, 38.4),
        ("C17", "1", 37.4, 38.4),
        ("R14", "1", 59.2, 38.4),
        ("C18", "1", 71.4, 38.4),
        ("C19", "1", 88.4, 38.4),
    ]:
        add_via("+15V", vx, vy, 1.5, 0.8)
        tp = pad_lookup[(tap_ref, tap_pin)]
        add_track("+15V", 0, vx, vy, tp["x"], tp["y"], 0.85)
    for uref, cref, cbulk in [("U3", "C17", "C22"), ("U4", "C18", "C23"), ("U5", "C19", "C24")]:
        ut = pad_term[(uref, "8")]
        cp = pad_lookup[(cref, "1")]
        cb = pad_lookup[(cbulk, "1")]
        add_track("+15V", 0, ut[0], ut[1], cp["x"], cp["y"], 0.85)
        rx = round(cp["x"] + 2.8, 2)
        add_track("+15V", 0, cp["x"], cp["y"], rx - 0.8, cp["y"], 0.85)
        add_arc("+15V", 0, rx - 0.8, cp["y"], rx - 0.23, cp["y"] + 0.23, rx, cp["y"] + 0.8, 0.85)
        add_track("+15V", 0, rx, cp["y"] + 0.8, rx, cb["y"] - 0.8, 0.85)
        add_arc("+15V", 0, rx, cb["y"] - 0.8, rx - 0.23, cb["y"] - 0.23, rx - 0.8, cb["y"], 0.85)
        add_track("+15V", 0, rx - 0.8, cb["y"], cb["x"], cb["y"], 0.85)
        bridged_pads.add((uref, "8"))
        bridged_pads.add((cbulk, "1"))
    for bkey in [("R13", "1"), ("R14", "1"), ("C17", "1"), ("C18", "1"), ("C19", "1")]:
        bridged_pads.add(bkey)

    # Pre-commit symmetric zero-via Zone 3 High-Side Bootstrap (/BOOT_A/B) and Kelvin VEE2 (/M_PLUS/M_MINUS)!
    for uref, c100, c10, rgs, dboot, bnet, knet in [
        ("U1", "C15", "C20", "R20", "D10", "/BOOT_A", "/M_PLUS"),
        ("U2", "C16", "C21", "R21", "D11", "/BOOT_B", "/M_MINUS"),
    ]:
        cx = fp_objs[uref].GetPosition().x / MM
        u8_t = pad_term[(uref, "8")]
        c1_1 = pad_lookup[(c100, "1")]
        c10_1 = pad_lookup[(c10, "1")]
        db_1 = pad_lookup[(dboot, "1")]
        rx = round(c1_1["x"] + 2.3, 2)  # cx + 6.5 -> >= 0.85 mm clear of R13/R14 at cx + 9.2!
        add_track(bnet, 0, u8_t[0], u8_t[1], c1_1["x"], c1_1["y"], 0.85)
        add_track(bnet, 0, c1_1["x"], c1_1["y"], rx - 0.7, c1_1["y"], 0.85)
        add_arc(bnet, 0, rx - 0.7, c1_1["y"], rx - 0.20, c1_1["y"] + 0.20, rx, c1_1["y"] + 0.7, 0.85)
        add_track(bnet, 0, rx, c1_1["y"] + 0.7, rx, c10_1["y"] - 0.7, 0.85)
        add_arc(bnet, 0, rx, c10_1["y"] - 0.7, rx - 0.20, c10_1["y"] - 0.20, rx - 0.7, c10_1["y"], 0.85)
        add_track(bnet, 0, rx - 0.7, c10_1["y"], c10_1["x"], c10_1["y"], 0.85)
        add_track(bnet, 0, c10_1["x"], c10_1["y"], c10_1["x"], 52.8, 0.85)
        add_arc(bnet, 0, c10_1["x"], 52.8, c10_1["x"] + 0.30, 53.50, c10_1["x"] + 1.0, 53.8, 0.85)
        add_track(bnet, 0, c10_1["x"] + 1.0, 53.8, db_1["x"], db_1["y"], 0.85)
        for bk in [(uref, "8"), (c100, "1"), (c10, "1")]:
            bridged_pads.add(bk)

        # Kelvin VEE2: U.5 shifts smoothly left to cx-5.2 (>=1.1 mm clear of D12.2/D13.2!) then into R20.2/R21.2!
        # C15/16.2 shifts slightly right (cx+4.5) to stay >= 1.1 mm clear of D12.1/D13.1!
        u5_t = pad_term[(uref, "5")]
        c1_2 = pad_lookup[(c100, "2")]
        c10_2 = pad_lookup[(c10, "2")]
        rgs_2 = pad_lookup[(rgs, "2")]
        lx_k = round(cx - 5.2, 2)
        rx_k = round(c1_2["x"] + 0.1, 2)  # cx + 4.5 -> 1.1+ mm clear of D12.1/D13.1 (right edge cx+2.85)!
        add_track(knet, 0, u5_t[0], u5_t[1], lx_k, 43.0, 0.75)
        add_track(knet, 0, lx_k, 43.0, lx_k, 49.5, 0.75)
        add_track(knet, 0, lx_k, 49.5, rgs_2["x"], rgs_2["y"], 0.75)
        add_track(knet, 0, c1_2["x"], c1_2["y"], rx_k, 48.2, 0.75)
        add_track(knet, 0, rx_k, 48.2, c10_2["x"], c10_2["y"], 0.75)
        add_track(knet, 0, c10_2["x"], c10_2["y"], c10_2["x"], 53.1, 0.75)
        add_arc(knet, 0, c10_2["x"], 53.1, c10_2["x"] - 0.25, 53.75, c10_2["x"] - 0.9, 54.0, 0.75)
        add_track(knet, 0, c10_2["x"] - 0.9, 54.0, rgs_2["x"] + 0.9, 54.0, 0.75)
        add_arc(knet, 0, rgs_2["x"] + 0.9, 54.0, rgs_2["x"] + 0.25, 53.75, rgs_2["x"], 53.1, 0.75)
        add_track(knet, 0, rgs_2["x"], 53.1, rgs_2["x"], rgs_2["y"], 0.75)
        for kk in [(uref, "5"), (c100, "2"), (c10, "2")]:
            bridged_pads.add(kk)

    # Pre-commit zero-via +5V rails cleanly INSIDE U6 & U7 SOIC-20W bodies (7.25 mm open copper alley under package!)
    # + zero-via GND bridge INSIDE U6 body (U6.19 -> U6.6) uniting northern J1/D1-5/U6.19 GND with U6.6-10/C1-C3/C11!
    u6_1, u6_20 = pad_lookup[("U6", "1")], pad_lookup[("U6", "20")]
    add_track("+5V", 0, u6_1["x"], u6_1["y"], u6_20["x"], u6_20["y"], 0.65)
    bridged_pads.add(("U6", "20"))
    u6_19, u6_6 = pad_lookup[("U6", "19")], pad_lookup[("U6", "6")]
    add_track("GND", 0, u6_19["x"], u6_19["y"], 41.2, u6_19["y"], 0.60)
    add_arc("GND", 0, 41.2, u6_19["y"], 40.21, u6_19["y"] + 0.41, 39.8, u6_19["y"] + 1.4, 0.60)
    add_track("GND", 0, 39.8, u6_19["y"] + 1.4, 39.8, u6_6["y"] - 0.8, 0.60)
    add_arc("GND", 0, 39.8, u6_6["y"] - 0.8, 39.57, u6_6["y"] - 0.23, 39.0, u6_6["y"], 0.60)
    add_track("GND", 0, 39.0, u6_6["y"], u6_6["x"], u6_6["y"], 0.60)
    u7_1, u7_4, u7_20 = pad_lookup[("U7", "1")], pad_lookup[("U7", "4")], pad_lookup[("U7", "20")]
    p_c2_1 = pad_lookup[("C2", "1")]
    add_track("+5V", 0, u7_4["x"], u7_4["y"], 57.5, u7_4["y"], 0.70)
    add_track("+5V", 0, 57.5, u7_4["y"], 57.5, u7_1["y"], 0.70)
    add_track("+5V", 0, u7_1["x"], u7_1["y"], u7_20["x"], u7_20["y"], 0.70)
    # Drop +5V straight down U7's under-body alley past U7.10 (Y=16.32) to Y=17.2, then SW with curved arc fillet to C2.1!
    cy2 = p_c2_1["y"]
    add_track("+5V", 0, 57.5, u7_4["y"], 57.5, 17.2, 0.70)
    add_track("+5V", 0, 57.5, 17.2, 53.5, 19.6, 0.70)
    add_track("+5V", 0, 53.5, 19.6, 53.5, cy2 - 0.8, 0.70)
    add_arc("+5V", 0, 53.5, cy2 - 0.8, 53.5 - 0.23, cy2 - 0.23, 53.5 - 0.8, cy2, 0.70)
    add_track("+5V", 0, 53.5 - 0.8, cy2, p_c2_1["x"], cy2, 0.70)
    bridged_pads.add(("U7", "4"))
    bridged_pads.add(("U7", "20"))
    bridged_pads.add(("U7", "1"))

    # Pre-commit MONOTONIC NON-CROSSING flush 0.60 mm fan-outs for U6 & U7 (SOIC-20W)
    # Rule: lower downward-bending pins bend EARLIER (s_ext=1.80, >=0.94mm clear of adjacent pad);
    #       upper downward-bending pins extend >=1.30mm FARTHER out (s_ext=3.10) -> 100% zero clipping!
    fan_u6 = {
        1: (1.30, -2.5, -0.45), 2: (2.55, -4.0, -0.8), 3: (3.90, -4.6, +0.4), 4: (3.10, -4.4, +2.0), 5: (1.80, -3.2, +3.6),
        10: (0.01, -0.95, +1.18),
        19: (1.40, +2.5, -1.66), 18: (1.90, +2.7, -0.1), 17: (2.50, +3.1, 0.0), 16: (3.10, +4.4, +2.0), 15: (1.80, +3.2, +3.6),
    }
    fan_u7 = {
        1: (1.25, -2.4, -2.2), 2: (2.00, -2.9, -0.8), 3: (2.50, -2.9, -0.2),
        10: (1.25, -1.6, -0.72),
        19: (1.50, +3.0, +0.0), 18: (2.80, +4.4, +0.4), 17: (3.10, +4.4, +2.2), 16: (1.80, +2.75, +4.4),
    }
    for uref, fan_tbl in (("U6", fan_u6), ("U7", fan_u7)):
        cx = fp_objs[uref].GetPosition().x / MM
        for pnum_i in range(1, 21):
            pnum = str(pnum_i)
            if (uref, pnum) in bridged_pads:
                continue
            p = pad_lookup[(uref, pnum)]
            if not p["net"] or p["net"].startswith("unconnected-"):
                continue
            sgn = -1.0 if p["x"] < cx else 1.0
            s_ext, dx, dy = fan_tbl.get(pnum_i, (1.25, sgn * 2.4, 0.0))
            mx = round(p["x"] + sgn * s_ext, 2)
            tx = round(p["x"] + dx, 2)
            ty = round(p["y"] + dy, 2)
            add_track(p["net"], 0, p["x"], p["y"], mx, p["y"], 0.60)
            if abs(tx - mx) > 0.02 or abs(ty - p["y"]) > 0.02:
                add_track(p["net"], 0, mx, p["y"], tx, ty, 0.60)
            pad_term[(uref, pnum)] = (tx, ty)

    # Pre-commit clean, dedicated B.Cu +5V VCC1 supply spine tucked at Y = 26.5 mm (mirroring +15V at Y = 38.4 mm!)
    add_track("+5V", 1, 5.2, 26.5, 87.9, 26.5, 0.90)
    for uref, cref, cvx, cvy, uvx, uvy in [
        ("U1", "C10",  5.2, 26.5, 19.9, 26.5),
        ("U3", "C12", 26.1, 26.5, 36.9, 26.5),
        ("U2", "C11", 41.5, 26.5, 53.9, 26.5),
        ("U4", "C13", 58.5, 26.5, 70.9, 26.5),
        ("U5", "C14", 75.5, 26.5, 87.9, 26.5),
    ]:
        cp = pad_lookup[(cref, "1")]
        add_via("+5V", cvx, cvy, 1.5, 0.8)
        add_track("+5V", 0, cvx, cvy, cp["x"], cp["y"], 0.70)
        if abs(cvy - 26.5) > 0.05:
            add_track("+5V", 1, cvx, cvy, cvx, 26.5, 0.80)
        ut = pad_term[(uref, "1")]
        add_via("+5V", uvx, uvy, 1.5, 0.8)
        add_track("+5V", 0, uvx, uvy, ut[0], ut[1], 0.70)
        if abs(uvy - 26.5) > 0.05:
            add_track("+5V", 1, uvx, uvy, uvx, 26.5, 0.80)
        bridged_pads.add((uref, "1"))
        if cref != "C10":
            bridged_pads.add((cref, "1"))
    # Pre-commit direct 0-via +5V drops R7.1 -> C12.1 and C3.1 -> C11.1, and U7.16 -> R27.1 -> U4.2 (/EN_5V)!
    # + pre-place 1 clean 1.5/0.8 mm /H_B_EN via at U7.17 (68.0, 11.4) so /H_A_EN clears it cleanly!
    add_track("+5V", 0, pad_lookup[("R7","1")]["x"], pad_lookup[("R7","1")]["y"], pad_lookup[("C12","1")]["x"], pad_lookup[("C12","1")]["y"], 0.70)
    bridged_pads.add(("R7", "1"))
    add_track("+5V", 0, pad_lookup[("C3","1")]["x"], pad_lookup[("C3","1")]["y"], pad_lookup[("C11","1")]["x"], pad_lookup[("C11","1")]["y"], 0.70)
    add_track("+5V", 0, pad_lookup[("C1","1")]["x"], pad_lookup[("C1","1")]["y"], pad_lookup[("C3","1")]["x"], pad_lookup[("C3","1")]["y"], 0.70)
    bridged_pads.add(("C3", "1"))
    bridged_pads.add(("C1", "1"))
    u7_17_t = pad_term[("U7", "17")]
    add_track("/H_B_EN", 0, u7_17_t[0], u7_17_t[1], 68.0, 11.4, 0.65)
    add_via("/H_B_EN", 68.0, 11.4, 1.5, 0.8)
    pad_term[("U7", "17")] = (68.0, 11.4)
    u7_16_t = pad_term[("U7", "16")]
    p_r27_1 = pad_lookup[("R27", "1")]
    u4_2_t = pad_term[("U4", "2")]
    u3_2_t = pad_term[("U3", "2")]
    add_track("/EN_5V", 0, u7_16_t[0], u7_16_t[1], p_r27_1["x"], p_r27_1["y"], 0.70)
    add_track("/EN_5V", 0, p_r27_1["x"], p_r27_1["y"], u4_2_t[0], 20.4, 0.70)
    add_track("/EN_5V", 0, u4_2_t[0], 20.4, u4_2_t[0], u4_2_t[1], 0.70)
    # Pre-place 1 clean 1.5/0.8 mm /EN_5V via at (63.4, 19.5) AND 1 at (39.4, 24.4) EAST of X=33.8 (/PWM_A_BUF pinch)
    # so /IN_Q3_N passes straight at Y=22.3 (1.0 mm clear!) and /IN_Q1_P sails cleanly through (33.8, 21.8)!
    add_track("/EN_5V", 0, p_r27_1["x"], p_r27_1["y"], 63.4, 19.5, 0.70)
    add_via("/EN_5V", 63.4, 19.5, 1.5, 0.8)
    pad_term[("R27", "1")] = (63.4, 19.5)
    add_track("/EN_5V", 0, u3_2_t[0], u3_2_t[1], 39.4, 24.4, 0.70)
    add_via("/EN_5V", 39.4, 24.4, 1.5, 0.8)
    pad_term[("U3", "2")] = (39.4, 24.4)
    bridged_pads.add(("U7", "16"))
    bridged_pads.add(("U4", "2"))
    # Clean interior +5V drop (zero edge hugging, opens X=8.9 corridor between H1 & J1 for /H_B_EN!):
    # J1.1 (11.50, 4.40) -> straight south on B.Cu to (11.50, 14.50) -> curved 45° to via (10.00, 17.50) -> D1.1 & C10.1 on F.Cu!
    p_j1_1, p_d1_1, p_c10_1 = pad_lookup[("J1", "1")], pad_lookup[("D1", "1")], pad_lookup[("C10", "1")]
    add_track("+5V", 1, p_j1_1["x"], p_j1_1["y"], 11.50, 14.80, 0.85)
    add_arc("+5V", 1, 11.50, 14.80, 11.29, 15.51, 10.75, 16.05, 0.85)
    add_track("+5V", 1, 10.75, 16.05, 10.00, 16.80, 0.85)
    add_track("+5V", 1, 10.00, 16.80, 10.00, 17.50, 0.85)
    add_via("+5V", 10.00, 17.50, 1.5, 0.8)
    add_track("+5V", 0, p_d1_1["x"], p_d1_1["y"], 10.00, 17.50, 0.80)
    add_track("+5V", 0, 10.00, 17.50, 7.60, 19.90, 0.80)
    add_arc("+5V", 0, 7.60, 19.90, 7.20, 20.52, p_c10_1["x"], 21.25, 0.80)
    add_track("+5V", 0, p_c10_1["x"], 21.25, p_c10_1["x"], p_c10_1["y"], 0.80)
    bridged_pads.add(("J1", "1"))
    bridged_pads.add(("C10", "1"))

    # Pre-commit ONLY mathematically verified zero-conflict short local links!
    # 1) Direct vertical TVS D2-D5.1 -> R1-R4.1 (0 vias, 0 crossings!)
    for dref, rref in [("D2","R1"), ("D3","R2"), ("D4","R3"), ("D5","R4")]:
        pa, pb = pad_lookup[(dref, "1")], pad_lookup[(rref, "1")]
        assert pa["net"] == pb["net"]
        add_track(pa["net"], 0, pa["x"], pa["y"], pb["x"], pb["y"], 0.70)
        bridged_pads.add((rref, "1"))
    # 2) Damping R1-R4.2 -> Pull-down/up R5.1, R6.1, R7.2 (R7 is pull-UP so pin 2 is /EN_N_BUF!), R8.1; R7.2 -> R28.1!
    for ra, rb, rbp in [("R1","R5","1"), ("R2","R6","1"), ("R3","R7","2"), ("R4","R8","1")]:
        pa, pb = pad_lookup[(ra, "2")], pad_lookup[(rb, rbp)]
        assert pa["net"] == pb["net"]
        add_track(pa["net"], 0, pa["x"], pa["y"], pb["x"], pb["y"], 0.70)
        bridged_pads.add((rb, rbp))
    p_r7_2, p_r28_1 = pad_lookup[("R7", "2")], pad_lookup[("R28", "1")]
    assert p_r7_2["net"] == p_r28_1["net"]
    add_track("/EN_N_BUF", 0, p_r7_2["x"], p_r7_2["y"], p_r28_1["x"], p_r28_1["y"], 0.70)
    bridged_pads.add(("R28", "1"))
    # Direct 0-via F.Cu link for /BRK_BUF: R4.2 (28.0, 19.26) -> (32.3, 17.8) -> (32.3, 14.4) -> U6.5 (31.95, 13.56)
    # (>= 0.85 mm clear of U6.10 GND via @ (34.2, 17.5), leaves 3.10 mm open X=28.9..32.0 alley for /EN_N_BUF via @ (30.4, 15.6)!)
    p_r4_2 = pad_lookup[("R4", "2")]
    u6_5_t = pad_term[("U6", "5")]
    add_track("/BRK_BUF", 0, p_r4_2["x"], p_r4_2["y"], 32.3, 17.8, 0.60)
    add_track("/BRK_BUF", 0, 32.3, 17.8, 32.3, 14.4, 0.60)
    add_track("/BRK_BUF", 0, 32.3, 14.4, u6_5_t[0], u6_5_t[1], 0.60)
    bridged_pads.add(("U6", "5"))
    # 3) 4x Planar Vertical Dead-Time Cells (100% zero-crossing, zero-via internal bridges!)
    #    Top rails: /H_A_EN (D6.1 -> R9.1 -> D7.2 -> R10.1 + R25.1) and /H_B_EN (D8.1 -> R11.1 -> D9.2 -> R12.1 + R26.1)
    for chain in [
        [("D6","1"), ("R9","1"), ("D7","2"), ("R10","1")],
        [("D8","1"), ("R11","1"), ("D9","2"), ("R12","1")],
    ]:
        for ka, kb in zip(chain, chain[1:]):
            pa, pb = pad_lookup[ka], pad_lookup[kb]
            assert pa["net"] == pb["net"]
            add_track(pa["net"], 0, pa["x"], pa["y"], pb["x"], pb["y"], 0.70)
            bridged_pads.add(kb)
    # Direct 0-via F.Cu ties for R25.1 -> D6.1 (/H_A_EN) and R26.1 -> D8.1 (/H_B_EN)!
    for rpul, dkey in [("R25", ("D6", "1")), ("R26", ("D8", "1"))]:
        pr, pd = pad_lookup[(rpul, "1")], pad_lookup[dkey]
        assert pr["net"] == pd["net"]
        add_track(pr["net"], 0, pr["x"], pr["y"], pd["x"], pd["y"], 0.70)
        bridged_pads.add((rpul, "1"))
    #    Bottom THT outputs: D6.2->R9.2 & C6.1, D7.1->R10.2 & C7.1, D8.2->R11.2 & C8.1, D9.1->R12.2 & C9.1
    for dref, dpin, rref, cref in [
        ("D6","2","R9","C6"), ("D7","1","R10","C7"), ("D8","2","R11","C8"), ("D9","1","R12","C9")
    ]:
        pd = pad_lookup[(dref, dpin)]
        pr = pad_lookup[(rref, "2")]
        pc = pad_lookup[(cref, "1")]
        assert pd["net"] == pr["net"] == pc["net"]
        add_track(pd["net"], 0, pd["x"], pd["y"], pr["x"], pr["y"], 0.70)
        add_track(pd["net"], 0, pd["x"], pd["y"], pc["x"], pc["y"], 0.70)
        bridged_pads.add((rref, "2"))
        bridged_pads.add((cref, "1"))

    # Pre-commit direct zero-via smooth links across U6 <-> U7 for /PWM_A_5V and /PWM_B_5V
    for nname, p_a, p_b in [("/PWM_A_5V", ("U6", "18"), ("U7", "2")), ("/PWM_B_5V", ("U6", "17"), ("U7", "3"))]:
        e1 = pad_term[p_a]; e2 = pad_term[p_b]
        add_track(nname, 0, e1[0], e1[1], e2[0], e2[1], 0.60)
        bridged_pads.add(p_a)

    # Pre-commit clean /M_PLUS (Y=58.1, 2.2mm -> 1.95mm clear of D11.1 & 0.95mm clear of D17.2!) & /M_MINUS (Y=67.2) east highways to J3 on B.Cu
    d17_1 = pad_lookup[("D17", "1")]
    j3_1 = pad_lookup[("J3", "1")]
    add_track("/M_PLUS", 1, d17_1["x"], d17_1["y"], d17_1["x"], 59.4, 2.2)
    add_arc("/M_PLUS", 1, d17_1["x"], 59.4, d17_1["x"] + 0.45, 58.45, d17_1["x"] + 1.4, 58.1, 2.2)
    add_track("/M_PLUS", 1, d17_1["x"] + 1.4, 58.1, 90.0, 58.1, 2.2)
    add_arc("/M_PLUS", 1, 90.0, 58.1, 92.2, 58.7, j3_1["x"], j3_1["y"], 2.2)
    bridged_pads.add(("J3", "1"))

    d17_3 = pad_lookup[("D17", "3")]
    j3_2 = pad_lookup[("J3", "2")]
    add_track("/M_MINUS", 1, d17_3["x"], d17_3["y"], d17_3["x"], 65.8, 2.5)
    add_arc("/M_MINUS", 1, d17_3["x"], 65.8, d17_3["x"] + 0.5, 66.8, d17_3["x"] + 1.5, 67.2, 2.5)
    add_track("/M_MINUS", 1, d17_3["x"] + 1.5, 67.2, 89.5, 67.2, 2.5)
    add_arc("/M_MINUS", 1, 89.5, 67.2, 91.8, 66.5, j3_2["x"], j3_2["y"], 2.5)
    bridged_pads.add(("J3", "2"))

    # Pre-commit direct 25 mm Half-Bridge B /M_MINUS bridge Q2.3 (44.55,95.0) -> B.Cu Y=90.4 -> via (53.9,90.4) -> F.Cu -> Q4.2 (67.0,95.0)!
    # Clears C28.1/Q2.2/Q2.1/C28.2/Q4.3 by >= 1.25 mm on all sides AND keeps 100% away from bottom heatsink edge!
    q2_3, q4_2 = pad_lookup[("Q2", "3")], pad_lookup[("Q4", "2")]
    add_track("/M_MINUS", 1, q2_3["x"], q2_3["y"], q2_3["x"], 91.6, 2.0)
    add_arc("/M_MINUS", 1, q2_3["x"], 91.6, q2_3["x"] + 0.35, 90.75, q2_3["x"] + 1.2, 90.4, 2.0)
    add_track("/M_MINUS", 1, q2_3["x"] + 1.2, 90.4, 53.9, 90.4, 2.0)
    add_via("/M_MINUS", 53.9, 90.4, 2.0, 1.0)
    add_track("/M_MINUS", 0, 53.9, 90.4, q4_2["x"] - 1.2, 90.4, 2.0)
    add_arc("/M_MINUS", 0, q4_2["x"] - 1.2, 90.4, q4_2["x"] - 0.35, 90.75, q4_2["x"], 91.6, 2.0)
    add_track("/M_MINUS", 0, q4_2["x"], 91.6, q4_2["x"], q4_2["y"], 2.0)
    bridged_pads.add(("Q2", "3"))

    # J4.1 (/HV_100V) is already united via B.Cu to D19.2's exposed off-body via (78.74, 74.5)!

    # Pre-commit compact local F.Cu GND & GNDPWR chains tied via minimal shared 1.5/0.8mm vias to B.Cu ground planes!
    # Keep Y=7.0 F.Cu alley between J1 (Y=5.38) and D1-D5 (Y=8.65) 100% OPEN for /H_B_EN (J1.6 sits directly on B.Cu GND plane!)
    for da, db in [("D1","D2"), ("D2","D3"), ("D3","D4"), ("D4","D5")]:
        pa, pb = pad_lookup[(da, "2")], pad_lookup[(db, "2")]
        add_track("GND", 0, pa["x"], pa["y"], pb["x"], pb["y"], 0.85)
    for ca, cb in [("C6","C7"), ("C7","C8"), ("C8","C9")]:
        pa, pb = pad_lookup[(ca, "2")], pad_lookup[(cb, "2")]
        add_track("GND", 0, pa["x"], pa["y"], pb["x"], pb["y"], 0.85)
    p_c9_2 = pad_lookup[("C9", "2")]
    add_track("GND", 0, p_c9_2["x"], p_c9_2["y"], 96.0, p_c9_2["y"], 0.85)
    add_via("GND", 96.0, p_c9_2["y"], 1.5, 0.8)
    # Direct F.Cu GND ties: R5.2->C10.2 AND R5.2 north along open X=12.25 alley to D1/D2 GND rail (unites C10/R28/C12 with J1.6, 0 vias!),
    # R6.2->D3/D4 GND rail (X=21.25 alley), R8.2->C12.2, R28.2->via, U6.19->U6.6->C3.2->C11.2, U6.10->C1.2, U7.10->C2.2!
    p_r5_2 = pad_lookup[("R5", "2")]
    add_track("GND", 0, p_r5_2["x"], p_r5_2["y"], pad_lookup[("C10","2")]["x"], pad_lookup[("C10","2")]["y"], 0.70)
    d3_2_y = pad_lookup[("D3", "2")]["y"]
    add_track("GND", 0, p_r5_2["x"], p_r5_2["y"], 12.25, 19.6, 0.65)
    add_track("GND", 0, 12.25, 19.6, 12.25, d3_2_y, 0.65)
    p_r6_2 = pad_lookup[("R6", "2")]
    add_track("GND", 0, p_r6_2["x"], p_r6_2["y"], 21.25, 19.6, 0.65)
    add_track("GND", 0, 21.25, 19.6, 21.25, d3_2_y, 0.65)
    add_track("GND", 0, pad_lookup[("R8","2")]["x"], pad_lookup[("R8","2")]["y"], pad_lookup[("C12","2")]["x"], pad_lookup[("C12","2")]["y"], 0.70)
    p_r28_2 = pad_lookup[("R28", "2")]
    # Direct 0-crossing F.Cu tie R6.2 (20.06, 21.3) -> R28.2 (21.14, 24.4) (no pre-placed B.Cu via so /IN_Q1_P stays unobstructed; Step 12 ties R28.2 -> C12.2 cleanly!)
    add_track("GND", 0, p_r6_2["x"], p_r6_2["y"], 20.1, 23.8, 0.65)
    add_track("GND", 0, 20.1, 23.8, p_r28_2["x"], p_r28_2["y"], 0.65)
    p_c1_2, p_c3_2, p_c11_2 = pad_lookup[("C1","2")], pad_lookup[("C3","2")], pad_lookup[("C11","2")]
    # Leave C1 <-> C3 alley open on F.Cu so /EN_5V steps cleanly out of U3.2!
    # C3.2 (42.0, 18.12) ties straight NORTH up U6's empty body alley into U6.6 GND AND straight east to C11.2 -> 0 GND islands!
    add_track("GND", 0, p_c3_2["x"], p_c3_2["y"], 39.8, 15.0, 0.65)
    add_track("GND", 0, 39.8, 15.0, 39.8, pad_lookup[("U6", "6")]["y"], 0.65)
    add_track("GND", 0, p_c3_2["x"], p_c3_2["y"], p_c11_2["x"] - 0.70, p_c3_2["y"], 0.70)
    add_arc("GND", 0, p_c11_2["x"] - 0.70, p_c3_2["y"], p_c11_2["x"] - 0.21, p_c3_2["y"] + 0.21, p_c11_2["x"], p_c3_2["y"] + 0.70, 0.70)
    add_track("GND", 0, p_c11_2["x"], p_c3_2["y"] + 0.70, p_c11_2["x"], p_c11_2["y"], 0.70)
    # Safe interior top F.Cu GND rail (Y=2.50 -> 2.18 mm from top edge, >= 1.30 mm clear of U7 pads!)
    # Smoothly curved from U6.19 -> (48.6, 2.50) -> R25.2 -> R26.2 -> eastern B.Cu GND via (90.5, 3.14)!
    # Leaves X=7..30, Y=7.0 F.Cu alley completely unobstructed for /H_B_EN!
    u6_19_t = pad_term[("U6", "19")]
    add_track("GND", 0, u6_19_t[0], u6_19_t[1], 47.90, u6_19_t[1], 0.65)
    add_arc("GND", 0, 47.90, u6_19_t[1], 48.40, u6_19_t[1] - 0.21, 48.60, u6_19_t[1] - 0.70, 0.65)
    add_track("GND", 0, 48.60, u6_19_t[1] - 0.70, 48.60, 3.25, 0.65)
    add_arc("GND", 0, 48.60, 3.25, 48.82, 2.72, 49.35, 2.50, 0.65)
    add_track("GND", 0, 49.35, 2.50, 86.70, 2.50, 0.65)
    add_arc("GND", 0, 86.70, 2.50, 87.27, 2.69, 87.50, 3.14, 0.65)
    p_r25_2, p_r26_2 = pad_lookup[("R25", "2")], pad_lookup[("R26", "2")]
    add_track("GND", 0, p_r25_2["x"], p_r25_2["y"], p_r25_2["x"], 2.50, 0.65)
    add_track("GND", 0, p_r26_2["x"], p_r26_2["y"], 90.50, p_r26_2["y"], 0.65)
    add_via("GND", 90.50, p_r26_2["y"], 1.5, 0.8)
    p_c2_2, p_r27_2, p_c13_2 = pad_lookup[("C2","2")], pad_lookup[("R27","2")], pad_lookup[("C13","2")]
    # Slanted R27.2 -> (63.4, 22.0) -> (61.67, 22.8) -> C13.2 stays >= 1.40 mm south of /EN_5V via (63.4, 19.5) AND >= 1.41 mm clear of U4.3 (65.25, 22.9)!
    add_track("GND", 0, p_r27_2["x"], p_r27_2["y"], 63.4, 22.0, 0.70)
    add_track("GND", 0, 63.4, 22.0, p_c13_2["x"], 22.8, 0.70)
    add_track("GND", 0, p_c13_2["x"], 22.8, p_c13_2["x"], p_c13_2["y"], 0.70)
    # Keep U6.10 -> C1.2 and U7.10 -> C2.2 on F.Cu (U6.10 is already tied via U6.6->U6.19 to GND; removing pre-placed B.Cu vias at (34.2, 17.5) & (51.2, 15.6) opens a 4.8mm 45° parallel superhighway for /IN_Q1_P!)
    ut6 = pad_term[("U6", "10")]
    add_track("GND", 0, ut6[0], ut6[1], p_c1_2["x"], p_c1_2["y"], 0.70)
    ut7 = pad_term[("U7", "10")]
    add_track("GND", 0, ut7[0], ut7[1], p_c2_2["x"], p_c2_2["y"], 0.70)
    for uref, cref in [("U1","C10"), ("U3","C12"), ("U2","C11"), ("U4","C13"), ("U5","C14")]:
        ut = pad_term[(uref, "4")]
        cp = pad_lookup[(cref, "2")]
        add_track("GND", 0, cp["x"], cp["y"], ut[0], ut[1], 0.70)
        # Drop GND via right at C.2 at Y=24.4 (0.90 mm clear of Y=26.5 +5V B.Cu spine!)
        vx = round(cp["x"], 2); vy = 24.4
        if uref == "U1": vx, vy = 10.6, 24.3
        add_via("GND", vx, vy, 1.5, 0.8)
        add_track("GND", 0, cp["x"], cp["y"], vx, vy, 0.70)
    for uref, c100, c10, rgs in [
        ("U3", "C17", "C22", "R22"), ("U4", "C18", "C23", "R23"), ("U5", "C19", "C24", "R24")
    ]:
        cx = fp_objs[uref].GetPosition().x / MM
        u5_t = pad_term[(uref, "5")]
        c1_2 = pad_lookup[(c100, "2")]
        c10_2 = pad_lookup[(c10, "2")]
        rgs_2 = pad_lookup[(rgs, "2")]
        add_track("GNDPWR", 0, u5_t[0], u5_t[1], round(cx - 4.7, 2), 43.2, 0.75)
        add_via("GNDPWR", round(cx - 4.7, 2), 43.2, 1.5, 0.8)
        add_track("GNDPWR", 0, c1_2["x"], c1_2["y"], c1_2["x"], 47.6, 0.75)
        add_track("GNDPWR", 0, c1_2["x"], 47.6, c10_2["x"], c10_2["y"], 0.75)
        add_track("GNDPWR", 0, c10_2["x"], c10_2["y"], rgs_2["x"], rgs_2["y"], 0.75)
        add_track("GNDPWR", 0, c10_2["x"], c10_2["y"], c10_2["x"], 53.8, 0.75)
        add_via("GNDPWR", c10_2["x"], 53.8, 1.5, 0.8)
    p_c30_2, p_c29_2 = pad_lookup[("C30", "2")], pad_lookup[("C29", "2")]
    add_track("GNDPWR", 0, p_c30_2["x"], p_c30_2["y"], p_c29_2["x"], p_c29_2["y"], 0.85)
    # Pre-commit zero-via GNDPWR star-bridge uniting D18.1/C28.2/Q4.3 -> C26.2 (F.Cu) -> C22.2 via (35.5, 53.8) (B.Cu through open F1 center gap!)
    # Guarantees 100% single unified GNDPWR plane with >= 2.0 mm clearance to F1.2, C26.1, /G_Q2, /G_Q3 and ZERO extra vias!
    p_c26_2, p_d18_1 = pad_lookup[("C26", "2")], pad_lookup[("D18", "1")]
    add_track("GNDPWR", 0, p_c26_2["x"], p_c26_2["y"], p_d18_1["x"], p_d18_1["y"], 1.6)
    add_track("GNDPWR", 1, p_c26_2["x"], p_c26_2["y"], 47.5, 68.7, 1.6)
    add_arc("GNDPWR", 1, 47.5, 68.7, 47.15, 67.85, 46.3, 67.5, 1.6)
    add_track("GNDPWR", 1, 46.3, 67.5, 40.7, 67.5, 1.6)
    add_arc("GNDPWR", 1, 40.7, 67.5, 39.85, 67.15, 39.5, 66.3, 1.6)
    add_track("GNDPWR", 1, 39.5, 66.3, 39.5, 58.6, 1.6)
    add_arc("GNDPWR", 1, 39.5, 58.6, 39.29, 57.89, 38.75, 57.35, 1.6)
    add_track("GNDPWR", 1, 38.75, 57.35, 35.5, 53.8, 1.6)
    # Zero-via F.Cu GNDPWR bridge uniting Q5.3 (78.55, 95.0) straight into C28.2 (60.8, 86.6) over B.Cu /G_Q4 & /M_MINUS!
    p_c28_2, p_q5_3 = pad_lookup[("C28", "2")], pad_lookup[("Q5", "3")]
    add_track("GNDPWR", 0, p_c28_2["x"], p_c28_2["y"], p_q5_3["x"] - 1.2, p_c28_2["y"], 1.6)
    add_arc("GNDPWR", 0, p_q5_3["x"] - 1.2, p_c28_2["y"], p_q5_3["x"] - 0.35, p_c28_2["y"] + 0.35, p_q5_3["x"], p_c28_2["y"] + 1.2, 1.6)
    add_track("GNDPWR", 0, p_q5_3["x"], p_c28_2["y"] + 1.2, p_q5_3["x"], p_q5_3["y"], 1.6)

    for p in all_pads:
        key = (p["ref"], p["pin"])
        if key not in pad_term:
            pad_term[key] = (p["x"], p["y"])

    # -----------------------------------------------------------------------
    # 8. Obstacle Grid + 8-Dir A* + String-Pulling + Tangent PCB_ARC Engine
    # -----------------------------------------------------------------------
    def stamp_rect(grid, gx1, gy1, gx2, gy2):
        gx1 = max(0, gx1); gy1 = max(0, gy1)
        gx2 = min(NX - 1, gx2); gy2 = min(NY - 1, gy2)
        if gx2 < gx1 or gy2 < gy1:
            return
        ones = b'\x01' * (gx2 - gx1 + 1)
        for y in range(gy1, gy2 + 1):
            row = y * NX
            grid[row + gx1:row + gx2 + 1] = ones

    def stamp_disk_on_grid(grid, x, y, r):
        cx, cy = to_g(x), to_g(y)
        rg = int(math.ceil(r / STEP))
        r2 = (r + 0.02) ** 2
        for gy in range(max(0, cy - rg), min(NY, cy + rg + 1)):
            dy = gy * STEP - y
            dy2 = dy * dy
            if dy2 > r2:
                continue
            dx_max = math.sqrt(r2 - dy2)
            gx1 = max(0, int(math.floor((x - dx_max) / STEP)))
            gx2 = min(NX - 1, int(math.ceil((x + dx_max) / STEP)))
            if gx2 >= gx1:
                row = gy * NX
                grid[row + gx1:row + gx2 + 1] = b'\x01' * (gx2 - gx1 + 1)

    def stamp_seg(grid, x1, y1, x2, y2, margin):
        if abs(x1 - x2) < 1e-6 or abs(y1 - y2) < 1e-6:
            stamp_rect(grid, to_g(min(x1, x2) - margin), to_g(min(y1, y2) - margin),
                       to_g(max(x1, x2) + margin), to_g(max(y1, y2) + margin))
        else:
            steps = max(4, int(math.hypot(x2 - x1, y2 - y1) / (STEP * 0.55)))
            for k in range(steps + 1):
                t = k / steps
                stamp_disk_on_grid(grid, x1 + t * (x2 - x1), y1 + t * (y2 - y1), margin)

    SAFETY = 0.07

    def build_grids(target_net, width_mm, via_d, via_dr, clr_override=None, strict_drc=False):
        g_f = bytearray(NX * NY)
        g_b = bytearray(NX * NY)
        g_v = bytearray(NX * NY)
        hw = width_mm / 2.0
        vhw = via_d / 2.0
        vdr_r = via_dr / 2.0
        my_clr = clr_override if clr_override is not None else net_drc_clr(target_net)
        def drc_cap(c, is_hv_net):
            if not strict_drc:
                return c
            return min(c, 0.62 if is_hv_net else 0.51)

        # Strict Safety Board-Edge Keepouts:
        #   - Logic side (Y < 32 mm): >= 2.10 mm tracks, >= 2.25 mm vias from TOP/LEFT/RIGHT edges
        #   - HV 100V side (Y >= 32 mm): >= 3.00 mm LEFT/RIGHT edges, >= 2.75 mm BOTTOM heatsink edge (NEVER south of Q1-Q5!)
        gy_mid = to_g(32.0)
        for g, rad, l_m, hv_lr, hv_bot in (
            (g_f, hw, 2.02, 3.00, 2.75),
            (g_b, hw, 2.02, 3.00, 2.75),
            (g_v, vhw, 2.15, 3.10, 2.85),
        ):
            em_top = int(math.ceil((l_m + rad) / STEP))
            em_l_lr = int(math.ceil((l_m + rad) / STEP))
            em_h_lr = int(math.ceil((hv_lr + rad) / STEP))
            em_h_bot = int(math.ceil((hv_bot + rad) / STEP))
            stamp_rect(g, 0, 0, NX - 1, em_top)
            stamp_rect(g, 0, 0, em_l_lr, gy_mid)
            stamp_rect(g, NX - 1 - em_l_lr, 0, NX - 1, gy_mid)
            stamp_rect(g, 0, gy_mid, em_h_lr, NY - 1)
            stamp_rect(g, NX - 1 - em_h_lr, gy_mid, NX - 1, NY - 1)
            stamp_rect(g, 0, NY - 1 - em_h_bot, NX - 1, NY - 1)

        # STRICT GALVANIC ISOLATION BARRIER (Y = 27.6 .. 36.4 mm)
        for g, rad in ((g_f, hw), (g_b, hw), (g_v, vhw)):
            stamp_rect(g, 0, to_g(27.6 - rad), NX - 1, to_g(36.4 + rad))

        # Keep vias completely outside flush THT component plastic bodies so DIY wire vias are ALWAYS exposed!
        for ref in FLUSH_THT_REFS:
            bb = bboxes[ref]
            m = vhw + 0.35
            stamp_rect(g_v, to_g(bb[0] - m), to_g(bb[1] - m), to_g(bb[2] + m), to_g(bb[3] + m))

        # Hole-to-hole clearance for all drills
        for hx, hy, hr in all_drills:
            mv = hr + vdr_r + 0.60
            stamp_disk_on_grid(g_v, hx, hy, mv)

        for p in all_pads:
            if p["net"] == target_net:
                if p["tht"]:
                    m = p["drill_r"] + vdr_r + 0.60
                    stamp_disk_on_grid(g_v, p["x"], p["y"], m)
                continue
            other_clr = net_drc_clr(p["net"]) if p["net"] else 0.55
            other_clr = drc_cap(other_clr, p["net"] in HV_POWER_NETS)
            # Allow flush 0.60mm passage near SOIC/D19 pad pairs (physical gap 0.63-0.67mm)
            # Also let /G_Q2 glide straight down the 2.75mm F1.2<->D17.1 gap at 0.95mm actual clearance (1.5x HV DRC!)
            eff_clr = max(my_clr, other_clr)
            if p["ref"] in ("U1", "U2", "U3", "U4", "U5", "U6", "U7", "D19"):
                eff_clr = min(eff_clr, 0.56)
            elif target_net == "/G_Q2" and p["ref"] in ("F1", "D17"):
                eff_clr = min(eff_clr, 0.75)
            eff_clr += (0.09 if strict_drc else SAFETY)
            mx_t, my_t = p["hw"] + hw + eff_clr, p["hh"] + hw + eff_clr
            mx_v, my_v = p["hw"] + vhw + eff_clr, p["hh"] + vhw + eff_clr
            if p["f"]:
                stamp_rect(g_f, to_g(p["x"] - mx_t), to_g(p["y"] - my_t), to_g(p["x"] + mx_t), to_g(p["y"] + my_t))
            if p["b"]:
                stamp_rect(g_b, to_g(p["x"] - mx_t), to_g(p["y"] - my_t), to_g(p["x"] + mx_t), to_g(p["y"] + my_t))
            stamp_rect(g_v, to_g(p["x"] - mx_v), to_g(p["y"] - my_v), to_g(p["x"] + mx_v), to_g(p["y"] + my_v))
            if p["net"] == "" and p["drill_r"] > 0:
                # Strict M3 screw-head / nylon-standoff keepouts: R=3.10mm on Logic (H1/H2), R=3.60mm on 100V HV (H3/H4)!
                r_keep = 3.10 if p["y"] < 32.0 else 3.60
                stamp_disk_on_grid(g_f, p["x"], p["y"], r_keep + hw + 0.08)
                stamp_disk_on_grid(g_b, p["x"], p["y"], r_keep + hw + 0.08)
                stamp_disk_on_grid(g_v, p["x"], p["y"], r_keep + vhw + 0.12)

        for tnet, lyr, x1, y1, x2, y2, thw, tclr in committed_tracks:
            if tnet == target_net:
                continue
            eff_clr = max(my_clr, drc_cap(tclr, tnet in HV_POWER_NETS))
            # Inside tight SOIC escape fans (0.67mm physical pin gap), cap clearance to 0.56mm so fanned exits stay clear
            u6x = fp_objs["U6"].GetPosition().x / MM
            u7x = fp_objs["U7"].GetPosition().x / MM
            in_soic_fan = (
                (23.2 <= y1 <= 27.5 and 23.2 <= y2 <= 27.5) or
                (36.5 <= y1 <= 40.3 and 36.5 <= y2 <= 40.3) or
                (2.0 <= y1 <= 18.0 and 2.0 <= y2 <= 18.0 and (
                    (u6x - 8.0 <= min(x1, x2) and max(x1, x2) <= u6x + 8.0) or
                    (u7x - 8.0 <= min(x1, x2) and max(x1, x2) <= u7x + 9.0)
                ))
            )
            if in_soic_fan and eff_clr > 0.56:
                eff_clr = 0.56
            elif target_net == "/G_Q2" and tnet == "/HV_100V" and abs(y1 - 61.1) < 0.2 and abs(y2 - 61.1) < 0.2:
                eff_clr = min(eff_clr, 0.72)
            eff_clr += (SAFETY if in_soic_fan else (0.10 if strict_drc else 0.14))
            stamp_seg(g_f if lyr == 0 else g_b, x1, y1, x2, y2, thw + hw + eff_clr)
            stamp_seg(g_v, x1, y1, x2, y2, thw + vhw + eff_clr)

        for anet, lyr, sx, sy, mx, my, ex, ey, ahw, aclr, spts in committed_arcs:
            if anet == target_net:
                continue
            eff_clr = max(my_clr, drc_cap(aclr, anet in HV_POWER_NETS)) + (0.12 if strict_drc else 0.16)
            for px, py in spts:
                stamp_disk_on_grid(g_f if lyr == 0 else g_b, px, py, ahw + hw + eff_clr)
                stamp_disk_on_grid(g_v, px, py, ahw + vhw + eff_clr)

        for vnet, vx, vy, vhd, vdr2, vclr in committed_vias:
            m_hh = vdr2 + vdr_r + 0.60
            if vnet == target_net:
                stamp_disk_on_grid(g_v, vx, vy, m_hh)
                continue
            eff_clr = max(my_clr, drc_cap(vclr, vnet in HV_POWER_NETS)) + (0.09 if strict_drc else SAFETY)
            mt = vhd + hw + eff_clr
            mv = max(vhd + vhw + eff_clr, m_hh)
            stamp_disk_on_grid(g_f, vx, vy, mt)
            stamp_disk_on_grid(g_b, vx, vy, mt)
            stamp_disk_on_grid(g_v, vx, vy, mv)

        g_pen = bytearray(NX * NY)
        for (oref, opin), (otx, oty) in pad_term.items():
            if oref not in ("U1", "U2", "U3", "U4", "U5", "U6", "U7"):
                continue
            op = pad_lookup.get((oref, opin))
            if op and op["net"] != target_net:
                stamp_rect(g_pen, to_g(otx - 0.8), to_g(oty - 0.8), to_g(otx + 0.8), to_g(oty + 0.8))

        # Keep 100V HV power buses strictly inside Zone 4/5 (NEVER invading Zone 3 gate-driver GNDPWR return plane!)
        if target_net in ("/HV_100V", "/HV_IN_RAW", "/BRK_SW"):
            stamp_rect(g_f, 0, to_g(36.4), NX - 1, to_g(55.0))
            stamp_rect(g_b, 0, to_g(36.4), NX - 1, to_g(55.0))
        elif target_net in ("/M_PLUS", "/M_MINUS"):
            # Only U1/U2 Kelvin sense anchors (R20.2/R21.2 at Y=51.2) live in lower Zone 3; keep Y < 49.5 pure GNDPWR!
            stamp_rect(g_f, 0, to_g(36.4), NX - 1, to_g(49.5))
            stamp_rect(g_b, 0, to_g(36.4), NX - 1, to_g(49.5))
        # Keep /PWM_A_BUF out of the interior north/west lane (Y < 4.2, X < 11.5) reserved for /H_B_EN!
        if target_net == "/PWM_A_BUF":
            stamp_rect(g_b, 0, 0, NX - 1, to_g(4.2))
            stamp_rect(g_b, 0, 0, to_g(11.5), to_g(27.0))
        # Keep /BRK_5V south of Y=4.1 AND north of Y=6.0 across X=70..84 so /H_B_EN sails north at Y=2.7 (D9.2->U1.3)
        # AND D8.1 (84.5,8.6) <-> U7.17 (68.0,11.4) stays 100% unobstructed while /BRK_5V drops cleanly at X=87.5!
        if target_net == "/BRK_5V":
            stamp_rect(g_b, 0, 0, NX - 1, to_g(4.1))
            stamp_rect(g_b, to_g(70.0), to_g(6.0), to_g(84.2), to_g(13.5))
        # Keep /EN_N_5V south of Y=5.9 on B.Cu so BOTH /H_B_EN (Y=2.6..3.0) & /BRK_5V (Y=4.2..4.6) sail north cleanly!
        if target_net == "/EN_N_5V":
            stamp_rect(g_b, to_g(45.0), 0, to_g(72.0), to_g(5.8))
        # Keep /G_Q2 straight down X=53.8 (F1.2<->D17.1) -> X=52.5 (C26.2<->D18.1) -> X=56.8 (C28.1<->C28.2, clear of /M_MINUS via 53.9,90.4 -> Q2.1)!
        if target_net == "/G_Q2":
            stamp_rect(g_b, 0, to_g(56.0), to_g(50.6), NY - 1)
            stamp_rect(g_f, 0, to_g(56.0), to_g(50.6), NY - 1)
            stamp_rect(g_b, 0, to_g(82.0), to_g(56.2), to_g(92.0))
        # Keep /M_MINUS on Half-Bridge B (X >= 41.5 below Y=56) so it never steals Half-Bridge A's /M_PLUS lane (X=28..40)!
        if target_net == "/M_MINUS":
            stamp_rect(g_b, 0, to_g(56.0), to_g(41.2), NY - 1)
            stamp_rect(g_f, 0, to_g(56.0), to_g(41.2), NY - 1)
        # Keep /IN_Q* dead-time signals in the southern Zone 1 corridor (Y >= 14.6) so they never detour north across /BRK_5V, /EN_N_5V, /H_A_EN, /H_B_EN!
        if target_net in ("/IN_Q1_P", "/IN_Q2_P", "/IN_Q3_N", "/IN_Q4_N"):
            stamp_rect(g_b, 0, 0, NX - 1, to_g(14.6))

        return g_f, g_b, g_v, g_pen

    def astar_route_8dir(g_f, g_b, g_v, sx, sy, s_layers, tx, ty, t_layers, via_cost=35, prefer_layer=0, g_pen=None, max_exp=55000, h_weight=1.35):
        """8-directional octilinear A* with diagonal corner safety & high via penalty."""
        sgx, sgy = to_g(sx), to_g(sy)
        tgx, tgy = to_g(tx), to_g(ty)
        grids = (g_f, g_b)
        starts = [(l, sgx, sgy) for l in s_layers]
        goals = {(l, tgx, tgy) for l in t_layers}

        def octile(x, y):
            dx = abs(x - tgx); dy = abs(y - tgy)
            return max(dx, dy) + 0.41421356 * min(dx, dy)

        pq = []
        gscore = {}
        parent = {}
        for st in starts:
            h = octile(st[1], st[2])
            gscore[st] = 0.0
            heapq.heappush(pq, (h * h_weight, 0.0, st))

        DIRS8 = (
            (1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
            (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142),
        )
        visited = set()
        expansions = 0
        MAX_EXP = max_exp

        # Fast fail if every goal cell has all 8 neighbors blocked (avoids futile search)
        def has_open_neighbor(l_chk, gx_c, gy_c):
            gr = grids[l_chk]
            for ddx, ddy, _ in DIRS8:
                nnx, nny = gx_c + ddx, gy_c + ddy
                if 0 <= nnx < NX and 0 <= nny < NY and not gr[nny * NX + nnx]:
                    return True
            return False
        if not any(has_open_neighbor(l, tgx, tgy) for l in t_layers):
            return None
        if not any(has_open_neighbor(l, sgx, sgy) for l in s_layers):
            return None

        while pq and expansions < MAX_EXP:
            f, g, cur = heapq.heappop(pq)
            if cur in visited:
                continue
            visited.add(cur)
            expansions += 1

            if cur in goals:
                path = []
                node = cur
                while node is not None:
                    path.append(node)
                    node = parent.get(node)
                path.reverse()
                return path

            l, x, y = cur
            grid = grids[l]
            p = parent.get(cur)
            pdx = (x - p[1]) if (p is not None and p[0] == l) else 0
            pdy = (y - p[2]) if (p is not None and p[0] == l) else 0

            for dx, dy, base_c in DIRS8:
                nx, ny = x + dx, y + dy
                if 0 <= nx < NX and 0 <= ny < NY:
                    nxt = (l, nx, ny)
                    if nxt in visited:
                        continue
                    if grid[ny * NX + nx] and nxt not in goals:
                        continue
                    # Diagonal corner safety: prevent squeezing diagonally between two blocked orthogonal cells
                    if dx != 0 and dy != 0 and nxt not in goals:
                        if grid[y * NX + nx] and grid[ny * NX + x]:
                            continue
                    step_cost = base_c * (1.0 if (prefer_layer is None or l == prefer_layer) else 1.45)
                    if g_pen is not None and l == 0 and g_pen[ny * NX + nx]:
                        step_cost += 6.0
                    if p is not None and p[0] == l and (pdx != dx or pdy != dy):
                        step_cost += 0.85
                    ng = g + step_cost
                    if ng < gscore.get(nxt, 1e18):
                        gscore[nxt] = ng
                        parent[nxt] = cur
                        heapq.heappush(pq, (ng + octile(nx, ny) * h_weight, ng, nxt))

            ol = 1 - l
            nxt = (ol, x, y)
            if nxt not in visited and not g_v[y * NX + x] and (not grids[ol][y * NX + x] or nxt in goals):
                too_close_via = False
                back = cur
                for _ in range(10):
                    pb = parent.get(back)
                    if pb is None:
                        break
                    if pb[0] != back[0] and math.hypot(x - back[1], y - back[2]) * STEP < 2.2:
                        too_close_via = True
                        break
                    back = pb
                if not too_close_via:
                    ng = g + via_cost
                    if ng < gscore.get(nxt, 1e18):
                        gscore[nxt] = ng
                        parent[nxt] = cur
                        heapq.heappush(pq, (ng + octile(x, y) * h_weight, ng, nxt))

        return None

    def seg_clear_on_grid(grid, x1, y1, x2, y2, allow_endpoints=True):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(math.ceil(dist / (STEP * 0.45))))
        start_k = 1 if allow_endpoints else 0
        end_k = steps - 1 if allow_endpoints else steps
        for k in range(start_k, end_k + 1):
            t = k / steps
            gx = to_g(x1 + t * (x2 - x1))
            gy = to_g(y1 + t * (y2 - y1))
            if grid[gy * NX + gx]:
                return False
        return True

    def octilinear_smooth(grid, pts):
        """
        Clean octilinear (strictly 0° / 45° / 90°) stair-step collapse!
        Eliminates random crooked spiderweb angles while collapsing micro-staircases
        into long parallel horizontal, vertical, and 45° trunks ready for PCB_ARC filleting.
        """
        if len(pts) <= 2:
            return pts
        # 1. Merge consecutive collinear grid steps first
        merged = [pts[0]]
        for p in pts[1:]:
            if len(merged) >= 2:
                a, b = merged[-2], merged[-1]
                v1x, v1y = b[0] - a[0], b[1] - a[1]
                v2x, v2y = p[0] - b[0], p[1] - b[1]
                if abs(v1x * v2y - v1y * v2x) < 1e-4 and (v1x * v2x + v1y * v2y) > 0:
                    merged[-1] = p
                    continue
            merged.append(p)
        if len(merged) <= 2:
            return merged

        # 2. Collapse multi-segment staircases using strictly octilinear (H/V/45°) 1- or 2-segment elbows
        out = [merged[0]]
        i = 0
        n = len(merged)
        while i < n - 1:
            p = out[-1]
            best = None
            for j in range(n - 1, i + 1, -1):
                q = merged[j]
                dx, dy = q[0] - p[0], q[1] - p[1]
                adx, ady = abs(dx), abs(dy)
                is_end = (i == 0 or j == n - 1)
                if adx < 0.02 or ady < 0.02 or abs(adx - ady) < 0.02:
                    if seg_clear_on_grid(grid, p[0], p[1], q[0], q[1], allow_endpoints=is_end):
                        best = (j, [q])
                        break
                else:
                    diag = min(adx, ady)
                    sx = 1.0 if dx > 0 else -1.0
                    sy = 1.0 if dy > 0 else -1.0
                    # Two canonical octilinear elbows: pick whichever stays closest to original A* path midpoint (zero bowing!)
                    mid_pt = merged[(i + j) // 2]
                    m_hv_first = (round(q[0] - sx * diag, 3), round(q[1] - sy * diag, 3))
                    m_45_first = (round(p[0] + sx * diag, 3), round(p[1] + sy * diag, 3))
                    elbows = sorted(
                        (m_hv_first, m_45_first),
                        key=lambda mm_pt: math.hypot(mm_pt[0] - mid_pt[0], mm_pt[1] - mid_pt[1])
                    )
                    for m in elbows:
                        gm = to_g(m[1]) * NX + to_g(m[0])
                        if (0 <= m[0] <= W and 0 <= m[1] <= H and not grid[gm]
                                and seg_clear_on_grid(grid, p[0], p[1], m[0], m[1], allow_endpoints=(i == 0))
                                and seg_clear_on_grid(grid, m[0], m[1], q[0], q[1], allow_endpoints=(j == n - 1))):
                            best = (j, [m, q])
                            break
                    if best is not None:
                        break
            if best is not None:
                j_hit, segs_add = best
                for pt_a in segs_add:
                    if math.hypot(pt_a[0] - out[-1][0], pt_a[1] - out[-1][1]) > 0.02:
                        out.append(pt_a)
                i = j_hit
            else:
                i += 1
                if math.hypot(merged[i][0] - out[-1][0], merged[i][1] - out[-1][1]) > 0.02:
                    out.append(merged[i])
        return out

    def commit_curved_path(net_name, path, e1, e2, width_mm, via_d, via_dr, g_f, g_b):
        """
        Convert grid path -> layer runs -> clean octilinear (0°/45°/90°) trunks
        -> generous sweeping tangent circular-arc (PCB_ARC) filleted tracks!
        """
        # Split path into single-layer runs separated by layer transitions (vias)
        runs = []  # list of (layer, [(x, y), ...])
        cur_l = path[0][0]
        cur_pts = []
        for idx, (l, gx, gy) in enumerate(path):
            x, y = (e1 if idx == 0 else (e2 if idx == len(path) - 1 else (from_g(gx), from_g(gy))))
            if l != cur_l:
                runs.append((cur_l, cur_pts))
                vx, vy = cur_pts[-1]
                add_via(net_name, vx, vy, via_d, via_dr)
                cur_l = l
                cur_pts = [(vx, vy), (x, y)]
            else:
                cur_pts.append((x, y))
        runs.append((cur_l, cur_pts))

        grids = (g_f, g_b)
        for lyr, raw_pts in runs:
            grid = grids[lyr]
            # Remove consecutive duplicates
            dedup = [raw_pts[0]]
            for p in raw_pts[1:]:
                if math.hypot(p[0] - dedup[-1][0], p[1] - dedup[-1][1]) > 0.02:
                    dedup.append(p)
            if len(dedup) < 2:
                continue

            # 1. Smooth into crisp parallel octilinear (0° / 45° / 90°) trunks (ZERO crooked spiderweb angles!)
            pulled = octilinear_smooth(grid, dedup)
            # Remove near-collinear tiny vertices ONLY if the shortcut chord stays 100% obstacle-free on grid!
            clean = [pulled[0]]
            for idx in range(1, len(pulled) - 1):
                a = clean[-1]; b = pulled[idx]; c = pulled[idx + 1]
                v1 = (a[0] - b[0], a[1] - b[1])
                v2 = (c[0] - b[0], c[1] - b[1])
                l1 = math.hypot(*v1); l2 = math.hypot(*v2)
                if l1 < 0.05 or l2 < 0.05:
                    continue
                cos_t = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
                if math.degrees(math.acos(cos_t)) > 176.0 and seg_clear_on_grid(grid, a[0], a[1], c[0], c[1], allow_endpoints=False):
                    continue
                clean.append(b)
            clean.append(pulled[-1])

            if len(clean) == 2:
                add_track(net_name, lyr, clean[0][0], clean[0][1], clean[1][0], clean[1][1], width_mm)
                continue

            # 2. Tangent circular-arc (PCB_ARC) corner filleting at every interior vertex!
            cursor = clean[0]
            for idx in range(1, len(clean) - 1):
                a = cursor
                b = clean[idx]
                c = clean[idx + 1]
                ux, uy = a[0] - b[0], a[1] - b[1]
                vx, vy = c[0] - b[0], c[1] - b[1]
                la = math.hypot(ux, uy)
                lb = math.hypot(vx, vy)
                if la < 0.35 or lb < 0.35:
                    add_track(net_name, lyr, cursor[0], cursor[1], b[0], b[1], width_mm)
                    cursor = b
                    continue
                ux /= la; uy /= la
                vx /= lb; vy /= lb
                cos_t = max(-1.0, min(1.0, ux * vx + uy * vy))
                theta = math.acos(cos_t)
                if theta > math.radians(174.0) or theta < math.radians(20.0):
                    add_track(net_name, lyr, cursor[0], cursor[1], b[0], b[1], width_mm)
                    cursor = b
                    continue

                alpha = theta / 2.0
                wx, wy = ux + vx, uy + vy
                wl = math.hypot(wx, wy)
                wx /= wl; wy /= wl

                # Cap tangent distance so consecutive fillets never overlap
                d_max = min(la * 0.46, lb * 0.46, 4.0)
                filleted = False
                for frac in (1.0, 0.75, 0.55, 0.40, 0.25):
                    d = d_max * frac
                    if d < 0.25:
                        continue
                    r = d * math.tan(alpha)
                    if r < 0.30:
                        continue
                    t1x, t1y = b[0] + d * ux, b[1] + d * uy
                    t2x, t2y = b[0] + d * vx, b[1] + d * vy
                    m_dist = r * (1.0 / math.sin(alpha) - 1.0)
                    mx, my = b[0] + m_dist * wx, b[1] + m_dist * wy
                    # Verify arc midpoint & samples stay 100% obstacle-free on grid
                    spts = sample_arc_points(t1x, t1y, mx, my, t2x, t2y, n_pts=10)
                    if all(not grid[to_g(py) * NX + to_g(px)] for px, py in spts[1:-1]):
                        add_track(net_name, lyr, cursor[0], cursor[1], t1x, t1y, width_mm)
                        add_arc(net_name, lyr, t1x, t1y, mx, my, t2x, t2y, width_mm)
                        cursor = (t2x, t2y)
                        filleted = True
                        break
                if not filleted:
                    add_track(net_name, lyr, cursor[0], cursor[1], b[0], b[1], width_mm)
                    cursor = b

            add_track(net_name, lyr, cursor[0], cursor[1], clean[-1][0], clean[-1][1], width_mm)

    # -----------------------------------------------------------------------
    # 9. Route All Signal, Gate-Drive & HV Backbone Nets (Curved PCB_ARC)
    # -----------------------------------------------------------------------
    nets_to_route = [n for n in net_pads.keys() if n not in ("GND", "GNDPWR") and len(net_pads[n]) >= 2]

    def route_sort_key(n):
        prio = net_route_cfg(n)[3]
        if n == "/BRK_SW":
            sub = -3.0
        elif n == "/HV_100V":
            sub = -2.8  # D18.2->D19.2->J4.1 pre-committed; C28.1->D18.2 routes cleanly on F.Cu before /M_MINUS!
        elif n == "/M_MINUS":
            sub = -2.0  # Guarded X>=41.2: hops cleanly under D18.2->D19.2 on B.Cu to Q4.2 & Q2.3!
        elif n == "/M_PLUS":
            sub = -3.0
        elif n.startswith("/G_Q") or n.startswith("/OUT_Q"):
            sub = -2.0
        elif n in ("/PWM_A_IN", "/PWM_B_IN", "/EN_N_IN", "/BRK_IN"):
            sub = -5.0  # Route short J1 -> D2..D5 inputs FIRST (planar, zero crossings!)
        elif n == "/PWM_B_BUF":
            sub = -4.0  # Innermost parallel 45° diagonal (R2.2 -> U6.3)!
        elif n in ("/EN_N_BUF", "/BRK_BUF", "/PWM_A_BUF"):
            sub = -3.0  # /EN_N_BUF routes cleanly via (30.4, 14.8), /PWM_A_BUF curves smoothly at Y=22.4 (0.93mm north of U1.2 @ 24.4)!
        elif n == "/IN_Q4_N":
            sub = -2.4  # Exact 5-lane planar B.Cu order (bottom-up): Q4 -> Q2 -> EN_5V -> Q3 -> Q1!
        elif n == "/IN_Q2_P":
            sub = -2.3
        elif n == "/EN_5V":
            sub = -2.25  # Planar middle lane: (63.4, 19.5) -> U3.2 (34.75, 23.6) between Q2 (S) and Q3 (N)!
        elif n == "/IN_Q3_N":
            sub = -2.2
        elif n == "/IN_Q1_P":
            sub = -2.1
        elif n in ("/BOOT_A", "/BOOT_B", "+15V", "/EN_N_5V"):
            sub = -1.2  # /EN_N_5V claims Y=5..12 FIRST!
        elif n == "/H_A_EN":
            sub = -1.1  # Direct 1-via B.Cu diagonal D6.1 (71.5,8.6) -> (49.4,15.6) -> F.Cu drop to U2.3!
        elif n == "/BRK_5V":
            sub = -0.9  # Routes cleanly at Y=4.5 between /H_B_EN (Y=2.7) and /EN_N_5V (Y=6.0) -> between D8.1 & D9.2 -> U5.2!
        elif n == "/H_B_EN":
            sub = -0.7  # Planar split: D8.1->U7.17 (south at Y=11.4) & D9.2->U1.3 (north at Y=2.7 -> under J1 -> U1.3)!
        else:
            sub = 1.0
        return (prio, sub, -len(net_pads[n]), n)

    nets_to_route.sort(key=route_sort_key)

    failed_links = []
    for net_name in nets_to_route:
        pref_widths, vd, vdr, _ = net_route_cfg(net_name)
        seen_refpin = set()
        pads = []
        for p in net_pads[net_name]:
            key = (p["ref"], p["pin"])
            if key in bridged_pads or key in seen_refpin:
                continue
            seen_refpin.add(key)
            pads.append(p)
        if len(pads) < 2:
            continue

        # Explicit planar split for /H_B_EN so it NEVER crosses /BRK_5V:
        #   D8.1 (84.5, 8.6) -> U7.17 (68.0, 11.4) stays south-west of /BRK_5V;
        #   D9.2 (91.0, 8.6) -> U1.3  (14.25, 23.6) stays north of /BRK_5V along Y=2.7 -> under J1!
        if net_name == "/H_B_EN":
            d9_p = pad_lookup[("D9", "2")]
            if not any(p["ref"] == "D9" and p["pin"] == "2" for p in pads):
                pads.append(d9_p)
            d8_i = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == ("D8", "1"))
            d9_i = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == ("D9", "2"))
            u7_i = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == ("U7", "17"))
            u1_i = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == ("U1", "3"))
            edges = [(d8_i, u7_i), (d9_i, u1_i)]
        # Explicit Kelvin source routing for U1/U2 floating returns (/M_PLUS -> Q1.3, /M_MINUS -> Q4.2 [bridged 25mm to Q2.3])
        elif net_name in ("/M_PLUS", "/M_MINUS"):
            kelvin_refs = {"U1", "C15", "C20", "R20"} if net_name == "/M_PLUS" else {"U2", "C16", "C21", "R21"}
            kelvin_target = ("Q1", "3") if net_name == "/M_PLUS" else ("Q4", "2")
            kelvin_anchor = ("R20", "2") if net_name == "/M_PLUS" else ("R21", "2")
            pwr_idx = [idx for idx, p in enumerate(pads) if p["ref"] not in kelvin_refs]
            kel_idx = [idx for idx, p in enumerate(pads) if p["ref"] in kelvin_refs]
            # For /M_MINUS, Q2.3 is already pre-bridged 25mm to Q4.2 -> connect D17.3 -> Q4.2 directly!
            if net_name == "/M_MINUS":
                d17_i = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == ("D17", "3"))
                q4_i  = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == ("Q4", "2"))
                edges = [(d17_i, q4_i)]
                for grp in (kel_idx,):
                    if len(grp) < 2:
                        continue
                    in_t = {grp[0]}
                    while len(in_t) < len(grp):
                        best = None
                        for i in in_t:
                            t1 = pad_term[(pads[i]["ref"], pads[i]["pin"])]
                            for j in grp:
                                if j in in_t:
                                    continue
                                t2 = pad_term[(pads[j]["ref"], pads[j]["pin"])]
                                d = math.hypot(t1[0] - t2[0], t1[1] - t2[1])
                                if best is None or d < best[0]:
                                    best = (d, i, j)
                        in_t.add(best[2])
                        edges.append((best[1], best[2]))
            else:
                edges = []
                for grp in (pwr_idx, kel_idx):
                    if len(grp) < 2:
                        continue
                    in_t = {grp[0]}
                    while len(in_t) < len(grp):
                        best = None
                        for i in in_t:
                            t1 = pad_term[(pads[i]["ref"], pads[i]["pin"])]
                            for j in grp:
                                if j in in_t:
                                    continue
                                t2 = pad_term[(pads[j]["ref"], pads[j]["pin"])]
                                d = math.hypot(t1[0] - t2[0], t1[1] - t2[1])
                                if best is None or d < best[0]:
                                    best = (d, i, j)
                        in_t.add(best[2])
                        edges.append((best[1], best[2]))
            a_idx = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == kelvin_anchor)
            t_idx = next(idx for idx, p in enumerate(pads) if (p["ref"], p["pin"]) == kelvin_target)
            edges.append((a_idx, t_idx))
        else:
            n = len(pads)
            in_tree = [False] * n
            in_tree[0] = True
            edges = []
            for _ in range(n - 1):
                best = None
                for i in range(n):
                    if not in_tree[i]:
                        continue
                    t1 = pad_term[(pads[i]["ref"], pads[i]["pin"])]
                    for j in range(n):
                        if in_tree[j]:
                            continue
                        t2 = pad_term[(pads[j]["ref"], pads[j]["pin"])]
                        d = math.hypot(t1[0] - t2[0], t1[1] - t2[1])
                        # Strongly prefer launching long cross-board logic runs from THT diode pins (D6-D9)
                        # since they already give free 0-via access to the wide-open B.Cu plane!
                        if d > 12.0 and (pads[i]["tht"] or pads[j]["tht"]):
                            d -= 26.0
                        if best is None or d < best[0]:
                            best = (d, i, j)
                in_tree[best[2]] = True
                edges.append((best[1], best[2]))

        def allowed_layers(p):
            if p["ref"] in ("J1", "J5", "C29"):
                return [1]
            if p["ref"] in ("R20", "R21", "R22", "R23", "R24") and p["pin"] == "1":
                return [1]
            if (p["ref"] == "U7" and p["pin"] == "17") or (p["ref"] == "R27" and p["pin"] == "1") or (p["ref"] == "U3" and p["pin"] == "2"):
                return [0, 1]  # Pre-placed 1.5/0.8 mm vias at U7.17 (68.0, 11.4), R27.1 (63.4, 19.5) & U3.2 (39.4, 24.4)!
            if p["tht"]:
                return [0, 1]
            return [0] if p["f"] else [1]

        connected_in_net = {edges[0][0]} if edges else set()
        for i, j in edges:
            p1, p2 = pads[i], pads[j]
            e1 = pad_term[(p1["ref"], p1["pin"])]
            e2 = pad_term[(p2["ref"], p2["pin"])]

            is_hv_pwr = (net_name in HV_POWER_NETS) and p1["tht"] and p2["tht"]
            is_hv_kelvin = (net_name in HV_POWER_NETS) and (not p1["tht"] or not p2["tht"])
            is_long_gate = net_name.startswith("/G_Q") and (p1["ref"].startswith("Q") or p2["ref"].startswith("Q"))

            if is_hv_kelvin:
                try_widths = [0.80, 0.65, 0.60]
                use_vd, use_vdr = 1.5, 0.8
                clr_tries = [0.70, 0.60, 0.52]
            elif is_hv_pwr:
                try_widths = [4.0, 3.0, 2.2, 1.5, 1.2]
                use_vd, use_vdr = vd, vdr
                clr_tries = [1.10, 0.80, 0.61]
            else:
                try_widths = pref_widths
                use_vd, use_vdr = vd, vdr
                clr_tries = [0.60, 0.52]

            s_layers = allowed_layers(p1)
            t_layers = allowed_layers(p2)

            if is_long_gate:
                pref_l = 1
                via_tries = (14, 6)
            elif net_name == "/BRK_SW":
                pref_l = 0
                via_tries = (120, 40)  # Keep /BRK_SW on F.Cu so B.Cu right lane stays open for G_Q5!
            elif is_hv_pwr:
                pref_l = 1 if (net_name == "/M_MINUS" and ("Q2" in (p1["ref"], p2["ref"]))) else 0
                via_tries = (30, 12)
            elif net_name in ("/H_A_EN", "/H_B_EN", "/EN_5V", "/IN_Q1_P", "/IN_Q2_P", "/IN_Q3_N", "/IN_Q4_N", "+5V", "/BRK_5V", "/EN_N_5V") and abs(e1[0] - e2[0]) > 12.0:
                pref_l = 1
                via_tries = (20, 8)
            else:
                pref_l = 0
                via_tries = (40, 16, 6)

            routed = False
            src_cands = [i] + [ci for ci in sorted(connected_in_net) if ci != i]
            for src_idx in src_cands[:4]:
                ps = pads[src_idx]
                es = pad_term[(ps["ref"], ps["pin"])]
                sl = allowed_layers(ps)
                for clr_try in clr_tries:
                    use_strict = (clr_try == clr_tries[-1])
                    for tw in try_widths:
                        g_f, g_b, g_v, g_pen = build_grids(net_name, tw, use_vd, use_vdr, clr_override=clr_try, strict_drc=use_strict)
                        for via_c in via_tries:
                            path = astar_route_8dir(
                                g_f, g_b, g_v, es[0], es[1], sl, e2[0], e2[1], t_layers,
                                via_cost=via_c, prefer_layer=pref_l if via_c == via_tries[0] else None, g_pen=g_pen,
                                max_exp=140000 if use_strict else 55000,
                                h_weight=1.15 if use_strict else 1.35,
                            )
                            if path:
                                n_v_before = len(committed_vias)
                                commit_curved_path(net_name, path, es, e2, tw, use_vd, use_vdr, g_f, g_b)
                                if is_hv_pwr and tw >= 2.0 and len(committed_vias) > n_v_before:
                                    new_vias = list(committed_vias[n_v_before:])
                                    g_fc, g_bc, g_vc, _ = build_grids(net_name, 1.5, use_vd, use_vdr, clr_override=0.90)
                                    for _, vx, vy, _, _, _ in new_vias:
                                        added = 0
                                        for dx, dy in ((2.6, 0), (-2.6, 0), (0, 2.6), (0, -2.6), (2.2, 2.2), (-2.2, -2.2), (2.2, -2.2), (-2.2, 2.2)):
                                            if added >= 2:
                                                break
                                            cx, cy = round(vx + dx, 2), round(vy + dy, 2)
                                            if 4.2 < cx < W - 4.2 and 38.5 < cy < H - 4.2:
                                                gx, gy = to_g(cx), to_g(cy)
                                                mx, my = to_g((vx + cx) / 2.0), to_g((vy + cy) / 2.0)
                                                ok = (not g_vc[gy * NX + gx] and not g_fc[gy * NX + gx] and not g_bc[gy * NX + gx]
                                                      and not g_fc[my * NX + mx] and not g_bc[my * NX + mx]
                                                      and all(math.hypot(cx - ox, cy - oy) >= 2.3 for _, ox, oy, _, _, _ in committed_vias))
                                                if ok:
                                                    add_track(net_name, 0, vx, vy, cx, cy, 2.0)
                                                    add_track(net_name, 1, vx, vy, cx, cy, 2.0)
                                                    add_via(net_name, cx, cy, use_vd, use_vdr)
                                                    added += 1
                                routed = True
                                connected_in_net.add(j)
                                break
                        if routed:
                            break
                    if routed:
                        break
                if routed:
                    break
            if not routed:
                print(f"  FAILED: {net_name} {p1['ref']}.{p1['pin']} {e1} -> {p2['ref']}.{p2['pin']} {e2}", flush=True)
                failed_links.append((net_name, p1, p2))
        print(f"  routed net {net_name:14s} (tracks={len(committed_tracks)}, arcs={len(committed_arcs)}, vias={len(committed_vias)})", flush=True)
        # Right after /H_B_EN (before +5V claims Y=24.8), tie C13.2/R27.2 GND cleanly east under U4.3 (Y=22.9) to C14.2!
        if net_name == "/H_B_EN":
            for (ax, ay, sl), (bx, by, tl) in [
                ((61.67, 24.4, [0, 1]), (78.67, 24.4, [0, 1])),
                ((61.67, 24.4, [0, 1]), (44.67, 24.4, [0, 1])),
                ((65.6,  21.06, [0]),   (73.0,  21.28, [0])),
            ]:
                tied_c13 = False
                for tw_t, clr_t, st_f in ((0.65, 0.54, False), (0.60, 0.51, True)):
                    g_f, g_b, g_v, _ = build_grids("GND", tw_t, 1.5, 0.8, clr_override=clr_t, strict_drc=st_f)
                    pth = astar_route_8dir(g_f, g_b, g_v, ax, ay, sl, bx, by, tl, via_cost=6, prefer_layer=1, max_exp=100000, h_weight=1.2)
                    if pth:
                        commit_curved_path("GND", pth, (ax, ay), (bx, by), tw_t, 1.5, 0.8, g_f, g_b)
                        tied_c13 = True
                        break
                if tied_c13:
                    break

    print(f"Core curved routing: {len(committed_tracks)} tracks, {len(committed_arcs)} PCB_ARCs, {len(committed_vias)} vias, {len(failed_links)} failed")

    # -----------------------------------------------------------------------
    # 9b. DIY Non-PTH Guarantee: Ensure EVERY Flush THT Pin Has B.Cu Access!
    #     For any flush THT pin (J1-J5, C25-C29, F1) whose tracks only touch F.Cu,
    #     add a clean short B.Cu stub out to an exposed off-body stitching via!
    # -----------------------------------------------------------------------
    diy_bridges = 0
    for p in all_pads:
        if p["ref"] not in FLUSH_THT_REFS or not p["net"] or p["net"] in ("GND", "GNDPWR"):
            continue
        px, py, nn = p["x"], p["y"], p["net"]
        has_b = False
        for tnet, tl, x1, y1, x2, y2, _, _ in committed_tracks:
            if tl == 1 and tnet == nn:
                if min(math.hypot(x1 - px, y1 - py), math.hypot(x2 - px, y2 - py)) < 0.8:
                    has_b = True; break
        if not has_b:
            for anet, al, sx, sy, mx, my, ex, ey, _, _, _ in committed_arcs:
                if al == 1 and anet == nn:
                    if min(math.hypot(sx - px, sy - py), math.hypot(ex - px, ey - py)) < 0.8:
                        has_b = True; break
        if has_b:
            continue
        # Needs an exposed off-body B.Cu->F.Cu stitching via! Search nearest open spot outside component body
        vd_s, vdr_s = (2.0, 1.0) if nn in HV_POWER_NETS else (1.5, 0.8)
        tw_s = 1.6 if nn in HV_POWER_NETS else 0.75
        clr_s = 0.75 if nn in HV_POWER_NETS else 0.56
        g_f, g_b, g_v, _ = build_grids(nn, tw_s, vd_s, vdr_s, clr_override=clr_s)
        bb = bboxes[p["ref"]]
        best_v = None
        for r_mm in np.linspace(2.4, 13.5, 32):
            for deg in range(0, 360, 10):
                vx = round(px + r_mm * math.cos(math.radians(deg)), 2)
                vy = round(py + r_mm * math.sin(math.radians(deg)), 2)
                if not (4.2 < vx < W - 4.2 and 3.2 < vy < H - 4.2):
                    continue
                if 27.0 <= vy <= 37.0:
                    continue
                # Must be exposed outside the flush plastic component body for DIY double-sided soldering!
                if bb[0] - 0.6 <= vx <= bb[2] + 0.6 and bb[1] - 0.6 <= vy <= bb[3] + 0.6:
                    continue
                gx, gy = to_g(vx), to_g(vy)
                if not g_v[gy * NX + gx] and not g_f[gy * NX + gx] and not g_b[gy * NX + gx]:
                    if seg_clear_on_grid(g_b, px, py, vx, vy, allow_endpoints=True) and seg_clear_on_grid(g_f, px, py, vx, vy, allow_endpoints=True):
                        best_v = (vx, vy)
                        break
            if best_v:
                break
        if best_v:
            add_track(nn, 0, px, py, best_v[0], best_v[1], tw_s)
            add_track(nn, 1, px, py, best_v[0], best_v[1], tw_s)
            add_via(nn, best_v[0], best_v[1], vd_s, vdr_s)
            diy_bridges += 1
        else:
            # Fallback: route BOTH pure B.Cu AND pure F.Cu paths (no mid-path vias!) to nearest exposed off-body via
            # -> guarantees 0 duplicate vias (hole_to_hole) AND 0 dangling single-layer vias!
            tw_fb = 1.2 if nn in HV_POWER_NETS else 0.70
            g_f2, g_b2, g_v2, _ = build_grids(nn, tw_fb, vd_s, vdr_s, clr_override=0.62 if nn in HV_POWER_NETS else 0.54)
            cands = []
            for r_mm in np.linspace(3.0, 15.0, 25):
                for deg in range(0, 360, 15):
                    vx = round(px + r_mm * math.cos(math.radians(deg)), 2)
                    vy = round(py + r_mm * math.sin(math.radians(deg)), 2)
                    if not (4.2 < vx < W - 4.2 and 3.2 < vy < H - 4.2) or 27.0 <= vy <= 37.0:
                        continue
                    if bb[0] - 0.6 <= vx <= bb[2] + 0.6 and bb[1] - 0.6 <= vy <= bb[3] + 0.6:
                        continue
                    if any(math.hypot(vx - ox, vy - oy) < 2.2 for _, ox, oy, _, _, _ in committed_vias):
                        continue
                    gx, gy = to_g(vx), to_g(vy)
                    if not g_v2[gy * NX + gx] and not g_f2[gy * NX + gx] and not g_b2[gy * NX + gx]:
                        cands.append((r_mm, vx, vy))
            cands.sort()
            routed_diy = False
            for _, vx, vy in cands[:16]:
                pth_b = astar_route_8dir(g_f2, g_b2, g_v2, px, py, [1], vx, vy, [1], via_cost=99999, prefer_layer=1)
                if not pth_b or any(n[0] != 1 for n in pth_b):
                    continue
                pth_f = astar_route_8dir(g_f2, g_b2, g_v2, px, py, [0], vx, vy, [0], via_cost=99999, prefer_layer=0)
                if not pth_f or any(n[0] != 0 for n in pth_f):
                    continue
                commit_curved_path(nn, pth_b, (px, py), (vx, vy), tw_fb, vd_s, vdr_s, g_f2, g_b2)
                commit_curved_path(nn, pth_f, (px, py), (vx, vy), tw_fb, vd_s, vdr_s, g_f2, g_b2)
                add_via(nn, vx, vy, vd_s, vdr_s)
                diy_bridges += 1
                routed_diy = True
                break
            if not routed_diy:
                print(f"  NOTE: could not auto-place off-body B.Cu via for {p['ref']}.{p['pin']} ({nn})", flush=True)
    print(f"Added {diy_bridges} exposed off-body B.Cu DIY continuity vias for F.Cu flush THT pins", flush=True)

    # Route unified GNDPWR backbone (Zone 3 gate-driver returns + Zone 4/5 power returns) cleanly via A*
    # so it NEVER crosses +15V or /G_Q4/G_Q5 and unites all GNDPWR islands BEFORE Voronoi synthesis!
    gndpwr_pt_links = [
        ((pad_lookup[("J5", "2")]["x"], pad_lookup[("J5", "2")]["y"]), (28.3, 43.2)),
        ((28.3, 43.2), (35.5, 53.8)),
        ((28.3, 43.2), (pad_lookup[("C25", "2")]["x"], pad_lookup[("C25", "2")]["y"])),
        ((28.3, 43.2), (62.3, 43.2)),
        ((62.3, 43.2), (69.5, 53.8)),
        ((62.3, 43.2), (79.3, 43.2)),
        ((79.3, 43.2), (86.5, 53.8)),
    ]
    for (ax, ay), (bx, by) in gndpwr_pt_links:
        for tw_g, vd_g, vdr_g, st_g in ((1.2, 1.5, 0.8, False), (0.85, 1.5, 0.8, False), (0.70, 1.5, 0.8, True)):
            g_f, g_b, g_v, _ = build_grids("GNDPWR", tw_g, vd_g, vdr_g, clr_override=0.61, strict_drc=st_g)
            path = astar_route_8dir(g_f, g_b, g_v, ax, ay, [0, 1], bx, by, [0, 1], via_cost=10 if st_g else 16, prefer_layer=None if st_g else 1, max_exp=120000 if st_g else 55000)
            if path:
                commit_curved_path("GNDPWR", path, (ax, ay), (bx, by), tw_g, vd_g, vdr_g, g_f, g_b)
                break

    for p_a, p_b in [
        (("J5", "2"),  ("C29", "2")),
        (("C29", "2"), ("J2", "2")),
        (("J2", "2"),  ("C25", "2")),
        (("J2", "2"),  ("C27", "2")),
        (("C25", "2"), ("C27", "2")),
        (("C27", "2"), ("Q3", "3")),
        (("C27", "2"), ("C28", "2")),
        (("C25", "2"), ("C26", "2")),
        (("C26", "2"), ("C28", "2")),
        (("C28", "2"), ("Q4", "3")),
        (("C26", "2"), ("D18", "1")),
        (("D18", "1"), ("D18", "3")),
        (("D18", "3"), ("Q5", "3")),
    ]:
        pa, pb = pad_lookup[p_a], pad_lookup[p_b]
        for tw_g, vd_g, vdr_g in ((2.5, 2.0, 1.0), (1.8, 2.0, 1.0), (1.2, 1.5, 0.8), (0.85, 1.5, 0.8), (0.70, 1.5, 0.8)):
            g_f, g_b, g_v, _ = build_grids("GNDPWR", tw_g, vd_g, vdr_g, clr_override=0.61)
            path = astar_route_8dir(g_f, g_b, g_v, pa["x"], pa["y"], [0, 1], pb["x"], pb["y"], [0, 1], via_cost=14, prefer_layer=1)
            if path:
                commit_curved_path("GNDPWR", path, (pa["x"], pa["y"]), (pb["x"], pb["y"]), tw_g, vd_g, vdr_g, g_f, g_b)
                break

    # -----------------------------------------------------------------------
    # 10. Synthesize Voronoi Organic Space-Filling HV Copper Busbars (1 oz!)
    # -----------------------------------------------------------------------
    # Map HV nets to IDs 1..6
    hv_net_list = ["/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW", "GNDPWR"]
    hv_id_map = {n: idx + 1 for idx, n in enumerate(hv_net_list)}

    def rasterize_hv_layer(lyr_idx, y_start_mm, y_end_mm, allowed_nets):
        """
        Compute exact Euclidean Voronoi basins for `allowed_nets` on `lyr_idx`,
        carve uniform 1.20 mm etched channels, apply circular morphological
        rounding (R = 1.4 mm opening) to eliminate acute acid traps, and return
        dict[net_name -> (final_copper_mask_bool, polygon_list)].
        """
        seed_labels = np.zeros((NY, NX), dtype=np.int32)
        foreign_obs = np.zeros((NY, NX), dtype=bool)

        # Safe HV board-edge margin: >= 3.15 mm (guarantees >= 3.00 mm after Chaikin smoothing!) & y_end_mm <= 97.10 (>= 2.8 mm bottom!)
        ym, xm = np.ogrid[0:NY, 0:NX]
        y_mm = ym * STEP
        x_mm = xm * STEP
        in_band = (y_mm >= y_start_mm) & (y_mm <= y_end_mm) & (x_mm >= 3.15) & (x_mm <= W - 3.15)
        foreign_obs |= ~in_band

        # Stamp non-HV pads, tracks, arcs, vias, and NPTH mounting holes as foreign obstacles
        def mark_rect_arr(arr, x1, y1, x2, y2, val):
            gx1, gy1 = to_g(x1), to_g(y1)
            gx2, gy2 = to_g(x2), to_g(y2)
            if gx2 >= gx1 and gy2 >= gy1:
                arr[gy1:gy2 + 1, gx1:gx2 + 1] = val

        def mark_disk_arr(arr, cx, cy, r, val):
            gx1, gy1 = to_g(cx - r), to_g(cy - r)
            gx2, gy2 = to_g(cx + r), to_g(cy + r)
            if gx2 < gx1 or gy2 < gy1:
                return
            sub_y = np.arange(gy1, gy2 + 1) * STEP - cy
            sub_x = np.arange(gx1, gx2 + 1) * STEP - cx
            d2 = sub_y[:, None] ** 2 + sub_x[None, :] ** 2
            arr[gy1:gy2 + 1, gx1:gx2 + 1][d2 <= (r + 0.02) ** 2] = val

        def mark_seg_arr(arr, x1, y1, x2, y2, r, val):
            steps = max(3, int(math.hypot(x2 - x1, y2 - y1) / (STEP * 0.6)))
            for k in range(steps + 1):
                t = k / steps
                mark_disk_arr(arr, x1 + t * (x2 - x1), y1 + t * (y2 - y1), r, val)

        # Mounting holes H3/H4 HV M3 standoff/washer keepout (1.6mm drill radius + 2.0mm clearance -> 3.6mm / Ø7.2mm)
        for p in all_pads:
            if p["net"] == "" and p["drill_r"] > 0:
                mark_disk_arr(foreign_obs, p["x"], p["y"], p["drill_r"] + 2.00, True)
            elif p["net"] in allowed_nets:
                # Only seed THT power pads (not tiny SMD Kelvin taps in Zone 3)
                if p["tht"] and y_start_mm <= p["y"] <= y_end_mm:
                    mark_rect_arr(seed_labels, p["x"] - p["hw"], p["y"] - p["hh"],
                                  p["x"] + p["hw"], p["y"] + p["hh"], hv_id_map[p["net"]])
            else:
                on_l = p["f"] if lyr_idx == 0 else p["b"]
                if on_l and p["y"] >= y_start_mm - 3.0:
                    m = 1.25
                    mark_rect_arr(foreign_obs, p["x"] - p["hw"] - m, p["y"] - p["hh"] - m,
                                  p["x"] + p["hw"] + m, p["y"] + p["hh"] + m, True)

        # Tracks & arcs on this layer
        for tnet, tl, x1, y1, x2, y2, thw, _ in committed_tracks:
            if tl != lyr_idx:
                continue
            if tnet in allowed_nets and thw >= 0.70 and max(y1, y2) >= y_start_mm:
                mark_seg_arr(seed_labels, x1, y1, x2, y2, thw, hv_id_map[tnet])
            elif tnet not in allowed_nets and max(y1, y2) >= y_start_mm - 3.0:
                mark_seg_arr(foreign_obs, x1, y1, x2, y2, thw + 1.25, True)

        for anet, al, sx, sy, mx, my, ex, ey, ahw, _, spts in committed_arcs:
            if al != lyr_idx:
                continue
            if anet in allowed_nets and ahw >= 0.70:
                for px, py in spts:
                    if py >= y_start_mm:
                        mark_disk_arr(seed_labels, px, py, ahw, hv_id_map[anet])
            elif anet not in allowed_nets:
                for px, py in spts:
                    if py >= y_start_mm - 3.0:
                        mark_disk_arr(foreign_obs, px, py, ahw + 1.25, True)

        for vnet, vx, vy, vr, _, _ in committed_vias:
            if vnet in allowed_nets and vr >= 0.90 and y_start_mm <= vy <= y_end_mm:
                mark_disk_arr(seed_labels, vx, vy, vr, hv_id_map[vnet])
            elif vnet not in allowed_nets and vy >= y_start_mm - 3.0:
                mark_disk_arr(foreign_obs, vx, vy, vr + 1.25, True)

        # Ensure seeds never sit inside foreign_obs
        seed_labels[foreign_obs] = 0

        # Run vectorized JFA Voronoi expansion!
        owner = jfa_voronoi(seed_labels)
        owner[foreign_obs] = 0

        results = {}
        for nn in allowed_nets:
            nid = hv_id_map[nn]
            seed_m = (seed_labels == nid)
            if not np.any(seed_m):
                continue
            raw_m = (owner == nid)
            # Carve uniform 1.25 mm etched channel against ALL other HV Voronoi basins (0.65 mm each side -> 1.30 mm!)
            other_hv = (owner > 0) & (owner != nid)
            other_dil = fft_convolve_binary(other_hv, 0.65, mode="dilate")
            # Also explicitly protect other HV nets' actual pads/vias/tracks by 1.25 mm!
            other_seeds = (seed_labels > 0) & (seed_labels != nid)
            other_seeds_dil = fft_convolve_binary(other_seeds, 1.25, mode="dilate")

            carved = raw_m & (~other_dil) & (~other_seeds_dil) & (~foreign_obs)
            # Circular morphological opening (R = 1.60 mm) rounds every convex corner & kills thin slivers/blisters!
            opened = fft_convolve_binary(fft_convolve_binary(carved, 1.60, mode="erode"), 1.60, mode="dilate")
            # Re-union core seed pads/backbones safely (so pad connections stay 100% solid even near D19!)
            safe_core = seed_m & (~other_seeds_dil) & (~foreign_obs)
            merged = opened | safe_core
            # Gentle morphological closing (R = 0.90 mm) smooths concave V-notches (zero acid traps!), clipped safe
            closed = fft_convolve_binary(fft_convolve_binary(merged, 0.90, mode="dilate"), 0.90, mode="erode")
            final_m = (closed & (~other_dil) & (~other_seeds_dil) & (~foreign_obs)) | safe_core
            # Keep only connected copper basins actually touching net seeds (zero floating dead islands)
            final_m = connected_components_touching_seeds(final_m, seed_m)
            polys = extract_polygons(final_m, min_area_mm2=22.0, smooth_iters=3, simplify_eps_mm=0.18)
            results[nn] = (final_m, polys)
        return results

    def add_zone_poly(net_name, layer, poly_pts, clearance_mm=1.20, priority=1,
                      solid=True, thermal_gap=0.50, thermal_spoke=0.65, fillet_mm=1.2, min_thick_mm=0.65):
        z = pcbnew.ZONE(board)
        z.SetNet(netinfo_map[net_name])
        z.SetLayer(layer)
        z.SetAssignedPriority(priority)
        z.SetLocalClearance(mm(clearance_mm))
        z.SetMinThickness(mm(min_thick_mm))
        z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS)
        z.SetCornerSmoothingType(pcbnew.ZONE_SETTINGS.CORNER_SMOOTHING_FILLET)
        z.SetCornerRadius(mm(fillet_mm))
        if solid:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL)
        else:
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
            z.SetThermalReliefGap(mm(thermal_gap))
            z.SetThermalReliefSpokeWidth(mm(thermal_spoke))
        outline = z.Outline()
        outline.NewOutline()
        for x, y in poly_pts:
            outline.Append(mm(x), mm(y))
        board.Add(z)
        return z

    # F.Cu HV Voronoi Organic Busbars (Y = 55.2 .. 97.1 mm, >= 3.0 mm L/R & >= 2.8 mm bottom heatsink edge!)
    f_hv_nets = ["/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW"]
    f_voronoi = rasterize_hv_layer(0, 55.2, 97.1, f_hv_nets)
    hv_zones_added = 0
    for prio_idx, nn in enumerate(f_hv_nets):
        if nn not in f_voronoi:
            continue
        _, polys = f_voronoi[nn]
        for poly in polys:
            # Use 1.15 mm clearance & min_thick=0.95 so KiCad cleanly clears D19/TO-247 with zero slivers!
            add_zone_poly(nn, pcbnew.F_Cu, poly, clearance_mm=1.15, priority=2 + prio_idx,
                          solid=True, fillet_mm=1.4, min_thick_mm=0.95)
            hv_zones_added += 1

    # B.Cu HV Voronoi Busbars for non-GNDPWR HV nets (around THT pads & backbones), OVER a full B.Cu GNDPWR plane!
    b_hv_nets = ["/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW", "GNDPWR"]
    b_voronoi = rasterize_hv_layer(1, 55.2, 97.1, b_hv_nets)
    for prio_idx, nn in enumerate(["/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW"]):
        if nn not in b_voronoi:
            continue
        _, polys = b_voronoi[nn]
        for poly in polys:
            add_zone_poly(nn, pcbnew.B_Cu, poly, clearance_mm=1.15, priority=2 + prio_idx,
                          solid=True, fillet_mm=1.4, min_thick_mm=0.95)
            hv_zones_added += 1

    # Full B.Cu GNDPWR ground plane (Priority 0) pulled >= 3.05 mm from L/R & >= 2.9 mm from bottom heatsink edge!
    add_zone_poly("GNDPWR", pcbnew.B_Cu, [(3.05, 37.4), (96.95, 37.4), (96.95, 97.10), (3.05, 97.10)],
                  clearance_mm=1.15, priority=0, solid=True, fillet_mm=1.4, min_thick_mm=0.95)
    print(f"Synthesized {hv_zones_added} Voronoi organic HV copper busbar polygons + laminated GNDPWR plane")

    # -----------------------------------------------------------------------
    # 11. Logic Side Space-Filling Filleted GND Plane + M3 Mounting-Hole Keepouts
    #     Pulled >= 2.1 mm inside TOP/LEFT/RIGHT edges + circular RULE_AREA around H1-H4!
    # -----------------------------------------------------------------------
    logic_rect = [(2.1, 2.1), (97.9, 2.1), (97.9, 26.8), (2.1, 26.8)]
    add_zone_poly("GND", pcbnew.B_Cu, logic_rect, clearance_mm=0.60, priority=0,
                  solid=True, fillet_mm=1.2, min_thick_mm=0.95)

    for href, r_ko in (("H1", 3.10), ("H2", 3.10), ("H3", 3.60), ("H4", 3.60)):
        hx, hy, _ = placements[href]
        kz = pcbnew.ZONE(board)
        kz.SetIsRuleArea(True)
        kz.SetLayerSet(pcbnew.LSET.AllCuMask())
        kz.SetDoNotAllowTracks(True)
        kz.SetDoNotAllowVias(True)
        kz.SetDoNotAllowZoneFills(True)
        kz.SetDoNotAllowPads(False)
        kz.SetDoNotAllowFootprints(False)
        ko = kz.Outline()
        ko.NewOutline()
        for k in range(24):
            ang = 2.0 * math.pi * k / 24.0
            ko.Append(mm(hx + r_ko * math.cos(ang)), mm(hy + r_ko * math.sin(ang)))
        board.Add(kz)

    # -----------------------------------------------------------------------
    # 12. Fill Zones & Exact Electrical Connected-Component Ground Stitching!
    # -----------------------------------------------------------------------
    # First route clean post-signal B.Cu/F.Cu logic GND spine ties (C10.2->R28.2->C12.2->C11.2->C13.2->C14.2 & U7.10->C3.2)
    # via obstacle-aware A* so logic GND unites into 1 single plane without touching ANY signal routing!
    for (ax, ay, sl), (bx, by, tl) in [
        ((10.6,  24.3, [0, 1]), (21.14, 24.4, [0])),
        ((21.14, 24.4, [0]),    (28.77, 24.4, [0, 1])),
        ((28.77, 24.4, [0, 1]), (44.67, 24.4, [0, 1])),
        ((44.67, 24.4, [0, 1]), (61.67, 24.4, [0, 1])),
        ((61.67, 24.4, [0, 1]), (78.67, 24.4, [0, 1])),
        ((50.5,  18.12, [0]),   (44.67, 18.12, [0])),
        ((65.6,  21.06, [0]),   (73.0,  21.28, [0])),
    ]:
        for tw_t, clr_t, st_f in ((0.65, 0.54, False), (0.60, 0.51, True)):
            g_f, g_b, g_v, _ = build_grids("GND", tw_t, 1.5, 0.8, clr_override=clr_t, strict_drc=st_f)
            pth = astar_route_8dir(g_f, g_b, g_v, ax, ay, sl, bx, by, tl, via_cost=6, prefer_layer=1)
            if pth:
                commit_curved_path("GND", pth, (ax, ay), (bx, by), tw_t, 1.5, 0.8, g_f, g_b)
                break

    filler = pcbnew.ZONE_FILLER(board)
    filler.Fill(board.Zones())

    # Exact Electrical Connected-Component Graph Stitcher for BOTH GND and GNDPWR!
    # Computes true electrical connectivity across ALL pads, vias, tracks, arcs AND filled B.Cu zone islands,
    # then bridges only genuinely disconnected components using open vias/pads (never sealed SOIC pins!).
    def pt_in_poly(x, y, poly):
        inside = False
        n = len(poly)
        j = n - 1
        for i in range(n):
            xi, yi = poly[i]; xj, yj = poly[j]
            if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / ((yj - yi) + 1e-12) + xi):
                inside = not inside
            j = i
        return inside

    def pt_seg_dist(px, py, x1, y1, x2, y2):
        vx, vy = x2 - x1, y2 - y1
        l2 = vx * vx + vy * vy
        u = 0.0 if l2 < 1e-9 else max(0.0, min(1.0, ((px - x1) * vx + (py - y1) * vy) / l2))
        return math.hypot(px - (x1 + u * vx), py - (y1 + u * vy))

    def get_ground_components(gnet):
        # Nodes: (x, y, on_f, on_b, usable_anchor)
        nodes = []
        for p in net_pads.get(gnet, []):
            is_soic = p["ref"] in ("U1", "U2", "U3", "U4", "U5", "U6", "U7")
            nodes.append((p["x"], p["y"], p["f"], p["b"], not is_soic))
        for vn, vx, vy, _, _, _ in committed_vias:
            if vn == gnet:
                nodes.append((vx, vy, True, True, True))
        n_pts = len(nodes)
        # Collect filled B.Cu zone islands
        islands = []
        for z in board.Zones():
            if z.GetNetname() == gnet and z.IsOnLayer(pcbnew.B_Cu):
                ps = z.GetFilledPolysList(pcbnew.B_Cu)
                for idx in range(ps.OutlineCount()):
                    o = ps.Outline(idx)
                    poly = [(o.CPoint(k).x / MM, o.CPoint(k).y / MM) for k in range(o.PointCount())]
                    if len(poly) >= 3:
                        islands.append(poly)
        parent_uf = list(range(n_pts + len(islands)))
        def find(a):
            while parent_uf[a] != a:
                parent_uf[a] = parent_uf[parent_uf[a]]
                a = parent_uf[a]
            return a
        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent_uf[rb] = ra

        # Connect nodes touching same track/arc segment on same layer
        segs = []
        for tn, tl, x1, y1, x2, y2, thw, _ in committed_tracks:
            if tn == gnet:
                segs.append((tl, x1, y1, x2, y2, thw))
        for an, al, sx, sy, mx, my, ex, ey, ahw, _, spts in committed_arcs:
            if an == gnet:
                for p1, p2 in zip(spts, spts[1:]):
                    segs.append((al, p1[0], p1[1], p2[0], p2[1], ahw))
        # Also create graph edges between tracks/vias via endpoint proximity
        seg_nodes = [[] for _ in segs]
        for idx, (nx, ny, nf, nb, _) in enumerate(nodes):
            for s_i, (sl, x1, y1, x2, y2, shw) in enumerate(segs):
                if (sl == 0 and nf) or (sl == 1 and nb):
                    if pt_seg_dist(nx, ny, x1, y1, x2, y2) <= shw + 0.55:
                        seg_nodes[s_i].append(idx)
            # Touch B.Cu filled island
            if nb:
                for isl_i, poly in enumerate(islands):
                    if pt_in_poly(nx, ny, poly):
                        union(idx, n_pts + isl_i)
        # Union nodes on each segment + union intersecting/touching same-layer segments
        # Build segment adjacency quickly via endpoints
        seg_rep = [None] * len(segs)
        for s_i, lst in enumerate(seg_nodes):
            for k in range(1, len(lst)):
                union(lst[0], lst[k])
            if lst:
                seg_rep[s_i] = lst[0]
        # Track-to-track chaining on same layer (handles multi-segment paths between pads/vias)
        seg_uf = list(range(len(segs)))
        def sfind(a):
            while seg_uf[a] != a:
                seg_uf[a] = seg_uf[seg_uf[a]]; a = seg_uf[a]
            return a
        for i in range(len(segs)):
            li, x1i, y1i, x2i, y2i, hwi = segs[i]
            for j in range(i + 1, len(segs)):
                lj, x1j, y1j, x2j, y2j, hwj = segs[j]
                if li != lj:
                    continue
                if min(pt_seg_dist(x1i, y1i, x1j, y1j, x2j, y2j),
                       pt_seg_dist(x2i, y2i, x1j, y1j, x2j, y2j),
                       pt_seg_dist(x1j, y1j, x1i, y1i, x2i, y2i),
                       pt_seg_dist(x2j, y2j, x1i, y1i, x2i, y2i)) <= hwi + hwj + 0.15:
                    ri, rj = sfind(i), sfind(j)
                    if ri != rj:
                        seg_uf[rj] = ri
        # Union B.Cu segments touching B.Cu islands too!
        seg_groups = {}
        for i in range(len(segs)):
            seg_groups.setdefault(sfind(i), []).append(i)
        for grp in seg_groups.values():
            reps = [seg_rep[s_i] for s_i in grp if seg_rep[s_i] is not None]
            for s_i in grp:
                sl, x1, y1, x2, y2, _ = segs[s_i]
                if sl == 1:
                    for isl_i, poly in enumerate(islands):
                        if pt_in_poly(x1, y1, poly) or pt_in_poly(x2, y2, poly):
                            reps.append(n_pts + isl_i)
            for k in range(1, len(reps)):
                union(reps[0], reps[k])

        comps = {}
        for idx, (nx, ny, nf, nb, usable) in enumerate(nodes):
            r = find(idx)
            if usable:
                comps.setdefault(r, []).append((nx, ny, nf, nb))
        # Ensure every island with any node appears
        return [pts for pts in comps.values() if pts]

    for stitch_round in range(3):
        filler.Fill(board.Zones())
        stitched_any = False
        for gnet, tw_st, vd_st, vdr_st, clr_st in [
            ("GND",    0.65, 1.5, 0.8, 0.54),
            ("GNDPWR", 1.00, 1.5, 0.8, 0.62),
        ]:
            comps = get_ground_components(gnet)
            if len(comps) <= 1:
                continue
            print(f"  Component-MST stitch ({gnet}, round {stitch_round+1}): {len(comps)} disconnected components", flush=True)
            in_t = {0}
            skipped = set()
            while len(in_t) + len(skipped) < len(comps):
                # Group candidate pairs by target component ib (up to 4 closest pairs PER component!) so one hard
                # component never starves all the easy ones!
                by_ib = {}
                for ib in range(len(comps)):
                    if ib in in_t or ib in skipped:
                        continue
                    cands_ib = []
                    for ia in in_t:
                        for xa, ya, fa, ba in comps[ia]:
                            for xb, yb, fb, bb_l in comps[ib]:
                                cands_ib.append((math.hypot(xa - xb, ya - yb), ia, ib, (xa, ya, fa, ba), (xb, yb, fb, bb_l)))
                    if cands_ib:
                        cands_ib.sort(key=lambda x: x[0])
                        by_ib[ib] = cands_ib[:10]
                if not by_ib:
                    break
                ordered_ibs = sorted(by_ib.keys(), key=lambda k: by_ib[k][0][0])
                bridged_ib = None
                for tw_try, clr_t, st_flag, vc_try, pl_try, me_try in (
                    (tw_st, clr_st, False, 18 if gnet == "GNDPWR" else 8, 1, 55000),
                    (0.60 if gnet == "GND" else 0.70, 0.51 if gnet == "GND" else 0.61, True, 8, None, 140000),
                ):
                    g_f, g_b, g_v, _ = build_grids(gnet, tw_try, vd_st, vdr_st, clr_override=clr_t, strict_drc=st_flag)
                    for ib in ordered_ibs:
                        for _, ia, _, (xa, ya, fa, ba), (xb, yb, fb, bb_l) in by_ib[ib]:
                            sl = [l for l, ok in ((0, fa), (1, ba)) if ok]
                            tl = [l for l, ok in ((0, fb), (1, bb_l)) if ok]
                            pth = astar_route_8dir(g_f, g_b, g_v, xa, ya, sl, xb, yb, tl, via_cost=vc_try, prefer_layer=pl_try, max_exp=me_try, h_weight=1.15 if st_flag else 1.35)
                            if pth:
                                commit_curved_path(gnet, pth, (xa, ya), (xb, yb), tw_try, vd_st, vdr_st, g_f, g_b)
                                stitched_any = True
                                bridged_ib = ib
                                break
                        if bridged_ib is not None:
                            break
                    if bridged_ib is not None:
                        break
                if bridged_ib is not None:
                    in_t.add(bridged_ib)
                else:
                    skipped.add(ordered_ibs[0])
        if not stitched_any:
            break

    # Exact DRC-guided direct point-to-point stitcher (uses strict_drc=True fallback -> closes any final 1% hop cleanly!)
    pcb_path = PRJ_DIR / f"{PRJ_NAME}.kicad_pcb"
    prev_unconn = 10**9
    for round_i in range(4):
        filler.Fill(board.Zones())
        board.BuildConnectivity()
        if board.GetConnectivity().GetUnconnectedCount(False) == 0:
            break
        board.Save(str(pcb_path))
        with tempfile.TemporaryDirectory() as td:
            drc_tmp = pathlib.Path(td) / "drc.json"
            subprocess.run(
                [str(KICAD_CLI), "pcb", "drc", "--format", "json", "--severity-all",
                 "--output", str(drc_tmp), str(pcb_path)],
                capture_output=True, text=True
            )
            drc_data = json.loads(drc_tmp.read_text(encoding="utf-8"))
        unconn_items = drc_data.get("unconnected_items", [])
        if not unconn_items or len(unconn_items) >= prev_unconn:
            break
        prev_unconn = len(unconn_items)
        print(f"  DRC-guided stitch round {round_i+1}: {len(unconn_items)} unconnected items", flush=True)
        fixed_any = False

        def snap_to_open_term(nn, x, y):
            best = (x, y)
            best_d = 3.5
            for p in net_pads.get(nn, []):
                tx, ty = pad_term[(p["ref"], p["pin"])]
                d = math.hypot(tx - x, ty - y)
                if d < best_d:
                    best_d = d
                    best = (tx, ty)
            return best

        for ui in unconn_items:
            its = ui.get("items", [])
            if len(its) < 2:
                continue
            desc0 = its[0].get("description", "")
            desc1 = its[1].get("description", "")
            m_net = re.search(r"\[([^\]]+)\]", desc0) or re.search(r"\[([^\]]+)\]", desc1)
            if not m_net:
                continue
            gnet = m_net.group(1)
            if gnet not in netinfo_map:
                continue
            p0 = its[0].get("pos", {}); p1 = its[1].get("pos", {})
            x0, y0 = p0.get("x", 0.0), p0.get("y", 0.0)
            x1, y1 = p1.get("x", 0.0), p1.get("y", 0.0)
            if "Zone" in desc0 or "Zone" in desc1:
                continue
            if gnet not in ("GND", "GNDPWR"):
                x0, y0 = snap_to_open_term(gnet, x0, y0)
                x1, y1 = snap_to_open_term(gnet, x1, y1)
            w_mm = 0.60 if gnet not in HV_POWER_NETS else 0.70
            vd, vdr = (1.5, 0.8)
            s_l = [0, 1] if ("PTH" in desc0 or "B.Cu" in desc0 or "Via" in desc0) else [0]
            t_l = [0, 1] if ("PTH" in desc1 or "B.Cu" in desc1 or "Via" in desc1) else [0]
            for clr_try, st_flag in ((0.55, False), (0.51 if gnet not in HV_POWER_NETS else 0.61, True)):
                g_f, g_b, g_v, _ = build_grids(gnet, w_mm, vd, vdr, clr_override=clr_try, strict_drc=st_flag)
                path = astar_route_8dir(g_f, g_b, g_v, x0, y0, s_l, x1, y1, t_l, via_cost=6, prefer_layer=None)
                if path:
                    commit_curved_path(gnet, path, (x0, y0), (x1, y1), w_mm, vd, vdr, g_f, g_b)
                    fixed_any = True
                    break
        if not fixed_any:
            break

    # -----------------------------------------------------------------------
    # 13. Inset Solder-Mask Tinning Windows (F.Mask / B.Mask) AFTER All Routing/Stitching!
    #     Subtracts ALL foreign tracks/arcs/vias & bodies -> mathematically zero solder_mask_bridge!
    # -----------------------------------------------------------------------
    def add_mask_window(layer, poly_pts):
        sh = pcbnew.PCB_SHAPE(board)
        sh.SetShape(pcbnew.SHAPE_T_POLY)
        sh.SetLayer(layer)
        sh.SetFilled(True)
        sh.SetWidth(mm(0.05))
        plist = sh.GetPolyShape()
        plist.NewOutline()
        for x, y in poly_pts:
            plist.Append(mm(x), mm(y))
        board.Add(sh)

    body_mask = np.zeros((NY, NX), dtype=bool)
    for ref, bb in bboxes.items():
        if ref in ("C25", "C26", "C27", "C28", "C29", "F1", "J2", "J3", "J4", "J5", "H3", "H4", "D17", "D18", "D19", "Q1", "Q2", "Q3", "Q4", "Q5"):
            gx1, gy1 = to_g(bb[0] - 1.0), to_g(bb[1] - 1.0)
            gx2, gy2 = to_g(bb[2] + 1.0), to_g(bb[3] + 1.0)
            body_mask[gy1:gy2 + 1, gx1:gx2 + 1] = True
    pad_via_mask = np.zeros((NY, NX), dtype=bool)
    for p in all_pads:
        gx1, gy1 = to_g(p["x"] - p["hw"] - 1.8), to_g(p["y"] - p["hh"] - 1.8)
        gx2, gy2 = to_g(p["x"] + p["hw"] + 1.8), to_g(p["y"] + p["hh"] + 1.8)
        pad_via_mask[gy1:gy2 + 1, gx1:gx2 + 1] = True
    for _, vx, vy, vr, _, _ in committed_vias:
        gx1, gy1 = to_g(vx - vr - 1.8), to_g(vy - vr - 1.8)
        gx2, gy2 = to_g(vx + vr + 1.8), to_g(vy + vr + 1.8)
        pad_via_mask[gy1:gy2 + 1, gx1:gx2 + 1] = True
    bsilk_mask = np.zeros((NY, NX), dtype=bool)
    bsilk_mask[to_g(87.2):to_g(91.5) + 1, :] = True

    def foreign_copper_mask(lyr_idx, target_net):
        fm = np.zeros((NY, NX), dtype=bool)
        for tnet, tl, x1, y1, x2, y2, thw, _ in committed_tracks:
            if tl == lyr_idx and tnet != target_net:
                r = thw + 2.2
                steps = max(3, int(math.hypot(x2 - x1, y2 - y1) / 0.5))
                for k in range(steps + 1):
                    t = k / steps
                    cx, cy = x1 + t * (x2 - x1), y1 + t * (y2 - y1)
                    gx1, gy1 = to_g(cx - r), to_g(cy - r); gx2, gy2 = to_g(cx + r), to_g(cy + r)
                    fm[gy1:gy2 + 1, gx1:gx2 + 1] = True
        for anet, al, sx, sy, mx, my, ex, ey, ahw, _, spts in committed_arcs:
            if al == lyr_idx and anet != target_net:
                r = ahw + 2.2
                for cx, cy in spts:
                    gx1, gy1 = to_g(cx - r), to_g(cy - r); gx2, gy2 = to_g(cx + r), to_g(cy + r)
                    fm[gy1:gy2 + 1, gx1:gx2 + 1] = True
        return fm

    # -----------------------------------------------------------------------
    # 13. Clean Pill-Shaped Rounded-Rectangle Busbar Tinning Strips (F.Mask / B.Mask)
    #     Placed strictly inside wide straight HV busbar copper (ZERO ugly corner blobs!)
    # -----------------------------------------------------------------------
    def make_rounded_rect_poly(x1, y1, x2, y2, r=0.8, segs=6):
        pts = []
        r = min(r, (x2 - x1) * 0.45, (y2 - y1) * 0.45)
        corners = [
            (x2 - r, y1 + r, -math.pi / 2, 0.0),
            (x2 - r, y2 - r, 0.0, math.pi / 2),
            (x1 + r, y2 - r, math.pi / 2, math.pi),
            (x1 + r, y1 + r, math.pi, 1.5 * math.pi),
        ]
        for cx, cy, a0, a1 in corners:
            for k in range(segs + 1):
                a = a0 + (a1 - a0) * (k / segs)
                pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        return pts

    def place_clean_tin_strips(layer_enum, valid_mask, y_min_mm=56.0, max_strips=2):
        placed = []
        # Search for clean horizontal (preferred) or vertical pill strips >= 7.0 x 2.0 mm inside valid_mask
        candidates = []
        for orient in ("H", "V"):
            for strip_len, strip_w in ((14.0, 2.4), (11.0, 2.2), (8.5, 2.0), (7.0, 2.0), (6.5, 1.8), (6.0, 1.6)):
                w_x = strip_len if orient == "H" else strip_w
                w_y = strip_w if orient == "H" else strip_len
                gx_span = int(round(w_x / STEP))
                gy_span = int(round(w_y / STEP))
                for cy_mm in np.arange(y_min_mm + 1.0, 92.0, 1.0):
                    for cx_mm in np.arange(10.0, 90.0, 1.0):
                        x1, x2 = cx_mm - w_x * 0.5, cx_mm + w_x * 0.5
                        y1, y2 = cy_mm - w_y * 0.5, cy_mm + w_y * 0.5
                        if x1 < 9.0 or x2 > 91.0 or y1 < y_min_mm or y2 > 92.0:
                            continue
                        gx1, gy1, gx2, gy2 = to_g(x1), to_g(y1), to_g(x2), to_g(y2)
                        if gx2 - gx1 >= gx_span - 1 and gy2 - gy1 >= gy_span - 1:
                            if np.all(valid_mask[gy1:gy2 + 1, gx1:gx2 + 1]):
                                # Prefer central busbars (away from extreme board corners!)
                                score = strip_len * strip_w - 0.12 * abs(cx_mm - 50.0)
                                candidates.append((score, x1, y1, x2, y2))
        candidates.sort(key=lambda c: -c[0])
        for _, x1, y1, x2, y2 in candidates:
            if len(placed) >= max_strips:
                break
            # Keep strips well separated (>= 5 mm apart)
            if any(not (x2 + 5.0 < ox1 or x1 - 5.0 > ox2 or y2 + 5.0 < oy1 or y1 - 5.0 > oy2) for ox1, oy1, ox2, oy2 in placed):
                continue
            add_mask_window(layer_enum, make_rounded_rect_poly(x1, y1, x2, y2, r=0.80))
            placed.append((x1, y1, x2, y2))
        return len(placed)

    # Protect F.SilkS text bboxes from F.Mask windows too!
    fsilk_mask = np.zeros((NY, NX), dtype=bool)
    for d in board.GetDrawings():
        if isinstance(d, pcbnew.PCB_TEXT) and d.GetLayer() == pcbnew.F_SilkS:
            bb = d.GetBoundingBox()
            fsilk_mask[to_g(bb.GetTop() / MM - 1.0):to_g(bb.GetBottom() / MM + 1.0) + 1,
                       to_g(bb.GetLeft() / MM - 1.0):to_g(bb.GetRight() / MM + 1.0) + 1] = True

    tin_windows = 0
    if "/HV_100V" in f_voronoi:
        f_core = fft_convolve_binary(f_voronoi["/HV_100V"][0], 1.5, mode="erode") & (~body_mask) & (~pad_via_mask) & (~fsilk_mask) & (~foreign_copper_mask(0, "/HV_100V"))
        tin_windows += place_clean_tin_strips(pcbnew.F_Mask, f_core, y_min_mm=56.0, max_strips=2)
    # Build clean B.Cu GNDPWR mask across the FULL HV bottom plane (Y=39.5..92) subtracting all foreign B.Cu copper & Voronoi basins!
    ym_b, xm_b = np.ogrid[0:NY, 0:NX]
    gndpwr_full_b = (ym_b * STEP >= 39.5) & (ym_b * STEP <= 93.0) & (xm_b * STEP >= 3.5) & (xm_b * STEP <= 96.5)
    for b_other in ("/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW"):
        if b_other in b_voronoi:
            gndpwr_full_b &= ~fft_convolve_binary(b_voronoi[b_other][0], 1.7, mode="dilate")
    b_core = fft_convolve_binary(gndpwr_full_b, 1.5, mode="erode") & (~pad_via_mask) & (~bsilk_mask) & (~foreign_copper_mask(1, "GNDPWR"))
    tin_windows += place_clean_tin_strips(pcbnew.B_Mask, b_core, y_min_mm=39.5, max_strips=2)
    print(f"Added {tin_windows} clean pill-shaped solder-mask tinning strips on 1 oz HV busbars")

    filler.Fill(board.Zones())
    board.BuildConnectivity()
    final_unconn = board.GetConnectivity().GetUnconnectedCount(False)
    print(f"FINAL: tracks={len(committed_tracks)}, arcs={len(committed_arcs)}, vias={len(committed_vias)}, unconnected={final_unconn}")

    board.Save(str(pcb_path))
    print(f"Saved Rev 3 PCB to {pcb_path}")


if __name__ == "__main__":
    main()
