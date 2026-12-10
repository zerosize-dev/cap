# Survey track: scalar/SWAR JSON speed ideas + Rul 1.2 feature audit

Scope: (A) literature on fast JSON parsing without byte-SIMD, and on multicore parsing of one
document; (B) which Rul 1.2 opcodes/hints/codegen facts can make a byte-oriented parser faster.
Everything marked **[measured]** was run on this VM (Xeon Ice Lake, 4 vCPU, 1 thread/core, shared).
Everything marked **[cited]** comes from the URL given. **[read]** = from reading rul source (file:lines
are in /home/user/rul-lang/rul). **[inferred]** = my reasoning, not verified.

Files in this dir: `sj_impl_bench.cpp` (simdjson kernel sweep), `yy_bench.c` (yyjson),
`micro/gen.py` + `micro/mb.c` (Rul micro-kernels, see section B.6), `micro/gen_task.py` (spawn/join latency).

---------------------------------------------------------------------------------------------------
## Part A. Literature + measured scalar baselines

### A.0 Headline numbers (measured on THIS machine, median of >=0.4 s, GB/s)

simdjson 4.x DOM (singleheader built WITHOUT -march=native so every kernel is present, each forced
via `get_available_implementations()`), yyjson (master, gcc -O3, default flags and `YYJSON_READ_INSITU`),
cap (bench/RESULTS.md):

| file | simdjson icelake | haswell | westmere | **fallback (no SIMD)** | yyjson | **yyjson insitu** | cap now |
|---|---:|---:|---:|---:|---:|---:|---:|
| twitter | 4.96 | 4.36 | 3.18 | 0.98 | 1.56 | **3.44** | 0.75 |
| citm_catalog | 4.26 | 3.80 | 3.14 | 1.60 | 1.50 | **3.41** | 0.93 |
| gsoc-2018 | 4.99 | 4.43 | 3.27 | 1.11 | 1.48 | **2.90** | 1.65 |
| github_events | 5.64 | - | - | 0.92 | 3.34 | **3.61** | 1.02 |
| apache_builds | 5.14 | - | - | 0.88 | 2.20 | **3.16** | 0.73 |
| instruments | 4.16 | - | - | 1.22 | 1.66 | **2.76** | 0.63 |
| update-center | 4.01 | - | - | 0.70 | 1.86 | **2.04** | 0.92 |
| twitterescaped | 2.90 | - | - | 0.93 | 2.18 | **2.30** | 0.71 |
| random | 2.94 | - | - | 0.68 | 1.58 | **1.64** | 0.45 |
| canada | 1.29 | 1.20 | 0.68* | 0.73 | 1.12 | **1.22** | 0.43 |
| numbers | 1.55 | 1.48 | 1.36 | 0.76 | 1.25 | **1.29** | 0.52 |
| mesh | 1.40 | 1.27 | 1.15 | 0.69 | 1.06 | **1.13** | 0.39 |
| marine_ik | 1.34 | - | - | 0.71 | 1.15 | **1.24** | 0.40 |

(*westmere/canada median is noisy: best 1.16.)  Reproduce: `g++ -O3 -std=c++17 -I. sj_impl_bench.cpp simdjson.cpp`
(no -march=native!) and `gcc -O3 -march=native yy_bench.c yyjson.c`.

What this says:
1. **A purely scalar C parser (yyjson, in-situ) reaches 3.4-3.6 GB/s on twitter/citm/github_events and
   1.1-1.3 GB/s on the number-heavy files, i.e. 0.56-0.95x of simdjson-icelake.**  On number-heavy files
   (canada 0.95x, marine_ik 0.92x, numbers 0.83x, mesh 0.81x) a scalar parser is nearly at parity.
   On string/structure-heavy files simdjson's SIMD stage 1 buys 1.4-1.8x over the best scalar parser.
2. simdjson's own *fallback* kernel (byte-at-a-time stage 1 with a 256-entry char table + branchy UTF-8
   check, shared stage 2 with SWAR 8-digit numbers and `__uint128` Eisel-Lemire) is only 0.7-1.6 GB/s,
   2.5-5x slower than the SIMD kernels on string-heavy files, 1.5-2x on number-heavy files.
   cap (0.39-1.65) is already above the fallback kernel on gsoc, github_events, update-center, and
   below it elsewhere (twitter 0.75 vs 0.98, citm 0.93 vs 1.60, canada 0.43 vs 0.73).
3. Neither number is a hard ceiling for Rul: gcc -O3 on x86 emits ~4.4-6.7 instr/byte for yyjson
   ([cited] Keiser & Lemire, table 4: yyjson 4.4-6.7, simdjson DOM 3.3-5.8, On-Demand 1.3-4.4, RapidJSON
   18-24 instructions per input byte).  Rul's AOT emits noticeably more instructions per operation
   (see B), so a Rul parser that matches yyjson's *algorithmic* shape will land well under it.
4. **Single-thread scalar cannot beat simdjson on string-heavy files** (needs > 4.5-5 GB/s; best scalar C is
   3.4-3.6).  Beating it there requires multicore (section A.4).  On number-heavy files (canada,
   marine_ik, mesh, numbers) simdjson is only 1.3-1.55 GB/s, which is within reach of a good scalar
   number path (yyjson-class) or a 2-thread parse.

### A.1 simdjson paper (Langdale & Lemire, "Parsing Gigabytes of JSON per Second", VLDB J. 28 (2019))
URLs: https://arxiv.org/abs/1902.08318 , https://arxiv.org/html/1902.08318v7 ,
https://link.springer.com/article/10.1007/s00778-019-00578-5   [cited]

Stage 1 works on 64-byte blocks, branchless, then stage 2 is a goto-state-machine over the structural index.
Which pieces have a scalar-64 equivalent (cost in ALU ops per 64-bit word, no SIMD, no popcnt/tzcnt/clmul):

| simdjson step | needs | scalar/SWAR equivalent | notes |
|---|---|---|---|
| byte classify (2x vpshufb nibble lookup) | byte shuffle | per-byte `ConstDataLoad` table (**measured ~free over a plain byte load**, see B.6) or SWAR zero-byte tests per 8 bytes | per-byte lookup costs ~0.65 ns/B in a Rul loop, SWAR ~0.06 ns/B for "skip a run" |
| compare mask -> bitmask (movemask) | movemask | `((x & 0x8080..80) * 0x0002040810204081) >> 56` = and+mul+shr per 8 bytes | 8 of these per 64 B; cap measured full SWAR stage 1 at 1.53 GB/s (0.65 ns/B) |
| odd-length backslash runs (Fig. 3) | 64-bit add, and/or | works verbatim on a packed 64-bit mask (add-carry trick, ~10 ops) | needs the packed mask first |
| in-string mask = prefix XOR of quotes | `pclmulqdq` (7 cycles) | `x^=x<<1; x^=x<<2; x^=x<<4; x^=x<<8; x^=x<<16; x^=x<<32` = 12 ALU ops, serial 12-cycle chain | **the loop-carried quote parity across words is the real cost** |
| structural index extraction | `popcnt`, `tzcnt`, `blsr` | `s&(s-1)` is native; ctz = `((s&-s)*deBruijn)>>58` + `ConstDataLoad` (4 ops + 1 load); popcount = SWAR 12 ops | simdjson writes 8 indexes unconditionally to avoid branch misses |
| UTF-8 validation (Keiser-Lemire lookup) | vpshufb x3 | none; ASCII fast path `(w & 0x8080..80)==0` per 8 B, otherwise table + branches (cap `utf8_run`; simdjson fallback `validate_utf8_character`) | the fallback kernel does this branchy per char |
| number: 8-digit parse | SIMD multiply-add | **pure scalar already**: `(v&0x0F0F..)*2561>>8; (v&0x00FF00FF..)*6553601>>16; (v&0x0000FFFF0000FFFF)*42949672960001>>32` (3 mul) — from simdjson `internal/numberparsing.h:15-19`, used by the fallback kernel unchanged | cap already does this |
| number: Eisel-Lemire | 64x64->128 mul | **no mulhi in Rul**; 4x 32-bit-limb `Mul` + ~12 ALU (cap func 1) | the biggest Rul-specific tax on canada |
| stage 2 tape builder | none | scalar already | |

simdjson numbers [cited, Skylake GB/s, Table 10]: canada 1.1, citm 2.5, twitter 2.2, gsoc 3.2, numbers 1.1;
RapidJSON 0.4-1.0; sajson (scalar, "static") 0.6-1.2.  Cost model (R^2>=0.99, cycles): stage 1 = `1.7*S + 0.62*B`,
stage 2 = `19*F + 8.7*S + 0.31*B` (S structural chars, F floats, B bytes). "About half the cycles per byte (0.5-3)
are spent in stage 1"; "about a third of cycles go to number parsing" for canada/marine_ik/mesh/numbers.
=> **For float-heavy files the 19 cycles/float (SIMD path) is the dominant stage-2 term; cap's per-float cost
(~105 cycles/number if you divide canada by ~111k numbers, [inferred]) is 5x that.**

### A.2 Mison / Pison / JSONSki / On-Demand (structural-index family)
- Mison (VLDB 2017) https://www.microsoft.com/en-us/research/publication/mison-fast-json-parser-data-analytics/ [cited]:
  structural index built by bit-parallel ops in GPRs (simdjson paper: "branch-heavy loops"), speculative
  pattern-tree to jump straight to queried fields. Gains come from *skipping* work, not from faster full parses;
  irrelevant for a full-tape contract.
- **Pison (VLDB 2021)** https://par.nsf.gov/servlets/purl/10222359 (text extracted locally) [cited]: the key
  paper for **parallel parsing of one document**.  Dependences across chunk boundaries: (1) escaped-quote state,
  (2) inside/outside string at chunk start, (3) nesting level at chunk start.  Solutions:
  *contradiction-based context inference*: hypothesise "chunk starts INSIDE a string", tokenize the first K=64 bytes;
  an invalid token (e.g. a bare identifier, a stray `,`) is a contradiction => the opposite is true; try both
  hypotheses; if both pass (UNKNOWN) *speculate OUTSIDE* (strings rarely tokenize as valid JSON).  **Misspeculation
  repair is a bitwise NOT of the chunk's string mask** (quote parity: all later string definitions flip) — no
  reprocessing.  Level at chunk start: reduction-style (each thread reports min/net level; add up prefix).
  Numbers: 8 threads give 3.3x (SbS) / 3.8x (WbW) over serial index construction; sub-linear because the work is
  memory-bound; Table 4 per-step speedups 2.8x-6.5x; speculation mode loses locality (3.76x -> 2.45x), repairing 2
  misspeculations costs only 2.45x -> 2.33x.  Parallel Pison is 4.6x faster than simdjson (avg, 16 cores) and per
  its README 5.4x / 3.1x with 8 / 4 threads.  Note: this parallelizes **index construction only**; Pison's
  index is bitmaps, not a tape.
- JSONSki (ASPLOS 2022) https://github.com/automatalab/jsonski [cited]: streaming recursive-descent with
  bit-parallel *fast-forward* over irrelevant substructures; >4x simdjson on 1 GB single records for path queries
  (authors' benchmark).  Again skipping-based: not applicable to full tape output.
- On-Demand (Keiser & Lemire 2023) https://arxiv.org/abs/2312.17149 [cited, tables extracted from PDF]:
  no tape, lazy values.  GiB/s on a 3.2 GHz machine: simdjson On-Demand 4.8-5.2 / simdjson DOM 2.9-3.1 /
  **yyjson 0.96-2.0** / RapidJSON 0.38-0.48 (partial tweets); kostya (number-heavy): 2.5-2.7 / 1.5-1.6 /
  0.97-1.0 / 0.54-0.57; large random: 0.87-0.91 / 0.48-0.51 / 0.45-0.47 / 0.24.  Instructions per input byte:
  On-Demand 2.3 / DOM 3.5 / yyjson 4.5 / RapidJSON 22 (partial tweets).
  **Takeaway for cap: eager materialisation (tape + converting every number) costs ~1.5x in instructions
  vs lazy.  A tape that stores number *spans* and defers conversion would remove the single biggest
  cost on canada-class files, but it changes the contract (serde-equality gate, parity with simdjson DOM which
  converts eagerly).  Lead decision, not mine.**
- sonic-rs https://github.com/cloudwego/sonic-rs [cited]: SIMD (strings, whitespace skip, fraction digits, field
  skip), *no* two-stage index, parses straight into the target, arena for untyped docs, lazy/raw numbers.  Its own
  table (untyped, µs): twitter 556, citm 1698, canada 4957 vs simd-json 1756/4033/12846 and serde_json
  3801/8257/16980 (machine unspecified).  Nothing scalar-portable beyond "avoid the intermediate index".

### A.3 yyjson: why a scalar parser is fast  (source read: https://github.com/ibireme/yyjson/blob/master/src/yyjson.c)
[cited unless marked]  README: yyjson 1.72 (insitu 1.80) GB/s vs simdjson 1.52 on twitter, AWS EPYC 7R32 gcc 9.3 (old
simdjson); Apple A14: 2.39 (3.51 insitu) vs 2.19.  Authors' stated goal (via Keiser-Lemire) "get as close as
possible to simdjson using only generic C".  **[measured here] on Ice Lake with simdjson 4.x it reaches 0.56-0.95x of
simdjson** (table A.0), 0.65x on twitter.

Concrete tricks found in the source (all applicable to a scalar ISA):
1. **Three 256-entry u8 flag tables** (`char_table1..3`; whitespace, string-skip, number chars...) tested with one
   load + `and`/`test`.  Rul equivalent: `ConstDataLoad u8` (B.3: lea+cmp+movzx, measured ~0 extra vs a plain load).
2. **Strings: 16-way unrolled byte loop with explicit `goto` (lines ~4909-4937)**: `if (likely(char_is_ascii_skip(src[i]))) {} else goto stop_i;` x16,
   then `src += 16`. One predictable branch per byte, no SWAR.  Non-ASCII: consumes *runs of equal-length
   UTF-8 sequences* per inner loop "which is more friendly to branch prediction" (comment in source) and tests
   whole 3-byte sequences with a single 4-byte unaligned load (`is_utf8_seq3(byte_load_4(src))`).
3. **Numbers (lines ~4030-4300): fully unrolled 18-digit loop with gotos**:
   `if ((num = cur[i]-'0') <= 9) sig = num + sig*10; else goto digi_sepr_i;` — i.e. *no SWAR*, plain byte loop
   whose carried dependency is a single `lea`+`lea` (sig*10+num) ~2 cycles/digit; separate labels per digit count
   so the exit branch carries the digit count for free.  Then **fast path 1**: `sig < 2^53 && |exp| <= 22` ->
   one f64 mul/div (Clinger), else a 128-bit multiply against a precomputed `pow10_sig_table` (Eisel-Lemire-style),
   big mantissas -> slow path.
4. Reader is a **single-pass iterative goto state machine** (`read_root_minify`, line 5473) with an explicit
   container stack, in-situ mode (writes NUL terminators into the input, no copy), 16-byte value nodes
   (tag+payload) in one malloc'd array, geometric realloc.
5. Whitespace: "skip a single space inline, longer runs in a loop" (same as cap).
6. Needs: "high ILP, excellent branch predictor, cheap unaligned access" (README): i.e. it is the opposite of a
   SWAR design — it spends many *predictable* branches to avoid data dependencies.  On Rul, branches are
   cheap too (macro-fused cmp+jcc, see B.5) but every byte load carries a bounds check unless proven (B.4).

Quantified: yyjson 4.4-6.7 instr/byte vs simdjson 3.3-5.8 (On-Demand paper).  **On the number-heavy
large_random file yyjson needs *fewer* instructions than simdjson DOM (18.4 vs 19.9/byte)**, and measured here
it is within 5-20% of simdjson-icelake on all float-heavy files.

### A.4 fast_float / Eisel-Lemire / Clinger  (https://arxiv.org/abs/2101.11408, text extracted locally) [cited]
- Clinger fast path: w < 2^53 and |q| <= 22 -> one exact f64 mul/div.  **Covers only 8.8% of canada's numbers**
  (Table 12; canada numbers have 15-17 digits).  EL path takes the other 91.2%; "a single multiplication is all that
  is necessary in most cases" (two multiplications needed 0.6%); fallback to big arithmetic never observed.
- Speed (Table 9/10): canada 45 M floats/s Skylake 3.7 GHz, 51 M/s Zen2 3.39 GHz (= ~66 cycles/float uniform:
  280 instructions, IPC 4.2, 0.01 mispredicts/float); strtod 9 M/s.  1080 MiB/s on the canada number text on Zen2.
  "Just string" (digit scan + exponent, no conversion): 215 instr, 46 cycles — **the decimal->(w,q) scan is ~70%
  of the cost, conversion only ~25%**.  => In Rul the 4-Mul `mulhi` emulation hurts, but the digit scan and
  its dependency chain matter at least as much (cap README: "latency chain that dominated numbers.json").
- Table: 128-bit 5^q for q in [-342,308] (cap already embeds it as const_data seg 0).
- Relevant Rul-specific shortcut [inferred]: EL only needs the *top* 64 bits of w*T_hi plus a "low bits all ones"
  ambiguity test; dropping the carry from the lo*lo limb product (p00) changes the top word by at most 1 and can
  be folded into the existing ambiguity check -> 3 Mul instead of 4 and ~8 fewer ALU ops per `mulhi`.

### A.5 Multicore parsing of ONE document
No published scalar-multicore full-parse number exists that I could find; the usable literature is Pison
(A.2) + simdjson's `iterate_many` (2-thread stage1/stage2 pipeline for *streams* of documents; not applicable to one doc).
Design pattern that fits Rul's rules (B.7): split the byte range into W chunks at arbitrary offsets; each worker
(a) infers/speculates in-string state with Pison's 64-byte contradiction test, (b) parses its chunk to a *local*
tape with relative container nesting (open/close counts only), (c) the main thread stitches: validates each
chunk's assumed start state against the previous chunk's end state (flip rule: NOT the string mask), rebases
tape offsets/indexes, and copies local tapes to the output.  Because cap's fused one-pass parser interleaves
validation with tape building, step (b) needs "unclosed at chunk end / closing without open at chunk start"
tape records that the stitcher patches (like cap's back-patched start/end indexes).  Splitting at
*top-level array element boundaries* (twitter: `statuses`, citm: `events`, canada: `features[0].geometry.coordinates`)
would avoid speculation but needs a serial pre-scan.

Measured platform limits [measured, micro/gen_task.py]: see B.7 (spawn+join ~40-60 µs per worker, 4 threads =
2.0-2.35x not 4x on this VM).

---------------------------------------------------------------------------------------------------
## Part B. Rul 1.2 feature audit (what the AOT actually emits)

Sources read: docs/rul_isa_card_v1.md, rul_spec_v1.md, rul_v1_1_v1_2_rfc.md, README/ROADMAP/CHANGELOG (grep), and
src/aot.rs (22,782 lines), plus src/verifier.rs for proof rules and src/engine.rs / bytecode.rs for hints.

### B.1 Schedule hints (`fg=`, `pol=l1|simd|multicore|gpu`) — **no effect on the AOT**  [read]
- `ScheduleHint` is defined in bytecode.rs:1073-1135 (`ExecPolicy::{AutoL1Tile,SimdStream,MultiCore,GpuDma}`, 4-bit
  fusion group).  `grep -n -i 'schedule\|policy' src/aot.rs` -> **0 hits**: the native x86_64 AOT never reads them.
- `MultiCore` is consumed only by the Tier-2 *interpreter/engine* (`engine.rs:9600-9745`, `execute_tier2_fused`:
  1,024-element f64 tiles dispatched with `std::thread::scope`) for `arena` f64 DAGs (`cap 0x0`, ArenaInput...).  Not
  reachable from a structured i64/u8 byte parser, and not from `rul build --shared`.
- Fusion groups: same, engine-only.  The AOT's own "fusion" is *compare+branch fusion* (B.5).
- Verdict: **nothing to gain from `pol=`/`fg=` for cap.**  Parallelism must come from TaskSpawn (B.7).

### B.2 Columnar / f64 opcodes (RegionColumn, Gather, FilterCompact, ReduceSum, Fma)  [read]
- Lowered to AVX2 ymm (4 f64/step): `aot.rs:16745-16860` ("Primary 256-Bit AVX2 YMM Vector Loop, 4 elements per step").
- Only f64/bool-mask elements; a *Columnar Kernel Func* may not contain Loop/If/Br/Call/RegionLoad/ConstData/Sys ops
  (`verifier.rs` `check_active_func_frame` ~4200) and the scalar structured emitter rejects the columnar opcodes outright
  (`aot.rs:10616-10625`).  `Gather` requires a direct ArenaInput/ArenaSlice target (`aot.rs:968-985`).
- No bit-pattern access: f64 compare/select on raw input words are *numeric* compares (NaN, denormals), no
  `f64<->i64` bitcast exists, and a buffer cannot be declared both u8 and f64 (see B.4 aliasing note).
- Verdict: **dead end for byte classification.**  Possible but marginal use: none identified (f64 `Fma` is useful
  inside scalar code: it is lowered per-op in scalar `f64x1`, aot.rs:2999 `emit_vex_fma213_xmm_rr`, and could host a
  double-double exact product for the Clinger path, [inferred], unmeasured).

### B.3 Scalar structured codegen facts (single-pass, linear-scan)
All of this is in `sc_analyze_unit` (aot.rs:10071-10650) and `sc_emit_unit` (12040-14640).
1. **Registers.**  10 allocatable GPRs in order RDI,RSI,RDX,RCX,RBX,R12,R13,R8,R9,R10 (`aot.rs:1898-1905`); RAX/R11
   scratch; R14 = packed call-depth/stack budget; R15 = region-descriptor table base; RBP frame.  XMM2-15 for f64.
2. **Locals vs SSA values.**  Locals (`LocalGet/Set`) are scored by `sum 2^loop_depth` over uses (aot.rs:10154-10180),
   sorted, and the top **7 (leaf function) or 5 (function containing any "barrier")** are pinned to GPRs
   (`aot.rs:12116`: `max_pinned_gpr = if has_any_barrier {5} else {7}`); barrier functions pin only to the
   callee-saved pool [RBX,R12,R13,R8,R9,R10]; all other locals live at `[rbp-8k]` (memory).  A "barrier" is any `Call`,
   `CallIndirect`, `RegionNew/Grow/Free/Drop`, any Sys*/Chan*/Task*/Ffi* op (aot.rs:10454-10611, 9819-10064).
   SSA temporaries get the remaining GPRs (`ScRegAllocState::alloc_home`, 10655-10790); values live across a barrier are
   forced into callee-saved registers or spilled; `dist > 256 && <=2 free` also spills.  The pre-scan is O(N) so no
   fancy splitting; a long hot function with many simultaneously live temporaries spills heavily.
   **Consequence:** the hot token loop should be a *leaf* function (no `Call`) with <= 7 hot locals; anything with a
   Call in the loop body loses 2 pinned registers and ALL caller-saved registers across the call.
3. **Calls.**  Caller: parallel-move args to RDI/RSI/RDX/RCX, `call rel32` (14011-14200).  Callee prologue
   (`14472-14640`): `sub r14,imm32; js stub; test r14d,0x200000; jnz stub` (budget/depth check, 11004-11062), push each
   *used* callee-saved reg, optional `push rbp; mov rbp,rsp; sub rsp,N` if any spill/slot local, param moves; epilogue
   (13340-13365): `mov rsp,rbp; pop rbp`, pops, `add r14,imm32; ret`.  **No inlining anywhere** (`grep -i inlin` hits only
   `BrTable` comments).  Measured cost: B.6 (call vs inline +0.32 ns per call on a 2-op body, ~+80%).
   Return value is kept in RAX only if it feeds the next op or a pinned local (14130-14170); otherwise stored to a home.
4. **Loop fuel.**  Every `Loop` with `LoopBound` allocates a *register* (or spill slot) holding `hi` (13136-13178) and every
   back-edge emits `test r,r; jnz +12; <exit(70) 12 bytes>; dec r; jmp body` (`emit_loop_backedge_jump`, 3224-3262).  So each
   bounded loop *permanently consumes one GPR* and every iteration pays 3 uops (test+jnz fused, dec, jmp) on top of the
   body.  `cap`'s nested `Loop(64) x Loop(1M)` plus its own `bud` local counter therefore pays two counters per token.
5. **cmp+branch fusion.**  `Cmp{Gt,Lt,Eq,LtU}` on I64/U8 **immediately preceding** (node index = If/BrIf index - 1) an
   `If`/`BrIf`, or `Cmp; MaskNot; If/BrIf` as three adjacent nodes, is fused into `cmp; jcc` (analysis 10299-10372, emit
   13200-13230).  Non-adjacent or multi-use compares materialise a mask (`setcc`+`movzx`/`and 1`, then `test; jz`).
   [measured] `MaskOr(CmpEq,CmpEq)` + `Cast mask->i64` costs ~+0.5 ns/iter over a table lookup.
6. **Constants.**  `ConstI64` lives in no register: every use re-materialises (`mov r,imm32` / `movabs r,imm64`).  ALU
   immediates only if the constant fits `i32` (`emit_alu64_ri`); 64-bit SWAR masks (0x8080..80, 0x0101..01, ...) are
   `movabs` + op each time (1 extra uop each, 10 bytes).  `Mul` by i32 const -> `imul r,r,imm32`; Add/Sub const -> `lea`
   (9450-9660).
7. **Shifts.**  Constant shift -> `shl/shr r,imm8` (cheap).  **Variable shift** (`emit_sc_shift`, 9714-9788) loads the operand
   into RAX, the count into RCX, `shl/shr rax,cl`, and `push/pop rcx` if RCX is live: 3 uops (`shl r,cl`) + moves.
   [measured] one variable shift in a loop: +0.34 ns/iter (0.897 vs 0.555).  `cap::rd64` (unaligned 8-byte read) uses 2
   variable shifts + 2 region loads + a Call.
8. **Casts.** `Cast I64<->U8` = `movzx r32,r8` (1 uop); `Cast mask->I64` = `and r,1`; `I64->F64` `cvtsi2sd`; no i64<->f64 bitcast.
   `Min/Max` exist for f64 only; there is no integer select (only branches or arithmetic masks).  `Mul` is 64-bit low only
   (no mulhi/umulh) — emulate with 32-bit limbs as cap does.
9. **Entry cost** (`aot.rs:15020-15110`, `emit_sc_shared_export_stub` at 21104, `emit_sc_map_r15` 3346-3375): each exported C call
   `mmap`s the 4 KiB region-descriptor page and a private 8 MiB+4 KiB guarded stack (+mprotect, +munmap on exit).
   [measured] fixed cost of an empty export = **6.2 µs** (`task0`, n=1).  For a 34-64 KB file (35-110 µs of parse) that is 6-15%;
   unavoidable per call.

### B.4 Region access, bounds checks and proofs
- `RegionLoad` (emit `13757-13888`): `mov r11,[r15+slot*32]` (base reload from the descriptor table on **every** access),
  then if `proof_idx==0`: `cmp idx,[r15+slot*32+8]; jae -> ExitOob71 stub` (func mode, jump to shared stub), then
  `movzx dst,byte [r11+idx]` (u8) or `mov dst,qword [r11+idx*8]` (i64).  If proven and the index is a *constant*:
  `mov dst,[r11+disp32]` with no check.  Cost [measured] of the check+base reload on a hot byte loop:
  **0.636 -> 0.493 ns/iter (-22%)** (u8sum_masked vs u8sum_elided), mostly the `cmp`+branch uops.
- **What the verifier will prove** (`verifier.rs:4070-4140 verify_region_index_proof_on_slice`; `ConstI64` at 4850, `BitAnd` with a
  constant at 5307-5327): `RegionIndexInBounds` hi <= declared **min_len** AND the index node is a `ConstI64` or
  `BitAnd(x, C)` with C < hi.  Nothing else (not `Add`, not `ShrU`, not `Cast u8`, no induction variables).
  `rul check` prints `ZeroBoundsChecks=true` only when *every* RegionLoad/RegionStore is proven; cap is `false`
  because src/tape accesses use data-dependent indexes and `region_decl lo=0`.
- **How cap can use it**: (i) declare the depth stack region `lo=2048 hi=2048` (the C ABI already requires `>= 2048` words, and
  `validate_c_abi_slice_bounds_and_non_overlap` (bytecode.rs:187-234) enforces `elem_len >= min_len` -> ABI error)
  and index it with `BitAnd(frame_idx, 2047)`; (ii) all `ConstDataLoad` tables via `ConstDataInBounds` proofs with masked
  indexes (`& 255`), e.g. `tab[byte & 255]` — **note `Cast u8->i64` alone is not accepted, add the `& 255`**;
  (iii) src and tape have no static min_len, so their accesses stay checked.  Expected gain only a few % overall
  (stack + tables are a minority of loads).
- **Aliasing the input as both u8 and i64: NOT possible.** The C-ABI wrapper requires pointer alignment == element size and
  rejects any two overlapping slices (`bytecode.rs:187-234`: `RUL_ABI_ERR_BAD_PTR` / `RUL_ABI_ERR_OVERLAP`), and a region slot has
  one element type.  So byte-addressed unaligned i64 loads from the *input* do not exist; only `ConstDataLoad i64` is
  byte-addressed/unaligned (`aot.rs:13566-13700`: `mov r,[r11+idx]`, scale 1), and const data is immutable
  compile-time data.  (cap's `rd64` = 2 aligned loads + 2 var shifts is the best available.)

### B.5 Dispatch: BrTable, If chains, CallIndirect
- `BrTable` (13464-13530): `cmp rax,N; jae default; lea r11,[rip+tab]; movsxd rax,[r11+rax*4]; add r11,rax; jmp r11` — 5
  instructions + a 4N-byte table; verified `<=4096` entries (`MAX_TABLE_ENTRIES`).  Selector may be U8 (zero-extended).
  [measured] 8-way switch on a pseudo-random byte: **2.01 ns/iter vs 3.92 for an 8-deep If-chain** (both dominated by
  mispredicts on random data).  On skewed real data the If-chain predicts better; BrTable is a win for token-class
  dispatch keyed by a table-classified byte (`BrTable(ConstDataLoad class[byte])`) when >=4 outcomes are common.
- `CallIndirect`: bounds-checked table dispatch + a call (14202+): don't use in the hot loop.

### B.6 Micro-benchmarks (this machine; `micro/gen.py KERNEL`, driver `micro/mb.c`; n = 900,000 iterations/call; median of 15 x 20 calls)
| kernel | ns/iter | what it isolates |
|---|---:|---|
| empty_loop (acc += i) | 0.269 | loop overhead floor: fuel test/dec + cmp/jcc + incr + jmp |
| u8sum | 0.636 | byte load (checked) + add, 1 byte per back-edge |
| u8sum_x8 / x16 | 0.299 / 0.298 | same, 8 or 16 bytes per back-edge, 8 checked loads: **2.1x faster per byte** |
| u8sum_masked (`i&65535`, no proof) | 0.605 | |
| u8sum_elided (`i&65535`, proof, region min_len=65536) | 0.493 | bounds check removed: **-22%** |
| w64sum (n=131k words) | 0.471 per word | = 17 GB/s copy/sum speed |
| w64sum_x4 | 0.370 per word | 4 words per back-edge |
| call_leaf (Call to `3x+1`) | 0.726 | |
| inline_leaf (same ops inline) | 0.407 | **call overhead = +0.32 ns (+80%)** for a 2-op callee |
| shl_const (`w>>24`) | 0.555 | |
| shl_var (`w >> ((i&7)<<3)`) | 0.897 | **variable shift +0.34 ns** |
| ctab_u8 (`ConstDataLoad u8` 256-table + Cast) | 0.667 | table lookup +0.03 ns over u8sum (0.636): essentially free |
| ctab_u8_proof | 0.648 | |
| cmp_class (2x CmpEq, MaskOr, Cast) | 1.132 | mask materialisation is expensive: +0.47 vs table |
| brtable8 (random sel) | 2.014 | |
| ifchain8 (random sel) | 3.921 | |

Absolute clock is unknown (VM; a naive frequency probe was unreliable), so only ratios are meaningful.
Compile with: `python3 micro/gen.py KERNEL > k.rls; rul link --shared -o k.rl k.rls; rul build --shared -o libk.so k.rl; micro/mb ./libk.so 900000 15 KERNEL`
(i64-region kernels need n <= 131000).

### B.7 Threads: TaskSpawn / TaskJoin / channels  [read + measured]
- `cap TASK|DIVERGE` required; `c_export` of such a module works in `--shared` (spawn lowers to `pthread_create`/`pthread_join`,
  aot.rs:7721-8500).  CONTEXT.md already allows a separate parallel export.
- **Worker restrictions** (ISA card 6.2): worker `Func` may have *no* Input/Output regions, *no* `pre=leased`, *no*
  `pre=owned` on `min_len>0` regions, takes <=4 i64 args and returns one i64.  So a worker **cannot read the caller's
  `buf_ro`/`buf_mut` buffers** (those are leased/owned regions of the main thread).  Data must reach workers either
  (a) as a Region sent over a channel (`ChanSend`: linear ownership transfer `Owned->Moved`, zero-copy *between Rul
  threads*, `aot.rs:6869-7140`) after the main thread has *copied* it from the C buffer into a `Plain, min_len=0` region
  (copy speed [measured] ~17 GB/s = 36 µs/617 KB), or (b) not at all.  Results come back the same way (another copy: tape
  ~ as big as the input) or as i64 scalars via `TaskJoin`.
- **[measured] latencies** (`micro/gen_task.py W`, workers spin `sum 3*i`; main also computes one share):
  empty export 6.2 µs; +1 worker 67 µs; +3 workers 127 µs (≈ 40-60 µs per spawn+join).
  Scaling with n=900k (446 µs single): 2 threads (2x the work) 567 µs = speedup 1.57x incl. 67 µs spawn,
  4 threads 887 µs for 4x work (**speedup 2.0x including 127 µs overhead, 2.35x without**).  This 4-vCPU VM does not give
  4x on ALU-bound code.
- Implication: threading only pays for inputs where the single-thread parse time >> ~150 µs: canada (5 ms now), citm
  (1.8 ms), gsoc (2 ms), mesh/marine_ik (2-7 ms); NOT twitter (0.8 ms now, 0.12 ms for simdjson) unless the base parser
  becomes ~4x faster.  Realistic ceiling on this VM ~2x of whatever the single-thread parser achieves, minus
  copy-in/copy-out (~35 µs per MB each way) and spawn.
- Per-thread region isolation means each worker re-uses its own `mmap`'d regions (zero-initialised on `RegionNew`).

### B.8 Features checked and rejected
| feature | verdict |
|---|---|
| `pol=simd/multicore/l1`, `fg=` | ignored by AOT (B.1) |
| AVX2 columnar ops on bytes | impossible (f64 only, no bitcast) (B.2) |
| `Gather` | f64 arena columns only |
| u8/i64 aliasing of the input | rejected by C-ABI (overlap + alignment) (B.4) |
| `FFI` | forbidden by project rules (and `worker_safe`) |
| `RegionLease` etc. | zero runtime cost typestate only |
| `CallIndirect` | slower than direct Call + bounds check |
| function inlining / macros | **none in toolchain** -> must be done by a generator that emits `.rls` text (cap.rls is already hand-written text; a python macro layer is allowed since only the `.rls` is shipped) |
| register hints | none; only loop-depth weighting of locals (10154) |

---------------------------------------------------------------------------------------------------
## Ranked top-10 ideas for cap (expected gain = my estimate of whole-parse speedup; evidence tag)

1. **Make the token loop a leaf: inline `rd64`, `skip_ws`, `scan_string`, `digits8`, `num_fast`, `key_colon` (and clz/mulhi) with a
   generator-side macro expander.**  cap has 22+ `Call` sites (func 0 alone is called 8x; every token does 3-6 calls).  Each call
   costs the prologue budget check, pushes/pops, parameter shuffles, and — worse — marks the function a "barrier": only 5 pinned
   locals (callee-saved pool) instead of 7, and every live value must sit in callee-saved registers or spill.
   Evidence: measured +0.32 ns/call (+80% on a trivial callee) [B.6]; allocator rules [B.3.2-3].  Expected +10-25% on
   string/structure-heavy files (twitter, citm, github_events), +5-10% on numbers.  Risk: function node limit
   (`MAX_FUNC_NODES` 65,535) and linear-scan spilling in a huge function; inline selectively (rd64, skip_ws fast case first).

2. **Amortise the back-edge: process 2-4 tokens (or 16-32 string bytes) per loop iteration and drop the redundant `bud` counter.**
   Every back-edge pays the fuel `test/jnz/dec` plus `bud` load/add/cmp/branch; cap's `Loop(64)xLoop(1M)` is only there to get
   past `LoopBound<=1M`.  Make the fuel register *the* budget (outer loop counts re-arms) and unroll so one fuel step covers
   several tokens.  Evidence: x8 unrolling halves per-byte cost in the micro (0.636 -> 0.299 ns, B.6); fuel semantics [B.3.4].
   Expected +5-12% overall (less than micro because real bodies are heavier).

3. **Multicore variant for large inputs only (separate `cap_parse_mt` export, `cap TASK|DIVERGE`):** W workers on byte chunks with
   Pison-style context inference (64-byte contradiction test, speculate OUT, flip-the-mask repair), local tapes, serial stitch.
   Evidence: Pison 3.3-3.8x on 8 threads for index construction [A.2]; Rul limits: workers cannot see the C buffers, so copy-in
   (~17 GB/s) + copy-out + 40-60 µs per spawn, 4 vCPUs give 2.0-2.35x on ALU-bound code here [B.7, measured].  Expected
   1.6-1.9x on files > ~1 MB (canada, citm, gsoc, mesh, marine_ik); a loss below ~300 KB.  Biggest single lever for the
   "beat simdjson" goal on canada-class files if single-thread reaches ~0.7 GB/s (0.7 x 1.9 = 1.3 GB/s).  High effort.

4. **Number path: avoid per-number call chain and cut the digit-scan latency chain; EL with 3 `Mul` + early exit.**  canada, mesh,
   marine_ik, numbers = 4 of 15 files at 0.30-0.35x simdjson (cap 0.39-0.52 vs yyjson-insitu 1.13-1.29, fast_float-class
   ~1 GB/s on canada text).  91% of canada numbers go through EL, not Clinger [A.4]; digit scan is ~70% of the cost [A.4].
   Do: (a) yyjson-style 18-way unrolled `sig=sig*10+d` with per-digit-count exit labels for <=17-digit numbers instead of
   SWAR chunking (2 cycles/digit chain, no `rd64`, no variable shifts), (b) replace the 35-op SWAR `clz` by a digit-count table
   lookup + one compare (w in [10^(d-1),10^d) => lz is one of two values), (c) mulhi dropping the p00 carry (3 Mul), folded into the
   existing ambiguity test, (d) keep Clinger for <=15 digits.  Expected canada/mesh/marine_ik/numbers +30-60% (to ~0.6-0.7 GB/s); that
   is the cheapest route to the 0.8-0.9x-of-simdjson region where scalar can compete.

5. **Dispatch by table + `BrTable` instead of cmp-chains for the structural character** (`ConstDataLoad class[byte]` -> `BrTable` on
   {`{`,`[`,`"`,digit/`-`,`t`,`f`,`n`,`,`,`]`,`}`,`:`}).  Evidence: BrTable 2.0 vs If-chain 3.9 ns (random) [B.6], 5-instruction O(1)
   lowering [B.5], table load ~free [B.6], simdjson stage 2 and yyjson are goto/jump-table machines [A.1,A.3].  Expected +3-8% on
   structure-heavy files; could regress if the cmp chain predicts perfectly -> A/B it.

6. **Per-call fixed overhead and small files**: nothing to fix in Rul (6.2 µs per export call is mmap/munmap of the metadata page +
   8 MiB stack [B.3.9]), but make sure the harness amortises: for 34-64 KB inputs it is 6-15% of the measured time.  Free win only
   in how cap is *benchmarked* (batch), not in cap.  Expected 0% code gain; documents why tree-pretty/github_events cap numbers
   saturate ~1 GB/s.

7. **Eliminate variable shifts on the hot path**: `rd64` does `w0>>s | w1<<(63-s)<<1` with `s` variable (2 variable shifts + RCX
   shuffles).  For left shifts use `Mul` by `ConstDataLoad pow2[s]` (load ~free, imul 1 uop); for the right shift keep the aligned
   word and mask/shift by the *constant* distance when processing 8-byte-aligned positions (strings are scanned 8B/step from the
   first aligned boundary: handle the head bytes once, then everything is aligned).  Evidence: var shift +0.34 ns vs const [B.6,B.3.7].
   Expected +3-6%.

8. **Use `RegionIndexInBounds` for the depth stack and all const tables** (`& 2047`, `& 255` masked indexes, stack `lo=2048`); checks cannot be
   elided for src/tape.  Evidence: -22% on a pure byte-load micro with a proven index
   [B.4,B.6]; verifier accepts only `ConstI64`/`BitAnd(_,C)` [B.4].  Expected +1-3% overall (stack+table loads are a minority);
   makes `ZeroBoundsChecks` partially true but not fully.

9. **Compare+branch discipline**: emit each `Cmp` immediately before its `If`/`BrIf` (adjacent node ids), avoid `MaskOr`/`MaskAnd`/`Cast
   mask->i64` on the hot path; use arithmetic or table classification instead.  Evidence: cmp fusion rules [B.3.5]; mask materialisation
   +0.47 ns [B.6].  Expected +2-5% (depends on how much of cap's 2,900 lines already follows it; grep the emitted code).

10. **Two-level strings: keep SWAR for long runs, but add a yyjson-style short-string path** (first 8 bytes via one aligned-or-`rd64` load,
    byte-wise loop only when the run is short) and consume equal-length UTF-8 runs per inner loop (yyjson comment: friendlier to
    branch prediction).  Evidence: yyjson twitter-class speed comes from predictable per-byte branches [A.3]; SWAR "skip a run" is
    ~10x cheaper per byte than per-byte tables in Rul (0.47 ns/8B vs 0.64 ns/B) so keep it for >=16-byte strings [B.6].
    Expected +0-5%, evidence weakest.

Out-of-scope / explicitly not recommended: two-stage SWAR index (measured at 1.53 GB/s alone by cap, and fused one-pass is already
faster); any `pol=`/`fg=` hints; columnar kernels for bytes; deferring number conversion (lazy `RawNumber` as in sonic-rs / simdjson
On-Demand would give canada-class files a large gain — On-Demand needs 1.5x fewer instructions than eager DOM [A.2] — but changes the
tape contract; flag to the lead).

## Realistic ceiling summary (for planning)
- Single-thread, Rul codegen: algorithmic shape of yyjson would give maybe 1.2-2.0 GB/s on twitter-class and ~0.6-0.8 on canada-class
  [inferred from instruction counts]; simdjson-icelake is 4.0-5.6 / 1.3-1.55.  **Beating simdjson on string-heavy files is not credible
  single-threaded; with 2.0-2.35x multicore it needs a >=2.2 GB/s single-thread parser plus tiny spawn overhead -> only the >=2 MB files.**
- Number-heavy files (canada, mesh, marine_ik, numbers; simdjson 1.3-1.55): the only place where the target is within reach of
  scalar (yyjson is at 0.8-0.95x there) and where idea 4 + idea 3 together could cross over.
