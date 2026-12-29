cd /home/claude/work/r5/lay; cp ../repo/rev5/driver_board/driver_board.kicad_sch v/; cp ../repo/rev5/driver_board/sym-lib-table v/
(echo '(fp_lib_table (version 7)'; for l in Resistor_SMD Capacitor_SMD Capacitor_THT Diode_SMD LED_SMD MountingHole TerminalBlock_Phoenix Connector_JST Package_SO Package_DIP; do echo "(lib (name \"$l\")(type \"KiCad\")(uri \"/opt/sym/usr/share/kicad/footprints/$l.pretty\")(options \"\")(descr \"\"))"; done; echo ' (lib (name "HV_Spindle_Local")(type "KiCad")(uri "/r5/repo/HV_Spindle_Local.pretty")(options "")(descr "")))') > v/fp-lib-table
chroot /opt/dv bash -c "cd /r5/lay/v; kicad-cli pcb drc --refill-zones --save-board --schematic-parity --severity-all --format json -o /r5/lay/drc.json driver_board.kicad_pcb" 2>&1 | tail -2
python3 - <<'P'
import json,collections
d=json.load(open('/home/claude/work/r5/lay/drc.json'))
for k in('violations','unconnected_items','schematic_parity'):
    c=collections.Counter((v['severity'],v['type']) for v in d[k]);print(k,len(d[k]),dict(c))
    n=collections.Counter()
    for v in d[k]:
        if v['type'] in('lib_footprint_issues','silk_overlap','silk_over_copper','silk_edge_clearance') and n[v['type']]>=3:continue
        n[v['type']]+=1
        if n[v['type']]<=12:print('  ',v['type'],'|',v['description'][-70:],'|',' / '.join('%s @%.1f,%.1f'%(i['description'][:60],i['pos']['x'],i['pos']['y']) for i in v['items']))
P
