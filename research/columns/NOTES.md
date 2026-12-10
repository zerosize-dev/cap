# Track: f64 "column" machinery for JSON byte classification (Rul 1.2.0, stock)

VERDICT: **No.** Rul's column ops cannot beat 64-bit scalar SWAR for byte classification or structural indexing.
Best column pipeline built and verified (checksums match a C reference): **0.84 GB/s** for a union mask of
quote+structural (7 classes) on twitter.json vs **1.52 GB/s** for the equivalent scalar SWAR loop (0.55x), and
**1.2 GB/s vs 7.1 GB/s** for quote-only. No tested design wins at any class count a JSON parser needs
(extrapolated crossover ~25 classes). All numbers: Ice Lake 2.3 GHz, 1 core, rbench-style median of 1 s, GB/s of input bytes.

## 1. How the column ops are specified / lowered (src/aot.rs, x86_64)

* Columns exist only in two places: (a) top-level `arena` pipelines (ArenaInput etc.; run by `rul run`/engine, output is a
  scalar; cannot be c_exported -- c_export targets a `Func`), and (b) **Columnar Kernel `Func`s**: a Func whose body is only
  RegionColumn/RegionColumnStore + column math + at most ReduceSum/Max/Min + scalar consts (verifier.rs:4215-4232 forbids
  mixing with Block/Loop/If/Call/Region{Load,Store,New,...}/Gather/ArenaInput...).  Emitter: `emit_sc_columnar_func`, aot.rs:15988.
  Scalar Funcs may `Call` a kernel Func (works, tested).
* **Lane count 4 x f64 in a 256-bit ymm.** Vector loop: `lea rax,[rcx+4]; cmp rax,rbx; ja exit` (aot.rs ~16795-16800); `f64x8` is
  accepted in source but the Func emitter always runs 4 lanes/iteration; no zmm/EVEX is emitted anywhere in aot.rs (grep: 0 hits). So
  **no AVX-512**, even though the CPU has it.  Scalar SSE2 tail for n%4 (aot.rs:17206).
* RegionColumn F64 = `vmovupd ymm,[base+rcx*8]` (aot.rs ~16850).  RegionColumn of a **BoolMask** region = `vpmovzxbq ymm,[base+rcx]`
  + `vpcmpgtq` vs 0 (aot.rs:15597-15617): 4 bytes -> 4 lanes, lane = (byte != 0).  It can only test non-zero-ness, never byte value.
  RegionColumnStore of a mask = `vmovmskpd` + imul/and spread to 4 bytes of 0/1 (aot.rs:15619).
* A **mask value in a register is a ymm of all-ones/all-zeros 64-bit lanes** (cmppd result).  CmpEq = vcmppd imm 0, CmpLt/CmpGt imm 1
  (operands swapped for Gt) (aot.rs ~16990-17000).  MaskAnd/MaskOr = vandpd/vorpd, SelectZero = vandpd(mask, vals).
  There is no mask->bits (movemask) op visible to Rul code.
* `Cast Mask->I64` is a **scalar-only** op: `and reg,1` (aot.rs:9281).  It is not valid on columns (Cast is classified PreLoop/PostReduce
  scalar in the kernel pass, aot.rs:16416-16430).  There is no popcnt/lane-count of a mask except `ReduceSum(SelectZero(mask,1.0))`.
* Whole-region loops: a kernel always iterates rcx = 0..n over whole regions; **RegionColumn has no offset operand** (only slot + len),
  so tiling must be done by scalar code copying data into small regions.  Every column node is computed per iteration in ymm regs
  (linear scan ymm2..13, ymm14/15 reduction accumulators); no intermediate materialisation.
* **FilterCompact** (kernel Func, aot.rs:16147): allowed with a *single distinct mask*; its presence sets `avx2_vectorized=false`
  (aot.rs:16598) => the **whole kernel falls back to the scalar SSE2 loop** (measured: 8.5 GB/s of 8-byte lanes = 1.07 G lane/s
  vs 24 GB/s vectorized; with a reduction 3.2 GB/s).  It only changes *which lanes feed a Reduce*: a compacted column cannot be stored --
  the verifier rejects `RegionColumnStore(FilterCompact(..))` with `ShapeMismatch RegionCol vs CompactedRegionCol` (tested).  So FilterCompact
  can never materialise a compressed position list; it is a filtered reduction only (verified: sum(x>5)=40 on test data).
* **Gather** is forbidden inside kernel Funcs (verifier.rs:4223) and exists only in top-level arena pipelines (AOT: target must be a direct
  ArenaInput/ArenaSlice, aot.rs:983) -> unusable from a c_export.  No byte-table lookup from kernels.
* **ExecPolicy hints (SimdStream/AutoL1Tile/MultiCore)**: `aot.rs` never reads them (grep ExecPolicy/policy: 0 hits); they are honoured only by the
  interpreter tiers in engine.rs (e.g. engine.rs:9730 MultiCore) for arena pipelines.  In a shared library they are inert.
* Kernel Func region element types: only F64 or BoolMask (verifier.rs ~4290).  **c_export buffers can only be u8/i64/f64 regions**
  (BoolMask regions cannot be bound to a C buffer: "CallerBuf region element type must be u8, i64, or f64"); a u8 region cannot be read by
  RegionColumn (ElementTypeMismatch).  BoolMask regions can only exist as internal `RegionNew` regions, filled elementwise
  (`RegionStore maskx1`; storing an i64 word into a bool region is a type error) -- tested in t_bool.rls.
* Internal regions via `RegionNew` work in a CAP_NONE shared lib (used by tile.rls).
* **Per-C-ABI-call fixed cost ~5.7-6.1 us** (ovh.c; flat in n, same for kernel and scalar exports).  Irrelevant for a single big parse,
  fatal for per-tile C calls; inside one export, internal Func Calls are cheap.

## 2. Aliasing / reinterpretation
* The same C buffer passed as two params of ONE c_export (i64 view + f64 view) is **rejected at runtime**: pairwise-overlap guard in the
  C-ABI landing pad (aot.rs:21319-21345), status -4 `RUL_ABI_ERR_OVERLAP` (tested in t_alias.py; disjoint ranges OK, any overlap -4;
  only zero-length buffers are exempt).  Aliasing across *separate* exports works (the buffer is just memory) but needs the host to
  sequence two calls, i.e. not a single cap_parse call.
* There is no bitcast op, and Cast I64->F64 (cvtsi2sd) / F64->I64 (cvttsd2si) are value conversions.  So within one call, data can reach
  column lanes only via scalar `Cast`+`RegionStore` per lane (>= 1 scalar op + store per lane).
* What a (cross-export) f64 view of raw words would even give: 64-bit-lane ops; denormal patterns (ints < 2^52) are exact under Add/Sub/Min/Max/Cmp
  (k_addden 22.6 GB/s, k_minden 26 GB/s) but Mul on denormals takes microcode assists (k_mulden 0.92 GB/s, 25x slower).  There is NO bitwise
  AND/OR/XOR/shift on columns (only Abs=clear sign, SelectZero=AND with a lane mask), so the SWAR trick (xor, and 0x7f.., add, or) cannot be
  expressed, and ASCII text words are normal doubles anyway (top byte = exponent).  Verdict: dead.

## 3. Measured microbenchmarks (twitter.json, 4.9 MB)
Raw column kernel throughput (col.rls; 1 lane = one 8-byte f64, GB/s = bytes of 8B lanes; buffers huge => memory-bound):
copy 25.9, cmpeq+select+store 23.8, 6 cmp 14.0, 10 cmp 10.4 (=> 3.2 / 3.0 / 1.75 / 1.3 G lanes/s).  If a lane held ONE input byte this is
the ceiling: 10 classes = 1.3 GB/s before any widening/packing.

Scalar SWAR baseline (swar.rls, per-64B-block 64-bit masks, exact byte-equality, 5 ops/class + 3-op movemask):
| variant | masks | twitter | citm | canada |
|---|---|---|---|---|
| sw_q  quote | 1 | 7.10 | 6.73 | 4.47 |
| sw_qs quote + struct (2 masks) | 2 | 1.42 | | |
| sw_qbsw q,\,struct,ws (4 masks) | 4 | 0.67 | | |
| sw_u7 union mask of q+{}[]:, | 1 | 1.53 | 1.53 | 1.60 |
| sw_u10 union of 10 classes | 1 | 1.14 | 1.10 | 1.15 |
(checksum xor of masks == C reference ref.c for q, qs, qbsw, u7.)

Column pipelines built (all produce the same per-64B 64-bit mask, checksums verified equal to SWAR/ref for tile1, tile7):
1. **pipe.rls, naive**: scalar widen u8->f64 per byte (`p_widen`: 0.88 GB/s alone; 8x memory) + kernel (2.2/2.3/1.6 GB/s for 1/6/10 classes,
   memory-bound) -> pipeline 0.55/0.54/0.52 GB/s, *before* any bit packing.  Dead.
2. **p16.rls, exact 16-bit lanes**: feed 4 f64 lanes per word (scalar shr/and/cvtsi2sd/store: 1.75 GB/s alone), kernel splits lanes with
   Mul 1/256 + Floor + Fma(-256) and compares both halves (1.7/2.0/1.4 GB/s) -> 0.76/0.91/0.81 GB/s, still without bit packing (outputs are 0/1 doubles).
3. **tile.rls, best design (tiled, 4 planes, in-kernel packing)**: scalar feed of 256-word tiles into 4 f64 planes (internal RegionNew regions, L1 resident),
   kernel computes per plane hi/lo split + class compares + weights 2^byteidx via SelectZero/Add => ONE f64 per word holding the 8-bit class mask,
   scalar pack: Cast f64->i64, shl, or x8 -> 64-bit store.  Result (GB/s): 
   | | twitter | citm | canada |
   |---|---|---|---|
   | 1 class (quote) | 1.20 | 1.19 | 1.20 |
   | 7 classes | 0.85 | 0.87 | 0.85 |
   | 10 classes | 0.72 | 0.76 | 0.73 |
   vs SWAR 7.08/6.7/4.5, 1.53/1.53/1.60, 1.14/1.10/1.15.  Column fixed cost (feed + pack, scalar) ~0.8 ns/B, marginal ~0.06 ns/B/class;
   SWAR ~0.14 ns/B + ~0.09 ns/B/class => crossover ~25 classes, never reached by JSON (needs ~7-10).  The scalar feed (16 ops/word) and pack
   (~34 ops/word) alone already cost more than the entire SWAR classification of 7 classes (~40 ops/word).
Structural position list: not achievable -- FilterCompact cannot store; mask -> positions needs the same scalar tzcnt-less loop as today.

## 4. Non-classification uses (lead's question 4)
* Compacting structural positions with FilterCompact: impossible (see above; only filtered reductions; scalar-loop fallback).
* Batched position arithmetic: possible (Add/Mul/Floor kernels run at 10-25 GB/s of f64 lanes = 1.3-3 G lanes/s) but the data must cross the
  scalar/column boundary by Cast + RegionStore/RegionLoad per lane (~1-1.5 ns/lane measured via feed/pack), and each C call is 6 us; tape
  construction needs scatter (tape is written at data-dependent indexes), which columns cannot do.  No gain identified.
* Batched number conversion: for digit strings, gathering digits into planes needs the same per-lane scalar feed; kernels (Fma chains, Mul by 10^k) are exact
  below 2^53 and fast per lane, so a *bulk* mantissa-accumulate (lanes = numbers, planes = digit positions) is plausible only after a scalar pass that locates and
  extracts digits (>= the cost of the current scalar digit loop).  Not measured here (numbers agent's track).  Reductions (ReduceSum etc.) return a
  single double: useful for counts/checksums, e.g. count of quotes = ReduceSum(SelectZero(CmpEq(x,34),1.0)) (`k_cnt1`, 26.9 GB/s per 8B lane).

## 5. Recommendation
Stay with scalar SWAR (and fuse classification into the emitter, as cap.rls does).  Use columns only for bulk reductions or arithmetic over
already-materialised f64 arrays.  Possible micro-win to explore elsewhere: quote-only SWAR runs at 7 GB/s, i.e. the cost is per class; reduce
class count with the `|0x20` trick ({ and [ share a compare, } and ]) and a single range/whitespace test.

## Files
rg.py (node emitter), gen_swar.py/swar.rls (baseline), gen_col.py/col.rls, colfc.rls (kernel + FilterCompact), gen_pipe.py/pipe.rls (naive widen),
gen_p16.py/p16.rls, gen_tile.py/tile.rls (best column design), alias.rls + t_alias.py (overlap guard), t_bool.rls (bool region),
t_fc.py, cbench.c (driver: kinds r=input m=scratch d=denormal-ints; nmode b/k/w/h), ref.c (reference masks), ovh.c (call overhead).
Build: python3 gen_X.py && ../tools/build.sh out NAME X.rls ; ./cbench out/libNAME.so SYMBOL FILE rm w
