# Research: beating simdjson with stock Rul 1.2

Goal: a cap variant faster than simdjson (C++, icelake kernel) on the benchmark corpus, written
in **stock Rul 1.2.0** (no patches to the Rul compiler/toolchain, no C/asm via FFI doing the
parsing).  Everything must be pushable to this repo.

## Machine
Intel Xeon (Ice Lake) @ 2.30 GHz, **4 vCPU**, AVX-512 present, 15 GB RAM, shared cloud VM.
simdjson DOM parse here: twitter 4.86 GB/s, citm 4.52, canada 1.31, github_events 5.60,
gsoc-2018 5.28, mesh 1.30, marine_ik 1.33, numbers 1.51 (full table: bench/RESULTS.md).
cap today (src/cap.rls, single core, CAP_NONE): 0.39-1.65 GB/s (0.15-0.35x of simdjson).
4.86 GB/s at 2.3 GHz = 2.1 bytes/cycle for the *whole* parse.

## Toolchain
- `rul` 1.2.0 at ~/.local/bin/rul.  Source (read-only reference, DO NOT patch):
  /home/user/rul-lang/rul (docs/rul_isa_card_v1.md, docs/rul_spec_v1.md, src/aot.rs = x86_64
  codegen, src/verifier.rs, src/engine.rs, stdlib/*.rls, perf/*/ examples).
- `rul check --shared f.rls`; build: `research/tools/build.sh OUT NAME f.rls` -> OUT/libNAME.so.
- Throughput: `research/tools/rbench OUT/libNAME.so SYMBOL bench/data/twitter.json 1`
  (C ABI of cap_parse: src i64 words zero-padded >= (len>>3)+2 words, stack i64[2048],
  tape i64[2*len+2], len).  Build rbench: `gcc -O2 -o research/tools/rbench research/tools/rbench.c -ldl`.
- Corpus: /home/user/cap/bench/data/*.json.  Correctness oracle for full parsers:
  `cd harness && cargo test --release` (tests target src/cap.rls).

## Known ISA facts (learned the hard way, see src/cap.rls for working examples)
- Scalar i64/u8 ops only for integer work: Add/Sub/Mul, BitAnd/Or/Xor, Shl/ShrU/ShrS, CmpLt/CmpLtU/
  CmpEq -> mask, Cast (I64<->U8/F64, F64->I64 trunc, Mask->I64), SelectZero, Min/Max.
  No popcnt/tzcnt/clz/clmul/movemask/shuffle, no byte vectors, no f64<->i64 bitcast.
- f64 "column" ops (RegionColumn, CmpEq/CmpLt on columns, MaskAnd/Or, FilterCompact, Gather,
  ReduceSum, Fma, RegionColumnStore) are lowered to AVX2 (4 x f64) - investigate exactly what.
- ConstDataLoad reads embedded data segments (lookup tables).
- Locals are function-scoped; SSA values cannot escape Block/Loop/If.  Callee id < caller id
  (forward calls need DIVERGE).  Internal arity <= 4 (CallArg for args 2-3).
- LoopBound hi <= 1M; long loops = outer LoopBound(64) x inner LoopBound(1M) + step budget.
- Codegen: linear-scan over 10 GPRs + xmm2..15; heavy spilling in big functions.  Each C ABI
  call has a measurable fixed overhead (~ microseconds?) - measure it.
- TaskSpawn/TaskJoin/channels need cap TASK + DIVERGE (not allowed in cap_parse itself, which
  must stay CAP_NONE; a *separate* parallel export is acceptable if documented).

## Rules for agents
- Work ONLY inside your own directory research/<your-track>/ (create it).  Do not edit
  src/, harness/, README.md, or other tracks' dirs.  Do not run git commands (the lead commits).
- Keep a NOTES.md in your dir: what you tried, exact numbers (GB/s, file), what failed and why.
  Negative results are valuable - record them.  Keep the .rls sources that produced numbers.
- Report numbers from rbench (median, 1 s) on at least twitter.json, canada.json, citm_catalog.json.
