# swar track: scalar-SWAR stage 1 (structural indexer) in stock Rul 1.2

Files: `rg.py` (tiny .rls builder), `v0.py` (naive baseline), `v1.py` (tuned, knobs: `scal=0|1 qonly=0|1|2 extract=loop|two|none cm=imm|local`),
`s1check.c` (C reference + checker), `run.sh NAME` (build+check+bench), `hot.sh` (hot-loop asm dump), `search1.py/search2.py` (brute-force of
cheap byte-class tests).  Usage: `python3 v1.py v1 && ./run.sh v1`.  ABI = cap_parse's (`s1_index(src,stack,tape,len)`; positions go to tape[]; returns count).

Semantics (checked by s1check against a byte-at-a-time reference on twitter, citm_catalog, canada, gsoc-2018: all OK):
positions of `{ } [ ] : ,` outside strings, the OPENING quote of every string, and the first byte of every scalar token. Valid JSON only:
detectors use don't-care sets (any byte that cannot occur outside a string in valid JSON may be misclassified); quote/backslash are exact.
Limit: one word per loop iteration, LoopBound 1M => inputs <= 8 MB (a 64B/iter design would reach 64 MB).

## Results (rbench median GB/s, this box ~3.8 GHz effective)
| variant | twitter | citm | canada | gsoc |
|---|---|---|---|---|
| v0 naive (exact eq per char, per-bit loop) | 0.98 | 1.13 | 1.01 | 1.13 |
| **v1 full (struct+quote+scalar starts, loop extract)** | 1.14 | 1.39 | 1.26 | 1.38 |
| v1 no scalar starts | 1.26 | 1.84 | 1.59 | 1.68 |
| v1 full, classification only (count, no stores) | 1.81 | 1.78 | 1.84 | 1.65 |
| v1 no scalars, classification only | 2.23 | 2.31 | 2.33 | 1.93 |
| **v1 quote-only index (opening quotes), loop extract** | 1.97 | 2.42 | 3.00 | 2.14 |
| v1 quote-only, classification only | 2.83 | 3.07 | 3.02 | 2.47 |
| v1 quote-only both quotes, mask only | 2.93 | 3.17 | 3.14 | 2.50 |
| v1 full, "2 unconditional stores + loop" extract | 0.93 | 0.94 | 0.83 | 0.91 (worse: spills) |
| v1 constants as prologue LocalGet ("cm=local") | 1.23 | 1.28 | 1.28 | 1.14 (worse than imm) |

Take-away: full stage 1 is ~1.1-1.4 GB/s per core, NOT 3.  Mask-only for quotes reaches ~3 GB/s.  Cost is linear in the number of
byte-class tests; extraction (bit-by-bit loop) adds ~40%; scalar-start logic ~15%.  A quote(+backslash)-only index is the only form
that approaches the 3 GB/s target (2-3 GB/s with extraction); then stage 2 must find structurals itself between strings.

## Tricks that worked (all exact on valid JSON)
- L = w & 0x7f..; quote exact: `((L^0x22..)+0x7f..)|w` (hibit clear = match). Non-ASCII bytes must be excluded via `|w` (0xA2, 0xDC occur in UTF-8).
- 5 structurals in 2 ops: `(w & 0x1f..) + 0x66..` hibit set iff low-5-bits >= 26 (matches `: [ ] { }`; no valid outside-string byte collides). Comma: `0x80.. - ((w&0x4f..)^0x0c..)`. (found by search1/2.py; `x|0x20` also works but costs one op more.)
- non-whitespace in 1 op after L: `L + 0x5f..` (byte >= 0x21). Scalar lanes = `(nonws & nonquote) ^ S`.
- prefix-xor in lane domain (hibit per byte): `p^=p<<8; p^=p<<16; p^=p<<32` then `^carry`, new carry = `sar(P,63)`; result mask `((X|Q) & (P ^ nonquote)) & H` (simdjson string-tail trick, no NOTs).
- Backslash handling: cheap superset test `((L^0x5c..)+0x7f.. & H) != H` (or esc carry) gates an out-of-line byte loop; fast path never touches it (1-16% of words in the corpus have a backslash).
- Extraction without tzcnt: `iso = r & -r; idx = ((iso>>7) * 0x0001020304050607) >> 56; r ^= iso`.  (popcount of lanes: `((r>>7)*0x0101..)>>56`.)
- Per-word byte-lane domain beat the simdjson 64-bit-mask domain on paper: packing 8 lane masks (and, shift, or per word, +18-op 8x8 transpose per class) costs more than the lane-domain prefix-xor (~9 ops/word). I did not build the 64B-mask variant (estimated >=45 ops/word); recorded as untested.

## Rul AOT codegen lessons (objdump -d of the .so; see hot.sh)
1. Every ConstI64 that does not fit imm32 is re-materialised at EVERY use: `movabs $0x7f7f..,%r11; and %r11,%rax` (2 instrs, 10 bytes). A v1 word is ~95 x86 instrs for ~37 IR ops.
2. Two-address lowering adds a `mov %src,%rax` whenever the source stays live.  Mask->i64 `Cast` = `cmp; sete; movzbl` (3 instrs). Avoid Cast of masks in hot code.
3. Locals: the 7 highest-scoring locals (score = uses * 2^loopdepth; 5 if the function contains any Call/barrier) are pinned to GPRs, the rest live on the stack.  Only ~10 GPRs exist, so pinned locals + loop fuel (one GPR, `dec`+`test`/iter) leave 2-3 for temporaries; everything else spills (`mov %rax,-0x28(%rbp); mov -0x28(%rbp),%rax` store-forward pairs).  => keep the number of locals tiny (<=4), keep temporaries short-lived.
4. Loop carried state: LocalSet/LocalGet pinned works fine.  Values defined before a loop and used in it get long live ranges -> turned into spills when registers are scarce ("constants as prologue LocalGet" was SLOWER: 1.2 vs 1.8 GB/s).
5. `Loop proof=LoopBound` makes the AOT keep its own fuel counter (no manual budget needed); one loop of 1M iterations covers 64 MB at 64 B/iter.
6. RegionLoad = `cmp 0x8(%r15),idx; jae; mov 0(%r15),%r11; mov (%r11,idx,8),dst` (bounds check + base reload each time, 4 instrs); RegionStore similar.
7. Cold paths placed inline inside the loop body (If without Else) are just jumped over; they cost no hot instructions but do force the values live across them into spill slots.
8. Each C-ABI call wraps the function with 2 mmap syscalls (arena + stack) and munmap/mprotect on exit: fixed per-call overhead (visible only on small inputs).
9. Branch-free "2 unconditional stores then loop" extraction needs more live values and spilled badly (0.9 GB/s vs 1.2): simple `while(r) {iso...}` loop is best under this allocator.
10. Min/Max are f64-only (no i64 min); `Cast` mask->i64 is the only compare-to-int route.
11. f64 columns/AVX2 are unusable for byte work (no bitwise ops, kernels are reduction shaped); not pursued.

## Ideas not done
- 2-4 words per iteration with SSA-carried state to amortise loop/bounds/fuel overhead (~9 instrs/word) and drop cc/scp locals.
- Skip fast paths (all-whitespace word outside strings; no-quote word inside string) with a branch.
- Output positions as bitmap instead of position list (stage 2 does tzcnt-equivalent).
