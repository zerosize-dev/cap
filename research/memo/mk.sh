#!/bin/bash
n=$1; shift
mkdir -p out/$n
python3 gen_memo.py out/$n.rls "$@" && ../tools/build.sh out/$n $n out/$n.rls 2>&1 | grep -v "LINK OK" | cut -c1-200
