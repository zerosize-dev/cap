#!/bin/bash
# mk.sh NAME [gen opts...]  -> out/NAME.rls + out/NAME/libNAME.so
n=$1; shift
python3 gen_shapes.py out/$n.rls "$@" && ../tools/build.sh out/$n $n out/$n.rls 2>&1 | grep -iv "^\[RUL" ; true
