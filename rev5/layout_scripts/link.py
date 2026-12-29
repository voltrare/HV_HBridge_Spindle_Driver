import sys, pcbnew
N = ('TO-247-3_Flat_Under_Board', 'TO-220F-3_Flat_Under_Board', 'TI_SOIC-10W_DVG_10.3x10.3mm')
def fix(f):
    n = str(f.GetFPID().GetLibItemName())
    if n not in N: return 0
    f.Models().clear(); m = pcbnew.FP_3DMODEL(); m.m_Filename = '${KIPRJMOD}/../../HV_Spindle_Local.3dshapes/' + n + '.wrl'; m.m_Show = True; f.Models().push_back(m); return 1
lib, brd = sys.argv[1:3]
for n in N:
    f = pcbnew.FootprintLoad(lib, n); f.SetFPID(pcbnew.LIB_ID('HV_Spindle_Local', n)); fix(f); pcbnew.FootprintSave(lib, f)
b = pcbnew.LoadBoard(brd); print('3D shapes linked:', sum(fix(f) for f in b.GetFootprints())); pcbnew.SaveBoard(brd, b)
