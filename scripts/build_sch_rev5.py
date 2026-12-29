"""Rev 5 schematic + BOM generator: FPGA-controlled H-bridge spindle driver on two small boards.

  rev5/driver_board/driver_board.kicad_sch   H-bridge, gate drivers, current limit, FPGA connector
  rev5/brake_board/brake_board.kicad_sch     supply input, fuse, blocking diode, brake switch
  rev5/BOM_Rev5.csv                          every part of both boards
  rev5/BUY_LIST_Rev5.csv                     the same parts added up (owned parts marked)

Run with any Python 3.  KICAD_SYMBOLS can point at KiCad's symbol folder.
"""
import csv, json, os, pathlib, re, uuid
from collections import OrderedDict

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "rev5"
LOCAL = ROOT / "HV_Spindle_Local.kicad_sym"
SYM = next(p for p in (pathlib.Path(q) for q in (
    os.environ.get("KICAD_SYMBOLS", "?"),
    os.environ.get("LOCALAPPDATA", "?") + "/Programs/KiCad/10.0/share/kicad/symbols",
    "C:/Program Files/KiCad/10.0/share/kicad/symbols", "/usr/share/kicad/symbols")) if (p / "Device.kicad_sym").exists())
G = 2.54
RAILS = {"+5V": 1, "+15V": 1, "+3V3": 1, "GND": 0, "GNDPWR": 0}
_src = {}


def block(src, name):
    p = src.index('(symbol "%s"' % name); d = 0
    for i in range(p, len(src)):
        d += (src[i] == "(") - (src[i] == ")")
        if d == 0:
            return src[p:i + 1]


def load(lib_id):
    """Symbol text (derived symbols flattened, name = lib_id) and its pins {number: (x, y, angle, type)}."""
    lib, name = lib_id.split(":")
    f = LOCAL if lib == "HV_Spindle_Local" else SYM / (lib + ".kicad_sym")
    src = _src.setdefault(f, f.read_text(encoding="utf-8"))
    b = block(src, name); m = re.search(r'\(extends "(.*?)"\)', b)
    if m:
        par = m[1]; props = {k: v for k, v in re.findall(r'\(property "(.*?)" "(.*?)"', b)}
        b = block(src, par).replace('"%s_' % par, '"%s_' % name).replace('(symbol "%s"' % par, '(symbol "%s"' % name, 1)
        for k, v in props.items():
            b = re.sub(r'(\(property "%s" )"(?:[^"\\]|\\.)*"' % re.escape(k), lambda q: q[1] + '"%s"' % v, b, count=1)
    pins = {n: (float(x), float(y), int(a), t) for t, x, y, a, n in
            re.findall(r'\(pin (\S+) \S+\s+\(at (\S+) (\S+) (\d+)\).*?\(number "(.*?)"', b, re.S)}
    return b.replace('(symbol "%s"' % name, '(symbol "%s"' % lib_id, 1), pins


class Sheet:
    def __init__(s, project, title, paper, comments):
        s.project, s.title, s.paper, s.comments = project, title, paper, comments
        s.uuid = s.uid("sheet"); s.items = []; s.lib = OrderedDict(); s.pos = {}; s.bom = []; s.n = 0; s.used = {}

    def uid(s, seed):
        return str(uuid.uuid5(uuid.NAMESPACE_DNS, "hv_spindle_rev5:%s:%s" % (s.project, seed)))

    def nid(s, k):
        s.n += 1; return s.uid("%s%d" % (k, s.n))

    def raw(s, t): s.items.append(t)

    def text(s, x, y, t, size=1.3, bold=False):
        s.raw('\t(text "%s" (exclude_from_sim no) (at %.2f %.2f 0) (effects (font (size %.2f %.2f)%s) (justify left top)) (uuid "%s"))'
              % (t.replace('"', '\\"').replace("\n", "\\n"), x, y, size, size, " (bold yes)" if bold else "", s.nid("t")))

    def box(s, x1, y1, x2, y2, title):
        s.raw('\t(rectangle (start %.2f %.2f) (end %.2f %.2f) (stroke (width 0.25) (type dash_dot) (color 80 110 150 1)) (fill (type none)) (uuid "%s"))'
              % (x1, y1, x2, y2, s.nid("b")))
        s.text(x1 + 1.8, y1 + 1.6, title, 1.8, True)

    def wire(s, *pts):
        for (a, b), (c, d) in zip(pts, pts[1:]):
            s.raw('\t(wire (pts (xy %.2f %.2f) (xy %.2f %.2f)) (stroke (width 0) (type default)) (uuid "%s"))' % (a, b, c, d, s.nid("w")))

    def dot(s, x, y):
        s.raw('\t(junction (at %.2f %.2f) (diameter 0) (color 0 0 0 0) (uuid "%s"))' % (x, y, s.nid("j")))

    def label(s, name, x, y, d):
        rot, just = {"r": (0, "left"), "l": (180, "right"), "u": (90, "left"), "d": (270, "right")}[d]
        s.raw('\t(label "%s" (at %.2f %.2f %d) (effects (font (size 1.1 1.1)) (justify %s bottom)) (uuid "%s"))' % (name, x, y, rot, just, s.nid("l")))

    def symbol(s, ref, val, lib_id, x, y, rot, fields, rp, vp, just="left", hide_ref=False, dnp=False, bom=True):
        if lib_id not in s.lib: s.lib[lib_id] = load(lib_id)
        pins = s.lib[lib_id][1]; s.pos[ref] = (lib_id, x, y, rot)
        tr = 90 if rot % 180 else 0
        def prop(k, v, px, py, hide, j=None):
            return '\t\t(property "%s" "%s" (at %.2f %.2f %d) (effects (font (size 1.1 1.1))%s%s))' % (
                k, v, px, py, 0 if hide else tr, "" if hide or j == "center" else " (justify %s)" % j, " (hide yes)" if hide else "")
        flip = {"left": "right", "right": "left"}.get(just, just) if rot in (90, 180) else just
        out = ['\t(symbol (lib_id "%s") (at %.2f %.2f %d) (unit 1) (exclude_from_sim no) (in_bom %s) (on_board yes) (dnp %s) (uuid "%s")'
               % (lib_id, x, y, rot, "yes" if bom else "no", "yes" if dnp else "no", s.uid("s" + ref)),
               prop("Reference", ref, x + rp[0], y + rp[1], hide_ref, flip), prop("Value", val, x + vp[0], y + vp[1], False, flip)]
        for k, v in fields.items(): out.append(prop(k, v, x, y, True))
        for p in pins: out.append('\t\t(pin "%s" (uuid "%s"))' % (p, s.uid("p%s.%s" % (ref, p))))
        out.append('\t\t(instances (project "%s" (path "/%s" (reference "%s") (unit 1))))\n\t)' % (s.project, s.uuid, ref))
        s.raw("\n".join(out))

    def rail(s, name, x, y, d):
        up = RAILS[name]
        rot = {"u": 0, "l": 90, "d": 180, "r": 270}[d] if up else {"d": 0, "r": 90, "u": 180, "l": 270}[d]
        off = {"u": (0, -4.0), "d": (0, 4.0), "l": (-3.9, 0), "r": (3.9, 0)}[d]
        just = {"u": "center", "d": "center", "l": "right", "r": "left"}[d]
        s.n += 1
        s.symbol("#PWR%03d" % s.n, name, "power:" + name, x, y, rot, {"Footprint": "", "Datasheet": ""}, (0, 0), off, just, True, bom=False)

    def flag(s, x, y):
        s.n += 1
        s.symbol("#FLG%03d" % s.n, "PWR_FLAG", "power:PWR_FLAG", x, y, 0, {"Footprint": "", "Datasheet": ""}, (0, 0), (0, -4), "center", True, bom=False)

    def at(s, ref, pin):
        """Sheet position of a pin and the direction that leads away from the symbol."""
        lib, x, y, rot = s.pos[ref]; px, py, a, _ = s.lib[lib][1][pin]
        for _ in range(rot // 90): px, py = -py, px
        d = "lurd"[{0: 0, 270: 1, 180: 2, 90: 3}[a]]          # pin angle points into the body
        d = "ldru"[("ldru".index(d) + rot // 90) % 4]
        return round(x + px, 2), round(y - py, 2), d

    def stub(s, ref, pin, net, length=G):
        x, y, d = s.at(ref, pin); s.used[(ref, pin)] = net
        if net == "NC":
            s.raw('\t(no_connect (at %.2f %.2f) (uuid "%s"))' % (x, y, s.nid("n"))); return
        dx, dy = {"l": (-1, 0), "r": (1, 0), "u": (0, -1), "d": (0, 1)}[d]
        ex, ey = round(x + dx * length, 2), round(y + dy * length, 2)
        if length: s.wire((x, y), (ex, ey))
        s.rail(net, ex, ey, d) if net in RAILS else s.label(net, ex, ey, d)

    def part(s, ref, val, lib, x, y, rot=0, fp="", mpn="", nets=None, owned=False, note="", ln=None, off=None, buy=""):
        x, y = round(x * G, 2), round(y * G, 2)
        if off is None:
            if lib.startswith("Device:") and not lib.endswith("AKA"):
                horiz = (rot % 180 == 90) != lib.startswith("Device:D")
                off = ((0, -3.3), (0, 3.3), "center") if horiz else ((3.4 if "Polar" in lib else 2.4, -1.4), (3.4 if "Polar" in lib else 2.4, 1.4), "left")
            else:
                if lib not in s.lib: s.lib[lib] = load(lib)
                h = max(abs(p[1]) for p in s.lib[lib][1].values() or [(0, 0)]) + 4.6 if s.lib[lib][1] else 4
                off = ((0, -h - (2.6 if "IPW" in lib else 0)), (0, h + (2.2 if "IPW" in lib else -0.4)), "center")
        s.symbol(ref, val, lib, x, y, rot, {"Footprint": fp, "Datasheet": "", "MPN": mpn, "Status": "OWNED" if owned else "BUY"},
                 off[0], off[1], off[2], bom=not ref.startswith("H"))
        w = {p: s.at(ref, p) for p in nets or {}}
        for p, n in (nets or {}).items():
            if not n: continue
            near = n not in RAILS and any(nets[q] in RAILS and w[q][2] == w[p][2] and w[p][2] in "lr" and abs(w[q][1] - w[p][1]) < 2.6 for q in nets)
            s.stub(ref, p, n, (ln or {}).get(p, 10.16 if near else G))
        if not ref.startswith("H"):
            s.bom.append(dict(Board=s.project, Ref=ref, Value=val, MPN=mpn, Footprint=fp, Status="OWNED" if owned else "BUY", Source=buy, Notes=note))

    def join(s, a, pa, b, pb, net=None):
        """Straight wire between two pins, with the net name on it."""
        x1, y1, _ = s.at(a, pa); x2, y2, _ = s.at(b, pb); s.used[(a, pa)] = s.used[(b, pb)] = net or "~"
        s.wire((x1, y1), (x2, y2))
        if net: s.label(net, min(x1, x2), y1, "r") if y1 == y2 else s.label(net, x1, max(y1, y2), "u")

    def write(s):
        miss = [(r, p) for r, (lib, *_) in s.pos.items() if not r.startswith("#") for p in s.lib[lib][1] if (r, p) not in s.used]
        assert not miss, "pins without a net: %s" % miss
        d = OUT / s.project; d.mkdir(parents=True, exist_ok=True)
        libs = "\n".join("\t\t" + b.replace("\n", "\n\t\t") for b, _ in s.lib.values())
        c = "".join('\t\t(comment %d "%s")\n' % (i + 1, t) for i, t in enumerate(s.comments))
        (d / (s.project + ".kicad_sch")).write_text(
            '(kicad_sch\n\t(version 20250114)\n\t(generator "eeschema")\n\t(generator_version "10.0")\n\t(uuid "%s")\n\t(paper "%s")\n'
            '\t(title_block\n\t\t(title "%s")\n\t\t(date "2026-12-29")\n\t\t(rev "5.0")\n%s\t)\n\t(lib_symbols\n%s\n\t)\n%s\n'
            '\t(sheet_instances\n\t\t(path "/"\n\t\t\t(page "1")\n\t\t)\n\t)\n\t(embedded_fonts no)\n)\n'
            % (s.uuid, s.paper, s.title, c, libs, "\n".join(s.items)), encoding="utf-8", newline="\n")
        (d / "sym-lib-table").write_text('(sym_lib_table\n\t(version 7)\n\t(lib (name "HV_Spindle_Local")(type "KiCad")(uri "${KIPRJMOD}/../../HV_Spindle_Local.kicad_sym")(options "")(descr "Project symbols"))\n)\n', newline="\n")
        (d / "fp-lib-table").write_text('(fp_lib_table\n\t(version 7)\n\t(lib (name "HV_Spindle_Local")(type "KiCad")(uri "${KIPRJMOD}/../../HV_Spindle_Local.pretty")(options "")(descr "Project footprints"))\n)\n', newline="\n")
        pro = d / (s.project + ".kicad_pro")
        if not pro.exists():
            pro.write_text(json.dumps({"erc": json.loads((OUT / "driver_board" / "driver_board.kicad_pro").read_text(encoding="utf-8"))["erc"], "meta": {"filename": pro.name, "version": 3}}, indent=2) + "\n", newline="\n")


# ---------------------------------------------------------------- footprints and common parts
R1206 = "Resistor_SMD:R_1206_3216Metric"
C1206, C1812 = ("Capacitor_SMD:C_" + q for q in ("1206_3216Metric", "1812_4532Metric"))
R2512, SMA, SOD123, SOD323 = "Resistor_SMD:R_2512_6332Metric", "Diode_SMD:D_SMA", "Diode_SMD:D_SOD-123", "Diode_SMD:D_SOD-323"
T247, T220 = "Package_TO_SOT_THT:TO-247-3_Vertical", "Package_TO_SOT_THT:TO-220F-3_Vertical"
T247F, T220F = "HV_Spindle_Local:TO-247-3_Flat_Under_Board", "HV_Spindle_Local:TO-220F-3_Flat_Under_Board"   # placed on the back: metal side to the chassis
LED1206 = "LED_SMD:LED_1206_3216Metric"
SO8W, SO20W = "Package_SO:SOIC-8_7.5x5.85mm_P1.27mm", "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm"
EL18, EL8 = "Capacitor_THT:CP_Radial_D18.0mm_P7.50mm", "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
TB2, TB3 = ("TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-%d-5.08_1x0%d_P5.08mm_Horizontal" % (n, n) for n in (2, 3))
XH2 = "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical"
IDC14, DIP8W = "Connector_IDC:IDC-Header_2x07_P2.54mm_Vertical", "Package_DIP:DIP-8_W10.16mm"
FUSE = "Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_102_122_Inline_P34.21x7.62mm_D1.98mm_Horizontal"
MH = "MountingHole:MountingHole_3.2mm_M3"
L = "HV_Spindle_Local:"
TB, DK = "Taobao", "DigiKey / element14"


def r(s, ref, val, x, y, rot, a, b, note, **k):
    s.part(ref, val, "Device:R", x, y, rot, R1206, "%s 1%% 1206" % val, {"1": a, "2": b}, note=note, buy=TB, **k)


def c(s, ref, x, y, a, b, note, val="100nF", **k):
    fp, mpn = {"100nF": (C1206, "100nF 50V X7R 1206"), "10uF": (C1206, "10uF 25V X7R 1206")}[val]
    s.part(ref, val, "Device:C", x, y, 0, fp, mpn, {"1": a, "2": b}, note=note, buy=TB, **k)


def bulk(s, ref, x, y):
    s.part(ref, "470uF/250V", "Device:C_Polarized", x, y, 0, EL18, "Rubycon 250BXW470MEFR18X50", {"1": "HV", "2": "GNDPWR"}, note="bus capacitor", buy=DK)


def holes(s, x, y):
    for i in range(4): s.part("H%d" % (i + 1), "M3", "Mechanical:MountingHole", x + 5 * i, y, 0, MH, off=((0, -3.4), (0, 3.4), "center"))


def driver():
    s = Sheet("driver_board", "Rev 5 - H-bridge motor driver, 100 V, 7 A limit (one board)", "A3",
              ["Above 7 A (U8): only Q1 and Q2 go off, so a full brake can hold", "Above 145 V (U6) or no heartbeat: READY low, all off, motor coasts",
               "Isolation: logic GND and GNDPWR are never joined"])
    # --- 1. FPGA side
    s.box(12.7, 12.7, 200.66, 134.62, "1. FPGA connector, buffer and safety stop (logic side, GND)")
    s.part("J1", "FPGA (PMOD)", "Connector_Generic:Conn_02x06_Top_Bottom", 21, 16, 0, L + "PMOD_2x06_P2.54mm_Male_Vertical", "2x6 pin header 2.54 mm, male, straight",
           {"1": "AH", "2": "AL", "3": "BH", "4": "BL", "5": "GND", "6": "NC", "7": "HB", "8": "OC_N", "9": "READY", "10": "NC", "11": "GND", "12": "NC"},
           note="Pmod numbering: 1 AH, 2 AL, 3 BH, 4 BL, 7 HB, 8 OC_N, 9 READY, 5 and 11 GND, 6 and 12 (3.3 V of the FPGA board) and 10 not used", buy=TB, ln={"5": 2.54, "11": 2.54})
    s.part("J5", "5V IN", "Connector_Generic:Conn_01x02", 28, 36, 0, XH2, "JST XH 2-pin header B2B-XH-A", {"1": "+5V", "2": "GND"}, note="5 V for the logic side, less than 100 mA, from the FPGA board or a USB charger", buy=TB)
    r(s, "R47", "10k", 12, 35.5, 0, "OC_N", "OC_1", "with R13 and R48: 3.3 V high level from the 5 V")
    r(s, "R48", "10k", 18, 35.5, 0, "OC_1", "GND", "with R13 and R47: 3.3 V high level from the 5 V")
    s.text(15.24, 60.96, "From the FPGA (3.3 V): AH, AL, BH, BL, high = on. HB = heartbeat, toggle it once per PWM cycle (at least 5 kHz).\nTo the FPGA: OC_N low = current above 7 A. READY low = bus too high or no heartbeat, all off.\n\nForward: AH = PWM, BL = on, AL = 2 us pulse per cycle.   Coast: all low.   Full brake: AL + BL = on.\nFPGA rules: about 0.4 us dead time between high and low of one leg, 95 % PWM maximum.\nWhen OC_N goes low while driving, set all four lines low for 20 us (in full brake keep AL + BL on).\nStill tripping after 50 ms: stop.   Before reversing: full brake until the motor has stopped.", 1.2)
    s.part("U7", "74HCT245D", L + "74HCT245D", 60, 21, 0, SO20W, "74HCT245D", {
        "20": "+5V", "1": "READY", "19": "GND", "2": "AH_I", "3": "AL_I", "4": "BH_I", "5": "BL_I", "6": "GND", "7": "GND", "8": "GND", "9": "GND", "10": "GND",
        "18": "D_AH", "17": "D_AL", "16": "D_BH", "15": "D_BL", "14": "GND", "13": "GND", "12": "GND", "11": "GND"},
        owned=True, note="DIR = READY switches all outputs off. Unused A and B pins both to GND, so no fight in either direction")
    for i, n in enumerate(("AH", "AL", "BH", "BL")):
        r(s, "R%d" % (1 + i), "2.2k", 43, 11.5 + 3.5 * i, 90, n, n + "_I", "limits current when U7 turns round" + (" and when U8 trips" if n[1] == "H" else ""))
        r(s, "R%d" % (9 + i), "2.2k", 37 + 5 * i, 35.5, 0, "D_" + n, "GND", "gate off when U7 lets go, also while the FPGA starts up")
    r(s, "R13", "10k", 9, 46, 0, "+5V", "OC_N", "current limit line pull-up, 3.3 V with R47 and R48")
    c(s, "C1", 16, 46, "+5V", "GND", "U7 supply")
    c(s, "C2", 22, 46, "+5V", "GND", "5 V bulk", "10uF")
    bat = lambda ref, x, y, rot, k, a, note: s.part(ref, "BAT54WS", "Device:D_Schottky", x, y, rot, SOD323, "BAT54WS SOD-323", {"1": k, "2": a}, note=note, buy=TB)
    bat("D10", 71, 40, 0, "OC_N", "AH_I", "U8 trips: AH off, band to OC_N"); bat("D11", 71, 45, 0, "OC_N", "BH_I", "U8 trips: BH off, band to OC_N")
    s.text(167.64, 90.17, "Current limit: OC_N low pulls\nonly AH and BH low", 1.2)
    r(s, "R16", "33", 36, 46, 90, "HB", None, "softens the heartbeat edges")
    s.part("C27", "100nF", "Device:C", 43, 46, 90, C1206, "100nF 50V X7R 1206", {"1": None, "2": "HB_2"}, note="passes only a changing signal: a stuck heartbeat, high or low, does nothing", buy=TB)
    s.join("R16", "2", "C27", "1", "HB_1")
    bat("D12", 48.5, 46, 270, "HB_2", "GND", "heartbeat pump, band to HB_2"); bat("D13", 54, 43.5, 180, "HB_3", "HB_2", "heartbeat pump, band to HB_3")
    c(s, "C28", 59, 46, "HB_3", "GND", "heartbeat store, empties in about 1.5 ms")
    r(s, "R39", "10k", 64, 46, 0, "HB_3", "GND", "empties C28 when the heartbeat stops")
    r(s, "R44", "2.2k", 59, 37, 90, "HB_3", "READY", "lets U6 pull READY low")
    s.text(91.44, 130.0, "Heartbeat: HB must keep toggling, or READY falls and everything switches off", 1.2)
    # --- 2. sensing
    s.box(205.74, 12.7, 342.9, 134.62, "2. Current limit (7 A) and over-voltage cut-off")
    s.part("U8", "TMCS1123B5A", L + "TMCS1123A5A", 96, 17, 0, L + "TI_SOIC-10W_DVG_10.3x10.3mm", "TMCS1123B5AQDVGR (LCSC C22445469). TMCS1123A5AQDVGR (LCSC C22406673) fits too", {
        "1": "BRG_A", "2": "M_PLUS", "10": "NC", "8": "+5V", "9": "VOC", "7": "OC_N", "6": "NC", "5": "NC", "4": "GND", "3": "GND"},
        note="isolated Hall current sensor in the motor wire", buy="LCSC")
    for i, (ref, v, a, b) in enumerate((("R14", "10k", "+5V", "VOC_1"), ("R15", "2.2k", "VOC_1", "VOC"), ("R17", "2.2k", "VOC", "GND"))):
        r(s, ref, v, 113, 11 + 7 * i, 0, a if i == 0 else None, b if i == 2 else None, "sets the current limit: 6.9 A")
        if i: s.join(("R14", "R15")[i - 1], "2", ref, "1", a)
    r(s, "R45", "2.2k", 119, 25, 0, "VOC", "GND", "in parallel with R17, together 1.1k")
    c(s, "C3", 121, 33.5, "VOC", "GND", "holds the limit voltage steady, close to U8 pin 9", "10uF")
    c(s, "C4", 127, 33.5, "+5V", "GND", "U8 supply")
    s.text(208.28, 95.0, "I limit = 2.5 x VOC / 0.15.   VOC = 5 V x 1.1k / (10k + 2.2k + 1.1k) = 0.414 V  ->  6.9 A\n(1.1k = R17 and R45 in parallel)", 1.25)
    s.part("U6", "6N137", "Isolator:6N137", 116, 45, 0, DIP8W, "6N137 (DIP-8, legs bent to 10.16 mm)", {
        "1": "NC", "2": "OV_LED", "3": "GNDPWR", "4": "NC", "5": "GND", "6": "READY", "7": "+5V", "8": "+5V"}, owned=True, note="switches the bridge off when the bus is too high; bridges the isolation gap", off=((7, -9), (7, -6.4), "left"))
    s.part("D2", "68V 0.5W", "Device:D_Zener", 94, 44, 0, SOD123, "MMSZ5266B 68V 0.5W SOD-123", {"1": None, "2": None}, note="cut-off level, band to R18", buy=TB)
    s.part("D3", "68V 0.5W", "Device:D_Zener", 103, 44, 0, SOD123, "MMSZ5266B 68V 0.5W SOD-123", {"1": None, "2": "OV_LED"}, note="cut-off level, band to D2", buy=TB)
    r(s, "R18", "2.2k", 86, 44, 90, "HV", None, "LED current, about 4 mA at 145 V")
    s.join("R18", "2", "D2", "1", "OV_1"); s.join("D2", "2", "D3", "1", "OV_2")
    c(s, "C5", 129, 46, "+5V", "GND", "U6 supply")
    s.text(208.28, 127.0, "Bus above about 145 V (many brake pulses in a row by mistake):\ntwo 68 V Zeners conduct, U6 pulls READY low, the motor coasts.", 1.25)
    # --- 3. gate drivers
    s.box(12.7, 139.7, 406.4, 215.9, "3. Isolated gate drivers (crossed inputs: high and low side of one leg can never be on together)")
    for i, (u, inp, inn, sup, com, q, half) in enumerate((("U1", "D_AH", "D_AL", "BOOT_A", "BRG_A", "Q1", "A high"), ("U3", "D_AL", "D_AH", "+15V", "GNDPWR", "Q3", "A low"),
                                                       ("U2", "D_BH", "D_BL", "BOOT_B", "M_MINUS", "Q2", "B high"), ("U4", "D_BL", "D_BH", "+15V", "GNDPWR", "Q4", "B low"))):
        n = int(u[1]); X = 17 + 38 * i; g, o = "G" + q[1], "O" + q[1]; hi = i in (0, 2)
        s.part(u, "1ED3122MU12H", L + "1ED3122MU12H", X, 65, 0, SO8W, "1ED3122MU12HXUMA1", {"1": "+5V", "2": inp, "3": inn, "4": "GND", "8": sup, "7": o, "6": g, "5": com}, owned=True,
               note="gate driver for %s (%s side)" % (q, half))
        r(s, "R%d" % (18 + n), "100", X + 14.5, 63, 90, o, g, "%s turn-on speed" % q)
        s.part("D%d" % (3 + n), "SS24", "Device:D_Schottky", X + 14.5, 68, 0, SMA, "SS24", {"1": o, "2": g}, note="%s fast turn-off, band to driver" % q, buy=TB)
        r(s, "R%d" % (22 + n), "10k", X + 8, 77, 0, g, com, "keeps %s off" % q)
        c(s, "C%d" % (5 + n), X - 7, 77, "+5V", "GND", u + " logic supply")
        c(s, "C%d" % (9 + n), X - 1, 77, sup, com, u + " gate supply, close to pins 8 and 5")
        c(s, "C%d" % (13 + n), X + 14.5, 77, sup, com, u + " gate supply", "10uF")
        if hi:
            k = 1 if i == 0 else 2
            r(s, "R%d" % (26 + k), "4.7", X + 22.5, 59.5, 90, "+15V", "BT%d" % k, "bootstrap charging current")
            s.part("D%d" % (7 + k), "US1M", "Device:D", X + 22.5, 68, 180, SMA, "US1M", {"2": "BT%d" % k, "1": sup}, note="bootstrap diode 1000 V 75 ns", buy=TB)
    # --- 4. power stage
    s.box(12.7, 220.98, 287.02, 284.48, "4. H-bridge (power side, GNDPWR)")
    for i, (q, d, src) in enumerate((("Q1", "HV", "BRG_A"), ("Q3", "BRG_A", "GNDPWR"), ("Q2", "HV", "M_MINUS"), ("Q4", "M_MINUS", "GNDPWR"))):
        s.part(q, "IPW60R018CFD7", L + "IPW60R018CFD7", 12 + 15.5 * i, 96, 0, T247F, "IPW60R018CFD7XKSA1", {"1": "G" + q[1], "2": d, "3": src}, owned=True, note="flat under the board edge, screwed to the chassis with an insulating pad")
    for i, (rr, cc, n) in enumerate((("R29", "C18", "BRG_A"), ("R30", "C19", "M_MINUS"))):
        X = 70 + 6.5 * i
        s.part(rr, "4.7 2W", "Device:R", X, 92, 0, R2512, "Bourns CRM2512-JW-4R7ELF", {"1": "HV", "2": None}, note="spike filter, close to Q%d" % (1 + i), buy=DK)
        s.part(cc, "4.7nF/630V", "Device:C", X, 99, 0, C1206, "KEMET C1206C472JBGACTU", {"2": n, "1": None}, note="spike filter, C0G", buy=DK)
        s.join(rr, "2", cc, "1", "SN%d" % (1 + i))
    for i in range(4):
        s.part("C%d" % (20 + i), "0.47uF/250V", "Device:C", 84.5 + 7.5 * i, 97, 0, C1812, "TDK C4532X7R2E474K230KA", {"1": "HV", "2": "GNDPWR"}, note="straight across leg %s, shortest loop" % "AB"[i % 2], buy=DK)
    s.text(212.0, 262.0, "C20 and C22 close to Q1/Q3, C21 and C23 close to Q2/Q4", 1.2)
    s.text(15.24, 258.5, "Q1-Q4 and D20: flat under the board edge, metal side to the chassis. Insulating pad under each MOSFET, chassis to earth.", 1.2)
    # --- 5. supply input
    s.box(347.98, 12.7, 406.4, 134.62, "5. Supply input")
    s.part("J2", "SUPPLY: +100V, 0V, +15V", "Connector_Generic:Conn_01x03", 151, 11.5, 0, TB3, "screw terminal 5.08 mm 3-way", {"1": "HV_IN", "2": "GNDPWR", "3": "+15V"},
           note="1 +100 V through an inline 8 A fuse, 2 GNDPWR, 3 +15V isolated supply", buy=TB, off=((0, -5.6), (0, 5.6), "center"))
    s.part("D20", "MBR20200CT", "Device:D_Schottky_Dual_CommonCathode_AKA", 149, 20.5, 0, T220F, "MBR20200CT", {"1": "HV_IN", "3": "HV_IN", "2": "HV"}, owned=True, note="lets energy out of the supply, never back. Flat under the board edge, screwed to the chassis", off=((0, -5.4), (0, -8), "center"))
    bulk(s, "C24", 143, 29.5); bulk(s, "C25", 152, 29.5)
    for i in range(4): r(s, "R%d" % (40 + i), "10k", 141 + 5 * i, 38.5, 0, ("HV", "BL_1", "BL_2", "BL_3")[i], ("BL_1", "BL_2", "BL_3", "BL_4")[i], "empties the bus capacitors after power-off, below 30 V in about 50 s")
    s.part("C26", "100uF/35V", "Device:C_Polarized", 142, 47, 0, EL8, "100uF 35V 8 mm", {"1": "+15V", "2": "GNDPWR"}, note="15 V bulk", buy=TB)
    s.part("J4", "BRAKE BOARD (optional)", "Connector_Generic:Conn_01x03", 154, 46.5, 0, TB3, "screw terminal 5.08 mm 3-way", {"1": "HV", "2": "GNDPWR", "3": "+15V"},
           note="leave empty. Only for a motor with low resistance, with the separate brake board", buy="not needed now", off=((0, -5.6), (0, 5.6), "center"))
    # --- 6. motor
    s.box(292.1, 220.98, 406.4, 249.0, "6. Motor, and bus-charged light")
    s.text(294.5, 229.0, "Print on the board:\nJ2  SUPPLY  +100V  0V  +15V\nJ3  MOTOR  M+  empty  M-\n\nJ2 and J3 on opposite edges", 1.2)
    s.part("D14", "LED red", "Device:LED", 148, 93, 90, LED1206, "red LED 1206, bright at 2 mA", {"1": "GNDPWR", "2": "BL_4"}, note="glows while the bus is still charged, cathode to GNDPWR", buy=TB, off=((2.6, -1.4), (2.6, 1.4), "left"))
    r(s, "R46", "10k", 155, 93, 0, "BL_4", "GNDPWR", "keeps the bleeder working if the LED fails")
    s.part("J3", "MOTOR: M+, empty, M-", "Connector_Generic:Conn_01x03", 139, 93, 0, TB3, "screw terminal 5.08 mm 3-way", {"1": "M_PLUS", "2": "NC", "3": "M_MINUS"}, note="motor wires on pins 1 and 3, middle pin stays empty", buy=TB, off=((0, -5.6), (0, 5.6), "center"))
    for i, n in enumerate(("+5V", "GND", "+15V", "GNDPWR", "HV", "BRG_A", "M_MINUS", "BOOT_A", "BOOT_B")):
        x, y = round((36 + 5 * i) * G, 2), 271.78
        s.wire((x, y), (x, y + G)); s.flag(x, y); s.rail(n, x, y + G, "d") if n in RAILS else s.label(n, x, y + G, "d")
    holes(s, 12, 108)
    s.write(); return s


def brake():
    s = Sheet("brake_board", "Rev 5 - Brake board (OPTIONAL, only for low-resistance motors)", "A4",
              ["24-100 V isolated supply in, D20 stops energy flowing back into it", "Q5 burns braking energy in the 20 ohm 100 W resistor", "Works alone: no FPGA signal, only 3 power wires to board B"])
    s.box(12.7, 12.7, 284.48, 78.74, "1. Supply path and brake switch (power side, GNDPWR)")
    s.part("J1", "SUPPLY 24-100V", "Connector_Generic:Conn_01x02", 9, 14, 180, TB2, "screw terminal 5.08 mm 2-way", {"1": None, "2": "GNDPWR"}, note="isolated 100 V supply", buy=TB, off=((0, -6), (0, 6), "center"))
    s.part("F1", "10A", "Device:Fuse", 21, 14, 90, FUSE, "Littelfuse 0505010.MXP + 6.3x32 mm clips", {"1": None, "2": None}, note="10 A 250 V DC ceramic fuse", buy=DK)
    s.part("D20", "MBR20200CT", "Device:D_Schottky_Dual_CommonCathode_AKA", 33, 14, 0, T220, "MBR20200CT", {"1": None, "3": None, "2": None}, owned=True, note="lets energy out of the supply, never back. Needs a heatsink", off=((0, -9.4), (0, -12), "center"))
    s.part("C1", "470uF/250V", "Device:C_Polarized", 43, 23.5, 0, EL18, "Rubycon 250BXW470MEFR18X50", {"1": None, "2": "GNDPWR"}, note="bus capacitor", buy=DK)
    s.part("Q5", "IPW60R018CFD7", L + "IPW60R018CFD7", 64, 24.5, 0, T247, "IPW60R018CFD7XKSA1", {"1": "G5", "2": None, "3": "GNDPWR"}, owned=True, note="brake switch, on the heatsink with an insulating pad")
    s.part("D19", "MBR20200CT", "Device:D_Schottky_Dual_CommonCathode_AKA", 78, 14, 0, T220, "MBR20200CT", {"1": None, "3": None, "2": None}, owned=True, note="catches the resistor's inductive kick", off=((0, -9.4), (0, -12), "center"))
    s.part("J4", "BRAKE RESISTOR 20R", "Connector_Generic:Conn_01x02", 97, 14, 0, TB2, "screw terminal 5.08 mm 2-way", {"1": "HV", "2": None}, note="RX24 20 ohm 100 W resistor (owned)", buy=TB)
    s.part("J3", "TO DRIVER BOARD", "Connector_Generic:Conn_01x03", 97, 26, 0, TB3, "screw terminal 5.08 mm 3-way", {"1": "HV", "2": "GNDPWR", "3": "+15V"}, note="to J2 on the driver board: 1 HV, 2 GNDPWR, 3 +15V", buy=TB, off=((0, -5.6), (0, 5.6), "center"))
    P = lambda a, b: s.at(a, b)[:2]
    s.join("J1", "1", "F1", "1", "HV_IN"); s.join("F1", "2", "D20", "1", "HV_F")
    top = 14 * G - 3 * G; bus = round(18 * G, 2)
    for d in ("D20", "D19"):
        (x1, y1), (x3, y3), (x2, y2) = P(d, "1"), P(d, "3"), P(d, "2")
        s.wire((x1, y1), (x1, top), (x3, top), (x3, y3)); s.dot(x1, y1); s.wire((x2, y2), (x2, bus)); s.used.update({(d, k): "~" for k in "123"})
    xa, xb, xc = P("D20", "2")[0], P("D19", "2")[0], P("C1", "1")[0]
    s.wire((xa, bus), (xc, bus)); s.wire((xc, bus), (xb, bus)); s.dot(xc, bus); s.wire((xc, bus), P("C1", "1")); s.used[("C1", "1")] = "~"
    s.label("HV", xc + 5.08, bus, "r")
    x1, y1 = P("D19", "1"); s.wire((x1, y1), (x1 - 2.54, y1)); xq, yq = P("Q5", "2"); xs = round(89 * G, 2); s.used[("Q5", "2")] = s.used[("J4", "2")] = "~"
    s.label("BRK_SW", x1 - 2.54, y1, "l"); xj, yj = P("J4", "2")
    s.wire((xq, yq), (xs, yq), (xs, yj), (xj, yj)); s.label("BRK_SW", xq + 5.08, yq, "r")
    s.text(15.24, 74.0, "Braking: motor energy lifts HV above about 120 V, U5 turns Q5 on, the current runs HV - resistor - Q5 - GNDPWR and becomes heat.", 1.25)
    s.box(12.7, 83.82, 284.48, 162.56, "2. 15 V input, voltage detector and brake driver (all on GNDPWR)")
    s.part("J5", "15V IN", "Connector_Generic:Conn_01x02", 9, 41, 180, TB2, "screw terminal 5.08 mm 2-way", {"1": "+15V", "2": "GNDPWR"}, note="isolated 15 V supply, feeds both boards", buy=TB, off=((0, -6), (0, 6), "center"))
    s.part("C2", "100uF/35V", "Device:C_Polarized", 20, 41, 0, EL8, "100uF 35V 8 mm", {"1": "+15V", "2": "GNDPWR"}, note="15 V bulk", buy=TB)
    r(s, "R1", "2.2k", 31, 38, 90, "HV", None, "detector current, about 3 mA at 120 V")
    s.part("D2", "56V 0.5W", "Device:D_Zener", 40, 38, 0, SOD123, "MMSZ5263B 56V 0.5W SOD-123", {"1": None, "2": None}, note="brake level, band to R1", buy=TB)
    s.part("D3", "56V 0.5W", "Device:D_Zener", 49, 38, 0, SOD123, "MMSZ5263B 56V 0.5W SOD-123", {"1": None, "2": "SENSE"}, note="brake level, band to D2", buy=TB)
    s.join("R1", "2", "D2", "1", "DET_1"); s.join("D2", "2", "D3", "1", "DET_2")
    r(s, "R2", "1k", 31, 47, 0, "SENSE", "GNDPWR", "sets the brake level")
    s.part("D4", "5.1V 0.5W", "Device:D_Zener", 38, 47, 270, SOD123, "BZT52C5V1 0.5W SOD-123", {"1": "SENSE", "2": "GNDPWR"}, note="keeps the input of U5 below 5.5 V, band to SENSE", buy=TB)
    s.part("J6", "THERMAL SWITCH", "Connector_Generic:Conn_01x02", 50, 47, 0, XH2, "JST XH 2-pin", {"1": "SENSE", "2": "BRK_IN"}, note="KSD9700 90 C normally closed switch on the brake resistor. Hot = brake off, then board B lets the motor coast", buy=TB)
    r(s, "R3", "10k", 57, 47, 0, "BRK_IN", "GNDPWR", "brake off when the thermal switch is open")
    c(s, "C3", 64, 47, "BRK_IN", "GNDPWR", "noise filter, 0.07 ms")
    s.part("U5", "1ED3122MU12H", L + "1ED3122MU12H", 72, 38, 0, SO8W, "1ED3122MU12HXUMA1", {"1": "V5", "2": "BRK_IN", "3": "GNDPWR", "4": "GNDPWR", "8": "+15V", "7": "O5", "6": "G5", "5": "GNDPWR"}, owned=True, note="your fifth gate driver. Its input switches on at about 2 V and off at about 1.2 V, that is the brake hysteresis", ln={"2": 10.16})
    r(s, "R4", "1k", 13, 57, 0, "+15V", "V5", "makes 5 V for the input side of U5")
    s.part("D5", "5.1V 0.5W", "Device:D_Zener", 20, 57, 270, SOD123, "BZT52C5V1 0.5W SOD-123", {"1": "V5", "2": "GNDPWR"}, note="5 V for U5, band to V5", buy=TB)
    c(s, "C4", 27, 57, "V5", "GNDPWR", "U5 input supply")
    c(s, "C5", 72, 47, "+15V", "GNDPWR", "U5 gate supply, close to pins 8 and 5"); c(s, "C6", 79, 47, "+15V", "GNDPWR", "U5 gate supply", "10uF")
    r(s, "R5", "33", 94, 37, 90, "O5", "G5", "Q5 turn-on speed"); r(s, "R6", "33", 94, 41, 90, None, None, "in parallel with R5")
    s.part("D1", "SS24", "Device:D_Schottky", 94, 45, 0, SMA, "SS24", {"1": None, "2": None}, note="Q5 fast turn-off, band to driver", buy=TB)
    for k in "12": s.wire(P("R5", k), P("R6", k), P("D1", k)); s.dot(*P("R6", k)); s.dot(*P("R5", k)); s.used[("R6", k)] = s.used[("D1", k)] = "~"
    r(s, "R7", "10k", 104, 41, 0, "G5", "GNDPWR", "keeps Q5 off")
    s.text(88.9, 137.0, "On above about 119 V, off below about 116 V. Zener tolerance moves this by about 6 V,\nso it stays clear of a 100-105 V supply.", 1.25)
    for i, n in enumerate(("+15V", "GNDPWR", "HV_F", "HV", "V5")):
        x, y = round((88 + 4 * i) * G, 2), 132.08
        s.wire((x, y), (x, y + G)); s.flag(x, y); s.rail(n, x, y + G, "d") if n in RAILS else s.label(n, x, y + G, "d")
    holes(s, 88, 60.5)
    s.write(); return s


def main():
    a, b = brake(), driver(); rows = list(b.bom)
    num = lambda t: [int(q) if q.isdigit() else q for q in re.split(r"(\d+)", t)]
    rows.sort(key=lambda q: (q["Board"], num(q["Ref"])))
    with (OUT / "BOM_Rev5.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["Board", "Ref", "Value", "MPN", "Footprint", "Status", "Source", "Notes"], lineterminator="\n"); w.writeheader(); w.writerows(rows)
    buy = OrderedDict()
    for q in rows:
        e = buy.setdefault((q["Status"], q["Source"], "connector" if q["Ref"][0] == "J" else q["Value"], q["MPN"]), []); e.append(q["Ref"])
    extra = [("BUY", TB, "insulating pad TO-247", "silicone pad + bush", 4, "Q1-Q4"), ("BUY", TB, "insulating pad TO-220", "silicone pad + bush", 1, "D20, only if its back is metal"), ("BUY", TB, "standoff M3 10 mm", "with screws", 4, "board to chassis"),
             ("BUY", TB, "inline fuse", "6x30 mm ceramic 8 A 500 V + inline holder", 1, "in the +100 V supply wire")]
    with (OUT / "BUY_LIST_Rev5.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n"); w.writerow(["Status", "Where", "Value", "Part", "Qty", "Used at"])
        for k, v in sorted(buy.items(), key=lambda t: (t[0][0] == "OWNED", t[0][1], t[0][3])): w.writerow([*k, len(v), " ".join(v)])
        for e in extra: w.writerow(e)
    print("motor driver board %d parts (optional brake board %d parts)" % (len(b.bom), len(a.bom)))


if __name__ == "__main__":
    main()
