# research/memo: exact memoization of already-validated bytes (negative result)

Result: a key-prediction memo is exact (0 mismatches) but is **not a net win** in stock Rul: +2..+5% on the two files
where it hits ~99% (apache_builds, gsoc-2018), -2..-15% elsewhere.  Not recommended for src/cap.rls.
Baseline = current src/cap.rls (= research/core v7).  Files: gen_memo.py (generator, copy of core gen_core.py + memo),
cap_memo.rls (best variant, pol=1, ctx=1), est.py/sim*.py (hit-rate estimates), genadv.py (adversarial set), mk.sh/run.sh/chk.sh.

## 1. Hit-rate estimates (Python, exact byte equality, keys incl. closing quote + ws + ':')
Key position -> "same key as at this index of previous object at this depth" (A) / "same successor as after the previous key" (B, ideal map):
| file | keys | key bytes % file | A | B |
|---|---|---|---|---|
| twitter | 13345 | 32.8 | 54 | 80 |
| citm | 25869 | 16.4 | 95 | 97 |
| github_events | 1139 | 17.4 | 46 | 59 |
| apache_builds | 2650 | 16.7 | 99 | 99 |
| update-center | 14719 | 30.0 | 72 | 87 |
| gsoc-2018 | 18960 | 5.7 | 93 | 67 |
| tree-pretty | 954 | 30.0 | 76 | 90 |
| instruments | 6382 | 42.8 | 99 | 99 |
| mesh.pretty | 11 | 0 | - | - |
Key length (key+quote+colon) in 8-byte words: 1 word 24-100%, 2 words 27-49%, >=3 words 0-34% (twitter 33%).
String *values* (same value as previous value under the same key): only 5-10% on github/update-center/gsoc, 44% twitter but
mostly <= 8 bytes; matched bytes are only 0.3-4.3% of the file => value memo is not worth a table (not implemented).
Whitespace: the existing tier-1 SWAR ws skip already costs ~1 word compare after '\n'; a remembered-indent compare
cannot be cheaper (argued, not built; mesh.pretty is number-bound 0.52 GB/s).

## 2. Design actually built (gen_memo.py, opts memo/ctx/pol/strikes/nbits)
Direct-mapped table of 128 entries x 8 words in the *upper half of the caller's stack region* (stack[1024..2047); frames use
< 1024 since depth <= 1024; len word of every entry zeroed at entry: 128 stores).  Entry = [e0 e1 e2 m0 m1 m2 hdrx Lw]:
masked input words of `key" :`-span (L <= 24 bytes from key start through the ':'), masks, TAG_KEY|esc<<48, L | keylen<<8.
Lookup at a key position: need ps+32 < len (so the 3 unaligned rd64 stay in the padding); slot = hash((first 2 key bytes) + 0x10001*prev_slot)
(first 2 bytes only because the key length is unknown before scanning; hashing a full word would include value bytes after short keys);
compare word0 masked, then word1/word2 only if their mask != 0.  Hit: write KEY record from entry, pos = ps+L, no scan, no colon check.
Miss: normal scan, then install (pol=0 always replace, pol=1 only into empty slot, pol=2 strike counter).
Exactness argument: equal bytes over [ps, ps+L) (which contain the terminating quote and the ':'), the scanner/UTF-8 validator/escape
check is a deterministic function of those bytes, and the stored entry was produced from an accepted key; zero padding can never
match a stored nonzero quote/colon; uninitialised stack contents are cleared (tested with garbage stack).

## 3. Measurements (rbench median GB/s, single core, 1 s; VM noise is +-4%: repeated runs shown as range)
| file | cur | always-replace, no ctx (m1) | always, ctx (m2) | empty-slot-only, ctx (p1) |
|---|---|---|---|---|
| twitter | 1.32 | 1.12 | 1.14-1.16 | 1.27-1.30 |
| citm_catalog | 1.10-1.13 | 1.08-1.10 | 1.10 (0.68 outlier) | 1.05 |
| github_events | 1.45-1.50 | 1.32-1.39 | 1.25-1.36 | 1.34-1.39 |
| apache_builds | 1.24-1.27 | 1.30-1.32 | 1.30-1.31 | 1.29-1.32 |
| update-center | 1.32-1.39 | 1.18-1.20 | 1.18-1.19 | 1.29 |
| gsoc-2018 | 2.38-2.42 | 2.25-2.31 | 2.40-2.47 | 2.48-2.51 |
| tree-pretty | 0.96-0.98 | 0.90-0.91 | 0.93-0.96 | 0.96 (0.58 outlier) |
| instruments | 1.13 | 0.92-0.93 | 1.09-1.10 | 1.11-1.13 |
| mesh.pretty | 0.52 | 0.52 | 0.52 | 0.52 |
callgrind total instrs (cur -> p1): twitter 8.44M -> 9.26M, apache 2.04M -> 1.94M, instruments 4.06M -> 4.24M, citm 34.05M -> 35.98M,
gsoc 22.5M -> 22.8M, tree-pretty 0.857M -> 0.887M.

## 4. Why it does not pay
- Ceiling: apache_builds (99% hits, all keys 1 word) drops only 5% in instructions: a hit (rd64, mul-hash, 2-3 table loads with
  bounds checks, mask/xor/test, record write, hdr compose) is ~40-50 x86 instrs vs ~80-90 for the SWAR scan of a 1-word key + colon check.
  Saved ~40 instr/key => at most ~4% on twitter even at 60% hit rate.  Longer keys gain more but they are the minority.
- Misses are expensive: failed probe (~35 instrs) + install (3 rd64, mask build with 4 conditionals, 8 stores, ~100 instrs).
  Always-replace thrashes (direct-mapped, 128 slots, twitter 94 distinct keys, gsoc 1273): hit rates 31% (no ctx) / 55% (ctx) on twitter.
  Empty-slot-only installs (p1) removes thrash and recovers most losses but then gains vanish.
- Table capacity is capped at 1024 words by the ABI (stack is the only scratch region; tape is fully needed) => 128 8-word entries.
- Value-string and indent memo have too little matched volume (see section 1).
Idea not tried: successor-chain prediction without hashing (saves the hash and one probe), est. +1% more; not expected to change the verdict.

## 5. Correctness evidence
`./chk.sh NAME` (cmp.c: result code + tape words identical to the current src/cap.rls build) over bench/data/*.json, harness/testdata/jsontestsuite,
research/core fuzz1-3 + big adversarial sets, and out/adv (5312 predictor-adversarial files from genadv.py: same prefix/different suffix at all 8 alignments
and lengths 0..26, last-byte-differs, truncated keys at buffer end, random escaped keys (\\n \\" \\u0041 \\\\), UTF-8 keys, control/invalid bytes inside a key
whose valid twin is already memoized, space/newline before ':'): files=22662 ok_parse=11353 err_cases=11309 mismatches=0 for p1 and m2
(m1 earlier on 17351 files).  Also with garbage-initialised stack (GARB=1 ./cmpg): mismatches=0.
Bug found on the way: `esc` aliases local `c`, so the escape flag must be captured before the colon/ws code overwrites c (caught by cmp).
