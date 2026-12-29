cd /home/claude/work/r5; mountpoint -q /opt/dv/r5 || { mkdir -p /opt/dv/r5; mount --bind /home/claude/work/r5 /opt/dv/r5; }
KICAD_SYMBOLS=/opt/dv/opt/sym/usr/share/kicad/symbols python3 repo/scripts/build_sch_rev5.py || exit 1
for b in brake driver; do p=/r5/repo/rev5/${b}_board/${b}_board
chroot /opt/dv bash -c "cd /tmp; kicad-cli sch erc --severity-all --format json -o /r5/$b.erc.json $p.kicad_sch; kicad-cli sch export netlist -o /r5/$b.net $p.kicad_sch; kicad-cli sch export pdf -o /r5/$b.pdf $p.kicad_sch" 2>&1 | grep -iv "debug\|adding dupl" | tail -4
pdftoppm -r 110 -png $b.pdf $b; done
python3 - <<'P'
import json,collections
for b in('brake','driver'):
    d=json.load(open(b+'.erc.json'));v=[x for s in d['sheets'] for x in s['violations']]
    print(b,collections.Counter((x['severity'],x['type']) for x in v))
    seen=set()
    for x in v:
        if x['type'] in('footprint_link_issues','lib_symbol_issues','lib_symbol_mismatch'):continue
        k=(x['type'],x['items'][0]['description'][:110])
        if k not in seen and len(seen)<25: seen.add(k);print('  ',x['type'],'|',' / '.join(i['description'][:80] for i in x['items']))
P
ls *.png
