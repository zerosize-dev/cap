#!/bin/bash
# usage: run.sh NAME [files...]
n=$1; shift
for d in ${@:-twitter citm_catalog github_events apache_builds update-center gsoc-2018 mesh.pretty tree-pretty instruments}; do ../tools/rbench out/$n/lib$n.so cap_parse /home/user/cap/bench/data/$d.json 1; done | awk '{n=split($1,a,"/"); sub(".json","",a[n]); printf "%s %s | ", a[n], $2} END{print ""}'
