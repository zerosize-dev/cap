#!/bin/bash
# cmpr.sh file N ref lib... : per round, each lib's GB/s divided by ref's in the same round; prints median ratio (and ref median GB/s)
f=$1; N=$2; shift 2; libs=("$@")
run(){ if [ $1 = sj ]; then taskset -c 2 /tmp/claude-0/s/841364354675/scratchpad/sjb/sjb /home/user/cap/bench/data/$f.json 0.15 | grep icelake | awk '{print $2}'
       else taskset -c 2 /home/user/cap/research/tools/rbench /tmp/claude-0/s/841364354675/scratchpad/cref/lib$1.so fl /home/user/cap/bench/data/$f.json 0.15 | awk '{print $2}'; fi; }
tmp=$(mktemp -d /tmp/claude-0/s/841364354675/scratchpad/cmpr.XXXX)
for i in $(seq $N); do r=$(run ${libs[0]}); echo $r >> $tmp/ref; for l in "${libs[@]:1}"; do v=$(run $l); echo "$v $r" | awk '{print $1/$2}' >> $tmp/$l; done; done
med(){ sort -g $1 | awk '{a[NR]=$1} END{print a[int((NR+1)/2)]}'; }
printf "%s: %s=%s GB/s " $f ${libs[0]} $(med $tmp/ref); for l in "${libs[@]:1}"; do printf "%s=x%.3f " $l $(med $tmp/$l); done; echo; rm -r $tmp
