import math
fps=list(b.GetFootprints())
obs=[]
for f in fps:
    for q in f.Pads():
        B=q.GetBoundingBox();obs.append((q.GetNetname(),B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6))
# ---- stitching: only where both layers are the same ground and nothing else is near
class Q:pass
obs=[]
for f in fps:
    for q in f.Pads():
        B=q.GetBoundingBox();obs.append((q.GetNetname(),B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6))
for t in b.GetTracks():
    B=t.GetBoundingBox()
    if t.Type()==pcbnew.PCB_VIA_T:obs.append((t.GetNetname(),B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6))
    else:
        s0,e0=t.GetStart(),t.GetEnd();w=t.GetWidth()/2e6;n_=max(1,int(math.hypot(s0.x-e0.x,s0.y-e0.y)/4e5))
        for i in range(n_+1):
            X=(s0.x+(e0.x-s0.x)*i/n_)/1e6;Y=(s0.y+(e0.y-s0.y)*i/n_)/1e6;obs.append((t.GetNetname(),X-w,Y-w,X+w,Y+w))
gz={n:[(l,[z for z in b.Zones() if not z.GetIsRuleArea() and z.GetNetname()==n and z.IsOnLayer(l)]) for l in(pcbnew.F_Cu,pcbnew.B_Cu)] for n in('GND','GNDPWR')}
nst=0
for n,step in(('GND',5.0),('GNDPWR',5.0)):
    x=2.6
    while x<90.5:
        y=2.6
        while y<94.5:
            ok=all(x>o[1]-(.95) and x<o[3]+.95 and y>o[2]-.95 and y<o[4]+.95 for o in ()) if 0 else not any(x>o[1]-.95 and x<o[3]+.95 and y>o[2]-.95 and y<o[4]+.95 for o in obs)
            if ok:
                for l,zs in gz[n]:
                    for dx,dy in((0,0),(.8,0),(-.8,0),(0,.8),(0,-.8)):
                        if not any(z.HitTestFilledArea(l,V(x+dx,y+dy),0) for z in zs):ok=False;break
                    if not ok:break
            if ok:via(n,x,y,.8,.4);nst+=1;obs.append((n,x-.4,y-.4,x+.4,y+.4))
            y+=step
        x+=step
print('stitching vias',nst)
# ---- labels
S=10;WX,HY=920,965
import numpy as np
occ=np.zeros((HY,WX),np.float32)
def box(x1,y1,x2,y2,w,m=0):
    a,c=max(0,int((x1-m)*S)),min(WX,int((x2+m)*S)+1);d,e=max(0,int((y1-m)*S)),min(HY,int((y2+m)*S)+1)
    if a<c and d<e:occ[d:e,a:c]=np.maximum(occ[d:e,a:c],w)
occ[:8]=occ[-8:]=100;occ[:,:8]=occ[:,-8:]=100
for f in fps:
    if f.IsFlipped():continue
    B=f.GetCourtyard(pcbnew.F_CrtYd).BBox();box(B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6,2)
for f in fps:
    for g_ in f.GraphicalItems():
        if g_.GetLayer()==pcbnew.F_SilkS and g_.Type()!=pcbnew.PCB_SHAPE_T:
            B=g_.GetBoundingBox();box(B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6,60,.1)
        if g_.GetLayer()==pcbnew.F_SilkS and g_.Type()==pcbnew.PCB_SHAPE_T:
            B=g_.GetBoundingBox();x1,y1,x2,y2=[v/1e6 for v in(B.GetLeft(),B.GetTop(),B.GetRight(),B.GetBottom())]
            if min(x2-x1,y2-y1)<.6:box(x1,y1,x2,y2,20,.08)
            else:
                for q in((x1,y1,x2,y1),(x1,y2,x2,y2),(x1,y1,x1,y2),(x2,y1,x2,y2)):box(*q,12,.12)
for f in fps:
    for q in f.Pads():
        B=q.GetBoundingBox();box(B.GetLeft()/1e6,B.GetTop()/1e6,B.GetRight()/1e6,B.GetBottom()/1e6,100,.2)
for t in b.GetTracks():
    if t.Type()==pcbnew.PCB_VIA_T:
        p_=t.GetPosition();box(p_.x/1e6-.2,p_.y/1e6-.2,p_.x/1e6+.2,p_.y/1e6+.2,1.5)
def text(s,x,y,h=1.0,a=0,just=0,w=None,reserve=True):
    t=pcbnew.PCB_TEXT(b);t.SetText(s);t.SetLayer(pcbnew.F_SilkS);t.SetTextSize(VECTOR2I(mm(h),mm(h)));t.SetTextThickness(mm(w or max(.13,h*.15)));t.SetTextAngleDegrees(a);t.SetHorizJustify({0:pcbnew.GR_TEXT_H_ALIGN_CENTER,-1:pcbnew.GR_TEXT_H_ALIGN_LEFT,1:pcbnew.GR_TEXT_H_ALIGN_RIGHT}[just]);t.SetPosition(V(x,y));b.Add(t)
    B=t.GetBoundingBox();q=[v/1e6 for v in(B.GetLeft(),B.GetTop(),B.GetRight(),B.GetBottom())];m=occ[max(0,int(q[1]*S)):int(q[3]*S)+1,max(0,int(q[0]*S)):int(q[2]*S)+1].max()
    if m>=12:print('text hits something:',s,m)
    box(*q,100,.1);return t
exec(open('/r5/lay/texts.py').read())
for r_n,x_,y_,a_ in(('R15',71.0,12.6,0),('C2',39.0,15.75,0),('C27',55.6,4.45,0)):
    pass
order=sorted((f for f in fps if f.GetReference()[0]!='H' and not f.IsFlipped()),key=lambda f:f.GetCourtyard(pcbnew.F_CrtYd).Area())
badl=[]
for f in order:
    r_=f.Reference();h=.9;r_.SetTextSize(VECTOR2I(mm(h),mm(h)));r_.SetTextThickness(mm(.14));r_.SetHorizJustify(pcbnew.GR_TEXT_H_ALIGN_CENTER);r_.SetVertJustify(pcbnew.GR_TEXT_V_ALIGN_CENTER);r_.SetKeepUpright(False)
    B=f.GetCourtyard(pcbnew.F_CrtYd).BBox();x1,y1,x2,y2=[v/1e6 for v in(B.GetLeft(),B.GetTop(),B.GetRight(),B.GetBottom())]
    n_=len(f.GetReference());tw=n_*h*.86+.1;th=h+.15;best=None
    big=(x2-x1)*(y2-y1)>60
    for ang in(0,90):
        w_,h_=(tw,th) if ang==0 else (th,tw);C=[]
        for off in(.05,.35,.8,1.4,2.0):
            for k in np.linspace(-1,1,9):
                C+=[((x1+x2)/2+k*(x2-x1)/2,y1-off-h_/2,off+abs(k)*.4),((x1+x2)/2+k*(x2-x1)/2,y2+off+h_/2,off+abs(k)*.4),(x1-off-w_/2,(y1+y2)/2+k*(y2-y1)/2,off+abs(k)*.4),(x2+off+w_/2,(y1+y2)/2+k*(y2-y1)/2,off+abs(k)*.4)]
        if big:C.append(((x1+x2)/2,(y1+y2)/2,6))
        for cx,cy,pn in C:
            a0,a1,c0,c1=int((cx-w_/2)*S),int((cx+w_/2)*S)+1,int((cy-h_/2)*S),int((cy+h_/2)*S)+1
            if a0<8 or c0<8 or a1>WX-8 or c1>HY-8:continue
            o=occ[c0:c1,a0:a1];cost=pn+(ang!=0)*.5+float(o.max())*1.0+float((o>1.6).mean())*3
            if best is None or cost<best[0]:best=(cost,cx,cy,ang,w_,h_,float(o.max()))
    c_,cx,cy,ang,w_,h_,m=best
    r_.SetPosition(V(float(cx),float(cy)));r_.SetTextAngleDegrees(ang);box(cx-w_/2,cy-h_/2,cx+w_/2,cy+h_/2,100,.05)
    if m>=12:badl.append(f.GetReference())
for f in fps:
    if f.GetReference()[0]=='H':f.Reference().SetVisible(False)
print('labels that still touch something:',badl)
