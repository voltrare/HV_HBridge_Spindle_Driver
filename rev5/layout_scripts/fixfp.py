
import pcbnew,math
lib='/r5/repo/HV_Spindle_Local.pretty'
for n in('TO-247-3_Flat_Under_Board','TO-220F-3_Flat_Under_Board'):
    f=pcbnew.FootprintLoad(lib,n);h=[q for q in f.Pads() if not q.GetNumber()][0].GetPosition();k=0
    for g in list(f.GraphicalItems()):
        if g.GetClass()=='PCB_SHAPE' and g.GetLayer()==pcbnew.F_SilkS:
            B=g.GetBoundingBox();dx=max(B.GetLeft()-h.x,0,h.x-B.GetRight());dy=max(B.GetTop()-h.y,0,h.y-B.GetBottom())
            if math.hypot(dx,dy)<3.75e6:f.Delete(g);k+=1
    pcbnew.FootprintSave(lib,f);print(n,'silk lines removed',k)
