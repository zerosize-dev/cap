#!/bin/bash
# tl.sh "opts" file "a b c" : prof build + timeline
python3 mkpar3.py out/pp.rls prof=1 $1 && ../tools/build.sh out pp out/pp.rls >/dev/null || exit 1
read a b c <<< "$3"; k=0; [ "$a" != "0" ] && k=$(( (1<<30) | a | (b<<8) | (c<<16) ))
T=400 ./rbpar out/libpp.so cap_parse_par /home/user/cap/bench/data/$2.json 0.3 $k | awk '{printf "%s %s | ", $1,$2} END{print ""}' | sed 's/ | /\n/g' | paste - - - - - -
