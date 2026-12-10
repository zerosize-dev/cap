# research/core: string/structure-path speedups for cap_parse

Deliverable: `cap_core.rls` (= `v7.rls`, produced by `python3 gen_core.py OUT.rls` from `base.rls`
= copy of src/cap.rls). Same exports/ABI. Number path (funcs 3,7,8,11) untouched.
Replaced: func 12 (cap::parse, fully rewritten with inlined ws/string/key/escape paths), func 4 (utf8_run).
Added: `data seg 3` (escape class table). If another track adds data segs, renumber ESC_SEG in gen_core.py.

## Results (rbench median GB/s, 1 s, single core)
| file | base | cap_core | x |
|---|---|---|---|
| twitter | 0.754 | 1.321 | 1.75 |
| citm_catalog | 0.934 | 1.109 | 1.19 |
| github_events | 1.002 | 1.500 | 1.50 |
| apache_builds | 0.732 | 1.248 | 1.70 |
| gsoc-2018 | 1.641 | 2.428 | 1.48 |
| update-center | 0.908 | 1.375 | 1.51 |
| twitterescaped | 0.707 | 1.456 | 2.06 |
citm is ~50% number code (func 11/eisel), owned by the numbers track.

## Change log (GB/s, twitter / citm / github / apache / gsoc / update-center / escaped)
- base: 0.756 / 0.932 / 0.988 / 0.734 / 1.639 / 0.909 / 0.703
- v1 inline ws+string scan+key into parse (no calls on hot path), packed 1-word stack frame
  (cnt | kind<<25 | open_tape_idx<<28; start record written at close), `lim=pos+900000` replaces
  the `bud` counter: 0.891 / 1.030 / 1.303 / 0.987 / 2.236 / 1.382 / 0.858
- v2 drop live r_cap const, alias locals (sp/wp, esc=c) to keep 6 pinned regs on hot locals: 0.928 / 1.040 / 1.372 / 1.009 / 2.236 / 1.383 / 0.876
- v3 12-op SWAR classify, minimal live ranges: 0.916 / 1.024 / 1.352 / 0.996 / 2.181 / 1.303 / 0.842 (slightly worse; kept for later code)
- v4 single-space fast path before the SWAR whitespace skip: 1.018 / 1.109 / 1.503 / 1.238 / 2.299 / 1.326 / 0.827
- v5 new utf8_run with two-3-byte-sequence SWAR path (CJK): 1.311 / 1.098 / 1.505 / 1.219 / 2.348 / 1.296 / 0.823
- v6 inline escapes (ConstDataLoad class table + SWAR 4-hex check): 1.301 / 1.109 / 1.478 / 1.250 / 2.486 / 1.315 / 0.939
- v7 \uXXXX burst loop + fuel guard fix: 1.320 / 1.102 / 1.454 / 1.252 / 2.401 / 1.351 / 1.414
  (final re-measure: table above)

## Asm / instruction evidence
- callgrind: twitter parse+utf8 11.05M instrs (v2) -> 6.49M parse (v4) with utf8 reduced by v5; original utf8_run was 35% of twitter instrs.
- String scan: 12 SWAR ops/word, unrolled 4 words/iteration, quote located by iso=spf&-spf, multiply-extract; ~35-45 instrs per 8 bytes.
- Hot path has no Call in the common case, so pinned locals sit in RBX/R12/R13/R8/R9/R10 (objdump of out/v7.parse.dis via dis.sh).
- Remaining cost: per-token byte_at (~15 instrs: RegionLoad bounds check + variable shift), some spills around the dispatch chain.

## Negative / neutral results
- Leaf variant (calls stubbed out, v3leaf) vs non-leaf: update-center 1.300 vs 1.296, gsoc 2.223 vs 2.153. A leaf split is not worth it.
- Unroll sweep (gsoc/update-center/twitter GB/s): u1 1.792/1.085/0.854; u2 2.006/1.252/0.898; u4 2.155/1.309/0.914; u6 2.239/1.337/0.915; u8 2.210/1.342/0.905; u12 2.251/1.330/0.912. Plateau at 4-6; default 4.
- v3 (fewer classify ops) did not help by itself; IPC is ~4-5 so instruction count is only a rough proxy (v4 won by branch behavior, not instruction count).
- Not done / not measured: BrTable dispatch, RegionIndexInBounds / ConstDataInBounds proofs (proof syntax:
  `proof <k> rule=region_index_in_bounds target=<slot> lo=0 hi=<hi> witness=0`), 4-byte UTF-8 SWAR path, newline+indent ws path tuning.

## Pitfalls found
- Every Loop has 1M fuel (trap, exit 70). Long strings/escapes need guards: GUARD=900000 bytes then fall back to the budgeted func 6.
  A 1.8M guard failed on out/big/esc.json (3M escapes) and escu.json; fixed in v7.
- SSA values cannot escape scopes (ScopedValueEscaped); SSA temps live across a Call are spilled; data seg ids must be dense.
- Start records are written at close, so tapes for FAILED parses differ from base (only the result code is compared there; successful parses are bit-identical).

## Correctness
`./chk.sh v7` (cmp.c loads both .so files, compares result and tape words up to the result): files=17350 (bench corpus, jsontestsuite,
genfuzz/genfuzz2 fuzz1-3 random/mutated/string/UTF-8/escape/ws docs, out/big adversarial) ok_parse=8380 err_cases=8970 mismatches=0.
Adversarial big files (3M escapes, 1.5M é, 6M newlines, 15MB ascii, depth 1024/1025): 0 mismatches.

## Files
gen_core.py + rb.py (generator/SSA builder), base.rls (input), v1..v7.rls (variants), cmp.c, chk.sh, run.sh, ic.sh, dis.sh, hot.py, blocks.py, genfuzz*.py.
