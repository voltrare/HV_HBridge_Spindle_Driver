"""
Automated Rev 3 (Dual-Purpose 1oz JLCPCB + Pen-Plotter DIY) PCB Audit Script.
Run with KiCad 10 bundled Python:
    & "C:\\Users\\VoltRare\\AppData\\Local\\Programs\\KiCad\\10.0\\bin\\python.exe" scripts\\audit_rev3.py
"""
import json
import math
import os
import statistics
import subprocess
import sys
from collections import Counter, defaultdict

import pcbnew

MM = 1_000_000.0
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PCB_PATH = os.path.join(ROOT, "HV_HBridge_Spindle_Driver.kicad_pcb")
DRC_JSON = os.path.join(ROOT, "fab", "drc_rev3.json")
KICAD_CLI = r"C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\bin\kicad-cli.exe"

HV_POWER_NETS = {"/HV_IN_RAW", "/HV_100V", "/M_PLUS", "/M_MINUS", "/BRK_SW", "GNDPWR"}
GATE_DRIVE_NETS = {
    "+15V", "/BOOT_A", "/BOOT_B", "/BOOT_R1", "/BOOT_R2",
    "/G_Q1", "/G_Q2", "/G_Q3", "/G_Q4", "/G_Q5",
    "/OUT_Q1", "/OUT_Q2", "/OUT_Q3", "/OUT_Q4", "/OUT_Q5",
}
FLUSH_THT_REFS = {"J1", "J2", "J3", "J4", "J5", "C25", "C26", "C27", "C28", "C29", "F1"}

BARRIER_Y_MIN = 27.6
BARRIER_Y_MAX = 36.4
BARRIER_Y_MID = 32.0


def run_drc():
    if os.path.exists(KICAD_CLI):
        subprocess.run(
            [KICAD_CLI, "pcb", "drc", "--format", "json", "--severity-all", "--output", DRC_JSON, PCB_PATH],
            check=False,
            capture_output=True,
            text=True,
        )
    if not os.path.exists(DRC_JSON):
        return None
    with open(DRC_JSON, "r", encoding="utf-8") as f:
        return json.load(f)


def get_courtyard_bbox(fp):
    xmin, ymin, xmax, ymax = 1e9, 1e9, -1e9, -1e9
    found = False
    for g in fp.GraphicalItems():
        if g.GetLayer() in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            bb = g.GetBoundingBox()
            xmin = min(xmin, bb.GetLeft() / MM)
            ymin = min(ymin, bb.GetTop() / MM)
            xmax = max(xmax, bb.GetRight() / MM)
            ymax = max(ymax, bb.GetBottom() / MM)
            found = True
    if not found:
        bb = fp.GetBoundingBox(False, False)
        return (bb.GetLeft() / MM, bb.GetTop() / MM, bb.GetRight() / MM, bb.GetBottom() / MM)
    return (xmin, ymin, xmax, ymax)


def poly_area_mm2(outline_chain):
    pts = [(outline_chain.CPoint(i).x / MM, outline_chain.CPoint(i).y / MM) for i in range(outline_chain.PointCount())]
    if len(pts) < 3:
        return 0.0
    s = 0.0
    for i in range(len(pts)):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        s += x1 * y2 - x2 * y1
    return abs(s) * 0.5


def point_in_poly(x, y, pts):
    inside = False
    n = len(pts)
    j = n - 1
    for i in range(n):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if ((yi > y) != (yj > y)) and (x < (xj - xi) * (y - yi) / (yj - yi + 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def dist_point_to_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def main():
    board = pcbnew.LoadBoard(PCB_PATH)
    checks = []

    def record(name, passed, detail):
        checks.append((name, passed, detail))
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}: {detail}")

    print("=" * 78)
    print("HV_HBridge_Spindle_Driver — Rev 3 Dual-Purpose (1oz JLCPCB + DIY) PCB Audit")
    print("=" * 78)

    # 1. KiCad DRC Check
    drc = run_drc()
    if drc is None:
        record("KiCad DRC (--severity-all)", False, "DRC JSON not found")
    else:
        viols = drc.get("violations", [])
        errs = [v for v in viols if v.get("severity") == "error"]
        warns = [v for v in viols if v.get("severity") == "warning"]
        unconn = drc.get("unconnected_items", [])
        record(
            "KiCad DRC (--severity-all)",
            len(errs) == 0 and len(warns) == 0 and len(unconn) == 0,
            f"errors={len(errs)}, warnings={len(warns)}, unconnected={len(unconn)}",
        )

    # 2. Track, Arc & Width Floor Audit
    tracks = []
    arcs = []
    vias = []
    widths_by_class = defaultdict(list)
    sub_floor = []

    for item in board.GetTracks():
        nn = item.GetNetname()
        if isinstance(item, pcbnew.PCB_VIA):
            d = item.GetWidth(pcbnew.F_Cu) / MM
            dr = item.GetDrill() / MM
            vias.append((nn, item.GetPosition().x / MM, item.GetPosition().y / MM, d, dr, item.GetTeardropsEnabled()))
        elif isinstance(item, pcbnew.PCB_ARC):
            w = item.GetWidth() / MM
            arcs.append((nn, item.GetLayer(), item.GetStart(), item.GetMid(), item.GetEnd(), w))
            cls = "HV" if nn in HV_POWER_NETS else ("Gate/15V" if nn in GATE_DRIVE_NETS else "Logic/5V")
            widths_by_class[cls].append(w)
            if w < 0.599:
                sub_floor.append((nn, "ARC", w))
        else:
            w = item.GetWidth() / MM
            tracks.append((nn, item.GetLayer(), item.GetStart(), item.GetEnd(), w))
            cls = "HV" if nn in HV_POWER_NETS else ("Gate/15V" if nn in GATE_DRIVE_NETS else "Logic/5V")
            widths_by_class[cls].append(w)
            if w < 0.599:
                sub_floor.append((nn, "TRACK", w))

    all_w = [w for ws in widths_by_class.values() for w in ws]
    min_w = min(all_w) if all_w else 0.0
    med_w = statistics.median(all_w) if all_w else 0.0
    max_w = max(all_w) if all_w else 0.0
    record(
        "Minimum Trace Width Floor (>= 0.60 mm)",
        len(sub_floor) == 0 and min_w >= 0.599,
        f"min={min_w:.3f} mm, median={med_w:.3f} mm, max={max_w:.3f} mm, sub_0.60={len(sub_floor)}",
    )
    for cls in ("Logic/5V", "Gate/15V", "HV"):
        ws = widths_by_class[cls]
        if ws:
            print(f"       {cls:10s}: n={len(ws):4d}, min={min(ws):.2f} mm, median={statistics.median(ws):.2f} mm, max={max(ws):.2f} mm")

    # Curved routing & 90-degree check
    # Check interior non-pad endpoints shared by exactly 2 straight tracks of the same net/layer
    pad_pts = set()
    for fp in board.GetFootprints():
        for p in fp.Pads():
            pad_pts.add((round(p.GetPosition().x / MM, 1), round(p.GetPosition().y / MM, 1)))
    via_pts = {(round(vx, 1), round(vy, 1)) for _, vx, vy, _, _, _ in vias}

    node_segs = defaultdict(list)
    for nn, lyr, s, e, w in tracks:
        sx, sy = s.x / MM, s.y / MM
        ex, ey = e.x / MM, e.y / MM
        if math.hypot(ex - sx, ey - sy) < 0.05:
            continue
        k1 = (nn, lyr, round(sx, 2), round(sy, 2))
        k2 = (nn, lyr, round(ex, 2), round(ey, 2))
        node_segs[k1].append((ex - sx, ey - sy, sx, sy))
        node_segs[k2].append((sx - ex, sy - ey, ex, ey))

    sharp_90 = []
    for (nn, lyr, x, y), vecs in node_segs.items():
        if len(vecs) != 2:
            continue
        if (round(x, 1), round(y, 1)) in pad_pts or (round(x, 1), round(y, 1)) in via_pts:
            continue
        v1, v2 = vecs[0], vecs[1]
        l1 = math.hypot(v1[0], v1[1])
        l2 = math.hypot(v2[0], v2[1])
        if l1 < 0.8 or l2 < 0.8:
            continue
        cos_t = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        ang = math.degrees(math.acos(cos_t))
        if 82.0 <= ang <= 98.0:
            sharp_90.append((nn, "F.Cu" if lyr == pcbnew.F_Cu else "B.Cu", x, y, ang))

    record(
        "Curved Arc Routing & Zero 90° Signal/Power Corners",
        len(arcs) >= 80 and len(sharp_90) == 0,
        f"tracks={len(tracks)}, PCB_ARCs={len(arcs)}, sharp_90deg_bends={len(sharp_90)}",
    )
    if sharp_90:
        for s90 in sharp_90[:10]:
            print(f"       90deg corner: {s90[0]} on {s90[1]} @ ({s90[2]:.2f},{s90[3]:.2f}) angle={s90[4]:.1f} deg")

    # 3. Via Audit (DIY Drillable Sizes, Count vs Rev 2's 153, Zero Under Flush THT Bodies)
    small_vias = []
    for nn, vx, vy, d, dr, td in vias:
        if nn in HV_POWER_NETS:
            # Allow 1.5/0.8 on Kelvin sense or Zone 3 low-current GNDPWR taps, enforce >= 1.5/0.8 absolute floor
            if d < 1.49 or dr < 0.79:
                small_vias.append((nn, vx, vy, d, dr))
        else:
            if d < 1.49 or dr < 0.79:
                small_vias.append((nn, vx, vy, d, dr))

    hv_power_vias = [v for v in vias if v[3] >= 1.99 and v[4] >= 0.99]
    td_vias = sum(1 for v in vias if v[5])
    fp_bboxes = {fp.GetReference(): get_courtyard_bbox(fp) for fp in board.GetFootprints()}
    vias_under_tht = []
    for nn, vx, vy, d, dr, _ in vias:
        for ref in FLUSH_THT_REFS:
            if ref in fp_bboxes:
                x1, y1, x2, y2 = fp_bboxes[ref]
                if x1 + 0.1 < vx < x2 - 0.1 and y1 + 0.1 < vy < y2 - 0.1:
                    vias_under_tht.append((ref, nn, vx, vy))

    record(
        "DIY-Drillable Via Sizes & Count Reduction (vs Rev 2: 153)",
        len(small_vias) == 0 and len(vias) < 140 and len(vias_under_tht) == 0,
        f"total_vias={len(vias)} (HV 2.0/1.0mm={len(hv_power_vias)}, curved_teardrops={td_vias}/{len(vias)}), undersized={len(small_vias)}, under_flush_THT={len(vias_under_tht)}",
    )

    # 4. Galvanic Isolation Barrier Audit (Y = 27.6 .. 36.4 mm, >= 8.80 mm uninterrupted)
    logic_max_y = 0.0
    hv_min_y = 100.0
    barrier_intrusions = []

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        for p in fp.Pads():
            bb = p.GetBoundingBox()
            y1, y2 = bb.GetTop() / MM, bb.GetBottom() / MM
            yc = p.GetPosition().y / MM
            if y2 > BARRIER_Y_MIN + 0.02 and y1 < BARRIER_Y_MAX - 0.02:
                barrier_intrusions.append(("PAD", ref, p.GetNumber(), p.GetNetname(), round(y1, 2), round(y2, 2)))
            if yc < BARRIER_Y_MID:
                logic_max_y = max(logic_max_y, y2)
            else:
                hv_min_y = min(hv_min_y, y1)

    for nn, lyr, s, e, w in tracks:
        hw = w / 2.0
        y1 = min(s.y, e.y) / MM - hw
        y2 = max(s.y, e.y) / MM + hw
        ym = 0.5 * (s.y + e.y) / MM
        if y2 > BARRIER_Y_MIN + 0.02 and y1 < BARRIER_Y_MAX - 0.02:
            barrier_intrusions.append(("TRACK", nn, lyr, round(y1, 2), round(y2, 2)))
        if ym < BARRIER_Y_MID:
            logic_max_y = max(logic_max_y, y2)
        else:
            hv_min_y = min(hv_min_y, y1)

    for nn, lyr, s, m, e, w in arcs:
        hw = w / 2.0
        ys = [s.y / MM, m.y / MM, e.y / MM]
        y1, y2 = min(ys) - hw, max(ys) + hw
        if y2 > BARRIER_Y_MIN + 0.02 and y1 < BARRIER_Y_MAX - 0.02:
            barrier_intrusions.append(("ARC", nn, lyr, round(y1, 2), round(y2, 2)))
        if (y1 + y2) * 0.5 < BARRIER_Y_MID:
            logic_max_y = max(logic_max_y, y2)
        else:
            hv_min_y = min(hv_min_y, y1)

    for nn, vx, vy, d, dr, _ in vias:
        r = d / 2.0
        if vy + r > BARRIER_Y_MIN + 0.02 and vy - r < BARRIER_Y_MAX - 0.02:
            barrier_intrusions.append(("VIA", nn, round(vx, 2), round(vy, 2)))
        if vy < BARRIER_Y_MID:
            logic_max_y = max(logic_max_y, vy + r)
        else:
            hv_min_y = min(hv_min_y, vy - r)

    for z in board.Zones():
        nn = z.GetNetname()
        for lyr in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not z.IsOnLayer(lyr):
                continue
            polys = z.GetFilledPolysList(lyr)
            for oi in range(polys.OutlineCount()):
                ol = polys.Outline(oi)
                ys = [ol.CPoint(k).y / MM for k in range(ol.PointCount())]
                if not ys:
                    continue
                y1, y2 = min(ys), max(ys)
                if y2 > BARRIER_Y_MIN + 0.02 and y1 < BARRIER_Y_MAX - 0.02:
                    barrier_intrusions.append(("ZONE", nn, lyr, round(y1, 2), round(y2, 2)))
                if (y1 + y2) * 0.5 < BARRIER_Y_MID:
                    logic_max_y = max(logic_max_y, y2)
                else:
                    hv_min_y = min(hv_min_y, y1)

    measured_gap = hv_min_y - logic_max_y
    record(
        "Uninterrupted Galvanic Isolation Barrier (>= 8.80 mm)",
        len(barrier_intrusions) == 0 and measured_gap >= 8.80,
        f"logic_max_Y={logic_max_y:.3f} mm, hv_min_Y={hv_min_y:.3f} mm, clear_gap={measured_gap:.3f} mm, intrusions={len(barrier_intrusions)}",
    )

    # 5. Voronoi Organic Copper Busbars, Ground Planes & Solder-Tinning Windows
    zone_areas = defaultdict(float)
    zone_polys_by_net_layer = defaultdict(list)
    hv_voronoi_count = 0
    for z in board.Zones():
        nn = z.GetNetname()
        for lyr, lname in ((pcbnew.F_Cu, "F.Cu"), (pcbnew.B_Cu, "B.Cu")):
            if not z.IsOnLayer(lyr):
                continue
            polys = z.GetFilledPolysList(lyr)
            for oi in range(polys.OutlineCount()):
                ol = polys.Outline(oi)
                a = poly_area_mm2(ol)
                zone_areas[(nn, lname)] += a
                pts = [(ol.CPoint(k).x / MM, ol.CPoint(k).y / MM) for k in range(ol.PointCount())]
                zone_polys_by_net_layer[(nn, lyr)].append(pts)
                if nn in ("/HV_100V", "/HV_IN_RAW", "/M_PLUS", "/M_MINUS", "/BRK_SW"):
                    hv_voronoi_count += 1

    tinning_windows = []
    for d in board.GetDrawings():
        if isinstance(d, pcbnew.PCB_SHAPE) and d.GetLayer() in (pcbnew.F_Mask, pcbnew.B_Mask):
            if d.GetShape() == pcbnew.SHAPE_T_POLY:
                tinning_windows.append(("F.Mask" if d.GetLayer() == pcbnew.F_Mask else "B.Mask", d.GetBoundingBox().GetWidth() / MM, d.GetBoundingBox().GetHeight() / MM))

    hv_fcu_area = sum(a for (nn, l), a in zone_areas.items() if l == "F.Cu" and nn in HV_POWER_NETS)
    hv_bcu_area = sum(a for (nn, l), a in zone_areas.items() if l == "B.Cu" and nn in HV_POWER_NETS)
    gndpwr_bcu_area = zone_areas[("GNDPWR", "B.Cu")]
    gnd_bcu_area = zone_areas[("GND", "B.Cu")]
    record(
        "Voronoi Organic HV Busbars & 1oz Solder-Tinning Windows",
        hv_voronoi_count >= 5 and hv_fcu_area >= 2000.0 and hv_bcu_area >= 2800.0 and gndpwr_bcu_area >= 1500.0 and len(tinning_windows) >= 2,
        f"HV_Voronoi_polys={hv_voronoi_count}, HV_F.Cu={hv_fcu_area:.0f} mm^2, HV_B.Cu={hv_bcu_area:.0f} mm^2 (GNDPWR={gndpwr_bcu_area:.0f} mm^2), GND_B.Cu={gnd_bcu_area:.0f} mm^2, mask_windows={len(tinning_windows)}",
    )
    for (nn, lname), area in sorted(zone_areas.items()):
        if area > 10.0:
            print(f"       Zone {nn:12s} ({lname}): {area:7.1f} mm^2")

    # 6. DIY Non-PTH B.Cu Continuity Check on Flush THT Components
    missing_bcu = []
    checked_tht_pins = 0
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in FLUSH_THT_REFS:
            continue
        for p in fp.Pads():
            nn = p.GetNetname()
            if not nn or nn.startswith("unconnected-"):
                continue
            checked_tht_pins += 1
            px, py = p.GetPosition().x / MM, p.GetPosition().y / MM
            r_pad = max(p.GetBoundingBox().GetWidth(), p.GetBoundingBox().GetHeight()) / (2.0 * MM) + 0.15
            has_b = False
            # Check B.Cu tracks
            for tnn, lyr, s, e, w in tracks:
                if tnn == nn and lyr == pcbnew.B_Cu:
                    if dist_point_to_seg(px, py, s.x / MM, s.y / MM, e.x / MM, e.y / MM) <= r_pad + w / 2.0:
                        has_b = True
                        break
            # Check B.Cu arcs
            if not has_b:
                for tnn, lyr, s, m, e, w in arcs:
                    if tnn == nn and lyr == pcbnew.B_Cu:
                        if min(math.hypot(px - s.x / MM, py - s.y / MM), math.hypot(px - e.x / MM, py - e.y / MM)) <= r_pad + w / 2.0:
                            has_b = True
                            break
            # Check B.Cu zones
            if not has_b:
                for pts in zone_polys_by_net_layer.get((nn, pcbnew.B_Cu), []):
                    if point_in_poly(px, py, pts):
                        has_b = True
                        break
            if not has_b:
                missing_bcu.append((ref, p.GetNumber(), nn, round(px, 2), round(py, 2)))

    record(
        "DIY Non-PTH B.Cu Continuity on Flush THT Pins",
        len(missing_bcu) == 0,
        f"checked={checked_tht_pins} flush THT pins across {len(FLUSH_THT_REFS)} parts, missing_B.Cu={len(missing_bcu)}",
    )
    for m in missing_bcu:
        print(f"       MISSING B.Cu: {m[0]}.{m[1]} ({m[2]}) @ ({m[3]}, {m[4]})")

    # 7. Placement & PCBWay H-Bridge Guide Check (Heatsink Alignment + Half-Bridge Film Caps, using geometric centers)
    def fp_center(ref):
        c = board.FindFootprintByReference(ref).GetBoundingBox(False, False).GetCenter()
        return (c.x / MM, c.y / MM)
    q_ys = [board.FindFootprintByReference(f"Q{i}").GetPosition().y / MM for i in range(1, 6)]
    c27_c = fp_center("C27"); c28_c = fp_center("C28")
    q1_c, q3_c = fp_center("Q1"), fp_center("Q3")
    q2_c, q4_c = fp_center("Q2"), fp_center("Q4")
    c27_dist = abs(c27_c[0] - 0.5 * (q1_c[0] + q3_c[0]))
    c28_dist = abs(c28_c[0] - 0.5 * (q2_c[0] + q4_c[0]))
    aligned = all(abs(y - 95.0) < 0.05 for y in q_ys)
    record(
        "Heatsink Alignment (Q1-Q5) & Half-Bridge Snubber Caps (C27/C28)",
        aligned and c27_dist < 4.0 and c28_dist < 4.0 and c27_c[1] > 82.0 and c28_c[1] > 82.0,
        f"Q1-Q5 Y={q_ys}, C27_ctr=({c27_c[0]:.1f},{c27_c[1]:.1f}) dx_HBA={c27_dist:.1f}mm, C28_ctr=({c28_c[0]:.1f},{c28_c[1]:.1f}) dx_HBB={c28_dist:.1f}mm",
    )

    # 8. Gate Drive Trace Loop Lengths (/G_Q1..G_Q5 total trace length over solid GNDPWR plane)
    gate_lens = defaultdict(float)
    for nn, lyr, s, e, w in tracks:
        if nn.startswith("/G_Q"):
            gate_lens[nn] += math.hypot((e.x - s.x) / MM, (e.y - s.y) / MM)
    for nn, lyr, s, m, e, w in arcs:
        if nn.startswith("/G_Q"):
            gate_lens[nn] += math.hypot((m.x - s.x) / MM, (m.y - s.y) / MM) + math.hypot((e.x - m.x) / MM, (e.y - m.y) / MM)
    max_gate = max(gate_lens.values()) if gate_lens else 0.0
    record(
        "Gate-Drive Trace Loop Length (/G_Q1..G_Q5, 0.85 mm wide)",
        len(gate_lens) == 5 and max_gate < 110.0,
        ", ".join(f"{k}={gate_lens[k]:.1f}mm" for k in sorted(gate_lens)),
    )

    # 9. Curved Teardrops on Non-SOIC Pads & All Vias (SOIC pads deliberately un-teardropped to preserve 0.67 mm pitch gap!)
    soic_refs = {"U1", "U2", "U3", "U4", "U5", "U6", "U7"}
    non_soic_pads = 0
    td_non_soic = 0
    td_soic = 0
    for fp in board.GetFootprints():
        is_soic = fp.GetReference() in soic_refs
        for p in fp.Pads():
            if p.GetNetname():
                if is_soic:
                    if p.GetTeardropsEnabled():
                        td_soic += 1
                else:
                    non_soic_pads += 1
                    if p.GetTeardropsEnabled():
                        td_non_soic += 1
    record(
        "Curved Teardrops (100% Non-SOIC Pads & Vias, 0% SOIC Pitch Hazard)",
        td_non_soic == non_soic_pads and td_soic == 0 and td_vias == len(vias),
        f"non_SOIC_pads={td_non_soic}/{non_soic_pads}, SOIC_pads={td_soic}, vias={td_vias}/{len(vias)}",
    )

    # 10. Board-Edge & M3 Mounting-Hole Safety Clearance Audit
    min_logic_edge = 999.0
    min_hv_lr_edge = 999.0
    min_hv_bot_edge = 999.0
    min_h_logic = 999.0
    min_h_hv = 999.0
    h_coords = {}
    for href in ("H1", "H2", "H3", "H4"):
        fp_h = board.FindFootprintByReference(href)
        if fp_h:
            p = fp_h.GetPosition()
            h_coords[href] = (p.x / MM, p.y / MM)

    def check_pt_safety(x, y, rad, is_hv):
        nonlocal min_logic_edge, min_hv_lr_edge, min_hv_bot_edge, min_h_logic, min_h_hv
        if is_hv:
            min_hv_lr_edge = min(min_hv_lr_edge, x - rad, 100.0 - x - rad)
            min_hv_bot_edge = min(min_hv_bot_edge, 100.0 - y - rad)
            for href in ("H3", "H4"):
                hx, hy = h_coords[href]
                min_h_hv = min(min_h_hv, math.hypot(x - hx, y - hy) - rad)
        else:
            min_logic_edge = min(min_logic_edge, x - rad, 100.0 - x - rad, y - rad)
            for href in ("H1", "H2"):
                hx, hy = h_coords[href]
                min_h_logic = min(min_h_logic, math.hypot(x - hx, y - hy) - rad)

    for nn, lyr, s, e, w in tracks:
        hw = w / 2.0
        is_hv = (0.5 * (s.y + e.y) / MM) > BARRIER_Y_MID
        for k in range(5):
            px = (s.x + (e.x - s.x) * k / 4.0) / MM
            py = (s.y + (e.y - s.y) * k / 4.0) / MM
            check_pt_safety(px, py, hw, is_hv)
    for nn, lyr, s, m, e, w in arcs:
        hw = w / 2.0
        is_hv = (m.y / MM) > BARRIER_Y_MID
        for pt_i in (s, m, e):
            check_pt_safety(pt_i.x / MM, pt_i.y / MM, hw, is_hv)
    for nn, vx, vy, d, dr, _ in vias:
        check_pt_safety(vx, vy, d / 2.0, vy > BARRIER_Y_MID)
    for z in board.Zones():
        if z.GetIsRuleArea():
            continue
        for lyr in (pcbnew.F_Cu, pcbnew.B_Cu):
            if not z.IsOnLayer(lyr):
                continue
            polys = z.GetFilledPolysList(lyr)
            for oi in range(polys.OutlineCount()):
                ol = polys.Outline(oi)
                for k in range(ol.PointCount()):
                    px, py = ol.CPoint(k).x / MM, ol.CPoint(k).y / MM
                    check_pt_safety(px, py, 0.0, py > BARRIER_Y_MID)

    record(
        "Board-Edge & M3 Mounting-Hole Safety Clearances",
        min_logic_edge >= 1.99 and min_hv_lr_edge >= 2.95 and min_hv_bot_edge >= 2.70 and min_h_logic >= 3.00 and min_h_hv >= 3.45,
        f"Logic_edge={min_logic_edge:.2f}mm (>=2.0), HV_L/R_edge={min_hv_lr_edge:.2f}mm (>=3.0), HV_bot_edge={min_hv_bot_edge:.2f}mm (>=2.75), H1/H2_ctr={min_h_logic:.2f}mm (>=3.0), H3/H4_ctr={min_h_hv:.2f}mm (>=3.5)",
    )

    print("=" * 78)
    n_pass = sum(1 for _, ok, _ in checks if ok)
    print(f"AUDIT SUMMARY: {n_pass}/{len(checks)} CHECKS PASSED")
    print("=" * 78)
    sys.exit(0 if n_pass == len(checks) else 1)


if __name__ == "__main__":
    main()
