# Rul toolchain research before porting (Rul 1.2.0, upstream main 9902a65, 2026-12-10)

Sources: github.com/rul-lang/rul (CHANGELOG.md, ROADMAP.md, CONTRIBUTING.md,
docs/rul_isa_card_v1.md, docs/rul_spec_v1.md, docs/rul_v1_1_v1_2_rfc.md, src/*).
rul-lang.org llms-full.txt / spec are stale (still v0.4.0, 29 opcodes).

## Versions
- 1.2.0 (2026-12-09) is latest; main has only an issue-reporter commit since.
- 1.1: C-ABI shared libs (`rul build --shared --header`), worker_safe FFI,
  FuncProofBase, const/record, stdlib/slab.
- 1.2: macOS/Windows targets, stdlib json_tape / http_client / ws_frame / tls.
  No new SIMD/bit opcodes; no .rl format change.

## Native code generation (AOT)
- Single-pass direct emitter, no LLVM, no IR, no inlining (ROADMAP non-goal).
- Targets: x86_64 (AVX2 ymm + SSE2), aarch64 (NEON), aarch64-macos, x86_64-windows.
- No AVX-512/EVEX emission anywhere.
- Columnar f64 pipelines: Tier0 / Tier1 stencil / Tier2 L1-tile fuser / AVX2 AOT.
  Structured scalar code (loops, bytes): "Tier 0 == AOT" only, linear-scan over
  10 GPRs. Byte loops are not vectorized (`rul build` reports SIMD=false).
- `rul autotune` only applies to columnar f64 programs; it rejects structured code.

## Ops relevant to a JSON parser
- Lanes: f64x1/x4/x8, i64x1, u8x1, maskx1/x4/x8. No u8xN / i64xN vectors.
- Scalar int: BitAnd/Or/Xor, Shl, ShrU/ShrS, CmpLtU, MaskNot, Cast, Div, Rem.
- Missing: popcnt, tzcnt, lzcnt, pext/pdep, rotate, clmul, shuffles/permutes,
  compress/expand on bytes, gf2p8. (Our old vendored patches 5f3db90/8c16a23/
  316623e/04e7543 added several of these; they are not upstream.)
- No inline asm / intrinsics mechanism.

## FFI / C ABI
- `ffi <id> lib= sym= params=<i64|f64|ptr_ro|ptr_nul|ptr_mut,...> ret=...`, <=6 params,
  `FfiBuf` + `FfiCall`, requires `cap FFI`; dynamic linking.
- `c_export` + `rul build --shared --header`; returns rul_abi_result_t
  {int32 status; uint32 reserved; uint64 bits}; prologue validates slices.

## Verifier constraints for hot loops
- Loop needs `proof rule=loop_bound hi<=1_000_000` unless `cap DIVERGE`.
- RegionLoad/Store bounds-checked (trap 71) unless region_index_in_bounds with
  hi <= min_len.
- 64 locals, FuncSig arity <= 4, 64 region slots <= 256 MiB, call depth 4096.
- SSA values do not escape Block/Loop; loop-carried state via LocalSet/LocalGet.

## Upstream path for SIMD
- Ideas go to GitHub Discussions (Ideas category) first.
- PR bar: safe Rust only, O(N) verifier, Tier0==Tier1==Tier2==AOT equality,
  identical semantics on all 4 targets (NEON + Windows), opt-in minor header bump.
  An x86-only AVX-512 op set would need portable semantics + scalar/NEON lowering.

## Consequences for the port
1. Pure upstream Rul 1.2: scalar parser only (like stdlib/json_tape.rls); the
   C-reference SIMD design cannot be expressed. Expect far slower than simdjson.
2. Rul + FFI to a C kernel: violates the "no parsing in C in the product" rule.
3. Portable SIMD opcodes (vendored compiler from 2622cbd, rebased on 1.2.0,
   proposed upstream): the only route that keeps parsing in Rul and keeps the
   C-reference speed. Needed minimal op set (from the C design): 64-byte
   load + byte-compare/range -> u64 mask, popcnt/tzcnt, clmul (prefix-xor),
   byte compress / permute (vpermb/vpcompressb), mulhi, maddubs-style digit fold.
