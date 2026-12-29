# simple 3D shapes (VRML, 1 unit = 2.54 mm) in footprint coordinates: x right, y down, z away from the board
import math
D='/home/claude/work/r5/HV_Spindle_Local.3dshapes/'
C=dict(black='0.07 0.07 0.08',metal='0.78 0.79 0.8',lead='0.82 0.82 0.78')
class M:
    def __init__(s):s.o=['#VRML V2.0 utf8']
    def mesh(s,col,P,F):
        F=[t for f in F for t in ((f[0],f[1],f[2]),(f[0],f[2],f[3]))];F=F+[f[::-1] for f in F]
        s.o.append('Shape { appearance Appearance { material Material { diffuseColor %s specularColor 0.2 0.2 0.2 shininess 0.3 } }\n geometry IndexedFaceSet { solid FALSE coord Coordinate { point [ %s ] }\n coordIndex [ %s ] } }'%(C[col],', '.join('%.4f %.4f %.4f'%(x/2.54,-y/2.54,z/2.54) for x,y,z in P),' '.join(','.join(map(str,f))+',-1,' for f in F)))
    def box(s,col,x1,y1,z1,x2,y2,z2):
        P=[(x,y,z) for z in(z1,z2) for x,y in((x1,y1),(x2,y1),(x2,y2),(x1,y2))]
        s.mesh(col,P,[(0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)])
    def plate(s,col,x1,y1,z1,x2,y2,z2,cx,cy,r):
        # box with a round screw hole
        h=r+.6
        s.box(col,x1,y1,z1,x2,cy-h,z2)
        if y2-cy-h>.01:s.box(col,x1,cy+h,z1,x2,y2,z2)
        s.box(col,x1,cy-h,z1,cx-h,cy+h,z2);s.box(col,cx+h,cy-h,z1,x2,cy+h,z2)
        n=32;P=[];F=[]
        for k in range(n):
            a=2*math.pi*k/n;c,d=math.cos(a),math.sin(a);q=h/max(abs(c),abs(d))
            for z in(z1,z2):P+=[(cx+r*c,cy+r*d,z),(cx+q*c,cy+q*d,z)]
        for k in range(n):
            a=4*k;b=4*((k+1)%n);F+=[(a,a+1,b+1,b),(a+2,a+3,b+3,b+2),(a,a+2,b+2,b)]
        s.mesh(col,P,F)
    def save(s,n):open(D+n+'.wrl','w').write('\n'.join(s.o)+'\n')
def flat(name,xc,w,y1,y2,t,hy,hr,pitch,lw,z0,metal):
    m=M();zl=z0+t*.45
    m.plate('black',xc-w/2,y1,z0,xc+w/2,y2,z0+t*(.62 if metal else 1),xc,hy,hr)
    if metal:
        m.plate('black',xc-w/2,y1,z0+t*.62,xc+w/2,y1+3.2,z0+t,xc,y1+1.6,.01) if 0 else m.box('black',xc-w/2,y1,z0+t*.62,xc+w/2,y1+3.0,z0+t)
        m.plate('metal',xc-w/2+.8,y1+3.0,z0+t*.62,xc+w/2-.8,y2,z0+t,xc,hy,hr)
    for i in(-1,0,1):
        x=xc+i*pitch;m.box('lead',x-lw/2,-.3,zl-.3,x+lw/2,y1,zl+.3);m.box('lead',x-lw/2,-.3,-2.6,x+lw/2,.3,zl+.3)
    m.save(name)
# 10 mm standoffs: metal face 0.3 mm (pad) above the chassis
flat('TO-247-3_Flat_Under_Board',5.45,15.9,5.08,26.03,5.0,19.86,1.8,5.45,1.2,4.7,True)
flat('TO-220F-3_Flat_Under_Board',2.54,10.2,3.4,19.1,4.5,15.8,1.7,2.54,.8,5.2,True)
m=M();m.box('black',-3.75,-5.15,.15,3.75,5.15,2.5)
for y in(-2.54,2.54):m.box('lead',-5.15,y-2.1,0,-4.3,y+2.1,.25);m.box('lead',-4.4,y-2.1,0,-4.15,y+2.1,1.3);m.box('lead',-4.4,y-2.1,1.1,-3.7,y+2.1,1.35)
for i in range(8):
    y=4.445-1.27*i;m.box('lead',4.3,y-.2,0,5.15,y+.2,.25);m.box('lead',4.15,y-.2,0,4.4,y+.2,1.3);m.box('lead',3.7,y-.2,1.1,4.4,y+.2,1.35)
m.box('lead',-3.0,-4.6,2.5,-2.4,-4.0,2.52)
m.save('TI_SOIC-10W_DVG_10.3x10.3mm')
