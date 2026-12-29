import sys,json;sys.path[:0]=['/r5/lay']
import pcbnew
from plan import *
b=pcbnew.LoadBoard('/r5/lay/v/driver_board.kicad_pcb')
esc=lambda s:s.replace(' ','~')
names=sorted({n for n in (str(x) for x in b.GetNetsByName().keys()) if n});ix={n:i for i,n in enumerate(names)};ix['']=len(names);names.append('NONE')
O=[];pads=[]
for f in b.GetFootprints():
    for p in f.Pads():
        bb=p.GetBoundingBox();x1,y1,x2,y2=[v/1e6 for v in(bb.GetLeft(),bb.GetTop(),bb.GetRight(),bb.GetBottom())]
        n=p.GetNetname();a=p.GetAttribute();th=a in(pcbnew.PAD_ATTRIB_PTH,pcbnew.PAD_ATTRIB_NPTH)
        if f.GetReference()[0]=='H':continue
        if a==pcbnew.PAD_ATTRIB_NPTH:O.append((ix[''],3,(x1+x2)/2,(y1+y2)/2,(x1+x2)/2,(y1+y2)/2,(x2-x1)/2+1.0,1));continue
        O.append((ix[n],3 if th else 1,x1,y1,x2,y2,-1,int(th)))
        if p.GetShape() in(pcbnew.PAD_SHAPE_CIRCLE,pcbnew.PAD_SHAPE_OVAL):
            k=.16*min(x2-x1,y2-y1);x1+=k;x2-=k;y1+=k;y2-=k
        pads.append((f.GetReference(),p.GetNumber(),n,x1,y1,x2,y2,3 if th else 1))
for n,l,w,pt in T:
    for a,c in zip(pt,pt[1:]):O.append((ix[n],1 if l=='F' else 2,*a,*c,w/2,0))
for n,x,y in VS+BIG:O.append((ix[n],3,x,y,x,y,.4,1))
W={'+15V':.8,'+5V':.6,'/BOOT_A':.5,'/BOOT_B':.5,'/BT1':.5,'/BT2':.5,'/BRG_A':.6,'/M_MINUS':.6,'/HV':.5,'/OV_1':.4,'/OV_2':.4,'/OV_LED':.4}
for q in '1234':W['/G'+q]=.6;W['/O'+q]=.6
pp=lambda *k:[p[3:8] for r in k for p in pads if (p[0],p[1])==tuple(r.split('.'))]
N=[];job=lambda n,pins,w=None,pl=-1:N.append((n,w or W.get(n,.3),.8 if (w or W.get(n,.3))>=.5 else .7,.4 if (w or W.get(n,.3))>=.5 else .3,pl,pins))
by={}
for p in pads:by.setdefault(p[2],[]).append(p)
skip={'/HV_IN','/SN1','/SN2','/M_PLUS','/HV','GNDPWR','/BRG_A','/M_MINUS'}
for n,k in sorted(by.items()):
    if not n or n.startswith('unconnected') or n in skip or len(k)<2:continue
    if n=='GND':
        for p in k:
            if p[7]==1:job(n,[p[3:8]],.4,1)
        continue
    job(n,[p[3:8] for p in k])
job('/HV',pp('J4.1','R18.1'),.5);job('/HV',pp('R40.1')+[(20,86.5,40,87.8,1)],.5)
job('GNDPWR',pp('J4.2','U6.3'),.5)
for r in('D14.1','R46.2'):job('GNDPWR',pp(r),.5,1)
job('GNDPWR',pp('Q4.3','R26.2','C17.2','C13.2','U4.5'),.6);job('GNDPWR',pp('Q3.3','R25.2','C16.2','C12.2','U3.5'),.6)
job('/M_MINUS',pp('Q2.3','R24.2','C15.2','C11.2','U2.5'));job('/BRG_A',pp('Q1.3','R23.2','C14.2','C10.2','U1.5'))
with open('/r5/lay/route.in','w') as f:
    print(W_,H_,file=f);print(len(names),file=f);print('\n'.join(esc(n) for n in names),file=f)
    for a in names:print(' '.join('%g'%(clr(a,c) if 'NONE' not in(a,c) else .3) for c in names),file=f)
    print(' '.join('0' if dom(n)=='LOGIC' else '1' for n in names),file=f)
    print(2,file=f)
    for r in(LOGREG,HVREG):print(len(r),*[v for p in r for v in p],file=f)
    print(len(O),file=f)
    for o in O:print(*o,file=f)
    zz=[z for z in Z if z[3]>1];print(len(zz),file=f)
    for z in zz:print(ix[z[1]],0 if z[2]=='F' else 1,len(z[4]),*[v for p in z[4] for v in p],file=f)
    print(len(N),file=f)
    for n,w,v,d,pl,pins in N:print(ix[n],w,v,d,pl,len(pins),*[a for p in pins for a in p],file=f)
print(len(N),'routing jobs',len(O),'obstacles');print(sorted(n for n in names if n.startswith('unc')))
