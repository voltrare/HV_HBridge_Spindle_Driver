# real copper of the finished board, per net and layer, as polygons in mm (filled zones, tracks, pads, vias)
# run with KiCad's Python: python rev5/layout_scripts/export_copper.py   -> geom.json for copper_values.py
import pcbnew, json, os
H=os.path.dirname(os.path.abspath(__file__))
b=pcbnew.LoadBoard(os.path.join(H,'..','driver_board','driver_board.kicad_pcb'))
G={};V=[];P=[]
def polys(ps):
    out=[]
    for i in range(ps.OutlineCount()):
        ring=lambda c:[(round(c.CPoint(k).x/1e6,4),round(c.CPoint(k).y/1e6,4)) for k in range(c.PointCount())]
        out.append([ring(ps.Outline(i))]+[ring(ps.Hole(i,h)) for h in range(ps.HoleCount(i))])
    return out
for l,nm in((pcbnew.F_Cu,'F'),(pcbnew.B_Cu,'B')):
    S={}
    for it in [p for f in b.GetFootprints() for p in f.Pads()]+list(b.GetTracks())+[z for z in b.Zones() if not z.GetIsRuleArea()]:
        n=it.GetNetname()
        if not n or not it.IsOnLayer(l):continue
        ps=S.setdefault(n,pcbnew.SHAPE_POLY_SET())
        if isinstance(it,pcbnew.ZONE):ps.Append(it.GetFilledPolysList(l))
        else:it.TransformShapeToPolygon(ps,l,0,5000,pcbnew.ERROR_INSIDE)
    for n,ps in S.items():
        ps.Simplify();G[n+'|'+nm]=polys(ps)
for t in b.GetTracks():
    if t.GetClass()=='PCB_VIA':p=t.GetPosition();V.append((t.GetNetname(),p.x/1e6,p.y/1e6,t.GetDrillValue()/1e6))
for f in b.GetFootprints():
    for p in f.Pads():
        q=p.GetPosition();s=p.GetBoundingBox();P.append((f.GetReference(),p.GetNumber(),p.GetNetname(),q.x/1e6,q.y/1e6,s.GetWidth()/1e6,s.GetHeight()/1e6,p.GetDrillSize().x/1e6,'F' if p.IsOnLayer(pcbnew.F_Cu) and not p.IsOnLayer(pcbnew.B_Cu) else 'B' if not p.IsOnLayer(pcbnew.F_Cu) else 'FB'))
json.dump(dict(G=G,V=V,P=P),open(os.path.join(H,'geom.json'),'w'));print(len(G),'net layers',len(V),'vias',len(P),'pads')
