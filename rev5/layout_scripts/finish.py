import sys,json,os,math;sys.path[:0]=['/r5/lay']
import pcbnew
from pcbnew import VECTOR2I,FromMM as mm
from plan import *
F='/r5/lay/v/driver_board'
J=json.load(open('/r5/repo/rev5/driver_board/driver_board.kicad_pro'))
J.setdefault('board',{}).setdefault('design_settings',{}).setdefault('rules',{})
J['board']['design_settings']['rules'].update(min_clearance=0.2,min_track_width=0.3,min_via_diameter=0.6,min_through_hole_diameter=0.3,min_via_annular_width=0.15,min_copper_edge_clearance=0.5,min_hole_clearance=0.25,min_hole_to_hole=0.45,min_text_height=0.8,min_text_thickness=0.12,min_silk_clearance=0.0,min_resolved_spokes=1)
base=dict(J['net_settings']['classes'][0]) if J.get('net_settings',{}).get('classes') else dict(name='Default',bus_width=12,diff_pair_gap=.25,diff_pair_via_gap=.25,diff_pair_width=.2,line_style=0,microvia_diameter=.3,microvia_drill=.1,schematic_color='rgba(0, 0, 0, 0.000)',wire_width=6)
base.update(clearance=0.2,track_width=0.3,via_diameter=0.7,via_drill=0.3)
def cl(n,pr,w,col):
    d=dict(base);d.update(name=n,priority=pr,clearance=0.2,track_width=w,via_diameter=0.8,via_drill=0.4,pcb_color=col,schematic_color=col);return d
CL=[('LOGIC',.3,'30, 130, 220'),('PWR_LV',.5,'120, 120, 120'),('FLOAT_A',.6,'240, 140, 0'),('FLOAT_B',.6,'200, 160, 0'),('HV',3.0,'220, 40, 40'),('HV_IN',3.0,'160, 0, 80'),('SN1',2.4,'90, 90, 0'),('SN2',2.4,'90, 60, 0'),('OV_1',.4,'0, 150, 120'),('OV_2',.4,'0, 130, 120'),('BL_1',.3,'0, 110, 120'),('BL_2',.3,'0, 100, 120'),('BL_3',.3,'0, 90, 120'),('NCP',.3,'90, 90, 90')]
J.setdefault('net_settings',{});J['net_settings']['classes']=[base]+[cl(n,i+1,w,'rgb(%s)'%c) for i,(n,w,c) in enumerate(CL)]
nc=lambda d:{'LV':'PWR_LV','FA':'FLOAT_A','FB':'FLOAT_B'}.get(d,d.strip('/'))
b=pcbnew.LoadBoard(F+'.kicad_pcb')
names=[str(x) for x in b.GetNetsByName().keys() if str(x)]
J['net_settings']['netclass_assignments']={n:[nc(dom(n))] for n in names}
J['net_settings']['netclass_patterns']=[]
J['board']['design_settings']['track_widths']=[0.0,.3,.4,.5,.6,.8,2.4];J['board']['design_settings']['via_dimensions']=[{'diameter':0,'drill':0},{'diameter':.7,'drill':.3},{'diameter':.8,'drill':.4}]
soft=' || '.join("(A.NetClass == '%s' && B.NetClass == '%s')"%tuple(nc(x) for x in sorted(s)) for s in sorted(SOFT,key=sorted))
open(F+'.kicad_dru','w').write('''(version 1)
# Rev 5 voltage gaps. Later rules win over earlier ones.
(rule "different power voltages"
  (constraint clearance (min 0.8mm))
  (condition "A.NetClass != B.NetClass"))
(rule "small voltage between them"
  (constraint clearance (min 0.5mm))
  (condition "%s"))
(rule "unused power pins"
  (constraint clearance (min 0.5mm))
  (condition "A.NetClass == 'NCP' || B.NetClass == 'NCP'"))
(rule "pins of D20"
  (constraint clearance (min 0.5mm))
  (condition "A.memberOfFootprint('D20') && B.memberOfFootprint('D20')"))
(rule "isolation: FPGA side to power side 8 mm"
  (constraint clearance (min 8.0mm))
  (condition "A.NetClass == 'LOGIC' && B.NetClass != 'LOGIC'"))
'''%soft)
json.dump(J,open(F+'.kicad_pro','w'),indent=2);b=pcbnew.LoadBoard(F+'.kicad_pcb')
tb=b.GetTitleBlock();tb.SetTitle('HV H-Bridge Spindle Driver, motor driver board');tb.SetRevision('5.0');tb.SetDate('2026-12-29');tb.SetComment(0,'2 layers, 1.6 mm FR4, 1 oz copper');b.SetTitleBlock(tb)
net=lambda n:b.FindNet(n);L={'F':pcbnew.F_Cu,'B':pcbnew.B_Cu,0:pcbnew.F_Cu,1:pcbnew.B_Cu}
V=lambda x,y:VECTOR2I(mm(round(x,3)),mm(round(y,3)))
def trk(n,l,w,p,q):
    t=pcbnew.PCB_TRACK(b);t.SetStart(V(*p));t.SetEnd(V(*q));t.SetWidth(mm(w));t.SetLayer(L[l]);t.SetNet(net(n));b.Add(t)
def via(n,x,y,d,h):
    v=pcbnew.PCB_VIA(b);v.SetPosition(V(x,y));v.SetWidth(mm(d));v.SetDrill(mm(h));v.SetNet(net(n));b.Add(v)
for n,l,w,pt in T:
    for a,c in zip(pt,pt[1:]):trk(n,l,w,a,c)
for n,x,y in VS+BIG:via(n,x,y,.8,.4)
for ln in open('/r5/lay/route.out'):
    k=ln.split()
    if k[0]=='T':trk(k[1].replace('~',' '),int(k[2]),float(k[3]),(float(k[4]),float(k[5])),(float(k[6]),float(k[7])))
    else:via(k[1].replace('~',' '),*map(float,k[2:6]))
def poly(z,p):
    o=z.Outline();o.NewOutline()
    for x,y in p:o.Append(mm(x),mm(y))
for nm,n,l,pr,p in Z:
    z=pcbnew.ZONE(b);z.SetLayer(L[l]);z.SetNet(net(n));poly(z,p);z.SetAssignedPriority(pr);z.SetZoneName(nm)
    z.SetLocalClearance(mm(.25));z.SetMinThickness(mm(.25));z.SetPadConnection(pcbnew.ZONE_CONNECTION_FULL if pr>0 else pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefGap(mm(.3));z.SetThermalReliefSpokeWidth(mm(.5));z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS);b.Add(z)
AH=[(x+5.45,67.86) for x in(6.2,22.6,39.0,55.4)]+[(31.4,80.54)]
for i,(x,y) in enumerate(HOLES+AH):
    z=pcbnew.ZONE(b);z.SetIsRuleArea(True);ls=pcbnew.LSET();ls.AddLayer(pcbnew.F_Cu);ls.AddLayer(pcbnew.B_Cu);z.SetLayerSet(ls)
    r0=4.6 if i<4 else 4.5;p=[(x+r0*math.cos(a*math.pi/12),y+r0*math.sin(a*math.pi/12)) for a in range(24)];poly(z,[(min(W_-.1,max(.1,u)),min(H_-.1,max(.1,w))) for u,w in p])
    z.SetDoNotAllowTracks(True);z.SetDoNotAllowVias(True);z.SetDoNotAllowPads(False);z.SetDoNotAllowFootprints(False)
    z.SetDoNotAllowZoneFills(True) if hasattr(z,'SetDoNotAllowZoneFills') else z.SetDoNotAllowCopperPour(True);z.SetZoneName('screw head H%d'%(i+1) if i<4 else 'screwdriver hole %d'%(i-3));b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
exec(open('/r5/lay/dress.py').read())
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(F+'.kicad_pcb',b);json.dump(J,open(F+'.kicad_pro','w'),indent=2);print('saved',len(b.GetTracks()),'tracks/vias')
