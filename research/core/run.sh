#!/bin/bash
# usage: run.sh NAME [files...]  -> prints GB/s for the corpus subset
n=$1; shift
for d in ${@:-twitter citm_catalog github_events apache_builds gsoc-2018 update-center twitterescaped}; do ../tools/rbench out/$n/lib$n.so cap_parse /home/user/cap/bench/data/$d.json 1; done | awk '{n=split($1,a,"/"); sub(".json","",a[n]); printf "%s %s | ", a[n], $2} END{print ""}'
