# research/dfa: lookup tables instead of arithmetic -- verdict: NO WIN

Hypothesis: ConstDataLoad is ~free (survey B.6), SWAR constants cost movabs, so table automata that eat
>1 byte per step should beat SWAR / compare chains.  Tested at microbenchmark level and integrated into
a copy of research/core/cap_core.rls (v7, via gen_dfa.py = gen_core.py + options).  All variants are
bit-identical to base on 17341 files (bench, jsontestsuite, fuzz1-3, synthetic CJK): `./cmp ... mismatches=0`.
Result: every table variant is equal or slower than v7; best case within noise (+-3% VM noise).

## Facts about tables in Rul
- Data segs: Section 5a max 8 MiB total; verified a 64 KiB u8 seg and 256 KiB u8 seg build fine (ConstData=76 KB in out/*).
- ConstDataLoad u8 needs `Cast` before any arithmetic; the u8 lane can not be OR-ed directly.
- `const_data_in_bounds` proof only with `BitAnd(x, C)` index (C<hi) -> every index needs `&0xffff` / `&255`.
  i64 loads at `h<<3` cannot be proven (verifier rejects; hi must be <= len-7 and index form unsupported) -> checked.
- Proof/data-seg numbering: node proofs (1..N) must precede; `data seg`/`br_table` lines append proofs after them
  (gen_dfa.py inserts `proof 52/53` after `proof 51`, data segs dense 4,5).
- Max index width in practice: 16 bits (64 KiB). 24-bit tables (16 MiB) exceed the 8 MiB limit; 22 bits (4 MiB) would
  thrash L1/L2 (every miss ~14+ cycles) and cover only 2.75 bytes.

## Microbenchmarks (mb/gen.py, mb/mbf.c; whole file, one pass over 8-byte words, ns/word, twitter.json)
| kernel | ns/word | note |
|---|---|---|
| load_only (acc += w) | 0.48 | loop + load floor |
| swar3 (quote/backslash/ctrl: 10 ops, 7 movabs) | 1.80 | classifier ~1.32 over floor |
| tab16c (4 x (shr,and 0xffff,u8 lookup,Cast), 3 OR) 64 KiB table | 1.55 | classifier ~1.07; only 0.25 ns/word (-14% of the SWAR classifier) |
| tab8 (8 byte lookups) | 3.14 | per-byte tables lose |
| tab16sum | 1.53 | same |
| hash12 / hash16 (w*K>>(64-b), i64 table, xor; no compare/branch) | 1.22 / 1.35 | hash+probe alone already ~0.75-0.9 over floor, and needs a hit rate that string words (random text) do not have |
| dfa8 (state<<8 | byte, one dependent lookup per byte) | 17.0 | 0.47 GB/s: dependent load chain ~5 cycles/byte |
| dfa16 (state<<16 | 2 bytes, 256 KiB table) | 9.2 | 0.87 GB/s; still < the whole parser (1.3 GB/s) |
canada.json same ordering (swar3 2.19, tab16c 1.52, load 0.57).
=> A DFA (Hoehrmann / lexer automaton) is latency-bound by state->index->load: dead, even at 2 bytes per step.
=> Stateless 16-bit classification is only ~14% cheaper than the SWAR test in isolation.

## Integrated variants (rbench GB/s, 1 s, vs v7 re-measured alongside; VM noise +-3%)
twitter / citm / github / gsoc / update-center / twitterescaped / canada
- v7 (core, SWAR)       1.30-1.33 / 1.10-1.12 / 1.47-1.55 / 2.43-2.56 / 1.33-1.38 / 1.38-1.42 / 0.47-0.50
- tab1 (string scan: words 1..3 test with 4 x tab16 first, SWAR only on hit)    1.276 / 1.081 / 1.442 / 2.281 / 1.224 / 1.320 / 0.469 (worse)
- tab2 (same, words 2..3)                                                         1.287 / 1.091 / 1.491 / 2.381 / 1.289 / 1.396 / 0.480 (worse)
  (word 0 cannot use the table: it contains the opening quote.  Hit words pay table + SWAR.)
- full (tables give a per-byte special mask, ctz table instead of iso*IX multiply; no SWAR at all)  1.236 / 1.082 / 1.388 / 2.176 / 1.164 / 1.293 / 0.472 (-5..-15%)
- brt (token dispatch: string test, then `ConstDataLoad cls[c]` -> BrTable {digit,'-','{','[',other})  1.310-1.397 / 1.09-1.18 / 1.45-1.50 / 2.39-2.42 / 1.32-1.34 / 1.39-1.42 / 0.46-0.48 (= v7 within noise)
- u3t (UTF-8 3-byte pairs via lead table[256] x2 + continuation-pair table[64K] x2, instead of SWAR two-3-byte path)
  twitter 1.283 vs 1.315; synthetic pure-CJK file (761 KB, 3000 records) 1.35-1.36 vs 1.56-1.58 GB/s (-14%)
- mt (byte_at / quote-byte extract: variable shift replaced by `Mul(w, pow2tab[8k])>>56`) 1.29-1.31 / 1.09 / 1.43-1.48 / 2.43 / 1.33 / 1.41 / 0.48 (= v7)

## Why it does not work (explanations backed by the numbers)
1. A table lookup in Rul is `shr, and, lea/base, movzx` + `Cast` + combine = ~5 instrs per 16 bits; SWAR is ~2 instrs/op
   (movabs + op) but handles 64 bits per op.  16 bits/lookup vs 64 bits/op: tables only break even on instruction count
   for a 4-wide test and lose as soon as the result needs position (ctz) or must be combined (full: -5..-15%).
2. Double work on hits: the closing quote word is a hit in nearly every string, so a table pre-test is followed by SWAR
   anyway (tab1/tab2) -- adds a branch and ~50% extra instructions on the hit word.
3. UTF-8: SWAR handles 2 three-byte sequences with ~11 ops and no loads; the table version needs 4 lookups + shifts.
4. Stateful DFA = dependent loads: 2.1 ns/byte (dfa8), 1.15 ns/byte (dfa16), vs the current whole-parser 0.75 ns/byte.
5. BrTable: cmp-chain is already first-match on '"' (dominant) and fusion makes it cheap; indirect jump + class load costs the
   same on the mixed-token files and gives no gain (survey microbench of brtable8 vs ifchain8 was random selectors).
6. Pair/word hashing (verify by compare) only pays on repeating words (indent runs, repeated keys); string text words are
   unique, and whitespace is already a 3-word SWAR tier plus single-space fast path.  hash micro: no cheaper than SWAR.

## Not done / ideas left
- Hash-based key interning (repeated keys of twitter/github) would target tape-record emission, not scanning; the tape needs
  offsets anyway so there is nothing to save.
- Nibble (simdjson lo/hi) emulation: needs 2 lookups + AND per byte = tab8 (3.1 ns/word) -> strictly worse than tab16.
- `,"` byte-pair peek at after-value (save one byte_at): would need a branch on (pos&7)==7; expected <=2%, not tried.

## Files
gen_dfa.py (options: tab=N, full=1, brt=1, u3t=1, mt=1; usage `python3 gen_dfa.py out/X.rls opt=val`; needs rb.py, base.rls),
run.sh (rbench wrapper), cmp.c (correctness compare), mb/gen.py + mb/mbf.c + mb/*.rls (microbenchmarks), out/*.rls (generated variants).
