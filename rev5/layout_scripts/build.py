import sys,re;sys.path[:0]=['/r5/lay']
import pcbnew
from place import P,W,H
from pcbnew import VECTOR2I,FromMM as mm
exec(open('/r5/lay/an.py').read())
t=open('/r5/driver.net',encoding='utf-8').read();t=t[t.index('(export'):];N=parse(t[:t.rindex(')')+1])
b=pcbnew.CreateEmptyBoard();net={};pn={}
for n in g(g(N,'nets')[0],'net'):
    nm=g(n,'name')[0][1];ni=pcbnew.NETINFO_ITEM(b,nm);b.Add(ni);net[nm]=ni
    for x in g(n,'node'):pn[g(x,'ref')[0][1],g(x,'pin')[0][1]]=nm
MAP={}
for c in g(g(N,'components')[0],'comp'):
    r=g(c,'ref')[0][1];l,f=g(c,'footprint')[0][1].split(':')
    f={'TO-247-3_Horizontal_TabUp':'TO-247-3_Flat_Under_Board','TO-220F-3_Horizontal_TabUp':'TO-220F-3_Flat_Under_Board'}.get(f,f)
    if 'Flat_Under' in f:l='HV_Spindle_Local'
    fp=pcbnew.FootprintLoad('/r5/repo/HV_Spindle_Local.pretty' if l[:3]=='HV_' else f'/opt/sym/usr/share/kicad/footprints/{l}.pretty',f)
    fp.SetFPID(pcbnew.LIB_ID(l,f));fp.SetReference(r);fp.SetValue(g(c,'value')[0][1])
    ts=g(c,'tstamps')[0][1];fp.SetPath(pcbnew.KIID_PATH('/'+ts));fp.SetSheetname('/');fp.SetSheetfile('driver_board.kicad_sch')
    for x in (g(g(c,'fields')[0],'field') if g(c,'fields') else []):
        nm=g(x,'name')[0][1];val=x[-1] if isinstance(x[-1],str) else ''
        if nm not in('Footprint','Datasheet','Description'):
            fp.SetField(nm,val);fl=fp.GetField(nm);fl.SetVisible(False);fl.SetLayer(pcbnew.F_Fab)
    pr=[x[1][1] if isinstance(x[1],list) else x[1] for x in g(c,'property')]
    if 'dnp' in pr:fp.SetDNP(True)
    if 'exclude_from_bom' in pr:fp.SetExcludedFromBOM(True)
    fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText('')
    b.Add(fp)
    for q in fp.Pads():
        k=pn.get((r,q.GetNumber()))
        if k:q.SetNet(net[k])
    if r in P:
        x,y,a,s=P[r];fp.SetPosition(VECTOR2I(mm(x),mm(y)))
        if s=='B':fp.Flip(fp.GetPosition(),pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        fp.SetOrientationDegrees(a)
    else:fp.SetPosition(VECTOR2I(mm(100+(len(MAP)%8)*6),mm(3+(len(MAP)//8)*4)));MAP[r]=1
if MAP:print('NOT PLACED',' '.join(MAP))
s=pcbnew.PCB_SHAPE(b,pcbnew.SHAPE_T_RECT);s.SetStart(VECTOR2I(0,0));s.SetEnd(VECTOR2I(mm(W),mm(H)));s.SetLayer(pcbnew.Edge_Cuts);s.SetWidth(mm(.1));b.Add(s)
pcbnew.SaveBoard('/r5/lay/v/driver_board.kicad_pcb',b)
F=list(b.GetFootprints());B={};U={};HO=[]
for f in F:
    lay=pcbnew.B_CrtYd if f.IsFlipped() else pcbnew.F_CrtYd
    c=f.GetCourtyard(lay).BBox();bb=[v/1e6 for v in(c.GetLeft(),c.GetTop(),c.GetRight(),c.GetBottom())]
    (U if f.IsFlipped() else B)[f.GetReference()]=bb
    if f.IsFlipped():
        for q in f.Pads():
            c=q.GetBoundingBox();HO.append((f.GetReference()+'.'+(q.GetNumber() or 'hole'),[v/1e6 for v in(c.GetLeft(),c.GetTop(),c.GetRight(),c.GetBottom())]))
def ov(A,C):return min(A[2],C[2])-max(A[0],C[0]),min(A[3],C[3])-max(A[1],C[1])
for D in(B,U):
    K=sorted(k for k in D if k not in MAP)
    for i,a in enumerate(K):
        A=D[a]
        if A[0]<0 or A[1]<0 or A[2]>W or A[3]>H:print('edge',a,[round(v,1) for v in A])
        for c in K[i+1:]:
            x,y=ov(A,D[c])
            if x>.02 and y>.02:print('overlap',a,c,'%.2f x %.2f'%(x,y))
        if D is B:
            for n,C in HO:
                x,y=ov(A,C)
                if x>.02 and y>.02:print('over a leg or hole',a,n,'%.2f x %.2f'%(x,y))
# through-hole legs of top parts sitting on a flat body
for f in F:
    if not f.IsFlipped() and f.GetReference() not in MAP:
        for q in f.Pads():
            if q.GetAttribute()==pcbnew.PAD_ATTRIB_PTH:
                c=q.GetPosition()
                for k,A in U.items():
                    if A[0]<c.x/1e6<A[2] and A[1]+4.8<c.y/1e6<A[3]:print('leg above body',f.GetReference()+'.'+q.GetNumber(),k)
