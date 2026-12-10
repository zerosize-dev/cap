#!/bin/sh
# print the hot-loop region of the function: from first 'dec %r8'-style fuel init to back-edge
objdump -d --no-show-raw-insn out/lib$1.so | awk '/<s1_index>:/{p=1} p' | cut -c1-100 | awk '/call +[0-9a-f]+ <s1_index\+/{getline; } 1' > /tmp/claude-0/s/841364354675/scratchpad/$1.asm
start=$(grep -n 'sub    \$0x400' /tmp/claude-0/s/841364354675/scratchpad/$1.asm | tail -1 | cut -d: -f1)
tail -n +$start /tmp/claude-0/s/841364354675/scratchpad/$1.asm
