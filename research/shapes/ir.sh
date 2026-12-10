#!/bin/bash
# ir.sh NAME [files] -> total instructions per byte (callgrind) for each file
n=$1; shift
for f in ${@:-twitter citm_catalog canada github_events gsoc-2018 apache_builds update-center mesh marine_ik numbers}; do
 valgrind --tool=callgrind --callgrind-out-file=/tmp/cgir.$$ ./once out/$n/lib$n.so /home/user/cap/bench/data/$f.json >/dev/null 2>&1
 ir=$(grep -E "^(summary|totals):" /tmp/cgir.$$ | head -1 | awk '{print $2}')
 sz=$(stat -L -c %s /home/user/cap/bench/data/$f.json)
 printf "%s %.2f | " $f $(echo "$ir $sz" | awk '{print $1/$2}')
done; echo
