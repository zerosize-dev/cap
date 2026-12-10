# numbers track: number-path speed of cap (stock Rul 1.2)

Machine: 4 vCPU Ice Lake, effective clock ~3.8 GHz measured with a dependent-add loop (not the 2.3 GHz nominal).
Throughput numbers are `rbench ... 1` (median, 1 s), noise about +-5 %.
Baseline = src/cap.rls (copied to base.rls): canada 0.459, mesh 0.399, marine_ik 0.424, numbers 0.516 GB/s.

**Headline: no variant beat the baseline.** Everything below is a negative/diagnostic result, plus a
tool chain (generator, comparator, profiler scripts) and a cost model of the Rul AOT emitter that explains why.

## 1. Profile of the baseline (callgrind, instructions per number; `run1` + `cgsum.py`)
canada (111 126 numbers, 110 M instr/parse = 990 instr/number):
num_fast (func 11) 551, cap::parse main loop 250, eisel 112 + mulhi 33 + clz 42 (= 187 for the 17-digit mantissas,
since Clinger covers only w < 2^53).  Each 8-digit SWAR window iteration costs ~150 instructions.
Stub experiments (rbench GB/s, canada/mesh/marine/numbers):
| variant | canada | mesh | marine | numbers |
|---|---|---|---|---|
| base | 0.459 | 0.399 | 0.424 | 0.516 |
| EL call stubbed (const 0) | 0.496 | 0.364 | 0.408 | 0.476 |
| EL + Clinger stubbed (scan only) | 0.560 | 0.410 | 0.465 | 0.608 |
| Clinger stubbed only | 0.450 | 0.373 | 0.403 | 0.484 |
=> conversion (Clinger+EL+bit extraction) is only 3-18 % of the time; scan + loop structure is >80 %.
Scan-only ceiling of the current structure is just 0.41-0.61 GB/s, so a faster converter alone cannot reach 1.3 GB/s.
mesh.json has 40 614 small integers of 73 014 numbers and ", " separators; marine_ik 130 555 ints / 95 545 six-decimal floats.

## 2. Rul AOT cost model (from objdump + aot.rs sc_emit_unit / alloc_home)
* Every SSA node costs ~2.5-3.3 x86 instructions: results live in spill slots ([rbp-x]) unless a register is free;
  operations are `mov rax,a; op rax,b; mov dst,rax`.  Only int Cmp directly before If/BrIf is fused.
* Register pool: 10 GPRs.  Locals are pinned first (max 7 in a leaf function, 5 in a function that contains a Call);
  SSA temporaries get the rest and spill when pressure is high (`prefer_spill` when <=2 free and distance > 256).
  A function containing a Call restricts values spanning the call to the 6 callee-saved regs.
* RegionLoad = `cmp idx,[r15+8]; jae trap; mov r11,[r15]; mov rax,[r11+idx*8]` (4 instr).  An unaligned 8-byte load
  (2 loads + 2 variable shifts through RCX) is ~22 nodes / ~50 instr.
* ConstDataLoad adds `cmp; ja trap` unless a `const_data_in_bounds` proof is attached.  The verifier only accepts the
  proof when the index node is a `BitAnd` with a constant mask (nonneg_upper_bound comes only from BitAnd/ConstI64) and
  mask+8 <= hi <= seg len.  Idiom used: `ix = (h >> 55) & 0x1f8`.
* Function call prologue/epilogue ~25 instructions (7 pushes, budget check), so tiny helper functions do not pay.
* Reading src with `ldw2`-style shared loads past `(len>>3)+1` traps (exit 71): bound with RegionLen (found by the random corpus).
* IPC is ~4-6 on this code, so instruction count and dependent-chain latency both matter; a longer FP chain
  (div 14 cyc) cannot be overlapped across numbers because ROB (352 uops) holds < 1 number.

## 3. Aliasing / f64-view of the tape / batching (asked by lead)
* Same buffer bound as i64 region and f64 region in one c_export: rejected at call time, ABI status -4 (RUL_ABI_ERR_OVERLAP,
  aot.rs:21319; t/alias.rls). Adjacent non-overlapping buffers pass. => no aliasing.
* An f64-typed tape region IS legal and integer payloads can be written through it without bitcast:
  `Cast(i64->f64) * 2^-1074` (denormal multiply is exact) stored with RegionStore f64x1 gives the bit pattern i (t/f64t.rls, verified from C).
  Headers (tag<<56|aux<<48|off) can be built as `Cast(2^52+mant)*2^(E-1075)`.  BUT negative i64 payloads (and any NaN-space
  pattern, i.e. int64 < -2^52 or >= 2^63 as raw bits) cannot be formed, so the tape format (negative ints, TAG bits) cannot be
  represented exactly, and cap_unescape/find_key read the tape as i64.  Rejected for format compatibility; would only save the
  ~25-node bit extraction (<= 10 % on canada).
* Vector batching (f64x4 Mul/Div over 4 numbers): not pursued; conversion is <= 18 % of runtime (stub table) and the columns
  track measured 1-1.5 ns per scalar<->column lane crossing, which exceeds the whole conversion cost per number.

## 4. Variants built (all bit-exact vs base, see 5)
Common tooling: `gen.py` (Python node-graph builder emitting func 12 `num_run` + 9 lookup tables), `mk.py` (patches
cap.rls: new func 12 inserted, old cap::parse moved to id 17 because callee id < caller id, number branch in the main loop calls
`num_run` when the number is an array element; chains up to 48 numbers "x,y,..." per call, accepts ", " separators).
`skeleton.rls` is base.rls with parse moved.  `best_numrun_dd.rls` = v5.
num_run algorithm (v1..v5): sign, int-run window (<= 7 digits, leading-zero/`-0`/exponent -> bail to old path), '.' then frac windows,
digit-run length via `low=nd&-nd; idx=(low*MAGIC>>55)&0x1f8` perfect hash + tables (shift multiplier 2^(64-8k), 10^k, 8k),
unaligned loads as `(w0>>s)|(w1*tbl[s])`, no `&0x0f`, 3-multiply SWAR 8-digit convert.  Float conversion w < 1e18 (<=18 digits, <= 17 frac):
`wh=Cast(w)`, `wl=w-int(wh)`, `ip=1/10^f` (exact power), `q=wh*ip`, `rp=fma(q,10^f,-wh)` (exact), `d=(wl-rp)*ip`,
`v=fma(d,1+2^-44,q)`; accepted only if `v==fma(d,1-2^-44,q)` (else bail to Eisel-Lemire path = correctly rounded by monotonicity; ties impossible
for <=18 digits).  f64 bits without bitcast: decade D from int digits / leading frac zeros (hash of zero-byte mask), table-driven scale
2^M split in two factors, `s=Cast_i64(v*2^M)` in [2^57,2^62), `t=s>>57` -> shift table, `bits=((E0+sh)<<52)+(s>>sh)`.
| variant | what | canada | mesh | marine | numbers | Ir/parse canada |
|---|---|---|---|---|---|---|
| base | cap.rls | 0.459 | 0.399 | 0.424 | 0.516 | 110 M |
| v1 | num_run, loops, 13 locals, no ", " | 0.391 | 0.253 | 0.352 | 0.361 | 102 M |
| v2 | windows unrolled, duplicated tails | 0.436 | 0.298 | 0.326 | 0.406 | 102 M |
| v3 | + const_data proofs, hash idx via BitAnd | 0.434 | 0.286 | 0.343 | 0.403 | 97 M |
| v3s | v3 with conversion stubbed | 0.525 | 0.337 | 0.382 | 0.477 | |
| v4 | + ", " chaining | 0.408 | 0.331 | 0.318 | 0.383 | |
| v5 | + reciprocal instead of 2 divisions, RegionLen guard | 0.434 | 0.342 | 0.318 | 0.386 | |
| v6 | chain wrapper only: num_run calls old num_fast (func 11) in a loop | 0.397 | 0.388 | 0.373 | 0.503 | |
Findings: v6 shows the main-loop dispatch removal is worth ~0 (Ir marine 151.2 M -> 152.1 M, numbers 6.64 M -> 6.40 M): the per-number
main-loop cost on flat arrays is small; the 250 instr/number on canada are the `[`/`]` pair structure, not number dispatch.
v3s (conversion removed, ~520 instr/number on numbers.json) is already slower than the old scan-only stub B (597 instr, 0.608 GB/s):
my hash/table digit counting has a longer dependent chain (neg,and,imul,shr,and,table load,imul) than the old arithmetic k computation,
and the extra branchless work (z-count, D, gating) costs about what the removed loops saved.  Net: ~2.2-3.3 instr/node x ~200 nodes.
Node-count floor estimate for an optimal scalar design: ~150 nodes ~ 375 instr/number for 17-digit numbers (vs 990 now), i.e. at best
~0.8-1.0 GB/s on canada in this emitter, and only with a restructured digit scan that has a short dependent chain
(S-stream: 4 aligned loads, dot removed by byte merge, 3 independent windows) - designed on paper (more nodes, shorter chain), not built.

## 5. Correctness evidence
`cmp libA libB files...` (cmp.c) compares status, result and the whole tape word-for-word.  v5: 22 corpus files in bench/data + 6 random flat
arrays of 60 000 numbers (0-18 digits, leading frac zeros, ints, e/E exponents, 1- and 2-char separators), 6 arrays of 20 000 pairs,
an object with 50 000 number values, and `randmid.json` (200 000 near-halfway decimal strings built from the exact midpoint of adjacent doubles,
15-18 significant digits): all identical to base (generators: gen_rand.py).  v6 identical on corpus + random.
The random corpus found a real bug (OOB read trap 71 with a 3-word window near end of buffer), fixed by the RegionLen guard.

## 6. What would actually move the needle (not done)
1. Fewer nodes per window: the base per-window cost is ~55 nodes/150 instr; a cheap shared-load S-stream scan could reach ~35 nodes.
2. Replace Eisel-Lemire (187 instr, canada only) with the dd path above (~100 instr): <= 8 % on canada.
3. Parallel track (4 cores) is the only route to > 1 GB/s; per-core scalar ceiling here looks like 0.5-0.7 GB/s on number files.

Files: gen.py, mk.py, skeleton.rls, base.rls, v5.rls (= best_numrun_dd.rls), v6.rls, cmp.c, run1.c, cgsum.py, bench.sh, gen_rand.py, t/ (alias + f64-tape probes).
