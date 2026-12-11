#!/bin/bash
# il.sh LIB file "a b c" [rounds] [secs]: interleaved sjb vs par (knob from weights; "0 0 0" = default policy)
SJ=/tmp/claude-0/s/841364354675/scratchpad/sjb/sjb
D=/home/user/cap/bench/data
read a b c <<< "$3"; k=0; [ "$a" != "0" ] && k=$(( (1<<30) | a | (b<<8) | (c<<16) ))
for r in $(seq 1 ${4:-4}); do
 s=$($SJ $D/$2.json 1 | awk '{print $2}')
 p=$(/home/user/cap/research/par4/rbpar $1 cap_parse_par $D/$2.json ${5:-1} $k | awk '{print $2, $4}')
 echo "sjb $s GB/s | par $p"
done | awk '{print; s+=$2; split($0,q,"par "); }' 
