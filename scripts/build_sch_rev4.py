"""
Rev 4 Schematic & BOM Generator — 100V / 10A H-Bridge CNC Spindle Driver
Generates:
  - HV_HBridge_Spindle_Driver.kicad_sch (KiCad 10 A3 schematic, 0 electrical ERC errors, zero overlapping text)
  - fab/HV_HBridge_Spindle_Driver_BOM_Rev4.csv (Full BOM with Owned vs New status)

Strictly SCHEMATIC + BOM ONLY — does NOT modify HV_HBridge_Spindle_Driver.kicad_pcb!
"""
import csv
import pathlib
import re
import subprocess
import uuid

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCH_OUT = ROOT / "HV_HBridge_Spindle_Driver.kicad_sch"
LOCAL_SYM = ROOT / "HV_Spindle_Local.kicad_sym"
BOM_CSV = ROOT / "fab" / "HV_HBridge_Spindle_Driver_BOM_Rev4.csv"
KICAD_DEV_SYM = pathlib.Path(r"C:\Users\VoltRare\AppData\Local\Programs\KiCad\10.0\share\kicad\symbols\Device.kicad_sym")

SCH_UUID = "a9306401-5da3-45f5-ba94-5f79c2ffebaf"


def uid(seed: str) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"hv_spindle_rev4:{seed}"))


def extract_symbol_block(src: str, sym_name: str) -> str:
    token = f'(symbol "{sym_name}"'
    pos = src.find(token)
    if pos < 0:
        raise ValueError(f"Symbol {sym_name} not found")
    d = 0
    end = pos
    for i in range(pos, len(src)):
        c = src[i]
        if c == "(":
            d += 1
        elif c == ")":
            d -= 1
            if d == 0:
                end = i + 1
                break
    return src[pos:end]


def build_lib_symbols() -> str:
    base_sch = subprocess.check_output(
        ["git", "-C", str(ROOT), "show", "dev2:HV_HBridge_Spindle_Driver.kicad_sch"],
        text=True, encoding="utf-8"
    )
    m1 = base_sch.find("(lib_symbols")
    d = 0; end = m1
    for i in range(m1, len(base_sch)):
        if base_sch[i] == "(": d += 1
        elif base_sch[i] == ")":
            d -= 1
            if d == 0: end = i + 1; break
    base_lib = base_sch[m1:end]

    std_names = [
        "Device:R", "Device:C", "Device:C_Polarized", "Device:D", "Device:D_TVS",
        "Device:Fuse", "Device:D_Schottky_Dual_CommonCathode_AKA",
        "Connector_Generic:Conn_01x02", "Connector_Generic:Conn_01x06",
        "Mechanical:MountingHole",
        "power:PWR_FLAG", "power:+5V", "power:+15V", "power:GND", "power:GNDPWR",
    ]
    blocks = []

    local_src = LOCAL_SYM.read_text(encoding="utf-8")
    for nm in [
        "1ED3122MU12H", "IPW60R018CFD7", "74HCT245D",
        "TMCS1123A5A", "74HCT00D", "74HCT08D", "LM2903B", "TL431AIDBZR", "1EDN8511B",
    ]:
        blk = extract_symbol_block(local_src, nm)
        blk = blk.replace(f'(symbol "{nm}"', f'(symbol "HV_Spindle_Local:{nm}"', 1)
        blocks.append("\t\t" + blk.replace("\n", "\n\t\t"))

    for nm in std_names:
        blk = extract_symbol_block(base_lib, nm)
        blocks.append("\t\t" + blk.replace("\n", "\n\t"))

    dev_src = KICAD_DEV_SYM.read_text(encoding="utf-8")
    z_blk = extract_symbol_block(dev_src, "D_Zener")
    z_blk = z_blk.replace('(symbol "D_Zener"', '(symbol "Device:D_Zener"', 1)
    blocks.append("\t\t" + z_blk.replace("\n", "\n\t\t"))

    return "\t(lib_symbols\n" + "\n".join(blocks) + "\n\t)"


PIN_MAP = {
    "Device:R": {"1": (0.0, 3.81), "2": (0.0, -3.81)},
    "Device:C": {"1": (0.0, 3.81), "2": (0.0, -3.81)},
    "Device:C_Polarized": {"1": (0.0, 3.81), "2": (0.0, -3.81)},
    "Device:Fuse": {"1": (0.0, 3.81), "2": (0.0, -3.81)},
    "Device:D": {"1": (-3.81, 0.0), "2": (3.81, 0.0)},
    "Device:D_Zener": {"1": (-3.81, 0.0), "2": (3.81, 0.0)},
    "Device:D_TVS": {"1": (-3.81, 0.0), "2": (3.81, 0.0)},
    "Device:D_Schottky_Dual_CommonCathode_AKA": {"1": (-7.62, 0.0), "2": (0.0, -5.08), "3": (7.62, 0.0)},
    "Connector_Generic:Conn_01x02": {"1": (-5.08, 0.0), "2": (-5.08, -2.54)},
    "Connector_Generic:Conn_01x06": {
        "1": (-5.08, 5.08), "2": (-5.08, 2.54), "3": (-5.08, 0.0),
        "4": (-5.08, -2.54), "5": (-5.08, -5.08), "6": (-5.08, -7.62),
    },
    "Mechanical:MountingHole": {},
    "power:PWR_FLAG": {"1": (0.0, 0.0)},
    "power:+5V": {"1": (0.0, 0.0)},
    "power:+15V": {"1": (0.0, 0.0)},
    "power:GND": {"1": (0.0, 0.0)},
    "power:GNDPWR": {"1": (0.0, 0.0)},
    "HV_Spindle_Local:1ED3122MU12H": {
        "1": (-11.43, 5.08), "2": (-11.43, 2.54), "3": (-11.43, 0.0), "4": (-11.43, -2.54),
        "8": (11.43, 5.08),  "7": (11.43, 2.54),  "6": (11.43, 0.0),  "5": (11.43, -2.54),
    },
    "HV_Spindle_Local:IPW60R018CFD7": {
        "1": (-7.62, 3.81), "2": (7.62, 3.81), "3": (7.62, -1.27),
    },
    "HV_Spindle_Local:74HCT245D": {
        "20": (-10.16, 15.24), "1": (-10.16, 12.7), "19": (-10.16, 10.16),
        "2": (-10.16, 7.62), "3": (-10.16, 5.08), "4": (-10.16, 2.54), "5": (-10.16, 0.0),
        "6": (-10.16, -2.54), "7": (-10.16, -5.08), "8": (-10.16, -7.62), "9": (-10.16, -10.16),
        "10": (-10.16, -12.7),
        "18": (10.16, 15.24), "17": (10.16, 12.7), "16": (10.16, 10.16), "15": (10.16, 7.62),
        "14": (10.16, 5.08), "13": (10.16, 2.54), "12": (10.16, 0.0), "11": (10.16, -2.54),
    },
    "HV_Spindle_Local:TMCS1123A5A": {
        "1": (-11.43, 5.08), "2": (-11.43, -5.08), "10": (-11.43, 0.0),
        "8": (11.43, 7.62), "9": (11.43, 5.08), "7": (11.43, 2.54),
        "6": (11.43, 0.0), "5": (11.43, -2.54), "4": (11.43, -5.08), "3": (11.43, -7.62),
    },
    "HV_Spindle_Local:74HCT00D": {
        "14": (-10.16, 10.16), "1": (-10.16, 7.62), "2": (-10.16, 5.08),
        "4": (-10.16, 2.54), "5": (-10.16, 0.0), "9": (-10.16, -2.54),
        "10": (-10.16, -5.08), "12": (-10.16, -7.62), "13": (-10.16, -10.16),
        "3": (10.16, 7.62), "6": (10.16, 2.54), "8": (10.16, -2.54),
        "11": (10.16, -7.62), "7": (10.16, -10.16),
    },
    "HV_Spindle_Local:74HCT08D": {
        "14": (-10.16, 10.16), "1": (-10.16, 7.62), "2": (-10.16, 5.08),
        "4": (-10.16, 2.54), "5": (-10.16, 0.0), "9": (-10.16, -2.54),
        "10": (-10.16, -5.08), "12": (-10.16, -7.62), "13": (-10.16, -10.16),
        "3": (10.16, 7.62), "6": (10.16, 2.54), "8": (10.16, -2.54),
        "11": (10.16, -7.62), "7": (10.16, -10.16),
    },
    "HV_Spindle_Local:LM2903B": {
        "3": (-10.16, 5.08), "2": (-10.16, 2.54), "5": (-10.16, 0.0), "6": (-10.16, -2.54),
        "8": (10.16, 5.08), "1": (10.16, 2.54), "7": (10.16, 0.0), "4": (10.16, -2.54),
    },
    "HV_Spindle_Local:TL431AIDBZR": {
        "1": (-7.62, 2.54), "2": (7.62, 2.54), "3": (7.62, -2.54),
    },
    "HV_Spindle_Local:1EDN8511B": {
        "1": (-10.16, 3.81), "6": (-10.16, 1.27), "5": (-10.16, -1.27), "4": (-10.16, -3.81),
        "2": (10.16, 2.54), "3": (10.16, -2.54),
    },
}


def pin_world(lib_id: str, pin_num: str, sx: float, sy: float, rot: int = 0):
    px, py = PIN_MAP[lib_id][str(pin_num)]
    r = rot % 360
    if r == 0:
        return round(sx + px, 2), round(sy - py, 2)
    elif r == 90:
        return round(sx - py, 2), round(sy - px, 2)
    elif r == 180:
        return round(sx - px, 2), round(sy + py, 2)
    elif r == 270:
        return round(sx + py, 2), round(sy + px, 2)
    raise ValueError(f"Unsupported rot {rot}")


class SchBuilder:
    def __init__(self):
        self.items = []
        self.bom_rows = []
        self.pwr_idx = 1
        self.flg_idx = 1
        self.sym_pos = {}

    def add_box(self, x1, y1, x2, y2, title):
        self.items.append(
            f'\t(rectangle (start {x1:.2f} {y1:.2f}) (end {x2:.2f} {y2:.2f})\n'
            f'\t\t(stroke (width 0.25) (type dash_dot) (color 80 110 150 1))\n'
            f'\t\t(fill (type none))\n'
            f'\t\t(uuid "{uid(f"box_{x1}_{y1}_{title}")}")\n\t)'
        )
        self.add_text(x1 + 2.0, y1 + 2.8, title, size=1.65, bold=True)

    def add_text(self, x, y, txt, size=1.15, bold=False, rot=0):
        esc = txt.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        b = " (bold yes)" if bold else ""
        self.items.append(
            f'\t(text "{esc}" (exclude_from_sim no) (at {x:.2f} {y:.2f} {rot})\n'
            f'\t\t(effects (font (size {size:.2f} {size:.2f}){b}) (justify left))\n'
            f'\t\t(uuid "{uid(f"txt_{x}_{y}_{txt[:24]}_{len(self.items)}")}")\n\t)'
        )

    def wire(self, x1, y1, x2, y2):
        if abs(x1 - x2) < 1e-4 and abs(y1 - y2) < 1e-4:
            return
        self.items.append(
            f'\t(wire (pts (xy {x1:.2f} {y1:.2f}) (xy {x2:.2f} {y2:.2f}))\n'
            f'\t\t(stroke (width 0) (type default))\n'
            f'\t\t(uuid "{uid(f"w_{x1}_{y1}_{x2}_{y2}_{len(self.items)}")}")\n\t)'
        )

    def poly_wire(self, pts):
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            self.wire(x1, y1, x2, y2)

    def junction(self, x, y):
        self.items.append(
            f'\t(junction (at {x:.2f} {y:.2f}) (diameter 0) (color 0 0 0 0)\n'
            f'\t\t(uuid "{uid(f"j_{x}_{y}_{len(self.items)}")}")\n\t)'
        )

    def nc(self, x, y):
        self.items.append(
            f'\t(no_connect (at {x:.2f} {y:.2f}) (uuid "{uid(f"nc_{x}_{y}_{len(self.items)}")}"))'
        )

    def label(self, name, x, y, rot=0):
        just = "left" if rot == 0 else ("right" if rot == 180 else "left")
        self.items.append(
            f'\t(label "{name}" (at {x:.2f} {y:.2f} {rot}) (fields_autoplaced yes)\n'
            f'\t\t(effects (font (size 1.05 1.05)) (justify {just} bottom))\n'
            f'\t\t(uuid "{uid(f"lbl_{name}_{x}_{y}_{len(self.items)}")}")\n\t)'
        )

    def stub_label(self, px, py, dx, dy, name):
        ex, ey = round(px + dx, 2), round(py + dy, 2)
        self.wire(px, py, ex, ey)
        rot = 0 if dx >= 0 else 180
        self.label(name, ex, ey, rot=rot)

    def sym(self, ref, val, lib_id, x, y, rot=0, fp="", dnp=False,
            ref_off=None, val_off=None, just="center",
            mpn="", status="NEW", notes="", in_bom=True):
        self.sym_pos[ref] = (lib_id, x, y, rot)
        # Clean non-overlapping default Ref/Val positions (horizontal text everywhere!)
        if ref_off is None:
            if lib_id in ("Device:R", "Device:C", "Device:C_Polarized", "Device:Fuse"):
                if rot in (0, 180):
                    ref_off, val_off, just = (2.8, -1.2), (2.8, 1.4), "left"
                else:
                    ref_off, val_off, just = (0.0, -2.5), (0.0, 2.8), "center"
            elif lib_id in ("Device:D", "Device:D_Zener", "Device:D_TVS"):
                if rot in (0, 180):
                    ref_off, val_off, just = (0.0, -2.6), (0.0, 2.8), "center"
                else:
                    ref_off, val_off, just = (2.8, -1.2), (2.8, 1.4), "left"
            elif lib_id == "Device:D_Schottky_Dual_CommonCathode_AKA":
                ref_off, val_off = (0.0, -4.5), (0.0, 7.8)
            elif lib_id.startswith("Connector_Generic:"):
                ref_off = (0.0, -10.5) if "06" in lib_id else (0.0, -4.5)
                val_off = (0.0, 10.5) if "06" in lib_id else (0.0, 5.2)
            elif lib_id == "HV_Spindle_Local:IPW60R018CFD7":
                ref_off, val_off = (0.0, -10.2), (0.0, 8.0)
            elif lib_id == "HV_Spindle_Local:74HCT245D":
                ref_off, val_off = (0.0, -19.2), (0.0, 16.8)
            elif lib_id in ("HV_Spindle_Local:74HCT00D", "HV_Spindle_Local:74HCT08D"):
                ref_off, val_off = (0.0, -14.2), (0.0, 14.2)
            elif lib_id == "HV_Spindle_Local:TMCS1123A5A":
                ref_off, val_off = (0.0, -11.6), (0.0, 11.6)
            elif lib_id == "HV_Spindle_Local:1ED3122MU12H":
                ref_off, val_off = (0.0, -9.2), (0.0, 6.8)
            elif lib_id == "HV_Spindle_Local:LM2903B":
                ref_off, val_off = (0.0, -9.2), (0.0, 6.8)
            elif lib_id == "HV_Spindle_Local:1EDN8511B":
                ref_off, val_off = (0.0, -7.8), (0.0, 7.8)
            elif lib_id == "HV_Spindle_Local:TL431AIDBZR":
                ref_off, val_off = (0.0, -6.5), (0.0, 6.5)
            else:
                ref_off, val_off = (0.0, -4.5), (0.0, 4.5)
        if val_off is None:
            val_off = (ref_off[0], ref_off[1] + 2.6)

        rx, ry = x + ref_off[0], y + ref_off[1]
        vx, vy = x + val_off[0], y + val_off[1]
        j_str = f" (justify {just})" if just != "center" else ""
        dnp_str = "yes" if dnp else "no"
        bom_str = "yes" if (in_bom and not dnp) else "no"
        # In KiCad 10, property angle on a 90/270-rotated symbol adds to symbol rot;
        # use 90 so 90+90=180 -> auto-normalized horizontal (0 deg) on screen!
        trot = 90 if (rot % 180 == 90) else 0
        pins_xml = "\n".join(
            f'\t\t(pin "{pn}" (uuid "{uid(f"p_{ref}_{pn}")}"))'
            for pn in PIN_MAP[lib_id].keys()
        )
        disp_val = f"{val} (DNP)" if (dnp and "DNP" not in val) else val
        self.items.append(
            f'\t(symbol\n'
            f'\t\t(lib_id "{lib_id}")\n'
            f'\t\t(at {x:.2f} {y:.2f} {rot})\n'
            f'\t\t(unit 1)\n'
            f'\t\t(exclude_from_sim no)\n'
            f'\t\t(in_bom {bom_str})\n'
            f'\t\t(on_board yes)\n'
            f'\t\t(dnp {dnp_str})\n'
            f'\t\t(uuid "{uid(f"sym_{ref}")}")\n'
            f'\t\t(property "Reference" "{ref}" (at {rx:.2f} {ry:.2f} {trot}) (effects (font (size 1.05 1.05)){j_str}))\n'
            f'\t\t(property "Value" "{disp_val}" (at {vx:.2f} {vy:.2f} {trot}) (effects (font (size 0.95 0.95)){j_str}))\n'
            f'\t\t(property "Footprint" "{fp}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(property "Datasheet" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(property "MPN" "{mpn}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(property "Status" "{status}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'{pins_xml}\n'
            f'\t\t(instances (project "HV_HBridge_Spindle_Driver" (path "/{SCH_UUID}" (reference "{ref}") (unit 1))))\n'
            f'\t)'
        )
        if in_bom and not ref.startswith("#") and not ref.startswith("H"):
            self.bom_rows.append({
                "Ref": ref, "Value": val, "MPN": mpn, "Footprint": fp,
                "Qty": 1, "DNP": "DNP" if dnp else "", "Status": status, "Notes": notes,
            })

    def pin(self, ref, pnum):
        lib_id, x, y, rot = self.sym_pos[ref]
        return pin_world(lib_id, pnum, x, y, rot)

    def pwr(self, rail, x, y, rot=0):
        ref = f"#PWR{self.pwr_idx:03d}"
        self.pwr_idx += 1
        lib_id = f"power:{rail}"
        voff = (0, -3.5) if rail.startswith("+") else (0, 3.6)
        self.items.append(
            f'\t(symbol\n'
            f'\t\t(lib_id "{lib_id}")\n'
            f'\t\t(at {x:.2f} {y:.2f} {rot})\n'
            f'\t\t(unit 1)\n'
            f'\t\t(exclude_from_sim no)\n'
            f'\t\t(in_bom no)\n'
            f'\t\t(on_board yes)\n'
            f'\t\t(dnp no)\n'
            f'\t\t(uuid "{uid(f"pwr_{ref}_{x}_{y}")}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(property "Value" "{rail}" (at {x+voff[0]:.2f} {y+voff[1]:.2f} 0) (effects (font (size 0.95 0.95))))\n'
            f'\t\t(property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(pin "1" (uuid "{uid(f"pp_{ref}")}"))\n'
            f'\t\t(instances (project "HV_HBridge_Spindle_Driver" (path "/{SCH_UUID}" (reference "{ref}") (unit 1))))\n'
            f'\t)'
        )

    def pwr_flag(self, x, y):
        ref = f"#FLG{self.flg_idx:03d}"
        self.flg_idx += 1
        self.items.append(
            f'\t(symbol\n'
            f'\t\t(lib_id "power:PWR_FLAG")\n'
            f'\t\t(at {x:.2f} {y:.2f} 0)\n'
            f'\t\t(unit 1)\n'
            f'\t\t(exclude_from_sim no)\n'
            f'\t\t(in_bom no)\n'
            f'\t\t(on_board yes)\n'
            f'\t\t(dnp no)\n'
            f'\t\t(uuid "{uid(f"flg_{ref}_{x}_{y}")}")\n'
            f'\t\t(property "Reference" "{ref}" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(property "Value" "PWR_FLAG" (at {x:.2f} {y-2.54:.2f} 0) (effects (font (size 0.9 0.9)) (hide yes)))\n'
            f'\t\t(property "Footprint" "" (at {x:.2f} {y:.2f} 0) (effects (font (size 1.0 1.0)) (hide yes)))\n'
            f'\t\t(pin "1" (uuid "{uid(f"fp_{ref}")}"))\n'
            f'\t\t(instances (project "HV_HBridge_Spindle_Driver" (path "/{SCH_UUID}" (reference "{ref}") (unit 1))))\n'
            f'\t)'
        )

    def connect_pwr(self, px, py, rail, dy=-2.54):
        ex, ey = round(px, 2), round(py + dy, 2)
        self.wire(px, py, ex, ey)
        self.pwr(rail, ex, ey)

    def tie_nc(self, ref, pnum):
        px, py = self.pin(ref, pnum)
        self.nc(px, py)


def build_rev4():
    s = SchBuilder()

    FP_R1206 = "Resistor_SMD:R_1206_3216Metric"
    FP_C1206 = "Capacitor_SMD:C_1206_3216Metric"
    FP_C1210 = "Capacitor_SMD:C_1210_3225Metric"
    FP_SMA   = "Diode_SMD:D_SMA"
    FP_DO35  = "Diode_THT:D_DO-35_SOD27_P7.62mm_Horizontal"
    FP_DO41  = "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
    FP_TO247 = "Package_TO_SOT_THT:TO-247-3_Vertical"
    FP_TO220F = "Package_TO_SOT_THT:TO-220F-3_Vertical"
    FP_SOIC14 = "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm"
    FP_SOIC8W = "Package_SO:SOIC-8_7.5x5.85mm_P1.27mm"
    FP_SOIC8  = "Package_SO:SOIC-8_3.9x4.9mm_P1.27mm"
    FP_SOIC20W = "Package_SO:SOIC-20W_7.5x12.8mm_P1.27mm"
    FP_DVG10  = "HV_Spindle_Local:TI_SOIC-10W_DVG_10.3x10.3mm"
    FP_SOT23  = "Package_TO_SOT_SMD:SOT-23"
    FP_SOT236 = "Package_TO_SOT_SMD:SOT-23-6"
    FP_JST6   = "Connector_JST:JST_XH_B6B-XH-A_1x06_P2.50mm_Vertical"
    FP_JST2   = "Connector_JST:JST_XH_B2B-XH-A_1x02_P2.50mm_Vertical"
    FP_HDR2   = "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
    FP_MKDS2  = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-3-2-5.08_1x02_P5.08mm_Horizontal"
    FP_PT2    = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_PT-1,5-2-5.0-H_1x02_P5.00mm_Horizontal"
    FP_FUSE   = "Fuse:Fuseholder_Clip-6.3x32mm_Littelfuse_102_122_Inline_P34.21x7.62mm_D1.98mm_Horizontal"
    FP_EL18   = "Capacitor_THT:CP_Radial_D18.0mm_P7.50mm"
    FP_EL8    = "Capacitor_THT:CP_Radial_D8.0mm_P3.50mm"
    FP_FILM10   = "Capacitor_THT:C_Rect_L13.0mm_W4.0mm_P10.00mm_FKS3_FKP3_MKS4"
    FP_FILM15W6 = "Capacitor_THT:C_Rect_L18.0mm_W6.0mm_P15.00mm_FKS3_FKP3"
    FP_FILM15W5 = "Capacitor_THT:C_Rect_L18.0mm_W5.0mm_P15.00mm_FKS3_FKP3"
    FP_R3W      = "Resistor_THT:R_Axial_DIN0617_L17.0mm_D6.0mm_P25.40mm_Horizontal"
    FP_R2W      = "Resistor_THT:R_Axial_DIN0414_L11.9mm_D4.5mm_P15.24mm_Horizontal"
    FP_MH     = "MountingHole:MountingHole_3.2mm_M3"

    # =========================================================================
    # SECTION 1A: FPGA INTERFACE, J6 THERMAL STOP & ESD (X=15..124, Y=15..107)
    # =========================================================================
    s.add_box(15.24, 15.24, 124.46, 106.68, "1A. FPGA / 3.3V-5V INTERFACE & THERMAL STOP (J1, J6)")

    s.sym("J1", "CTRL_JST_XH_6P", "Connector_Generic:Conn_01x06", 25.40, 48.26, rot=180,
          fp=FP_JST6, ref_off=(-3.5, -10.5), val_off=(-3.5, 11.5),
          mpn="B6B-XH-A(LF)(SN)", status="NEW", notes="3.3V/5V FPGA header (1:+5V, 2:PWMA, 3:PWMB, 4:~EN, 5:FAULT, 6:GND)")
    p1x, p1y = s.pin("J1", "1")
    s.poly_wire([(p1x, p1y), (p1x + 5.08, p1y), (p1x + 5.08, p1y + 5.08), (p1x + 10.16, p1y + 5.08), (p1x + 10.16, p1y + 3.81)])
    s.pwr("+5V", p1x + 10.16, p1y + 3.81)
    s.pwr_flag(p1x + 5.08, p1y + 5.08); s.junction(p1x + 5.08, p1y + 5.08)

    p6x, p6y = s.pin("J1", "6")
    s.poly_wire([(p6x, p6y), (p6x + 5.08, p6y), (p6x + 5.08, p6y - 5.08), (p6x + 10.16, p6y - 5.08), (p6x + 10.16, p6y - 3.81)])
    s.pwr("GND", p6x + 10.16, p6y - 3.81)
    s.pwr_flag(p6x + 5.08, p6y - 5.08); s.junction(p6x + 5.08, p6y - 5.08)

    s.stub_label(*s.pin("J1", "2"), 6.35, 0, "PWM_A_IN")
    s.stub_label(*s.pin("J1", "3"), 6.35, 0, "PWM_B_IN")
    s.stub_label(*s.pin("J1", "4"), 6.35, 0, "EN_N_EXT")
    s.stub_label(*s.pin("J1", "5"), 6.35, 0, "FAULT_OUT")

    # J6 NC Thermal Switch in SERIES with ~EN (dogleg pin 2 up & pin 1 down so labels never collide!)
    s.sym("J6", "THERM_SW_NC", "Connector_Generic:Conn_01x02", 25.40, 78.74, rot=180,
          fp=FP_JST2, ref_off=(-3.5, -5.5), val_off=(-3.5, 5.5),
          mpn="B2B-XH-A(LF)(SN)", status="NEW",
          notes="NC thermal switch on RX24 in series with ~EN (fit jumper if unused). Ext 100V PSU/contactor trip STILL REQUIRED!")
    j6_1 = s.pin("J6", "1"); j6_2 = s.pin("J6", "2")
    s.poly_wire([j6_1, (j6_1[0] + 3.81, j6_1[1]), (j6_1[0] + 3.81, j6_1[1] + 2.54), (j6_1[0] + 7.62, j6_1[1] + 2.54)])
    s.label("EN_N_EXT", j6_1[0] + 7.62, j6_1[1] + 2.54)
    s.poly_wire([j6_2, (j6_2[0] + 3.81, j6_2[1]), (j6_2[0] + 3.81, j6_2[1] - 2.54), (j6_2[0] + 7.62, j6_2[1] - 2.54)])
    s.label("EN_N_IN", j6_2[0] + 7.62, j6_2[1] - 2.54)
    s.add_text(17.78, 92.71, "J6: NC thermal switch in SERIES with ~EN (fit link if unused).\nHot / broken wire / unplugged = STOP. External 100V PSU/contactor\ntrip STILL REQUIRED (J6 cannot stop a shorted Q5!).", size=0.90)

    # TVS row (D1 fitted +5V; D2-D5 DNP — D5 SMAJ3.3A leakage loads 10k/15k FAULT divider)
    tvs_cfg = [
        ("D1", "SMAJ5.0A", "+5V",       False, "SMAJ5.0A", "Logic +5V rail ESD/surge clamp"),
        ("D2", "SMAJ5.0A", "PWM_A_IN",  True,  "SMAJ5.0A", "DNP per Rev 4 review"),
        ("D3", "SMAJ5.0A", "PWM_B_IN",  True,  "SMAJ5.0A", "DNP per Rev 4 review"),
        ("D4", "SMAJ5.0A", "EN_N_IN",   True,  "SMAJ5.0A", "DNP per Rev 4 review"),
        ("D5", "SMAJ3.3A", "FAULT_OUT", True,  "SMAJ3.3A", "DNP (SMAJ3.3A leakage loads 10k/15k FAULT divider)"),
    ]
    for i, (ref, val, net, is_dnp, mpn, note) in enumerate(tvs_cfg):
        tx = 48.26 + i * 15.24
        ty = 33.02
        # rot=270: pin 1 = D_SMA pad 1 = cathode band -> must go to the +5V/signal side, pin 2 -> GND
        s.sym(ref, val, "Device:D_TVS", tx, ty, rot=270, fp=FP_SMA, dnp=is_dnp,
              ref_off=(5.8, -1.2), val_off=(6.8, 1.4), just="center",
              mpn=mpn, status="NEW", notes=note)
        p2x, p2y = s.pin(ref, "2"); p1x, p1y = s.pin(ref, "1")
        if net == "+5V":
            s.connect_pwr(p1x, p1y, "+5V", -2.54)
        else:
            s.wire(p1x, p1y, p1x, p1y - 2.54); s.label(net, p1x, p1y - 2.54)
        s.connect_pwr(p2x, p2y, "GND", 2.54)

    # Series damping R1-R3 (100R) + bias R5/R6 (10k) + R7(10k)/R28(15k) 3.0V divider
    for i, (ref, in_n, buf_n) in enumerate([("R1", "PWM_A_IN", "PWM_A_BUF"), ("R2", "PWM_B_IN", "PWM_B_BUF"), ("R3", "EN_N_IN", "EN_N_BUF")]):
        rx, ry = 60.96, 53.34 + i * 12.70
        s.sym(ref, "100R", "Device:R", rx, ry, rot=90, fp=FP_R1206, mpn="RC1206FR-07100RL", status="NEW", notes="Input series damping")
        s.stub_label(*s.pin(ref, "1"), -3.81, 0, in_n)
        s.stub_label(*s.pin(ref, "2"), 3.81, 0, buf_n)

    for i, (ref, net) in enumerate([("R5", "PWM_A_BUF"), ("R6", "PWM_B_BUF")]):
        rx, ry = 83.82 + i * 12.70, 58.42
        s.sym(ref, "10k", "Device:R", rx, ry, rot=0, fp=FP_R1206, mpn="RC1206FR-0710KL", status="NEW", notes="Fail-safe PWM pull-down")
        p1x, p1y = s.pin(ref, "1"); s.wire(p1x, p1y, p1x, p1y - 2.54); s.label(net, p1x, p1y - 2.54)
        s.connect_pwr(*s.pin(ref, "2"), "GND", 2.54)

    s.sym("R7", "10k", "Device:R", 114.30, 55.88, rot=0, fp=FP_R1206, mpn="RC1206FR-0710KL", status="NEW", notes="3.0V ~EN fail-safe upper divider")
    s.sym("R28", "15k", "Device:R", 114.30, 71.12, rot=0, fp=FP_R1206, mpn="RC1206FR-0715KL", status="NEW", notes="3.0V ~EN fail-safe lower divider (FPGA-safe)")
    s.connect_pwr(*s.pin("R7", "1"), "+5V", -2.54)
    s.wire(*s.pin("R7", "2"), *s.pin("R28", "1")); s.junction(114.30, 63.50)
    s.stub_label(114.30, 63.50, -6.35, 0, "EN_N_BUF")
    s.connect_pwr(*s.pin("R28", "2"), "GND", 2.54)

    # =========================================================================
    # SECTION 1B: INTERLOCK LOGIC (U9, U10 BEFORE U7, ACTIVE DRIVE) (X=127..277, Y=15..107)
    # =========================================================================
    s.add_box(127.00, 15.24, 276.86, 106.68, "1B. OC/EN INTERLOCK (74HCT00 + 74HCT08 BEFORE U7, ACTIVE DRIVE)")

    # Generous horizontal spacing: U9 @ 147.32, U10 @ 198.12, U7 @ 248.92 (50.8mm pitch -> ZERO label overlaps!)
    s.sym("U9", "74HCT00D", "HV_Spindle_Local:74HCT00D", 147.32, 43.18, rot=0,
          fp=FP_SOIC14, mpn="74HCT00D,653", status="NEW", notes="Gate 1 inv ~EN; Gates 2+3 buffer OC_N to FAULT_OUT")
    s.connect_pwr(*s.pin("U9", "14"), "+5V", -2.54)
    s.connect_pwr(*s.pin("U9", "7"), "GND", 2.54)
    for pa, pb, py, in_n, out_n in [
        ("1", "2", "3", "EN_N_BUF", "EN_HI"),
        ("4", "5", "6", "OC_N_FLT", "OC_BUF_N"),
        ("9", "10", "8", "OC_BUF_N", "FAULT_5V"),
    ]:
        ax, ay = s.pin("U9", pa); bx, by = s.pin("U9", pb)
        s.wire(ax, ay, ax - 2.54, ay); s.wire(bx, by, bx - 2.54, by); s.wire(ax - 2.54, ay, bx - 2.54, by)
        s.junction(ax - 2.54, ay); s.stub_label(ax - 2.54, ay, -3.81, 0, in_n)
        s.stub_label(*s.pin("U9", py), 3.81, 0, out_n)
    a4x, a4y = s.pin("U9", "12"); b4x, b4y = s.pin("U9", "13")
    s.wire(a4x, a4y, a4x - 2.54, a4y); s.wire(b4x, b4y, b4x - 2.54, b4y); s.wire(a4x - 2.54, a4y, b4x - 2.54, b4y)
    s.connect_pwr(b4x - 2.54, b4y, "GND", 2.54); s.tie_nc("U9", "11")

    s.sym("U10", "74HCT08D", "HV_Spindle_Local:74HCT08D", 198.12, 43.18, rot=0,
          fp=FP_SOIC14, mpn="74HCT08D,653", status="NEW", notes="Gates PWM_A, PWM_B, EN_G with EN_OK BEFORE U7 (~210ns active OC shutoff)")
    s.connect_pwr(*s.pin("U10", "14"), "+5V", -2.54)
    s.connect_pwr(*s.pin("U10", "7"), "GND", 2.54)
    s.stub_label(*s.pin("U10", "1"), -3.81, 0, "EN_HI")
    s.stub_label(*s.pin("U10", "2"), -3.81, 0, "OC_N_FLT")
    s.stub_label(*s.pin("U10", "3"), 3.81, 0, "EN_OK")
    s.stub_label(*s.pin("U10", "4"), -3.81, 0, "PWM_A_BUF")
    s.stub_label(*s.pin("U10", "5"), -3.81, 0, "EN_OK")
    s.stub_label(*s.pin("U10", "6"), 3.81, 0, "PWM_A_G")
    s.stub_label(*s.pin("U10", "9"), -3.81, 0, "PWM_B_BUF")
    s.stub_label(*s.pin("U10", "10"), -3.81, 0, "EN_OK")
    s.stub_label(*s.pin("U10", "8"), 3.81, 0, "PWM_B_G")
    a4x, a4y = s.pin("U10", "12"); b4x, b4y = s.pin("U10", "13")
    s.wire(a4x, a4y, a4x - 2.54, a4y); s.wire(b4x, b4y, b4x - 2.54, b4y); s.wire(a4x - 2.54, a4y, b4x - 2.54, b4y)
    s.junction(a4x - 2.54, a4y); s.stub_label(a4x - 2.54, a4y, -3.81, 0, "EN_OK")
    s.stub_label(*s.pin("U10", "11"), 3.81, 0, "EN_G")

    s.sym("U7", "74HCT245D", "HV_Spindle_Local:74HCT245D", 251.46, 45.72, rot=0,
          fp=FP_SOIC20W, mpn="74HCT245D,653", status="OWNED", notes="Active line driver (~OE=GND, DIR=+5V); 1 of 15 owned")
    p20 = s.pin("U7", "20"); p1 = s.pin("U7", "1")
    s.wire(p20[0], p20[1], p20[0] - 2.54, p20[1]); s.wire(p1[0], p1[1], p1[0] - 2.54, p1[1])
    s.wire(p20[0] - 2.54, p20[1], p1[0] - 2.54, p1[1]); s.junction(p20[0] - 2.54, p20[1])
    s.connect_pwr(p20[0] - 2.54, p20[1], "+5V", -2.54)
    p19 = s.pin("U7", "19")
    s.wire(p19[0], p19[1], p19[0] - 3.81, p19[1]); s.connect_pwr(p19[0] - 3.81, p19[1], "GND", 1.27)
    s.stub_label(*s.pin("U7", "2"), -6.35, 0, "PWM_A_G")
    s.stub_label(*s.pin("U7", "3"), -6.35, 0, "PWM_B_G")
    s.stub_label(*s.pin("U7", "4"), -6.35, 0, "EN_G")
    gx = s.pin("U7", "5")[0] - 2.54
    for pnum in ("5", "6", "7", "8", "9", "10"):
        px, py = s.pin("U7", pnum); s.wire(px, py, gx, py)
        if pnum != "5": s.junction(gx, py)
    s.wire(gx, s.pin("U7", "5")[1], gx, s.pin("U7", "10")[1])
    s.connect_pwr(gx, s.pin("U7", "10")[1], "GND", 2.54)
    s.stub_label(*s.pin("U7", "18"), 3.81, 0, "H_A_EN")
    s.stub_label(*s.pin("U7", "17"), 3.81, 0, "H_B_EN")
    s.stub_label(*s.pin("U7", "16"), 3.81, 0, "EN_5V_RAW")
    for pnum in ("15", "14", "13", "12", "11"):
        s.tie_nc("U7", pnum)

    # Bottom sub-row 1B: Left = R34/R35 FAULT divider, Middle = R25-R27 pull-downs + EN_5V anti-glitch, Right/Bottom = Decoupling
    s.sym("R34", "10k", "Device:R", 142.24, 67.31, rot=90, fp=FP_R1206, mpn="RC1206FR-0710KL", status="NEW", notes="FAULT 3.0V divider upper (0.44mA max back-feed)")
    s.sym("R35", "15k", "Device:R", 152.40, 74.93, rot=0, fp=FP_R1206, mpn="RC1206FR-0715KL", status="NEW", notes="FAULT 3.0V divider lower")
    s.stub_label(*s.pin("R34", "1"), -3.81, 0, "FAULT_5V")
    r34_2 = s.pin("R34", "2"); r35_1 = s.pin("R35", "1")
    s.poly_wire([r34_2, (r35_1[0], r34_2[1]), r35_1]); s.junction(r35_1[0], r34_2[1])
    s.stub_label(r35_1[0], r34_2[1], 3.81, 0, "FAULT_OUT")
    s.connect_pwr(*s.pin("R35", "2"), "GND", 2.54)

    for i, (ref, net) in enumerate([("R25", "H_A_EN"), ("R26", "H_B_EN"), ("R27", "EN_5V")]):
        rx, ry = 175.26 + i * 13.97, 76.20
        s.sym(ref, "10k", "Device:R", rx, ry, rot=0, fp=FP_R1206, mpn="RC1206FR-0710KL", status="NEW", notes="Power-up pull-down")
        p1x, p1y = s.pin(ref, "1"); s.wire(p1x, p1y, p1x, p1y - 2.54); s.label(net, p1x, p1y - 2.54)
        s.connect_pwr(*s.pin(ref, "2"), "GND", 2.54)

    s.sym("R36", "470R", "Device:R", 236.22, 73.66, rot=90, fp=FP_R1206, ref_off=(0.0, -4.2), val_off=(0.0, -2.0), mpn="RC1206FR-07470RL", status="NEW", notes="EN_5V re-enable delay (~100ns -> 0ns Q3/Q4 race)")
    s.sym("D21", "1N4148", "Device:D", 236.22, 83.82, rot=0, fp=FP_DO35, ref_off=(0.0, 2.6), val_off=(0.0, 4.8), mpn="1N4148", status="NEW", notes="Fast EN_5V turn-off bypass (K to EN_5V_RAW)")
    s.sym("C35", "220pF", "Device:C", 251.46, 83.82, rot=0, fp=FP_C1206, mpn="C1206C221J5GAC", status="NEW", notes="EN_5V anti-glitch cap (C0G/NP0)")
    r36_1 = s.pin("R36", "1"); r36_2 = s.pin("R36", "2")
    d21_1 = s.pin("D21", "1"); d21_2 = s.pin("D21", "2"); c35_1 = s.pin("C35", "1")
    s.wire(r36_1[0], r36_1[1], d21_1[0], d21_1[1]); s.junction(r36_1[0], r36_1[1])
    s.stub_label(r36_1[0], r36_1[1], -5.08, 0, "EN_5V_RAW")
    s.wire(r36_2[0], r36_2[1], d21_2[0], d21_2[1]); s.junction(r36_2[0], r36_2[1])
    s.poly_wire([r36_2, (c35_1[0], r36_2[1]), c35_1]); s.junction(c35_1[0], r36_2[1])
    s.stub_label(c35_1[0], r36_2[1], 5.08, 0, "EN_5V")
    s.connect_pwr(*s.pin("C35", "2"), "GND", 2.54)

    # Clean bottom decoupling strip (Y=96.52, spaced 17.78mm -> ZERO overlaps!)
    dec_logic = [
        ("C1",  "100nF",    FP_C1206, "CL31B104KBCNNNC", "U7 VCC decoupling #1"),
        ("C2",  "100nF",    FP_C1206, "CL31B104KBCNNNC", "U7 VCC decoupling #2"),
        ("C3",  "10uF/25V", FP_C1210, "CL32A106KAJNNNE", "5V logic rail bulk cap"),
        ("C33", "100nF",    FP_C1206, "CL31B104KBCNNNC", "U9 (74HCT00) VCC decoupling"),
        ("C34", "100nF",    FP_C1206, "CL31B104KBCNNNC", "U10 (74HCT08) VCC decoupling"),
    ]
    for i, (ref, val, fp, mpn, note) in enumerate(dec_logic):
        cx = 134.62 + i * 20.32
        s.sym(ref, val, "Device:C", cx, 96.52, rot=0, fp=fp, mpn=mpn, status="NEW", notes=note)
        s.connect_pwr(*s.pin(ref, "1"), "+5V", -1.27)
        s.connect_pwr(*s.pin(ref, "2"), "GND", 1.27)

    # =========================================================================
    # SECTION 1C: DEAD-TIME RC & U8 TMCS1123A5A CURRENT LIMIT (X=279..406, Y=15..107)
    # =========================================================================
    s.add_box(279.40, 15.24, 406.40, 106.68, "1C. DEAD-TIME RC (R9-R12) & 10A/5A ISOLATED CURRENT LIMIT (U8)")

    dt_cfg = [
        ("R9",  "D6", "C6", "H_A_EN", "IN_Q1_P", 0,   297.18, 25.40),
        ("R10", "D7", "C7", "H_A_EN", "IN_Q3_N", 180, 360.68, 25.40),
        ("R11", "D8", "C8", "H_B_EN", "IN_Q2_P", 0,   297.18, 48.26),
        ("R12", "D9", "C9", "H_B_EN", "IN_Q4_N", 180, 360.68, 48.26),
    ]
    for rref, dref, cref, src_n, dst_n, drot, x0, y0 in dt_cfg:
        s.sym(rref, "1k", "Device:R", x0, y0, rot=90, fp=FP_R1206, ref_off=(0.0, -4.2), val_off=(0.0, -2.0), mpn="RC1206FR-071KL", status="NEW", notes="Asymmetric dead-time RC (~487ns)")
        s.sym(dref, "1N4148", "Device:D", x0, y0 + 7.62, rot=drot, fp=FP_DO35, ref_off=(0.0, 2.6), val_off=(0.0, 4.8), mpn="1N4148", status="NEW", notes="Fast turn-off dead-time bypass diode")
        s.sym(cref, "680pF", "Device:C", x0 + 12.70, y0 + 7.62, rot=0, fp=FP_C1206, mpn="C1206C681J5GAC", status="NEW", notes="Dead-time C0G/NP0 capacitor")
        r1 = s.pin(rref, "1"); r2 = s.pin(rref, "2")
        dl = s.pin(dref, "1" if drot == 0 else "2"); dr = s.pin(dref, "2" if drot == 0 else "1")
        c1 = s.pin(cref, "1")
        s.wire(r1[0], r1[1], dl[0], dl[1]); s.junction(r1[0], r1[1]); s.stub_label(r1[0], r1[1], -5.08, 0, src_n)
        s.wire(r2[0], r2[1], dr[0], dr[1]); s.junction(r2[0], r2[1])
        s.poly_wire([r2, (c1[0], r2[1]), c1]); s.junction(c1[0], r2[1]); s.stub_label(c1[0], r2[1], 5.08, 0, dst_n)
        s.connect_pwr(*s.pin(cref, "2"), "GND", 1.27)

    # U8 TMCS1123A5A + VOC divider + JP1 + R32/R33/C32 cleanly spaced inside X=282..404
    s.sym("U8", "TMCS1123A5A", "HV_Spindle_Local:TMCS1123A5A", 304.80, 81.28, rot=0,
          fp=FP_DVG10, mpn="TMCS1123A5AQDVGR", status="NEW", notes="150mV/A isolated Hall current sensor in series with M+ (2.7A hys)")
    s.stub_label(*s.pin("U8", "1"), -6.35, 0, "M_PLUS_BRG")
    s.stub_label(*s.pin("U8", "2"), -6.35, 0, "M_PLUS")
    s.tie_nc("U8", "10")
    s.connect_pwr(*s.pin("U8", "8"), "+5V", -2.54)
    s.tie_nc("U8", "6"); s.tie_nc("U8", "5")
    p4 = s.pin("U8", "4"); p3 = s.pin("U8", "3")
    s.wire(p4[0], p4[1], p4[0] + 2.54, p4[1]); s.wire(p3[0], p3[1], p3[0] + 2.54, p3[1])
    s.wire(p4[0] + 2.54, p4[1], p3[0] + 2.54, p3[1]); s.junction(p3[0] + 2.54, p3[1])
    s.connect_pwr(p3[0] + 2.54, p3[1], "GND", 2.54)
    s.stub_label(*s.pin("U8", "9"), 3.81, 0, "VOC_PIN")
    s.stub_label(*s.pin("U8", "7"), 3.81, 0, "OC_N")

    s.sym("C31", "100nF", "Device:C", 325.12, 96.52, rot=0, fp=FP_C1206, mpn="CL31B104KBCNNNC", status="NEW", notes="U8 (TMCS1123) VS decoupling")
    s.connect_pwr(*s.pin("C31", "1"), "+5V", -1.27); s.connect_pwr(*s.pin("C31", "2"), "GND", 1.27)

    s.sym("R29", "7.32k", "Device:R", 342.90, 73.66, rot=0, fp=FP_R1206, mpn="ERJ-8ENF7321V", status="NEW", notes="VOC upper 1% (10.02A when JP1 closed)")
    s.sym("R30", "8.25k", "Device:R", 342.90, 83.82, rot=0, fp=FP_R1206, mpn="ERJ-8ENF8251V", status="NEW", notes="VOC series 1% (5.03A when JP1 open)")
    s.sym("R31", "1.00k", "Device:R", 342.90, 96.52, rot=0, fp=FP_R1206, mpn="ERJ-8ENF1001V", status="NEW", notes="VOC lower 1% (Rth < 1k)")
    s.sym("JP1", "ILIM_10A/5A", "Connector_Generic:Conn_01x02", 360.68, 83.82, rot=0,
          fp=FP_HDR2, ref_off=(2.5, -4.5), val_off=(2.5, 5.2),
          mpn="PinHeader_1x02_2.54mm + Shunt", status="NEW", notes="Closed=10A limit, Open=5A limit (fail-safe)")
    s.connect_pwr(*s.pin("R29", "1"), "+5V", -1.27)
    s.wire(*s.pin("R29", "2"), *s.pin("R30", "1"))
    s.wire(*s.pin("R30", "2"), *s.pin("R31", "1"))
    s.connect_pwr(*s.pin("R31", "2"), "GND", 1.27)
    j1p = s.pin("JP1", "1"); j2p = s.pin("JP1", "2")
    s.poly_wire([s.pin("R29", "2"), (j1p[0], s.pin("R29", "2")[1]), j1p]); s.junction(*s.pin("R29", "2"))
    s.poly_wire([s.pin("R30", "2"), (j2p[0], s.pin("R30", "2")[1]), j2p]); s.junction(*s.pin("R30", "2"))
    s.stub_label(342.90, 90.17, -6.35, 0, "VOC_PIN"); s.junction(342.90, 90.17)

    s.sym("R32", "4.7k", "Device:R", 375.92, 73.66, rot=0, fp=FP_R1206, mpn="RC1206FR-074K7L", status="NEW", notes="TMCS1123 open-drain OC_N pull-up")
    s.sym("R33", "0R", "Device:R", 386.08, 81.28, rot=90, fp=FP_R1206, mpn="RC1206JR-070RL", status="NEW", notes="Optional OC cable-noise filter (swap to 100R if C32 fitted)")
    s.sym("C32", "470pF", "Device:C", 393.70, 93.98, rot=0, fp=FP_C1206, dnp=True,
          ref_off=(-2.8, -1.2), val_off=(-2.8, 1.4), just="right",
          mpn="C1206C471J5GAC", status="NEW", notes="DNP: optional OC filter for >10nF shielded cables")
    s.connect_pwr(*s.pin("R32", "1"), "+5V", -1.27)
    r32_2 = s.pin("R32", "2"); r33_1 = s.pin("R33", "1"); r33_2 = s.pin("R33", "2"); c32_1 = s.pin("C32", "1")
    s.poly_wire([r32_2, (r32_2[0], r33_1[1]), r33_1]); s.junction(r32_2[0], r33_1[1])
    s.stub_label(r32_2[0], r33_1[1], -3.81, 0, "OC_N")
    s.poly_wire([r33_2, (c32_1[0], r33_2[1]), c32_1]); s.junction(c32_1[0], r33_2[1])
    s.stub_label(c32_1[0], r33_2[1], 3.81, 0, "OC_N_FLT")
    s.connect_pwr(*s.pin("C32", "2"), "GND", 1.27)

    # =========================================================================
    # SECTION 2: 4x ISOLATED GATE DRIVERS U1-U4 (U5 REMOVED!) (X=15..406, Y=111..185)
    # =========================================================================
    s.add_box(15.24, 111.76, 406.40, 185.42, "2. GALVANIC ISOLATION BARRIER — 4x 1ED3122MU12H GATE DRIVERS (U1-U4, 33R TURN-ON / SS24 OFF; U5 REMOVED)")

    drv_cfg = [
        ("U1", 43.18,  "IN_Q1_P", "H_B_EN",  "BOOT_A", "M_PLUS_BRG", "OUT_Q1", "G_Q1", "C10", "C15", "C20", "R15", "D12", "R20", "R13", "D10", "BOOT_R1", "HS-A (Q1)"),
        ("U2", 142.24, "IN_Q2_P", "H_A_EN",  "BOOT_B", "M_MINUS",    "OUT_Q2", "G_Q2", "C11", "C16", "C21", "R16", "D13", "R21", "R14", "D11", "BOOT_R2", "HS-B (Q2)"),
        ("U3", 241.30, "EN_5V",   "IN_Q3_N", "+15V",   "GNDPWR",     "OUT_Q3", "G_Q3", "C12", "C17", "C22", "R17", "D14", "R22", None,  None,  None,      "LS-A (Q3)"),
        ("U4", 340.36, "EN_5V",   "IN_Q4_N", "+15V",   "GNDPWR",     "OUT_Q4", "G_Q4", "C13", "C18", "C23", "R18", "D15", "R23", None,  None,  None,      "LS-B (Q4)"),
    ]
    for (uref, ux, inp, inn, vcc2, vee2, outn, gn, cpri, csec, cblk, ron, doff, rpd, br, bd, bmid, title) in drv_cfg:
        uy = 142.24
        s.add_text(ux - 10.16, 118.11, f"{uref}: {title}", size=1.30, bold=True)
        s.sym(uref, "1ED3122MU12H", "HV_Spindle_Local:1ED3122MU12H", ux, uy, rot=0,
              fp=FP_SOIC8W, mpn="1ED3122MU12HXUMA1", status="OWNED", notes=f"Isolated gate driver {title} (4 of 5 owned used; 1 spare)")
        s.connect_pwr(*s.pin(uref, "1"), "+5V", -2.54)
        s.stub_label(*s.pin(uref, "2"), -3.81, 0, inp)
        s.stub_label(*s.pin(uref, "3"), -3.81, 0, inn)
        s.connect_pwr(*s.pin(uref, "4"), "GND", 2.54)

        p8 = s.pin(uref, "8"); p5 = s.pin(uref, "5")
        if vcc2 == "+15V":
            s.connect_pwr(*p8, "+15V", -2.54)
        else:
            s.stub_label(*p8, 5.08, 0, vcc2)
            s.pwr_flag(p8[0] + 2.54, p8[1]); s.junction(p8[0] + 2.54, p8[1])
        if vee2 == "GNDPWR":
            s.connect_pwr(*p5, "GNDPWR", 2.54)
        else:
            s.stub_label(*p5, 5.08, 0, vee2)
            s.pwr_flag(p5[0] + 2.54, p5[1]); s.junction(p5[0] + 2.54, p5[1])

        s.stub_label(*s.pin(uref, "7"), 3.81, 0, outn)
        s.stub_label(*s.pin(uref, "6"), 3.81, 0, gn)

        # Gate resistor network moved further right (ux + 35.56) -> ZERO overlap with driver labels!
        gx = ux + 35.56
        s.sym(ron, "33R", "Device:R", gx, uy - 2.54, rot=90, fp=FP_R1206, ref_off=(0.0, -4.2), val_off=(0.0, -2.0), mpn="RC1206FR-0733RL", status="NEW", notes=f"{title} 33R turn-on gate resistor (tames CoolMOS Qrr/dvdt)")
        s.sym(doff, "SS24", "Device:D", gx, uy + 5.08, rot=0, fp=FP_SMA, ref_off=(0.0, 2.6), val_off=(0.0, 4.8), mpn="SS24", status="NEW", notes=f"{title} fast turn-off Schottky (K to OUT)")
        s.sym(rpd, "10k", "Device:R", gx + 12.70, uy + 10.16, rot=0, fp=FP_R1206, mpn="RC1206FR-0710KL", status="NEW", notes=f"{title} gate-source pull-down")
        r1 = s.pin(ron, "1"); r2 = s.pin(ron, "2"); d1 = s.pin(doff, "1"); d2 = s.pin(doff, "2"); rp1 = s.pin(rpd, "1")
        s.wire(r1[0], r1[1], d1[0], d1[1]); s.junction(r1[0], r1[1]); s.stub_label(r1[0], r1[1], -3.81, 0, outn)
        s.wire(r2[0], r2[1], d2[0], d2[1]); s.junction(r2[0], r2[1])
        s.poly_wire([r2, (rp1[0], r2[1]), rp1]); s.junction(rp1[0], r2[1])
        s.stub_label(rp1[0], r2[1], 3.81, 0, gn)
        if vee2 == "GNDPWR":
            s.connect_pwr(*s.pin(rpd, "2"), "GNDPWR", 2.54)
        else:
            s.stub_label(*s.pin(rpd, "2"), 3.81, 0, vee2)

        # Decoupling caps cleanly spaced underneath each driver
        s.sym(cpri, "100nF", "Device:C", ux - 12.70, 170.18, rot=0, fp=FP_C1206, mpn="CL31B104KBCNNNC", status="NEW", notes=f"{uref} VCC1 decoupling")
        s.connect_pwr(*s.pin(cpri, "1"), "+5V", -1.27); s.connect_pwr(*s.pin(cpri, "2"), "GND", 1.27)

        s.sym(csec, "100nF", "Device:C", ux + 7.62, 170.18, rot=0, fp=FP_C1206, mpn="CL31B104KBCNNNC", status="NEW", notes=f"{uref} VCC2/boot HF decoupling")
        s.sym(cblk, "10uF/25V", "Device:C", ux + 27.94, 170.18, rot=0, fp=FP_C1210, mpn="CL32A106KAJNNNE", status="NEW", notes=f"{uref} VCC2/boot bulk cap")
        for cref in (csec, cblk):
            if vcc2 == "+15V": s.connect_pwr(*s.pin(cref, "1"), "+15V", -1.27)
            else: s.stub_label(*s.pin(cref, "1"), 0, -2.54, vcc2)
            if vee2 == "GNDPWR": s.connect_pwr(*s.pin(cref, "2"), "GNDPWR", 1.27)
            else: s.stub_label(*s.pin(cref, "2"), 0, 2.54, vee2)

        if br is not None:
            s.sym(br, "4.7R", "Device:R", ux + 15.24, 127.00, rot=90, fp=FP_R1206, mpn="RC1206FR-074R7L", status="NEW", notes=f"{title} bootstrap surge limiter")
            s.sym(bd, "UF4007", "Device:D", ux + 35.56, 127.00, rot=180, fp=FP_DO41, mpn="UF4007", status="NEW", notes=f"{title} 1000V 75ns bootstrap diode")
            p_br1 = s.pin(br, "1"); s.connect_pwr(p_br1[0], p_br1[1], "+15V", -2.54)
            s.wire(*s.pin(br, "2"), *s.pin(bd, "2"))
            s.label(bmid, round((s.pin(br, "2")[0] + s.pin(bd, "2")[0]) / 2 - 2.54, 2), 127.00)
            s.stub_label(*s.pin(bd, "1"), 5.08, 0, vcc2)

    # =========================================================================
    # SECTION 3A: HV INPUT, FUSE, D20 BLOCKING, DC-LINK & BUS DAMPERS (X=15..140, Y=190..282)
    # =========================================================================
    s.add_box(15.24, 190.50, 139.70, 281.94, "3A. HV INPUT, FUSE, D20 BLOCKING, DC-LINK & BUS DAMPERS")

    s.sym("J2", "HV_100V_IN", "Connector_Generic:Conn_01x02", 25.40, 213.36, rot=180,
          fp=FP_MKDS2, ref_off=(-3.5, -4.5), val_off=(-3.5, 5.2),
          mpn="Phoenix MKDS 3/2-5.08", status="NEW", notes="Main 24-100V DC isolated input (GNDPWR NOT earthed!)")
    s.sym("F1", "10A_500VDC", "Device:Fuse", 53.34, 213.36, rot=90,
          fp=FP_FUSE, mpn="Littelfuse 01020071Z (clips) + 0505010.MX500P (cartridge)", status="NEW", notes="10A 500VDC 6.3x32mm ceramic fuse + PCB clips")
    s.sym("D20", "MBR20200CT", "Device:D_Schottky_Dual_CommonCathode_AKA", 86.36, 213.36, rot=0,
          fp=FP_TO220F, mpn="MBR20200CT (ITO-220AB)", status="OWNED", notes="Blocking diode Va->Vb (both legs paralleled! 2nd of 2 owned; own <=4C/W heatsink)")

    j2_1 = s.pin("J2", "1"); j2_2 = s.pin("J2", "2")
    f1_1 = s.pin("F1", "1"); f1_2 = s.pin("F1", "2")
    d20_1 = s.pin("D20", "1"); d20_2 = s.pin("D20", "2"); d20_3 = s.pin("D20", "3")
    s.wire(*j2_1, *f1_1); s.label("HV_IN_RAW", 34.29, 213.36)
    s.poly_wire([j2_2, (j2_2[0] + 5.08, j2_2[1]), (j2_2[0] + 5.08, j2_2[1] - 5.08), (j2_2[0] + 10.16, j2_2[1] - 5.08), (j2_2[0] + 10.16, j2_2[1] - 3.81)])
    s.pwr("GNDPWR", j2_2[0] + 10.16, j2_2[1] - 3.81)
    s.pwr_flag(j2_2[0] + 5.08, j2_2[1] - 5.08); s.junction(j2_2[0] + 5.08, j2_2[1] - 5.08)
    s.wire(*f1_2, *d20_1); s.label("HV_VA", 63.50, 213.36)
    s.poly_wire([d20_1, (d20_1[0], 205.74), (d20_3[0], 205.74), d20_3]); s.junction(*d20_1)
    s.stub_label(*d20_2, 7.62, 0, "HV_100V")

    for i, (ref, val, fp, mpn, note) in enumerate([
        ("C25", "470uF/250V", FP_EL18, "Rubycon 250BXW470MEFR18X50", "DC-link bulk #1 (18x50mm, 7.5mm pitch)"),
        ("C26", "470uF/250V", FP_EL18, "Rubycon 250BXW470MEFR18X50", "DC-link bulk #2 (18x50mm, 7.5mm pitch)"),
        ("C27", "100nF/250V", FP_FILM10, "WIMA MKS4 100nF 250V P10", "Half-bridge A local HF film cap"),
        ("C28", "100nF/250V", FP_FILM10, "WIMA MKS4 100nF 250V P10", "Half-bridge B local HF film cap"),
    ]):
        cx, cy = 22.86 + i * 20.32, 238.76
        lib = "Device:C_Polarized" if "470uF" in val else "Device:C"
        s.sym(ref, val, lib, cx, cy, rot=0, fp=fp, mpn=mpn, status="NEW", notes=note)
        p1 = s.pin(ref, "1"); s.wire(p1[0], p1[1], p1[0], p1[1] - 2.54); s.label("HV_100V", p1[0], p1[1] - 2.54)
        s.connect_pwr(*s.pin(ref, "2"), "GNDPWR", 2.54)

    for i, (rref, cref, hb) in enumerate([("R37", "C36", "HB-A"), ("R38", "C37", "HB-B")]):
        bx = 104.14 + i * 20.32
        s.sym(rref, "1.0R/2W", "Device:R", bx, 228.60, rot=0, fp=FP_R2W, mpn="Vishay PR02000201008JR500", status="NEW", notes=f"{hb} damped bus decoupling resistor (PR02 1.0R 2W)")
        s.sym(cref, "0.47uF/250V", "Device:C", bx, 243.84, rot=0, fp=FP_FILM15W6, mpn="WIMA MKS4F034704C00KSSD", status="NEW", notes=f"{hb} damped bus decoupling film cap (WIMA MKS4 0.47uF 250V P15)")
        p1 = s.pin(rref, "1"); s.wire(p1[0], p1[1], p1[0], p1[1] - 2.54); s.label("HV_100V", p1[0], p1[1] - 2.54)
        s.wire(*s.pin(rref, "2"), *s.pin(cref, "1"))
        s.connect_pwr(*s.pin(cref, "2"), "GNDPWR", 2.54)

    s.sym("J5", "DRV_15V_IN", "Connector_Generic:Conn_01x02", 25.40, 266.70, rot=180,
          fp=FP_PT2, ref_off=(-3.5, -4.5), val_off=(-3.5, 5.2),
          mpn="Phoenix PT 1,5/2-5.0-H", status="NEW", notes="External 15V DC gate-drive supply (13.5-16.5V)")
    j5_1 = s.pin("J5", "1"); j5_2 = s.pin("J5", "2")
    s.poly_wire([j5_1, (j5_1[0] + 5.08, j5_1[1]), (j5_1[0] + 5.08, j5_1[1] + 5.08), (j5_1[0] + 10.16, j5_1[1] + 5.08), (j5_1[0] + 10.16, j5_1[1] + 3.81)])
    s.pwr("+15V", j5_1[0] + 10.16, j5_1[1] + 3.81)
    s.pwr_flag(j5_1[0] + 5.08, j5_1[1] + 5.08); s.junction(j5_1[0] + 5.08, j5_1[1] + 5.08)
    s.poly_wire([j5_2, (j5_2[0] + 5.08, j5_2[1]), (j5_2[0] + 5.08, j5_2[1] - 5.08), (j5_2[0] + 10.16, j5_2[1] - 5.08), (j5_2[0] + 10.16, j5_2[1] - 3.81)])
    s.pwr("GNDPWR", j5_2[0] + 10.16, j5_2[1] - 3.81)

    s.sym("C29", "100uF/35V", "Device:C_Polarized", 48.26, 266.70, rot=0, fp=FP_EL8, mpn="ECA-1VHG101", status="NEW", notes="15V supply bulk cap")
    s.sym("C30", "100nF", "Device:C", 68.58, 266.70, rot=0, fp=FP_C1206, mpn="CL31B104KBCNNNC", status="NEW", notes="15V supply HF decoupling")
    for cref in ("C29", "C30"):
        s.connect_pwr(*s.pin(cref, "1"), "+15V", -1.27)
        s.connect_pwr(*s.pin(cref, "2"), "GNDPWR", 1.27)

    for i in range(1, 5):
        s.sym(f"H{i}", "M3_NPTH", "Mechanical:MountingHole", 91.44 + (i - 1) * 12.70, 269.24, rot=0, fp=FP_MH, in_bom=False)

    # =========================================================================
    # SECTION 3B: H-BRIDGE (Q1-Q4), SWITCH SNUBBERS, AND BRAKE POWER STAGE (Q5/D19/J4) (X=142..282, Y=190..282)
    #   Putting Q5/D19/J4 here keeps Box 3C 100% ABOVE the A3 Title Block (Y<=252)!
    # =========================================================================
    s.add_box(142.24, 190.50, 281.94, 281.94, "3B. H-BRIDGE (Q1-Q4, NO D17/D18), 4.7R/4.7nF SNUBBERS & BRAKE STAGE (Q5/D19)")

    q_cfg = [
        ("Q1", 157.48, 213.36, "G_Q1", "HV_100V",    "M_PLUS_BRG"),
        ("Q3", 157.48, 248.92, "G_Q3", "M_PLUS_BRG", "GNDPWR"),
        ("Q2", 203.20, 213.36, "G_Q2", "HV_100V",    "M_MINUS"),
        ("Q4", 203.20, 248.92, "G_Q4", "M_MINUS",    "GNDPWR"),
        ("Q5", 248.92, 213.36, "G_Q5", "BRK_SW",     "GNDPWR"),
    ]
    for qref, qx, qy, gn, dn, sn in q_cfg:
        s.sym(qref, "IPW60R018CFD7", "HV_Spindle_Local:IPW60R018CFD7", qx, qy, rot=0,
              fp=FP_TO247, ref_off=(-2.0, -9.8), val_off=(-2.5, 8.2),
              mpn="IPW60R018CFD7XKSA1", status="OWNED", notes="600V 18mR CoolMOS CFD7 (1 of 5 owned)")
        s.stub_label(*s.pin(qref, "1"), -3.81, 0, gn)
        s.stub_label(*s.pin(qref, "2"), 3.81, 0, dn)
        if sn == "GNDPWR":
            p3 = s.pin(qref, "3")
            s.poly_wire([p3, (p3[0] + 3.81, p3[1]), (p3[0] + 3.81, p3[1] + 3.81)])
            s.pwr("GNDPWR", p3[0] + 3.81, p3[1] + 3.81)
        else:
            s.stub_label(*s.pin(qref, "3"), 3.81, 0, sn)

    # Per-HB Switch Snubbers (4.7R 3W + 4.7nF 630V across Q1 & Q2)
    for rref, cref, sx, sw_n, hb in [
        ("R39", "C38", 181.61, "M_PLUS_BRG", "Q1 (HB-A)"),
        ("R40", "C39", 227.33, "M_MINUS",    "Q2 (HB-B)"),
    ]:
        s.sym(rref, "4.7R/3W", "Device:R", sx, 208.28, rot=0, fp=FP_R3W, ref_off=(-2.8, -1.2), val_off=(-2.8, 1.4), just="right", mpn="Vishay PR03000204708JAC00", status="NEW", notes=f"{hb} RC snubber resistor (PR03 4.7R 3W non-inductive)")
        s.sym(cref, "4.7nF/630V", "Device:C", sx, 223.52, rot=0, fp=FP_FILM15W5, ref_off=(-2.8, -1.2), val_off=(-2.8, 1.4), just="right", mpn="WIMA FKP1J014704B00KSSD", status="NEW", notes=f"{hb} RC snubber pulse film cap (WIMA FKP1 4.7nF 630V P15)")
        p1 = s.pin(rref, "1"); s.wire(p1[0], p1[1], p1[0], p1[1] - 2.54); s.label("HV_100V", p1[0], p1[1] - 2.54)
        s.wire(*s.pin(rref, "2"), *s.pin(cref, "1"))
        p2 = s.pin(cref, "2"); s.wire(p2[0], p2[1], p2[0], p2[1] + 2.54); s.label(sw_n, p2[0], p2[1] + 2.54)

    # D19 (MBR20200CT OWNED) + J4 (RX24 20R 100W) + J3 (MOTOR_OUT) neatly at bottom right of 3B (zero title block overlap!)
    s.sym("D19", "MBR20200CT", "Device:D_Schottky_Dual_CommonCathode_AKA", 256.54, 241.30, rot=0,
          fp=FP_TO220F, mpn="MBR20200CT (ITO-220AB)", status="OWNED", notes="Braking freewheel diode (both legs paralleled! 1st of 2 owned)")
    d19_1 = s.pin("D19", "1"); d19_2 = s.pin("D19", "2"); d19_3 = s.pin("D19", "3")
    s.poly_wire([d19_1, (d19_1[0], 234.95), (d19_3[0], 234.95), d19_3]); s.junction(*d19_1)
    s.stub_label(*d19_1, -3.81, 0, "BRK_SW")
    s.stub_label(*d19_2, 5.08, 0, "HV_100V")

    s.sym("J3", "MOTOR_OUT", "Connector_Generic:Conn_01x02", 236.22, 266.70, rot=0,
          fp=FP_MKDS2, ref_off=(2.5, -4.5), val_off=(2.5, 5.2),
          mpn="Phoenix MKDS 3/2-5.08", status="NEW", notes="Spindle motor output (Pin 1=M_PLUS post-TMCS1123, Pin 2=M_MINUS)")
    s.stub_label(*s.pin("J3", "1"), -6.35, 0, "M_PLUS")
    s.stub_label(*s.pin("J3", "2"), -6.35, 0, "M_MINUS")

    s.sym("J4", "BRAKE_RES_20R", "Connector_Generic:Conn_01x02", 269.24, 266.70, rot=0,
          fp=FP_MKDS2, ref_off=(2.5, -4.5), val_off=(2.5, 5.2),
          mpn="Phoenix MKDS 3/2-5.08", status="NEW", notes="External RX24 20R 100W brake resistor (resistor OWNED)")
    s.stub_label(*s.pin("J4", "1"), -6.35, 0, "HV_100V")
    s.stub_label(*s.pin("J4", "2"), -6.35, 0, "BRK_SW")

    s.add_text(144.78, 274.32, "D17/D18 (MUR3060PT) removed in Rev 4. M_PLUS_BRG -> U8 (TMCS1123A5A) -> M_PLUS -> J3.1.", size=0.95)

    # =========================================================================
    # SECTION 3C: HV-SIDE BRAKE CONTROLLER (X=284.48..406.40, Y=190.50..252.73 — 100% ABOVE TITLE BLOCK!)
    # =========================================================================
    s.add_box(284.48, 190.50, 406.40, 252.73, "3C. HV-SIDE AUTO BRAKE CTRL (1.15xVa+5.7V, OPEN-Va FAIL-SAFE)")

    # Top-Left: TL431 + 6.8k bias (well below title bar Y=193.3!)
    s.sym("R41", "6.8k", "Device:R", 302.26, 204.47, rot=0, fp=FP_R1206, mpn="RC1206FR-076K8L", status="NEW", notes="TL431 bias (1.54mA @ 13.5V min 15V rail)")
    s.sym("U11", "TL431AIDBZR", "HV_Spindle_Local:TL431AIDBZR", 294.64, 214.63, rot=0,
          fp=FP_SOT23, ref_off=(-3.5, -7.8), val_off=(-1.5, -5.6),
          mpn="TL431AIDBZR", status="NEW", notes="2.50V precision shunt ref (DBZ: 1=REF, 2=K, 3=A; 0pF cap=stable)")
    s.connect_pwr(*s.pin("R41", "1"), "+15V", -1.27)
    u11_k = s.pin("U11", "2"); u11_r = s.pin("U11", "1"); r41_2 = s.pin("R41", "2")
    s.wire(r41_2[0], r41_2[1], u11_k[0], u11_k[1]); s.junction(*u11_k)
    s.poly_wire([u11_r, (u11_r[0], 209.55), (u11_k[0], 209.55), u11_k]); s.junction(u11_k[0], 209.55)
    s.stub_label(u11_k[0], u11_k[1], 2.54, 0, "VREF_2V5")
    s.connect_pwr(*s.pin("U11", "3"), "GNDPWR", 1.27)

    # Bottom row of 3C (Y=228..247): Va summer, Vb divider, V_FLOOR, Decoupling
    s.sym("R45", "49.9k", "Device:R", 289.56, 229.87, rot=0, fp=FP_R1206, mpn="ERJ-8ENF4992V", status="NEW", notes="Va divider upper #1 (1%, 200V/ea)")
    s.sym("R46", "49.9k", "Device:R", 289.56, 237.49, rot=0, fp=FP_R1206, mpn="ERJ-8ENF4992V", status="NEW", notes="Va divider upper #2 (1%)")
    s.sym("R48", "5.23k", "Device:R", 289.56, 245.11, rot=0, fp=FP_R1206, mpn="ERJ-8ENF5231V", status="NEW", notes="Va summer lower 1%")
    s.sym("R47", "49.9k", "Device:R", 304.80, 234.95, rot=0, fp=FP_R1206, mpn="ERJ-8ENF4992V", status="NEW", notes="+5.73V offset from TL431 2.50V (1%)")
    s.sym("C43", "100pF", "Device:C", 304.80, 245.11, rot=0, fp=FP_C1206, mpn="C1206C101J5GAC", status="NEW", notes="Va_ref filter (faster than C42 -> safe startup)")
    p = s.pin("R45", "1"); s.wire(p[0], p[1], p[0], p[1] - 1.27); s.label("HV_VA", p[0], p[1] - 1.27)
    s.wire(*s.pin("R45", "2"), *s.pin("R46", "1"))
    s.wire(*s.pin("R46", "2"), *s.pin("R48", "1"))
    s.connect_pwr(*s.pin("R48", "2"), "GNDPWR", 1.27)
    p = s.pin("R47", "1"); s.wire(p[0], p[1], p[0], p[1] - 1.27); s.label("VREF_2V5", p[0], p[1] - 1.27)
    s.wire(*s.pin("R47", "2"), *s.pin("C43", "1"))
    s.connect_pwr(*s.pin("C43", "2"), "GNDPWR", 1.27)
    s.wire(289.56, 241.30, 304.80, 241.30); s.junction(289.56, 241.30); s.junction(304.80, 241.30)
    s.stub_label(304.80, 241.30, 3.81, 0, "VA_REF")

    s.sym("R42", "49.9k", "Device:R", 320.04, 229.87, rot=0, fp=FP_R1206, mpn="ERJ-8ENF4992V", status="NEW", notes="Vb divider upper #1 (1%)")
    s.sym("R43", "49.9k", "Device:R", 320.04, 237.49, rot=0, fp=FP_R1206, mpn="ERJ-8ENF4992V", status="NEW", notes="Vb divider upper #2 (1%)")
    s.sym("R44", "4.12k", "Device:R", 320.04, 245.11, rot=0, fp=FP_R1206, mpn="ERJ-8ENF4121V", status="NEW", notes="Vb divider lower 1%")
    s.sym("C42", "470pF", "Device:C", 335.28, 245.11, rot=0, fp=FP_C1206, mpn="C1206C471J5GAC", status="NEW", notes="Vb sense switching-noise filter")
    p = s.pin("R42", "1"); s.wire(p[0], p[1], p[0], p[1] - 1.27); s.label("HV_100V", p[0], p[1] - 1.27)
    s.wire(*s.pin("R42", "2"), *s.pin("R43", "1"))
    s.wire(*s.pin("R43", "2"), *s.pin("R44", "1"))
    s.connect_pwr(*s.pin("R44", "2"), "GNDPWR", 1.27)
    s.poly_wire([(320.04, 241.30), (335.28, 241.30), s.pin("C42", "1")]); s.junction(320.04, 241.30)
    s.connect_pwr(*s.pin("C42", "2"), "GNDPWR", 1.27)
    s.stub_label(335.28, 241.30, 3.81, 0, "VB_SENSE")

    s.sym("R49", "18.0k", "Device:R", 350.52, 234.95, rot=0, fp=FP_R1206, mpn="ERJ-8ENF1802V", status="NEW", notes="Open-Va floor upper 1%")
    s.sym("R50", "10.0k", "Device:R", 350.52, 245.11, rot=0, fp=FP_R1206, mpn="ERJ-8ENF1002V", status="NEW", notes="Open-Va floor lower 1% (0.893V -> 14.7V)")
    p = s.pin("R49", "1"); s.wire(p[0], p[1], p[0], p[1] - 1.27); s.label("VREF_2V5", p[0], p[1] - 1.27)
    s.wire(*s.pin("R49", "2"), *s.pin("R50", "1"))
    s.junction(350.52, 240.03); s.stub_label(350.52, 240.03, 3.81, 0, "V_FLOOR")
    s.connect_pwr(*s.pin("R50", "2"), "GNDPWR", 1.27)

    # Middle-Top: U12 (LM2903B) + R51/R52/R53 cleanly spaced!
    s.sym("U12", "LM2903B", "HV_Spindle_Local:LM2903B", 335.28, 212.09, rot=0,
          fp=FP_SOIC8, ref_off=(0.0, -8.2), val_off=(0.0, 6.2),
          mpn="LM2903BDR", status="NEW", notes="Dual comparator: Ch1=Vb vs Va+5.7V, Ch2=open-Va interlock (<14.7V=OFF)")
    s.stub_label(*s.pin("U12", "3"), -3.81, 0, "VB_SENSE")
    s.stub_label(*s.pin("U12", "2"), -3.81, 0, "VA_REF")
    s.stub_label(*s.pin("U12", "5"), -3.81, 0, "VA_REF")
    s.stub_label(*s.pin("U12", "6"), -3.81, 0, "V_FLOOR")
    s.connect_pwr(*s.pin("U12", "8"), "+15V", -1.27)
    s.connect_pwr(*s.pin("U12", "4"), "GNDPWR", 1.27)
    o1 = s.pin("U12", "1"); o2 = s.pin("U12", "7")
    s.wire(o1[0], o1[1], o1[0] + 2.54, o1[1]); s.wire(o2[0], o2[1], o2[0] + 2.54, o2[1])
    s.wire(o1[0] + 2.54, o1[1], o2[0] + 2.54, o2[1]); s.junction(o1[0] + 2.54, o1[1])

    s.sym("R51", "4.7k", "Device:R", 358.14, 203.20, rot=0, fp=FP_R1206, mpn="RC1206FR-074K7L", status="NEW", notes="Wire-AND BRAKE_CMD pull-up to +15V")
    s.connect_pwr(*s.pin("R51", "1"), "+15V", -1.27)
    r51_2 = s.pin("R51", "2")
    s.poly_wire([(o1[0] + 2.54, o1[1]), (r51_2[0], o1[1]), r51_2]); s.junction(r51_2[0], o1[1])
    s.label("BRAKE_CMD", round(o1[0] + 3.81, 2), o1[1])

    s.sym("R52", "1.0M", "Device:R", 358.14, 217.17, rot=90, fp=FP_R1206, ref_off=(0.0, -3.2), val_off=(0.0, 2.8), mpn="RC1206FR-071ML", status="NEW", notes="1.49V bus hysteresis feedback")
    s.stub_label(*s.pin("R52", "1"), -2.54, 0, "VB_SENSE")
    s.poly_wire([s.pin("R52", "2"), (r51_2[0] + 3.81, s.pin("R52", "2")[1]), (r51_2[0] + 3.81, o1[1]), (r51_2[0], o1[1])])

    s.sym("R53", "2.2k", "Device:R", 358.14, 227.33, rot=90, fp=FP_R1206, ref_off=(0.0, -3.2), val_off=(0.0, 2.8), mpn="RC1206FR-072K2L", status="NEW", notes="Isolates BRAKE_CMD for backup OV Zener")
    s.stub_label(*s.pin("R53", "1"), -2.54, 0, "BRAKE_CMD")
    s.stub_label(*s.pin("R53", "2"), 2.54, 0, "DRV5_IN")

    # Top-Right: Backup 2x68V Zeners (Y=203.20, completely below box title!)
    s.sym("R54", "3.3k", "Device:R", 373.38, 203.20, rot=90, fp=FP_R1206, ref_off=(0.0, -3.2), val_off=(0.0, 2.8), mpn="RC1206FR-073K3L", status="NEW", notes="Backup OV Zener current limiter")
    s.sym("D22", "1N5266B_68V", "Device:D_Zener", 383.54, 203.20, rot=0, fp=FP_DO35, ref_off=(0.0, -3.2), val_off=(0.0, 3.0), mpn="1N5266B (68V 0.5W)", status="NEW", notes="Backup OV clamp Zener #1 (~141V clamp)")
    s.sym("D23", "1N5266B_68V", "Device:D_Zener", 396.24, 203.20, rot=0, fp=FP_DO35, ref_off=(0.0, -3.2), val_off=(0.0, 3.0), mpn="1N5266B (68V 0.5W)", status="NEW", notes="Backup OV clamp Zener #2")
    s.stub_label(*s.pin("R54", "1"), -2.54, 0, "HV_100V")
    s.wire(*s.pin("R54", "2"), *s.pin("D22", "1"))
    s.wire(*s.pin("D22", "2"), *s.pin("D23", "1"))
    s.stub_label(*s.pin("D23", "2"), 2.54, 0, "DRV5_IN")

    # Middle-Right: U13 (1EDN8511B) + R55/R56/R57 cleanly separated from decoupling caps!
    s.sym("U13", "1EDN8511B", "HV_Spindle_Local:1EDN8511B", 381.00, 219.71, rot=0,
          fp=FP_SOT236, ref_off=(0.0, -7.2), val_off=(0.0, 7.2),
          mpn="1EDN8511BXUSA1", status="NEW", notes="HV-side low-side gate driver for Q5 (8V UVLO, 4A src / 8A snk)")
    s.connect_pwr(*s.pin("U13", "1"), "+15V", -1.27)
    s.stub_label(*s.pin("U13", "6"), -2.54, 0, "DRV5_IN")
    p5 = s.pin("U13", "5"); p4 = s.pin("U13", "4")
    s.wire(p5[0], p5[1], p5[0] - 2.54, p5[1]); s.wire(p4[0], p4[1], p4[0] - 2.54, p4[1])
    s.wire(p5[0] - 2.54, p5[1], p4[0] - 2.54, p4[1]); s.junction(p4[0] - 2.54, p4[1])
    s.connect_pwr(p4[0] - 2.54, p4[1], "GNDPWR", 1.27)

    s.sym("R55", "15R", "Device:R", 396.24, 217.17, rot=90, fp=FP_R1206, ref_off=(0.0, -4.2), val_off=(0.0, -2.0), mpn="RC1206FR-0715RL", status="NEW", notes="Q5 brake turn-on resistor (OUT_SRC)")
    s.sym("R56", "4.7R", "Device:R", 396.24, 224.79, rot=90, fp=FP_R1206, ref_off=(0.0, 2.2), val_off=(0.0, 4.4), mpn="RC1206FR-074R7L", status="NEW", notes="Q5 brake turn-off resistor (OUT_SNK)")
    s.sym("R57", "10k", "Device:R", 401.32, 237.49, rot=0, fp=FP_R1206, ref_off=(-2.8, -1.2), val_off=(-2.8, 1.4), just="right",
          mpn="RC1206FR-0710KL", status="NEW", notes="Q5 gate-source pull-down")
    s.wire(*s.pin("U13", "2"), *s.pin("R55", "1"))
    s.poly_wire([s.pin("U13", "3"), (s.pin("U13", "3")[0], s.pin("R56", "1")[1]), s.pin("R56", "1")])
    r55_2 = s.pin("R55", "2"); r56_2 = s.pin("R56", "2"); r57_1 = s.pin("R57", "1")
    s.poly_wire([r55_2, (r57_1[0], r55_2[1]), r57_1]); s.poly_wire([r56_2, (r57_1[0], r56_2[1])])
    s.junction(r57_1[0], r56_2[1]); s.label("G_Q5", r57_1[0], r55_2[1])
    s.connect_pwr(*s.pin("R57", "2"), "GNDPWR", 1.27)

    # Decoupling caps C41, C44, C45 neatly along Y=245.11 with generous horizontal gap before R57
    for cx, ref, val, fp, mpn, note in [
        (363.22, "C41", "100nF",    FP_C1206, "CL31B104KBCNNNC", "U12 (LM2903B) VCC decoupling"),
        (374.65, "C44", "100nF",    FP_C1206, "CL31B104KBCNNNC", "U13 (1EDN8511B) VDD decoupling"),
        (386.08, "C45", "10uF/25V", FP_C1210, "CL32A106KAJNNNE", "U13 (1EDN8511B) VDD bulk"),
    ]:
        s.sym(ref, val, "Device:C", cx, 245.11, rot=0, fp=fp, mpn=mpn, status="NEW", notes=note)
        s.connect_pwr(*s.pin(ref, "1"), "+15V", -1.27); s.connect_pwr(*s.pin(ref, "2"), "GNDPWR", 1.27)

    # C46: 10uF on U8 VOC (TI TMCS1123 datasheet advice for noisy, fast-switching boards; logic GND side).
    # Added last so existing #PWR numbers / UUIDs stay unchanged.
    s.sym("C46", "10uF/25V", "Device:C", 360.68, 96.52, rot=0, fp=FP_C1210, mpn="CL32A106KAJNNNE", status="NEW", notes="U8 (TMCS1123) VOC filter - place right at U8 pin 9")
    s.poly_wire([(342.90, 90.17), (360.68, 90.17), s.pin("C46", "1")])
    s.connect_pwr(*s.pin("C46", "2"), "GND", 1.27)

    extra_bom = [
        {"Ref": "F1_CART", "Value": "10A 500VDC Ceramic Fuse", "MPN": "Littelfuse 0505010.MX500P", "Footprint": "6.3x32mm Cartridge", "Qty": 1, "DNP": "", "Status": "NEW", "Notes": "Fits F1 Littelfuse 102/122 clips (500VDC rated)"},
        {"Ref": "R_BRK_EXT", "Value": "20R 100W Aluminum Housed", "MPN": "RX24-100W-20RJ", "Footprint": "Off-board chassis mount", "Qty": 1, "DNP": "", "Status": "OWNED", "Notes": "Connects to J4; mount NC thermal switch to body"},
        {"Ref": "SW_TH_EXT", "Value": "NC Bimetal Thermal Switch (85-95C)", "MPN": "KSD9700-90C-NC (Insulated)", "Footprint": "Off-board on RX24", "Qty": 1, "DNP": "", "Status": "NEW", "Notes": "Low-voltage 5V loop to J6 + separate 100V PSU/contactor trip!"},
        {"Ref": "HS_D20", "Value": "TO-220 Clip-On Heatsink (<=4C/W)", "MPN": "Wakefield 637-20ABP / Fischer SK104", "Footprint": "Vertical on D20", "Qty": 1, "DNP": "", "Status": "NEW", "Notes": "Dedicated heatsink for D20 (~8W @ 10A); ITO-220 needs no Sil-Pad"},
        {"Ref": "HS_MAIN", "Value": "Shared Heatsink + 5x TO-247 Sil-Pad", "MPN": "Aluminum <=2.5C/W + 5x Sil-Pad + Bushings", "Footprint": "Bottom edge Q1-Q5", "Qty": 1, "DNP": "", "Status": "NEW", "Notes": "Electrically isolate Q1-Q5 tabs (Drain = HV_100V/M+/M-/BRK_SW!)"},
        {"Ref": "SPARE_OWNED", "Value": "2x MUR3060PT + 1x 1ED3122MU12H + 14x 74HCT245D", "MPN": "Already purchased spares", "Footprint": "Not installed", "Qty": 0, "DNP": "SPARE", "Status": "OWNED", "Notes": "D17/D18, U5, U6 removed in Rev 4 -> kept as spares"},
    ]

    lib_symbols = build_lib_symbols()
    header = (
        '(kicad_sch\n'
        '\t(version 20250114)\n'
        '\t(generator "eeschema")\n'
        '\t(generator_version "10.0")\n'
        f'\t(uuid "{SCH_UUID}")\n'
        '\t(paper "A3")\n'
        '\t(title_block\n'
        '\t\t(title "24-100V 10A H-Bridge CNC Spindle Driver (Rev 4)")\n'
        '\t\t(date "2026-12-27")\n'
        '\t\t(rev "4.0")\n'
        '\t\t(comment 1 "TMCS1123A5A 10A/5A OC | 74HCT00+74HCT08 pre-U7")\n'
        '\t\t(comment 2 "HV Brake: LM2903B+TL431+1EDN8511B | D20 MBR20200CT")\n'
        '\t\t(comment 3 "33R Gate + 4.7R/4.7nF + 0.47uF/1R | D2-D5,C32 DNP")\n'
        '\t)\n'
    )
    footer = (
        '\t(sheet_instances\n'
        '\t\t(path "/"\n'
        '\t\t\t(page "1")\n'
        '\t\t)\n'
        '\t)\n'
        '\t(embedded_fonts no)\n'
        ')\n'
    )
    SCH_OUT.write_text(header + lib_symbols + "\n" + "\n".join(s.items) + "\n" + footer, encoding="utf-8")

    all_bom = s.bom_rows + extra_bom
    def ref_key(r):
        m = re.match(r"([A-Za-z_]+)(\d*)", r["Ref"])
        return (0 if r["Status"] == "OWNED" else 1, m.group(1), int(m.group(2) or 0))
    all_bom.sort(key=ref_key)
    with BOM_CSV.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["Ref", "Value", "MPN", "Footprint", "Qty", "DNP", "Status", "Notes"])
        w.writeheader()
        w.writerows(all_bom)

    print(f"Wrote Rev 4 schematic: {SCH_OUT} ({len(s.bom_rows)} PCB components)")
    print(f"Wrote Rev 4 BOM:       {BOM_CSV} ({len(all_bom)} total rows)")


if __name__ == "__main__":
    build_rev4()
