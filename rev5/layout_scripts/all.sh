cd /home/claude/work/r5/lay
(chroot /opt/dv python3 /r5/lay/build.py; chroot /opt/dv python3 /r5/lay/mkroute.py) 2>&1 | grep -v -i "debug\|^\['unc"
timeout 400 ./route route.in > route.out 2> route.err; tail -4 route.err
chroot /opt/dv python3 /r5/lay/finish.py 2>&1 | grep -v -i debug; ./drc.sh
