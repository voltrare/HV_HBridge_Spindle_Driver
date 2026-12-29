# magnetostatic loop inductance of one bridge leg from the copper: filament (PEEC) grid, two layers
import numpy as np
mu=4e-7*np.pi
S=1.0 # mm cell
def inp(p,x,y):
    c=False;j=len(p)-1
    for i in range(len(p)):
        if (p[i][1]>y)!=(p[j][1]>y) and x<(p[j][0]-p[i][0])*(y-p[i][1])/(p[j][1]-p[i][1])+p[i][0]:c=not c
        j=i
    return c
import sys;sys.path.insert(0,'/home/claude/work/r5/lay')
from plan import Z
zs={z[0]:z for z in Z}
def leg(sheets,ports,x0):
    # nodes per sheet
    nodes={};br=[]
    def nid(k):
        return nodes.setdefault(k,len(nodes))
    for s,(names,z) in sheets.items():
        ps=[zs[n][4] for n in names]
        xs=np.arange(x0-12,x0+45,S);ys=np.arange(44,72,S)
        cell={(i,j) for i,x in enumerate(xs) for j,y in enumerate(ys) if any(inp(p,x,y) for p in ps)}
        for (i,j) in cell:
            for d in((1,0),(0,1)):
                k=(i+d[0],j+d[1])
                if k in cell:br.append((nid((s,i,j)),nid((s,)+k),(xs[i],ys[j],z),(xs[k[0]],ys[k[1]],z),S))
    xs=np.arange(x0-12,x0+45,S);ys=np.arange(44,72,S)
    def near(s,x,y,r):
        return [nid((s,i,j)) for i in range(len(xs)) for j in range(len(ys)) if (s,i,j) in nodes and abs(xs[i]-x)<=r[0] and abs(ys[j]-y)<=r[1]]
    return nodes,br,near
def solve(sheets,links,x0,src):
    nodes,br,near=leg(sheets,None,x0)
    # links: ideal shorts between node groups (parts), as branches with own path at height h
    for (s1,p1,r1),(s2,p2,r2),h in links:
        a=near(s1,*p1,r1);b=near(s2,*p2,r2);ax=nid=None
        m=len(nodes);nodes[('L',m)]=m;m2=len(nodes);nodes[('L',m2)]=m2
        z1=sheets[s1][1];z2=sheets[s2][1]
        for q in a:br.append((q,m,(p1[0],p1[1],z1),(p1[0],p1[1],h),None))
        for q in b:br.append((m2,q,(p2[0],p2[1],h),(p2[0],p2[1],z2),None))
        if h!=0 or p1!=p2:
            for off in(-1.5,-.5,.5,1.5):br.append((m,m2,(p1[0],p1[1]+off,h),(p2[0],p2[1]+off,h),1.0))
        else:br.append((m,m2,(p1[0],p1[1],0),(p2[0],p2[1],0),None))
    a=near(src[0][0],*src[0][1],(1.2,2.2));b=near(src[1][0],*src[1][1],(1.2,2.2))
    n=len(nodes);A=n;B=n+1;n+=2
    for q in a:br.append((A,q,None,None,None))
    for q in b:br.append((q,B,None,None,None))
    P=np.array([(k[2] if k[2] else (0,0,0)) for k in br],float);Q=np.array([(k[3] if k[3] else (0,0,0)) for k in br],float)
    w=np.array([k[4] or .8 for k in br]);d=Q-P;l=np.linalg.norm(d,axis=1);c=(P+Q)/2;N=len(br)
    M=np.zeros((N,N))
    # Neumann with 3 point sampling
    g=np.array([-.3873,0,.3873]);wt=np.array([5,8,5])/18
    for a1,wa in zip(g,wt):
        for b1,wb in zip(g,wt):
            r=np.linalg.norm((c+a1*d)[:,None]-(c+b1*d)[None],axis=2)
            M+=wa*wb/np.maximum(r,.3)
    M*=d@d.T
    i=l>1e-9;Ls=np.zeros(N);Ls[i]=2*l[i]*(np.log(2*l[i]/w[i])+.5+.2235*w[i]/l[i])
    np.fill_diagonal(M,Ls);M*=1e-7*1e-3 # H, mm
    I=np.zeros((n,N))
    for k,x in enumerate(br):I[x[0],k]=1;I[x[1],k]=-1
    w0=2*np.pi*30e6;Zm=1j*w0*M+np.diag(np.where(l>0,5e-4*np.maximum(l,.1)/w,1e-6))
    KKT=np.zeros((N+n-1,N+n-1),complex);KKT[:N,:N]=Zm;KKT[:N,N:]=-I[:-1].T;KKT[N:,:N]=I[:-1]
    rhs=np.zeros(N+n-1,complex);rhs[N+A]=1
    s=np.linalg.solve(KKT,rhs);V=s[N+A]
    return V.imag/w0*1e9,N
H=0;Bz=-1.6
for nm,x0,hv,gv,sw in(('leg B',6.2,'HV leg B','0V leg B','M- link'),('leg A',39.0,'HV leg A','0V leg A','A link')):
    sh={'H':([hv],H),'G':([gv],H),'S':([sw],Bz)}
    dx,sx=x0+5.45,x0+16.4
    caps=[(('H',(x0+8.85,y),(.8,1.7)),('G',(x0+12.95,y),(.8,1.7)),1.2) for y in(52.9,57.1)]
    # upper switch S pin(x0) .. D pin; lower switch D pin (x0+21.85) .. S pin. Close the lower switch on the board, drive the upper one
    low=[(('S',(x0+21.85,48),(1.2,2.2)),('G',(sx,48),(1.2,2.2)),0.5)]
    L,N=solve(sh,caps+low,x0,(('H',(dx,48)),('S',(x0,48))))
    print(nm,'copper + capacitor loop about %.1f nH (%d branches)'%(L,N))
