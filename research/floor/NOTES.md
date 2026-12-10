# floor: how fast can ANY stock-Rul program do strictly-less-than-a-parser work on JSON?

Question (BOUND.md): can any Rul 1.2 parser beat simdjson (twitter 4.86, citm 4.52, gsoc 5.28, canada 1.31 GB/s)?
Method: build a ladder of tasks that each do *less* than a parser (no validation, no number parsing, no tree, no
nesting), make each rung as fast as I can by hand-tuning the generated x86 (objdump), and compare to simdjson.
If a rung cannot reach simdjson, no parser built on top of it can.

Everything here is stock Rul 1.2 (no toolchain patches, no FFI), same C ABI as `cap_parse` (src words, stack i64[2048],
tape i64[2*len+2], len), run with `research/tools/rbench` (median, 1 s; table = best of 3 runs of that).
All rungs verified against a Python reference (`check.py`); instructions/byte from callgrind (`ib.c`, `icount.sh`,
difference of 3 calls vs 1 call, so it excludes load/startup).  Machine: Golden-Cove-class Xeon (the `add $1` chain folds,
`imul` chain says ~3.8 GHz), 6-wide: the best loop here (F2) sustains ~5.7 IPC, F0 ~4.

## Results (GB/s, rbench median; simdjson = full DOM parse)

| rung | what it does (all verified) | twitter | citm | gsoc | canada | instr/B (tw / citm / gsoc / canada) |
|---|---|---:|---:|---:|---:|---|
| simdjson (reference, full parse) | | 4.86 | 4.52 | 5.28 | 1.31 | |
| F0 | xor of every input word | 16.9 | 15.3 | 13.3 | 15.7 | 0.91 |
| F1 | count of `"` (exact incl. non-ASCII, ignores escapes) | 9.6 | 8.6 | 4.8* | 6.1* | 2.31 |
| F2 | F1 + tape record per string (hdr=tag\|open, payload=len), verified | 3.76 | 4.36 | 4.19 | 5.12 | 5.8 / 4.6 / 4.6 / 4.2 |
| F2skip | F2 + "block has no quote => skip" pre-pass | 3.12 | 3.78 | **5.24** | 12.9 | 7.2 / 5.7 / 3.3 / 1.7 |
| F3cls | F3 classification only: Q, `{[}]`, scalar-start masks + in-string prefix-xor, count events, **no emission** | 2.46 | 2.55 | 2.40 | 2.39 | 8.4 / 8.3 / 8.3 / 8.3 |
| F3pos | F3 + sorted event positions to tape (no records) | 1.79 | 2.07 | 1.36 | 1.73 | 11.0 / 10.0 / 12.4 / 11.2 |
| **F3tape** | F3 + real tape (2-word str/`{[}]`, 1-word scalar), verified | **1.25** | **1.42** | **0.95** | **1.11** | 15.7 / 14.0 / 18.5 / 17.2 |
| F4pos | F3pos + exact backslash-escape quotes + non-ASCII/backslash cold path | 1.41 | 1.85 | 1.56 | 1.61 | 14.5 / 11.3 / 12.9 / 12.6 |
| **F4tape** | F4 + real tape, verified on the original files | **1.03** | **1.31** | **1.36** | **1.06** | 19.1 / 15.3 / 14.3 / 18.6 |
| F4tapeskip | F4tape + in-string-block skip | 0.96 | 1.15 | 1.72 | 0.97 | 21.5 / 17.8 / 10.9 / 21.1 |

\* F1 gsoc/canada: pure cache effect (same code does 9.6 on twitter); the 3.3 MB / 2.2 MB inputs fall out of L2.  F1 on a
1.2 MB prefix of gsoc: 9.7.  Everything else is compute-bound.
F3 rungs ignore escapes by definition, so F3 *outputs* are only meaningful on escape-free data (checked on `san/`, the 4 files
with `\"`->`/'` and `\\`->`//`); timings above are on the original files.  F4 is checked on the original files.
Budget view: simdjson-parity is 4.86 GB/s; at the best IPC seen (5.7 @3.8 GHz = 21.7 G instr/s) that is **<= 4.5 instr/byte for the
entire parse**.  F1 alone is 2.3, F2 is 4.2-5.8, F3tape is 14-18.5, F4tape is 14-19.

## Verdict

**No.  Even rung F2 (one record per string, nothing else) is below simdjson on twitter (3.8 vs 4.86) and citm (4.4 vs 4.52) and
only at parity on gsoc (4.2, 5.2 with a skip heuristic vs 5.28); F3 (the actual token index minus nesting/values) is 0.95-1.4 GB/s
= 0.18-0.31x of simdjson on twitter/citm/gsoc, F4 (escape-correct) 0.21-0.29x.  On the three string/structure-heavy files not one
F3/F4 variant (classification only 2.4-2.5, positions only 1.4-2.1, with tape 1.0-1.4) comes within 2x of simdjson.  Only canada
is different (F3tape 1.11 / F4tape 1.06 = 0.8x of simdjson's 1.31) because simdjson spends its time on 111k doubles there, which
none of these rungs parse.**  The only places a Rul rung "beats" simdjson are F0/F1
(trivial scans), F2/F2skip on canada (which has 0 quotes - the file's cost is number parsing, not structure), and F2skip on gsoc by 1%.
BOUND.md's conclusion (>=12 cycles/record vs simdjson's ~10 before dispatch/validation) is confirmed and is in fact optimistic:
measured F3tape is ~50 ns/64 B block vs simdjson's whole-parse 13 ns/64 B on twitter.  canada: F3/F4 reach 1.1-1.7 with no number
parsing at all, versus simdjson 1.31 *including* it; a parser would be at ~0.5.

Headroom: none found.  The floor is set by instruction count, not by tricks left unplayed: per 64-byte block the cheapest
unspilled classification (quote, struct, scalar -> three 64-bit masks) is ~46 x86 instrs/word = 370/block *before* prefix-xor, event
extraction and emission; the whole machine budget for parity is ~290 instrs/block for everything.

## Code shapes that mattered (what a "blueprint" would have to copy, and why it is still not enough)

Measured effect on the rung where I A/B'ed it.

1. **Leaf functions + SSA, split the program into several functions** (hot block loop / tail / entry / fixup / pass 2),
   state in args+return value: F2 2.1-2.4 -> 3.1-3.8 GB/s (+50%).  Putting the tail block and the fixup in the same function as the
   hot loop makes the allocator pin more locals and spill the hot loop.
2. **<=2-3 pinned locals in the hot function; keep other loop-carried state in the stack region** (`RegionLoad/Store` on
   `stack[16..20]`, loaded once and stored once per 64B block): F3pos 1.51->1.79, F4pos 1.06->1.40 (+17-32%).  Frees the registers
   so the 8-word classification stops spilling (word cost 65 -> 46 instrs).  No effect on F2 (already few locals).
3. **64-byte blocks, one `LoopBound` loop, no manual budget**: 1 fuel `dec`+`test`+`jne` per 64 B.  F0 loop is 60 instrs/64 B
   (7.5 instr/word: lea, cmp [r15+8], jae, mov r11,[r15], mov load, xor) = 16.9 GB/s.
4. **Mask-domain (64-bit) design** per block: lane-hibit flags per word (`(H-(w^0x22..))&H`, exact in ASCII blocks) ->
   gather to 8 bits with one `imul` by 0x0002040810204081 + `and 0xff<<56` + `shr 8; or` chain -> 64-bit mask.
   Extraction = N unconditional `iso=m&-m; idx=(iso*DEBRUIJN)>>58; pos=tab[idx]; store tape[j+s]=base+pos` steps then
   `j += popcount(m)` (13-op SWAR popcount) and a rare overflow loop for >N bits (simdjson's trick).  N=4 beats 8 (F2: twitter
   3.65/3.15, citm 4.4/3.5); N=3..6 are within 3% of each other.  Lane-domain extraction (per-word, no gather) was estimated at
   >=35 instr/word and not built.
5. **ASCII-block fast path**: OR the 8 words; if no byte >= 0x80 use the 3-op quote test, else branch to a 6-op exact path (twitter: 23% of
   blocks, 1104 transitions = 11% mispredict rate on the guard).  Removing the guard on twitter is *slower* (1.7 vs 3.8, false-positive quotes).
6. **Cold path for backslash / non-ASCII** (F4): hot test = `((OR(w) | OR(H-(w^0x5c..))) & H) | carry_e == 0`
   (4 ops/word); cold path = exact masks + simdjson `find_escaped` odd-backslash-run arithmetic (`add` with carry-out via `CmpLtU`).
   F4pos runs at 0.79x (twitter) / 0.89x (citm) of F3pos.
7. **Skip pre-pass** ("block has no quote and we are inside a string and ASCII"): gsoc F2 4.2 -> 5.2 (70% of its 64 B blocks are quote-free),
   F4tape 1.36 -> 1.72, canada F2 5.1 -> 12.9; costs 10-20% on files where few blocks skip (twitter 13%, citm 13%).
8. Tail: one overlapping window `[nw-8, nw)` with the already-done low bytes masked out (`shl -1, shift`) - correct for any len >= 64.

## Where the instructions go (F3cls, 8.3 instr/B = 530 per 64 B block, no emission)

Per word ~46 x86 instrs for ~22 IR ops (3 classes); per block 8 words = 370, prefix-xor + carry + masks ~80, popcount ~25, loop ~20.
 - every non-imm32 constant = `movabs r11,imm64; op r11` (2 instrs, H=0x8080.. appears 5x/word);
 - `RegionLoad` = `lea; cmp 0x8(%r15),idx; jae; mov 0(%r15),r11; mov (r11,idx,8),dst` (5 instrs; src is an Input region so `min_len` must be 0
   => no `RegionIndexInBounds` proof possible, verified in verifier.rs:1218);
 - gather = `movabs G; imul; movabs TOP; and; shr 8; or` = 6 instrs/class/word (3 classes => 18 of the 46);
 - 8-lane flags cannot be packed two words per `imul` (target bit of lane 7 of word 0 would need a negative shift).

Hot-loop excerpt, F0 (60 instrs per 64 B; `%r15` = region table, `%r12` = loop fuel):
```
714: cmp %rcx,%rsi ; jge exit            ; i < nblocks
71d: mov %rsi,%r13 ; shl $3,%r13 ; mov %r13,%r8
727: cmp 0x8(%r15),%r8 ; jae oob         ; bounds check
731: mov 0x0(%r15),%r11 ; mov (%r11,%r8,8),%r9 ; xor %rdx,%r9     ; word 0
73c: lea 1(%r13),%r8 ; cmp 0x8(%r15),%r8 ; jae oob ; mov 0(%r15),%r11 ; mov (%r11,%r8,8),%r10 ; xor %r10,%r9   ; word 1 ... x8
7ee: add $1,%rsi ; test %r12,%r12 ; jne ok ; (budget stub) ; dec %r12 ; jmp 714
```
F1, one word (nonmatch lanes, summed into byte counters; 18 instrs/word):
```
mov %r9,%r8 ; movabs 0x7f7f..,%r11 ; and %r11,%r8 ; movabs 0x2222..,%r11 ; xor %r11,%r8 ; movabs 0x7f7f..,%r11 ; add %r11,%r8
or %r9,%r8 ; shr $7,%r8 ; movabs 0x0101..,%r11 ; and %r11,%r8 ; add %r9,%r8(acc)      (+5 for the load)
```
F2 quote lanes -> mask byte (ASCII path, 3-op test + gather, 24 instrs/word incl. load) and one extraction step (26 instrs):
```
movabs 0x2222..,%r11 ; xor %r11,%r10 ; movabs 0x8080..,%r8 ; sub %r10,%r8 ; movabs 0x8080..,%r11 ; and %r11,%r8   ; (H-(w^q))&H
movabs 0x0002040810204081,%r11 ; imul %r11,%r8 ; movabs 0xff00..,%r11 ; and %r11,%r8 ; shr $8,%r13 ; or %r8,%r13    ; gather
--- step ---
xor %r9d,%r9d ; sub %r13,%r9 ; and %r13,%r9            ; iso = m & -m
mov %r9,%r10 ; movabs DEBRUIJN,%r11 ; imul %r11,%r10 ; shr $0x3a,%r10 ; cmp $0x3f,%r10 ; ja oob ; lea tab(%rip),%r11 ; movzbl (%r11,%r10),%eax
xor %r9,%r13                                           ; m ^= iso
mov %rcx,%rax ; shl $3,%rax ; add %rax,%r10            ; base + pos
lea 3(%r12),%r9 ; cmp 0x48(%r15),%r9 ; jae oob ; mov 0x40(%r15),%r11 ; mov %r10,(%r11,%r9,8)   ; store tape[j+s]
```
F3 one word (3 classes, after the register-pressure fix; one spill left):
```
xor 0x2222.. / sub from H / and H                        ; quote lanes
mov w,%r8 ; add 0x5353..                                  ; b >= 0x2d
and 0x1f1f.. ; add 0x6666.. ; (spill s5)                  ; low5 >= 26  (: [ ] { })
shl $1,w ; and s5 ; and H                                 ; { [ } ] only (bit 6 set)
xor H,s5 ; and x ; and H                                  ; scalar char = >=0x2d and not struct/colon
3x (movabs G ; imul ; movabs TOP ; and ; shr $8,acc ; or)  ; three gathers
```
F3tape pass 2 (106 instrs for the loop, ~45-60 executed per event; byte re-read via variable shift because the input is only addressable as words):
```
lea (%rsi,%rbx),%r9 ; cmp 0x48(%r15),%r9 ; jae ; mov 0x40(%r15),%r11 ; mov (%r11,%r9,8),%r10     ; p = ev[k]
mov %r10,%r9 ; shr $3 ; cmp 0x8(%r15) ; jae ; mov 0(%r15),%r11 ; mov (%r11,%r9,8),%rax          ; w = src[p>>3]
and $7 ; shl $3 ; push %rcx ; mov %r9,%rcx ; shr %cl,%rax ; pop %rcx ; and $0xff                  ; byte
cmp $0xff ; ja ; lea cls(%rip) ; movzbl ... ; cmp $1 ; jne ... (branchy open/close/struct/scalar dispatch, 2 stores)
```

## What was tried and did not pay

- Constants kept in pinned locals ("cm=local", F1): 7.5 vs 9.5 GB/s (register pressure).
- Separate pass per class (3 passes over the 8 words to keep fewer values live): 2.48 vs 2.76 (extra loads cost more than spills).
- `ConstDataLoad u8` + `Cast` vs unaligned `i64` load + `and 63` for the de Bruijn table: same within noise (kept i64).
- `RegionIndexInBounds`: impossible for the input (Input region `min_len` must be 0).  For the tape it would trade a fused `cmp/jae` for an `and`; not built.
- Branch-free pass 2 (arithmetic selects for open/close/struct/scalar) estimated ~100 instrs/event; the branchy version is ~10 cycles/event (~0.2 ns/B on twitter).  Kept branchy.
- Tape fixup pass for F2 (hdr |= tag, payload = close-open-1) costs ~9%; folding it into extraction needs parity-dependent selects (>= 6 ops/step), not built.
- Sharing one gather for two 1-bit classes (flags at bit 7 and bit 6 of a lane): output bits collide (lane j bit 6 lands on lane j-1 bit 7's target); proven impossible by position arithmetic.
- Scalar-start in lane domain (shift lanes by 8, carry between words, then one combined gather): +2 ops/word vs 3 gathers + 5 mask ops; not better.
- 8 steps of extraction (N=8): 15-20% slower than N=4 on every file.

## Caveats / honesty

- F3/F4 scalar-start treats `+` as a non-scalar byte (so `1e+5` would emit a second start at `5`); `+` occurs outside strings in none of the 4 files.
  Doing it right costs ~2 ops/word more (strengthens the verdict).
- F3 tape records: tags `"`=1 `{`=2 `[`=3 `}`=4 `]`=5 scalar=6 in bits 60+, payload of `{[}]` = 0; string payload = close-open-1.
  Colons/commas are skipped as asked.  Whitespace-only / 0-event blocks are not special-cased in F3/F4 (except `skip` variants).
- Requires len >= 64 (tail window); F2 fixup rounds up by <=3 records (writes garbage into unused tape words after the real ones).
- F3tape/F4tape put the raw event list at `tape[len+2 ..]` and the records at `tape[0..]` (tape is 2*len+2 words; the write cursor can never catch up with the read cursor).
- Per-call fixed cost (mmap of region page + 8 MiB stack, ~6 us) is included in every number (16% of F0 on twitter).
- Benchmarks were taken on a shared 4-vCPU VM while other agents ran; numbers are best-of-3 medians, +-5%.

## Files

`rg.py` (IR builder, from swar/ + multi-arg `call`), `lib.py` (gather, popcount, de Bruijn tz step, tables),
`f0.py f1.py f2.py f3.py f3b.py f4.py` generators (see `final.sh` for the exact variant list/options), `check.py` (ctypes harness + references),
`hot.py` (hot-loop extractor from objdump), `ib.c` + `icount.sh`/`icount_all.sh` (callgrind), `bench.sh`, `bench_results.txt`, `icount_results.txt`,
`san/` (escape-free copies of the corpus used for F3 correctness), `*.rls` generated sources, `out/` built libraries.
