# Values of the real copper for ../../simulation/rev5/real_layout.py, and the heat map of the board.
#   1. python export_copper.py   (KiCad's Python) writes geom.json from the board file
#   2. pip install pypeec shapely, then python copper_values.py
# Resistance: DC solve on a 0.2 mm grid, copper at 60 C. Inductance: PyPEEC, 30 MHz (gate loops 5 MHz), shorted part bodies, bent MOSFET legs 5.35 mm down and 5 mm out.
# Heat (guesses to change: box air 40 C, plate 50 C, MOSFET bodies 60 C, 10 W/m2K): two copper layers with FR4 between.
import json, os, copy, logging, tempfile, time, numpy as np, scipy.sparse as sp, scipy.sparse.linalg as sla, yaml, pypeec
from matplotlib.path import Path as MP
from scipy.ndimage import binary_dilation
HERE = os.path.dirname(os.path.abspath(__file__)); EX = tempfile.mkdtemp(); pypeec.run_extract_examples(EX)

# --- resistance and current density
g=json.load(open(os.path.join(HERE,'geom.json'))); W,H=92.,96.5
h=0.2; nx,ny=int(round(W/h)),int(round(H/h)); X,Y=np.meshgrid((np.arange(nx)+.5)*h,(np.arange(ny)+.5)*h); XY=np.c_[X.ravel(),Y.ravel()]
def raster(polys):
    m=np.zeros(nx*ny,bool)
    for rings in polys:
        a=np.array(rings[0]); lo,hi=a.min(0),a.max(0); idx=np.where((XY[:,0]>=lo[0])&(XY[:,0]<=hi[0])&(XY[:,1]>=lo[1])&(XY[:,1]<=hi[1]))[0]
        if len(idx)==0: continue
        k=MP(a).contains_points(XY[idx])
        for r in rings[1:]: k&=~MP(np.array(r)).contains_points(XY[idx])
        m[idx[k]]=True
    return m.reshape(ny,nx)
nets=sorted({k.split('|')[0] for k in g['G']}); MASK={k:raster(v) for k,v in g['G'].items()}
RHO=1.72e-8*(1+.00393*40); TCU=35e-6; Rs=RHO/TCU   # copper at 60 C, 1 oz
PAD={(r[0],r[1]):r for r in g['P'] if r[2]}
def dc(net,src,snk,I=1.):
    """src/snk: list of pads (joined). returns R, map of sheet current density A/mm on F and B, loss map W/cell"""
    f,b=MASK.get(net+'|F'),MASK.get(net+'|B'); f=np.zeros((ny,nx),bool) if f is None else f; b=np.zeros((ny,nx),bool) if b is None else b
    idF=-np.ones((ny,nx),int); idF[f]=np.arange(f.sum()); idB=-np.ones((ny,nx),int); idB[b]=f.sum()+np.arange(b.sum()); n=f.sum()+b.sum()
    ii,jj,gg=[],[],[]
    for idm in(idF,idB):
        for a,c in((idm[:,:-1],idm[:,1:]),(idm[:-1],idm[1:])):
            k=(a>=0)&(c>=0); ii.append(a[k]); jj.append(c[k]); gg.append(np.full(k.sum(),1/Rs))
    def link(x,y,d,wall):
        iy,ix=int(y/h),int(x/h); r=max(1,int(round(d/2/h)));  A=[(yy,xx) for yy in range(iy-r,iy+r+1) for xx in range(ix-r,ix+r+1) if 0<=yy<ny and 0<=xx<nx and (xx*h+h/2-x)**2+(yy*h+h/2-y)**2<=(d/2+h)**2]
        q=[(idF[p],idB[p]) for p in A if idF[p]>=0 and idB[p]>=0]
        if q:
            R=RHO*1.6e-3/(np.pi*d*1e-3*wall)
            ii.append(np.array([u for u,_ in q])); jj.append(np.array([v for _,v in q])); gg.append(np.full(len(q),1/R/len(q)))
    for nn,x,y,d in g['V']:
        if nn==net: link(x,y,d,20e-6)
    for r in g['P']:
        if r[2]==net and r[7]>0: link(r[3],r[4],r[7],300e-6)   # soldered pin
    ii,jj,gg=map(np.concatenate,(ii,jj,gg)); L=sp.coo_matrix((np.r_[-gg,-gg,gg,gg],(np.r_[ii,jj,ii,jj],np.r_[jj,ii,ii,jj])),shape=(n,n)).tocsr()
    def cells(p):
        r=PAD[p]; k=(abs(X-r[3])<=r[5]/2)&(abs(Y-r[4])<=r[6]/2); q=[]
        if 'F' in r[8]: q+=list(idF[k&f])
        if 'B' in r[8]: q+=list(idB[k&b])
        return np.array(q)
    S=np.concatenate([cells(p) for p in src]); T=np.concatenate([cells(p) for p in snk]); G0=1e6
    V0=np.zeros(n); D=np.zeros(n); D[S]=G0; D[T]=G0; rhs=np.zeros(n); rhs[S]=G0
    V=sla.spsolve((L+sp.diags(D+1e-9)).tocsc(),rhs); i0=(G0*(1-V[S])).sum(); R=1/i0; V=V*R*I
    out=[]
    for idm in(idF,idB):
        v=np.full((ny,nx),np.nan); v[idm>=0]=V[idm[idm>=0]]; jx=np.zeros((ny,nx)); jy=jx.copy()
        dx=np.nan_to_num((v[:,:-1]-v[:,1:])/Rs); dy=np.nan_to_num((v[:-1]-v[1:])/Rs)
        jx[:,:-1]+=dx/2; jx[:,1:]+=dx/2; jy[:-1]+=dy/2; jy[1:]+=dy/2; J=np.hypot(jx,jy)/h
        p=np.zeros((ny,nx)); e=dx**2*Rs/2; p[:,:-1]+=e; p[:,1:]+=e; e=dy**2*Rs/2; p[:-1]+=e; p[1:]+=e; out+=[J,p]
    return R,out[0],out[2],out[1],out[3]
P=lambda s:[tuple(q.split('.')) for q in s.split()]
FWD=[('/HV_IN','J2.1','D20.1 D20.3'),('/HV','D20.2','Q1.2'),('/BRG_A','Q1.3','U8.1'),('/M_PLUS','U8.2','J3.1'),('/M_MINUS','J3.3','Q4.2'),('GNDPWR','Q4.3','J2.2')]
REV=[('/HV_IN','J2.1','D20.1 D20.3'),('/HV','D20.2','Q2.2'),('/M_MINUS','Q2.3','J3.3'),('/M_PLUS','J3.1','U8.2'),('/BRG_A','U8.1','Q3.2'),('GNDPWR','Q3.3','J2.2')]
BRK=[('/M_MINUS','J3.3','Q4.2'),('GNDPWR','Q4.3','Q3.3'),('/BRG_A','Q3.2','U8.1'),('/M_PLUS','U8.2','J3.1')]
RES={}
for nm,L in(('forward',FWD),('reverse',REV),('brake',BRK)):
    I=5.3; tot=0; JF=np.zeros((ny,nx)); JB=JF.copy(); PF=JF.copy(); PB=JF.copy(); print(nm)
    for net,a,b in L:
        R,jf,jb,pf,pb=dc(net,P(a),P(b),1.); tot+=R; JF=np.maximum(JF,jf); JB=np.maximum(JB,jb); PF+=pf; PB+=pb
        print('  %-9s %-12s to %-12s %6.2f mohm  drop at %.1f A %5.1f mV  max sheet density %.2f A/mm (99.9%% of copper below %.2f)'%(net,a,b,R*1e3,I,R*I*1e3,max(jf.max(),jb.max())*I,np.quantile(np.r_[jf[jf>0],jb[jb>0]],.999)*I))
    RES[nm]=dict(JF=JF,JB=JB,PF=PF,PB=PB,R=tot); print('  total %.2f mohm, loss at 5.3 A %.2f W, at 7 A %.2f W'%(tot*1e3,tot*I*I,tot*49))
R2={k:dc(*v)[0] for k,v in {'bulk to leg A +':('/HV',P('C24.1 C25.1'),P('C20.1 C22.1')),'bulk to leg A -':('GNDPWR',P('C24.2 C25.2'),P('C20.2 C22.2')),'bulk to leg B +':('/HV',P('C24.1 C25.1'),P('C21.1 C23.1')),'bulk to leg B -':('GNDPWR',P('C24.2 C25.2'),P('C21.2 C23.2'))}.items()}
print({k:'%.2f mohm'%(v*1e3) for k,v in R2.items()})

# --- inductance
logging.disable(logging.INFO)
TOL=yaml.safe_load(open(EX+'/config/tolerance.yaml')); TOL['condition_options']['check']=False; TOL['solver_options']['power_options']['rel_tol']=1e-3
TOL['solver_options']['direct_options'].update(rel_tol=1e-4)
def rast(polys,xs,ys):
    XX,YY=np.meshgrid(xs,ys,indexing='ij'); q=np.c_[XX.ravel(),YY.ravel()]; m=np.zeros(len(q),bool)
    for rings in polys:
        a=np.array(rings[0]); lo,hi=a.min(0),a.max(0); k=np.where((q[:,0]>=lo[0])&(q[:,0]<=hi[0])&(q[:,1]>=lo[1])&(q[:,1]<=hi[1]))[0]
        if len(k)==0: continue
        z=MP(a).contains_points(q[k])
        for r in rings[1:]: z&=~MP(np.array(r)).contains_points(q[k])
        m[k[z]]=True
    return m.reshape(XX.shape)
class M3:
    """voxel model: copper of the named nets in a window, part bodies and MOSFET legs as metal bars. z in mm, 0 = top copper, -1.6 = bottom copper"""
    def __init__(s,nets,win,h=.5,dz=.2,zlo=-7.4,zhi=1.4):
        s.h,s.dz=h,dz; s.xs=np.arange(win[0]+h/2,win[1],h); s.ys=np.arange(win[2]+h/2,win[3],h); s.zs=np.arange(round(zlo/dz),round(zhi/dz)+1)*dz
        s.D=np.zeros((len(s.xs),len(s.ys),len(s.zs)),np.int16); s.net=np.zeros_like(s.D); s.names=['wire']; kF,kB=s.k(0),s.k(-1.6)
        for i,n in enumerate(nets):
            for l,k in(('F',kF),('B',kB)):
                if n+'|'+l in g['G']:
                    m=rast(g['G'][n+'|'+l],s.xs,s.ys); free=~binary_dilation((s.net[:,:,k]>0)&(s.net[:,:,k]!=i+1),iterations=1)
                    m&=free; s.D[:,:,k][m]=1; s.net[:,:,k][m]=i+1
            for nn,x,y,d in g['V']:
                if nn==n: s.bar(x,y,-1.6,x,y,0,h*.9,n=i+1)
            for r in g['P']:
                if r[2]==n and r[7]>0: s.bar(r[3],r[4],-1.6,r[3],r[4],0,1.0,n=i+1)
        s.nets=list(nets)
    def k(s,z): return int(np.argmin(abs(s.zs-z)))
    def sel(s,x1,y1,z1,x2,y2,z2):
        e=1e-6; ix=np.where((s.xs>=x1-e)&(s.xs<=x2+e))[0]; iy=np.where((s.ys>=y1-e)&(s.ys<=y2+e))[0]
        if len(ix)==0: ix=[int(np.argmin(abs(s.xs-(x1+x2)/2)))]
        if len(iy)==0: iy=[int(np.argmin(abs(s.ys-(y1+y2)/2)))]
        return np.ix_(ix,iy,np.arange(s.k(z1),s.k(z2)+1))
    def bar(s,x1,y1,z1,x2,y2,z2,w=1.0,lab=1,n=99):
        q=s.sel(min(x1,x2)-w/2,min(y1,y2)-w/2,min(z1,z2),max(x1,x2)+w/2,max(y1,y2)+w/2,max(z1,z2)); d=s.D[q]; d[d==0]=lab; s.D[q]=d
    def term(s,name,*q):
        s.names.append(name); L=len(s.names); 
        for b in q: s.D[s.sel(*b)]=L
    def pad(s,ref,z=0,f=.8):
        r=PAD[tuple(ref.split('.'))]; return (r[3]-r[5]/2*f,r[4]-r[6]/2*f,z,r[3]+r[5]/2*f,r[4]+r[6]/2*f,z)
    def part(s,a,b,hgt=1.0,w=None):
        """a two-terminal part lying on the top side, shorted: metal bar at height hgt between its pads"""
        A,B=PAD[tuple(a.split('.'))],PAD[tuple(b.split('.'))]; horiz=abs(A[3]-B[3])>abs(A[4]-B[4]); w=w or (min(A[6],B[6]) if horiz else min(A[5],B[5]))
        for r in(A,B):
            q=(r[3]-.4,r[4]-w/2,0,r[3]+.4,r[4]+w/2,hgt) if horiz else (r[3]-w/2,r[4]-.4,0,r[3]+w/2,r[4]+.4,hgt); z=s.sel(*q); d=s.D[z]; d[d==0]=1; s.D[z]=d
        q=(min(A[3],B[3])-.4,A[4]-w/2,hgt,max(A[3],B[3])+.4,A[4]+w/2,hgt) if horiz else (A[3]-w/2,min(A[4],B[4])-.4,hgt,A[3]+w/2,max(A[4],B[4])+.4,hgt); z=s.sel(*q); d=s.D[z]; d[d==0]=1; s.D[z]=d
    def leg(s,ref,drop=5.35,out=5.0):
        r=PAD[tuple(ref.split('.'))]; s.bar(r[3],r[4],-1.6-drop,r[3],r[4],-1.6,.9); z=-1.6-drop; q=s.sel(r[3]-.6,r[4]-.4,z-.2,r[3]+.6,r[4]+out,z+.2); d=s.D[q]; d[d==0]=1; s.D[q]=d; return (r[3]-.6,r[4]+out-.5,z-.2,r[3]+.6,r[4]+out,z+.2)
    def solve(s,src,sink,zero=(),f=30e6):
        n=s.D.shape; dom={}; F=s.D.ravel(order='F')
        for i,nm in enumerate(s.names):
            k=np.where(F==(1 if i==0 else i+1))[0]
            if len(k): dom[nm]=k.tolist()
        # keep only metal that is joined to the source
        from scipy.ndimage import label
        lab,_=label(s.D>0); lf=lab.ravel(order='F'); keep={lf[dom[src][0]]}|{lf[dom[z[0]][0]] for z in zero}|{lf[dom[z[1]][0]] for z in zero}; assert lf[dom[sink][0]] in keep,'terminals not joined'
        dom['wire']=[q for q in dom['wire'] if lf[q] in keep]
        geo=dict(mesh_type='voxel',data_voxelize=dict(param=dict(n=[int(v) for v in n],d=[s.h*1e-3,s.h*1e-3,s.dz*1e-3],c=[0.,0.,0.]),domain_index=dom),data_point=dict(check_cloud=True,filter_cloud=True,pts_cloud=[]),data_resampling=dict(use_reduce=False,use_resample=False,resampling_factor=[1,1,1]),data_conflict=dict(resolve_rules=False,resolve_random=False,conflict_rules=[]),data_integrity=dict(check_integrity=False,domain_connected={},domain_adjacent={}))
        rho=1.72e-8*1.157*s.dz*1e-3/TCU; I={src:dict(I_re=1.,I_im=0.,Y_re=0.,Y_im=0.)}; T={}
        sd={src:'current',sink:'voltage'}; val={src:I[src],sink:dict(V_re=0.,V_im=0.,Z_re=0.,Z_im=0.)}
        for a,b in zero: sd[a]='current'; val[a]=dict(I_re=0.,I_im=0.,Y_re=0.,Y_im=0.); sd[b]='current'; val[b]=dict(I_re=0.,I_im=0.,Y_re=0.,Y_im=0.)
        prob=dict(material_def=dict(cu=dict(domain_list=list(dom),material_type='electric',orientation_type='isotropic',var_type='lumped')),source_def={k:dict(domain_list=[k],source_type=v,var_type='lumped') for k,v in sd.items()},sweep_solver=dict(ac=dict(init=None,param=dict(freq=f,material_val=dict(cu=dict(rho_re=rho,rho_im=0.)),source_val=val))))
        t=time.time(); vox=pypeec.run_mesher_data(geo); sol=pypeec.run_solver_data(vox,prob,TOL); s.t=time.time()-t; s.nv=sum(map(len,dom.values())); return sol

w0=2*np.pi*30e6
def drv(sol,a,b=None):
    f=lambda t: complex(np.asarray(sol['data_sweep']['ac']['source_values'][t]['V']).ravel()[0])
    return (f(a)-(f(b) if b else 0))/(1j*w0)*1e9
L={}
def loop(up,lo,caps,sw,win,legs,h=.5):
    m=M3(['/HV','GNDPWR',sw],win,h=h)
    for q in caps: m.part(q+'.1',q+'.2')
    if legs:
        a,b=m.leg(lo+'.2'),m.leg(lo+'.3'); q=(min(a[0],b[0]),a[1],a[2],max(a[3],b[3]),a[4],a[5]); z=m.sel(*q); d=m.D[z]; d[d==0]=1; m.D[z]=d
        a,b=m.leg(up+'.2'),m.leg(up+'.3'); m.term('src',a); m.term('snk',b)
    else: m.part(lo+'.2',lo+'.3',.6,2.0); m.term('src',m.pad(up+'.2')); m.term('snk',m.pad(up+'.3'))
    s=m.solve('src','snk'); return drv(s,'src').real,m.nv,m.t
for nm,a in {'leg A board':('Q1','Q3',['C20','C22'],'/BRG_A',(30,74,42,72),0),'leg A with legs':('Q1','Q3',['C20','C22'],'/BRG_A',(30,74,42,72),1),'leg B board':('Q2','Q4',['C21','C23'],'/M_MINUS',(0,40,42,72),0),'leg B with legs':('Q2','Q4',['C21','C23'],'/M_MINUS',(0,40,42,72),1)}.items():
    L[nm],nv,t=loop(*a); print('%-18s %.2f nH  (%d voxels, %.0f s)'%(nm,L[nm],nv,t),flush=True)
L['leg A legs fine']=loop('Q1','Q3',['C20','C22'],'/BRG_A',(33,70,42,66),1,h=.4)[0]; print('leg A with legs, finer grid %.2f nH'%L['leg A legs fine'])
# bulk capacitors to the bridge capacitors: two ports, bulk capacitors shorted
def bus(src,oth):
    m=M3(['/HV','GNDPWR'],(0,76,44,92),h=.5,zlo=-1.8)
    for q in('C24','C25'):
        a,b=PAD[(q,'1')],PAD[(q,'2')]; m.bar(a[3],a[4],0,a[3],a[4],1.4,1.2); m.bar(b[3],b[4],0,b[3],b[4],1.4,1.2); m.bar(a[3],a[4],1.4,b[3],b[4],1.4,1.2)
    P1={'A':('C20','C22'),'B':('C21','C23')}
    for k,n in((src,'s'),(oth,'o')):
        m.term(n+'p',*[m.pad(q+'.1') for q in P1[k]]); m.term(n+'n',*[m.pad(q+'.2') for q in P1[k]])
    s=m.solve('sp','sn',zero=(('op','on'),)); return drv(s,'sp').real,drv(s,'op','on').real,m.nv,m.t
for a,b in(('A','B'),('B','A')):
    L['bus '+a+a],L['bus '+a+b],nv,t=bus(a,b); print('bulk to leg %s: %.2f nH, shared with leg %s: %.2f nH (%d voxels, %.0f s)'%(a,L['bus '+a+a],b,L['bus '+a+b],nv,t),flush=True)
# gate loops on a finer grid: driver output, gate resistor, gate, MOSFET leg, back through the source
for q,u,r,d,src,x0 in(('Q1','U1','R19','D4','/BRG_A',39.0),('Q3','U3','R21','D6','GNDPWR',55.4),('Q2','U2','R20','D5','/M_MINUS',6.2),('Q4','U4','R22','D7','GNDPWR',22.6)):
    k=q[1]; m=M3(['/G'+k,'/O'+k,src],(x0-3.2,x0+14.2,28.5,54),h=.25)
    m.part(r+'.1',r+'.2',.6,1.6)
    a,b=m.leg(q+'.1'),m.leg(q+'.3'); z=m.sel(min(a[0],b[0]),a[1],a[2],max(a[3],b[3]),a[4],a[5]); e=m.D[z]; e[e==0]=1; m.D[z]=e
    m.term('src',m.pad(u+'.7')); m.term('snk',m.pad(u+'.5'))
    try: s=m.solve('src','snk',f=5e6); L['gate '+q]=(drv(s,'src')*30/5).real; print('gate loop %s %.1f nH (%d voxels, %.0f s)'%(q,L['gate '+q],m.nv,m.t),flush=True)
    except Exception as e: print(q,repr(e)[:200])
# --- heat
def therm(jm,I,loss,Tbox=40.,Tplate=50.,Tbody=60.,hc=10.,upto=None):
    """two copper layers with FR4 between, 0.4 mm grid. loss: W per part, spread on its pads"""
    H=2*h; NY,NX=ny//2,nx//2; bl=lambda a: a[:2*NY,:2*NX].reshape(NY,2,NX,2)
    cu=[np.zeros((ny,nx),bool),np.zeros((ny,nx),bool)]
    for k,m in MASK.items(): cu[0 if k.endswith('F') else 1]|=m
    fr=[bl(c.astype(float)).mean((1,3)) for c in cu]; hole=np.zeros((ny,nx),bool)
    for r in g['P']:
        if r[1]=='' and r[7]>0: hole|=(X-r[3])**2+(Y-r[4])**2<(r[7]/2)**2
    solid=bl(1-hole.astype(float)).mean((1,3))>.5
    kt=[385*35e-6*f+0.8*0.8e-3 for f in fr]; idx=-np.ones((2,NY,NX),int); idx[0][solid]=np.arange(solid.sum()); idx[1][solid]=solid.sum()+np.arange(solid.sum()); n=2*solid.sum()
    ii,jj,gg=[],[],[]
    for q in(0,1):
        k=kt[q]; a=idx[q]
        for s,t,u,v in((a[:,:-1],a[:,1:],k[:,:-1],k[:,1:]),(a[:-1],a[1:],k[:-1],k[1:])):
            m=(s>=0)&(t>=0); ii.append(s[m]); jj.append(t[m]); gg.append((2*u*v/(u+v))[m])
    A=(H*1e-3)**2; ii.append(idx[0][solid]); jj.append(idx[1][solid]); gv=np.full((NY,NX),.3*A/1.6e-3)
    for nn,x,y,d in g['V']: gv[min(NY-1,int(y/H)),min(NX-1,int(x/H))]+=385*np.pi*d*1e-3*20e-6/1.6e-3
    gg.append(gv[solid]); xs=(np.arange(NX)+.5)*H; ys=(np.arange(NY)+.5)*H; XX,YY=np.meshgrid(xs,ys)
    D=np.zeros(n); S=np.zeros(n); D[idx[0][solid]]+=hc*A; S[idx[0][solid]]+=hc*A*Tbox; D[idx[1][solid]]+=hc*A; S[idx[1][solid]]+=hc*A*Tplate
    for q,nm in((0,'PF'),(1,'PB')):
        p=bl(RES[jm][nm]).sum((1,3))*I*I; S[idx[q][solid]]+=p[solid]; lost=p[~solid].sum()
    def box(r,q): m=(abs(XX-r[3])<=max(r[5],H)/2)&(abs(YY-r[4])<=max(r[6],H)/2)&solid; return idx[q][m]
    tot=0
    for ref,w in loss.items():
        pads=[r for r in g['P'] if r[0]==ref and r[1]!='']; cells=np.concatenate([box(r,0 if 'F' in r[8] else 1) for r in pads]); S[cells]+=w/len(cells); tot+=w
    for r in g['P']:      # MOSFET and diode legs: 12 mm of 1.2 x 0.6 mm copper from a warm body, soldered to both layers
        if r[0] in('Q1','Q2','Q3','Q4','D20') and r[1]!='':
            G=385*.72e-6/12e-3; c=np.concatenate([box(r,0),box(r,1)]); D[c]+=G/len(c); S[c]+=G/len(c)*Tbody
        if r[7]>0 and r[1]!='':   # soldered pins tie both layers
            a,b=box(r,0),box(r,1); m=min(len(a),len(b)); ii.append(a[:m]); jj.append(b[:m]); gg.append(np.full(m,.05/m))
    i,j,G=map(np.concatenate,(ii,jj,gg)); L=sp.coo_matrix((np.r_[-G,-G,G,G],(np.r_[i,j,i,j],np.r_[j,i,i,j])),shape=(n,n)).tocsr()+sp.diags(D)
    T=sla.spsolve(L.tocsc(),S); o=np.full((2,NY,NX),np.nan)
    for q in(0,1): o[q][solid]=T[idx[q][solid]]
    return o,xs,ys,tot

# full load, 2 ohm motor, 5 A, part losses from SPICE (R29 with 100 ohm gate resistors)
T0,xs,ys,_=therm('forward',5.0,{'R29':.26,'U1':.09,'U2':.05,'U3':.09,'U4':.06,'U8':.047,'C20':.005,'C24':.07,'C25':.07})
q=np.unravel_index(np.nanargmax(T0),T0.shape); print('hottest point %.0f C at x %.1f y %.1f mm'%(np.nanmax(T0),xs[q[2]],ys[q[1]]))
