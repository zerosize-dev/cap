#!/bin/bash
# usage: run.sh NAME [files...]
n=$1; shift
for d in ${@:-twitter citm_catalog canada github_events gsoc-2018 apache_builds update-center mesh marine_ik numbers}; do ../tools/rbench out/$n/lib$n.so cap_parse /home/user/cap/bench/data/$d.json 1; done | awk '{n=split($1,a,"/"); sub(".json","",a[n]); printf "%s %s | ", a[n], $2} END{print ""}'
