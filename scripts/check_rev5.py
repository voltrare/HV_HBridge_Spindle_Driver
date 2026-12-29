"""Checks the Rev 5 netlists exported by KiCad: every connection against the simulated circuit, isolation, and the cables.

usage: check_rev5.py driver.net brake.net   (from: kicad-cli sch export netlist)
"""
import re, sys


def nets(path):
    t = open(path, encoding="utf-8").read(); t = t[t.index("(nets"):]; out = {}
    for n in re.split(r"\n\s*\(net\s*\n?", t)[1:]:
        name = re.search(r'\(name "(.*?)"', n)[1].lstrip("/")
        for r, p in re.findall(r'\(node\s*\(ref "(.*?)"\)\s*\(pin "(.*?)"\)', n): out[r, p] = name
    return out


D, B = nets(sys.argv[1]), nets(sys.argv[2]); bad = []
def two(n, ref, a, b, swap=True):
    g = (n.get((ref, "1")), n.get((ref, "2")))
    if g != (a, b) and not (swap and g == (b, a)): bad.append((ref, "is", g, "should be", (a, b)))
def pins(n, ref, **k):
    for p, w in k.items():
        if n.get((ref, p[1:])) != w: bad.append((ref, p, "is", n.get((ref, p[1:])), "should be", w))

# --- driver board, element by element as simulated (diodes and Zeners: pin 1 = cathode, no swap)
for i, a in enumerate(("AH", "AL", "BH", "BL")):
    two(D, "R%d" % (1 + i), a, a + "_I"); two(D, "R%d" % (9 + i), "D_" + a, "GND")
    pins(D, "U7", **{"p%d" % (2 + i): a + "_I", "p%d" % (18 - i): "D_" + a}); pins(D, "J1", **{"p%d" % (1 + i): a})
pins(D, "U7", p1="READY", p20="+5V", **{"p%d" % q: "GND" for q in (19, 10, 6, 7, 8, 9, 11, 12, 13, 14)})
pins(D, "J1", p5="GND", p7="HB", p8="OC_N", p9="READY", p11="GND"); two(D, "J5", "+5V", "GND", False); two(D, "R13", "+5V", "OC_N"); two(D, "R47", "OC_N", "OC_1"); two(D, "R48", "OC_1", "GND")
for q in ("6", "10", "12"):
    if not D["J1", q].startswith("unconnected"): bad.append(("J1 pin", q, "must stay open", D["J1", q]))
pins(D, "U8", p1="BRG_A", p2="M_PLUS", p7="OC_N", p8="+5V", p9="VOC", p3="GND", p4="GND"); two(D, "C3", "VOC", "GND")
for ref, a, b in (("R14", "+5V", "VOC_1"), ("R15", "VOC_1", "VOC"), ("R16", "HB", "HB_1"), ("C27", "HB_1", "HB_2"), ("C28", "HB_3", "GND"), ("R39", "HB_3", "GND"), ("R44", "HB_3", "READY"), ("R40", "HV", "BL_1"), ("R41", "BL_1", "BL_2"), ("R42", "BL_2", "BL_3"), ("R43", "BL_3", "BL_4"), ("R46", "BL_4", "GNDPWR"), ("R17", "VOC", "GND"), ("R45", "VOC", "GND"), ("R18", "HV", "OV_1")): two(D, ref, a, b)
two(D, "D2", "OV_1", "OV_2", False); two(D, "D3", "OV_2", "OV_LED", False); two(D, "D14", "GNDPWR", "BL_4", False)
for ref, k, a in (("D10", "OC_N", "AH_I"), ("D11", "OC_N", "BH_I"), ("D12", "HB_2", "GND"), ("D13", "HB_3", "HB_2"), ("C24", "HV", "GNDPWR"), ("C25", "HV", "GNDPWR"), ("C26", "+15V", "GNDPWR")): two(D, ref, k, a, False)
pins(D, "J2", p1="HV_IN", p2="GNDPWR", p3="+15V"); pins(D, "D20", p1="HV_IN", p3="HV_IN", p2="HV")
pins(D, "U6", p2="OV_LED", p3="GNDPWR", p5="GND", p6="READY", p7="+5V", p8="+5V")
for q in (1, 2, 4, 5): two(D, "C%d" % q, "+5V", "GND")
for n, inp, inn, sup, com, dr in ((1, "D_AH", "D_AL", "BOOT_A", "BRG_A", "HV"), (2, "D_BH", "D_BL", "BOOT_B", "M_MINUS", "HV"), (3, "D_AL", "D_AH", "+15V", "GNDPWR", "BRG_A"), (4, "D_BL", "D_BH", "+15V", "GNDPWR", "M_MINUS")):
    g, o = "G%d" % n, "O%d" % n
    pins(D, "U%d" % n, p1="+5V", p2=inp, p3=inn, p4="GND", p5=com, p6=g, p7=o, p8=sup); pins(D, "Q%d" % n, p1=g, p2=dr, p3=com)
    two(D, "R%d" % (18 + n), o, g); two(D, "D%d" % (3 + n), o, g, False); two(D, "R%d" % (22 + n), g, com)
    two(D, "C%d" % (5 + n), "+5V", "GND"); two(D, "C%d" % (9 + n), sup, com); two(D, "C%d" % (13 + n), sup, com)
for k, sup in ((1, "BOOT_A"), (2, "BOOT_B")): two(D, "R%d" % (26 + k), "+15V", "BT%d" % k); two(D, "D%d" % (7 + k), sup, "BT%d" % k, False)
for k, n in ((1, "BRG_A"), (2, "M_MINUS")):
    two(D, "R%d" % (28 + k), "HV", "SN%d" % k); two(D, "C%d" % (17 + k), "SN%d" % k, n)
    two(D, "C%d" % (21 + k), "HV", "GNDPWR"); two(D, "C%d" % (19 + k), "HV", "GNDPWR")
pins(D, "J3", p1="M_PLUS", p3="M_MINUS")
gone = {r for r, p in D} & ({"D1"} | {"R%d" % q for q in (*range(5, 9), *range(31, 39))})
if gone: bad.append(("parts that should be gone", gone))
for w in set(D.values()):
    if sum(v == w for v in D.values()) < 2 and not w.startswith("unconnected"): bad.append(("net with only one pin", w))
# --- brake board
pins(B, "D20", p1="HV_F", p3="HV_F", p2="HV"); pins(B, "D19", p1="BRK_SW", p3="BRK_SW", p2="HV"); pins(B, "Q5", p1="G5", p2="BRK_SW", p3="GNDPWR")
two(B, "J1", "HV_IN", "GNDPWR", False); two(B, "F1", "HV_IN", "HV_F"); two(B, "J4", "HV", "BRK_SW"); two(B, "C1", "HV", "GNDPWR", False); two(B, "C2", "+15V", "GNDPWR", False); two(B, "J5", "+15V", "GNDPWR", False)
two(B, "R1", "HV", "DET_1"); two(B, "D2", "DET_1", "DET_2", False); two(B, "D3", "DET_2", "SENSE", False); two(B, "R2", "SENSE", "GNDPWR"); two(B, "D4", "SENSE", "GNDPWR", False)
two(B, "J6", "SENSE", "BRK_IN"); two(B, "R3", "BRK_IN", "GNDPWR"); two(B, "C3", "BRK_IN", "GNDPWR"); two(B, "R4", "+15V", "V5"); two(B, "D5", "V5", "GNDPWR", False); two(B, "C4", "V5", "GNDPWR")
pins(B, "U5", p1="V5", p2="BRK_IN", p3="GNDPWR", p4="GNDPWR", p5="GNDPWR", p6="G5", p7="O5", p8="+15V"); two(B, "C5", "+15V", "GNDPWR"); two(B, "C6", "+15V", "GNDPWR")
two(B, "R5", "O5", "G5"); two(B, "R6", "O5", "G5"); two(B, "D1", "O5", "G5", False); two(B, "R7", "G5", "GNDPWR")
# --- cable: same net on the same pin number at both ends
for p in "123":
    if D["J4", p] != B["J3", p]: bad.append(("cable", p, D["J4", p], B["J3", p]))
# --- isolation: only these parts may touch both sides
LOGIC = {"+5V", "OC_1", "GND", "OC_N", "VOC", "VOC_1", "READY", "HB", "HB_1", "HB_2", "HB_3"} | {p + q + r for p, r in (("", ""), ("", "_I"), ("D_", "")) for q in ("AH", "AL", "BH", "BL")}
for n, ok in ((D, {"U1", "U2", "U3", "U4", "U6", "U8"}), (B, set())):
    side = {}
    for (r, p), w in n.items():
        if not w.startswith("unconnected"): side.setdefault(r, set()).add(w in LOGIC)
    x = {r for r, v in side.items() if len(v) == 2}
    if x != ok: bad.append(("isolation bridged by", x, "expected", ok))
print("%d + %d pins checked" % (len(D), len(B)))
print("\n".join(map(str, bad)) or "ALL CONNECTIONS MATCH")
sys.exit(bool(bad))
