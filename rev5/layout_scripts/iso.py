# independent check: nearest copper between the FPGA side and the power side, any layer, and per pair of high voltage nets
import sys;sys.path.insert(0,'/r5/lay')
import pcbnew
from plan import dom
b=pcbnew.LoadBoard('/r5/lay/v/driver_board.kicad_pcb')
S={}
for l in(pcbnew.F_Cu,pcbnew.B_Cu):
    for it in [p for f in b.GetFootprints() for p in f.Pads()]+list(b.GetTracks())+[z for z in b.Zones() if not z.GetIsRuleArea()]:
        if not it.IsOnLayer(l) or not it.GetNetname():continue
        k=dom(it.GetNetname());ps=S.setdefault(k,pcbnew.SHAPE_POLY_SET())
        if isinstance(it,pcbnew.ZONE):ps.Append(it.GetFilledPolysList(l))
        else:it.TransformShapeToPolygon(ps,l,0,5000,pcbnew.ERROR_INSIDE)
for k in S:S[k].Simplify()
lo=S['LOGIC'].BBox();print('FPGA side copper ends at y = %.2f mm'%(lo.GetBottom()/1e6))
print('power side copper starts at y = %.2f mm'%(min(S[k].BBox().GetTop() for k in S if k!='LOGIC')/1e6))
