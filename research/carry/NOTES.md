# research/carry: multiplication and carries as parallel-prefix hardware (stock Rul 1.2)

Sources here: `ident.c` (exhaustive identity checker), `search_cls.c` `sub.c` `two_bit.c` `cover.c` (class-test searches),
`multiint.c` (identity D checker), `rg.py`+`v1.py` (copy of swar stage-1 builder with new knobs `par=xor|mul|mulc`, `extract=scat8`),
`mi.py` + `mi_ref.c` (multi-int decode kernel + checker), `s1check.c`, `run.sh`, `stats.py`.
Numbers: rbench median GB/s, 1 s, single core, same box as the other tracks (~3.8 GHz effective).

## Verdict (short)
All identities below are exact (exhaustively checked) and a few are neat, but none moves end-to-end speed in a way that matters:
the Rul emitter (2.5-3.3 x86 instrs per node, constants rematerialised, ~10 GPRs) makes every extra node cost the same
whether it is "a free multiply" or not.  The only measurable win is in the stage-1 indexer: parity-by-multiply with the carry
folded into the multiply operand ("mulc") gives +1..+7 % over the swar v1 baseline (still ~1.15-1.5 GB/s, nowhere near
the main parser's regime).  The production parser (research/core, token-at-a-time) has no prefix-parity / depth / rank
work to replace, so nothing was merged into cap_core.rls.

## Identities (all verified by `ident.c` / `multiint.c`; K = 0x0101..01, H = 0x8080..80)
A. **In-string parity by one multiply.**  q = hibit quote flags (garbage in low 7 bits allowed).  t = ((q & H) >> 7) * K has lane i = #quotes in lanes 0..i
   (<= 8, no inter-lane carry, so the product is exactly the lane-wise prefix sum).  Inclusive in-string mask = (t << 7) ^ carryMask, & H.
   Variant **mulc**: fold the cross-word parity c in {0,1} into lane 0 *before* the multiply: t = (((q&H)>>7) + c) * K (lane <= 9);
   mask = t << 7, next c = (t >> 56) & 1.  No sar/xor chain; replaces 3 shl + 3 xor + xor + sar (8 ops) by shr, and, add, mul, shl, shr, and (7 ops,
   but 1 mul instead of a 6-long dependent chain).  Checked: all 256 flag patterns x 2 carries, random garbage low bits, chained words (`ident A`).
B. **Bracket depth per lane.**  lane = 1 + d (d = +1 '{[', -1 '}]', 0 else) in {0,1,2}.  w*K - 0x0807060504030201 has lane i = depth after lane i
   (+8 bias: `w*K + 8K - T` -> 0..16, no borrow).  Underflow test (depth never < -c inside the word): `(((P|H) - (8-c)*K) & H) == H`.
   Checked over all 3^8 lane combos, c = 0..7.  Absolute depth = word base depth (scalar) + lane.  Cost ~ 6 ops + classification of 4 bracket bytes.
   Assessment: gives max-depth/underflow checks word-parallel, but close->open matching still needs a per-depth array (the stack) and
   kind checking ({ vs ]) needs per-bracket compare; the end-index backpatch is a scatter by depth = exactly what the existing stack does.  No saving found.
C. **Counts, ranks, first/last lane by multiply.**  popcount of 0/1 lanes `(f*K)>>56`; of hibit lanes `((x>>7)*K)>>56`; lane rank = lane of f*K;
   first set lane `((iso>>7)*0x0001020304050607)>>56`, iso = x & -x; **last** set lane: s = x|x>>8|x>>16|x>>32 (hibit domain), last = s & ~(s>>8), same multiply.
   All 256 masks checked.  (First/last lane via multiply is what swar already used; "last" is new but not needed by the parser.)
D. **Several short integers per word.**  For an aligned word: L = w&M7; nd = (((L^0x30K)+0x76K)|w)&H (hibit set iff not a digit; exact for all 256 byte values);
   D = (nd^H)>>7; dd = L & (D*0x0f); a = dd*0x0a01 (lane i = dd_i + 10 dd_{i-1}, <= 99, one multiply = convolution);
   Gp = D & (D>>8); ag = a & (Gp*0xff); split even/odd bytes into 16-bit lanes (E16 = 0x00ff00ff00ff00ff):
   vE = (a&E16) + ((ag&E16)<<16)*100, vO = ((a>>8)&E16) + (((ag>>8)&E16)<<16)*100 -> lane value at every run-end lane is the 1-4 digit value.
   The gate Gp is needed: plain convolution by (1,10,100,1000) is wrong across a separator ("5,12" would give 5*1000).  Overlong (>=5 digit) runs flagged by
   D & D>>8 & D>>16 & D>>24 & D>>32.  Run-end lanes End = D & ~(D>>8); sum of ends = ((sE+sO)*0x0001000100010001)>>48.
   Checked: 256 digit patterns x 4000 random digit/non-digit (any byte) fills, run-end values exact, overlong flag exact (`multiint`).
   Straddling runs (word boundary) need a carry state (value, length): not implemented.
E. **Several class tests in one add.**  Exhaustive search (`search_cls.c`, `sub.c`, `cover.c`) over lane-safe 2-op (x&m)+a, (x^k)+a, (x|k)+a, a-(x&m), a-(x^k), a-(x|k)
   and 3-op forms with a second mask/xor, using the valid-JSON don't-care set (outside strings only whitespace, quote, digits, + - . e E, letters of true/false/null may occur):
   - 5 structurals `: [ ] { }` in 2 ops: (x & 0x1e) + 0x66 (also 0x1f/0x66; known from swar).
   - all 6 incl. ',' in one add: **impossible** (0 hits in 2- and 3-op families).
   - 6 structurals as two bits of one add (bit 7 for the five, bit j<7 for the comma, so the comma costs `shl, or` instead of the 3-op test): **0 hits**;
     best cover of 6 classes by any two result bits of one add is 5.  So the comma needs its own test (3 ops).
F. **Branch-free position list with ranks.**  Exclusive rank lanes Pex = f01*K - f01; for each of the 8 lanes unconditionally store (base+i) to tape[n + Pex_i]
   (unflagged lanes write the next free slot, overwritten later by the next flagged lane in ascending order; the last garbage lands past the count); n += (f01*K)>>56.  Exact (twitter, canada checked).
   Measured below: much slower.

## Measurements
Stage-1 indexer (swar v1: struct + quote + scalar starts, loop extraction), 4 runs, rbench GB/s (twitter / citm / canada / gsoc):
| variant | twitter | citm | canada | gsoc |
|---|---|---|---|---|
| x0 baseline (xor prefix) | 1.136-1.142 | 1.378-1.419 | 1.214-1.235 | 1.373-1.388 |
| x1 par=mul (A, carry via sar/xor) | 1.142 | 1.384 | 1.217 | 1.384 |
| **x2 par=mulc (A, carry in operand)** | 1.142-1.160 | 1.478-1.512 | 1.249-1.313 | 1.355-1.490 |
| s8 extract=scat8 (F) + mulc | 0.840 | 0.866 | 0.846 | 0.833 |
mask-only (no extraction) variants: n0 xor 1.73/1.74/1.75/1.61, n1 mul 1.70/1.84/1.81/1.59, n2 mulc 1.78/1.88/1.87/1.67.
quote-only (qonly=1): xor 2.07/2.45/3.02/2.13, mulc 1.94/2.55/2.93/2.15 (no gain: parity is a small part there).
All counts identical to the reference (s1check OK on twitter, citm, canada, gsoc for x0/x1/x2/s8).
=> A/mulc: +1..+7 % on a stage that is itself 3x slower than the token-at-a-time parser.  F: -26 %: 8 unconditional stores (~12 instrs each) cost more
than the iso/mul loop at ~0.7-1.2 tokens/word; break-even would be ~5 tokens/word.

Multi-int decode kernel (D, aligned words, independent per word, no straddle, no tape writes; `mi.py`, verified by `mi_ref` on twitter, canada, mesh, marine_ik, numbers):
| kernel | twitter | canada | mesh | marine_ik | numbers |
|---|---|---|---|---|---|
| mi_none (load+add, loop floor) | 17.0 | 14.3 | 17.3 | 13.7 | 11.5 |
| mi_word (D) | 1.71 | 1.57 | 1.61 | 1.46 | 1.44 |
| mi_byte (per-byte state machine, same semantics) | 1.34 | 1.52 | 1.44 | 1.25 | 1.43 |
D costs ~55 nodes/word and runs at only ~1.5 GB/s *before* straddle handling, extraction and tape writes, i.e. ~ the same as a naive byte loop, because the emitter turns every
mul/shift into ~3 instructions.  And the target is small: short ints (<=4 digits) exist in meaningful numbers only in marine_ik (130k) and mesh (37k);
canada/numbers.json have none (111k/10k floats with 12-18 digit mantissas -> flagged overlong), citm ints are long ids.  Float mantissa digit runs are beyond the 4-digit design.
Not integrated: even a perfect integration is bounded by the number track's finding that conversion is only 3-18 % of the number path and scan/dispatch >80 %.

## Negative / neutral results (summary)
- B (depth by multiply): exact, but no cheaper than the existing sp counter + stack for matching/backpatch/kind check.
- E: no single-add 6-structural classifier exists; comma stays a 3-op test.
- F (rank scatter): -26 % vs loop extraction.
- D: exact, ~= byte loop speed in Rul.
- A (mulc): only positive result, +1..+7 % in stage-1; irrelevant to cap_core (no prefix parity there).  Recommended only if a stage-1 design is revived.
