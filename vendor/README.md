# Vendored toolchain

`vendor/rul` is the Rul compiler (https://github.com/rul-lang/rul, MIT OR Apache-2.0; see
`vendor/rul/LICENSE-MIT`, `vendor/rul/LICENSE-APACHE`, `vendor/rul/NOTICE`), imported from upstream
commit `9902a65` (v1.2.0) without `.git` and `target/`. The pristine import is its own commit; every
change made for cap comes in later commits and is listed below, so it can be offered upstream.

Build: `cargo build --release --manifest-path vendor/rul/Cargo.toml --bin rul`
(the pristine import builds a compiler byte-identical in output to the released `rul 1.2.0`).

## Local changes

### Byte-SIMD and bit-manipulation opcodes (x86-64 AOT; interpreter reference semantics)

| opcode | operands | result |
|---|---|---|
| `Popcnt` 0x93 | `a` = i64 | number of set bits |
| `Tzcnt` 0x94 | `a` = i64 | trailing zeros, 64 for 0 |
| `Lzcnt` 0x95 | `a` = i64 | leading zeros, 64 for 0 |
| `Clmul` 0x96 | `a`, `b` = i64 | low 64 bits of the carry-less product (`pclmulqdq`) |
| `ByteEqMask64` 0x97 | `a` = region slot, `b` = byte offset, `c` = byte | bit i = `bytes[off+i] == c & 0xFF` |
| `ByteLtMask64` 0x98 | same | bit i = `bytes[off+i] < c & 0xFF` (unsigned) |
| `ByteSetMask64` 0x99 | same, `c` = 8 packed bytes | bit i = `bytes[off+i]` is one of the 8 bytes of `c` |

- The mask ops read the region's raw little-endian bytes, whatever its element type. They trap with
  `AOT_EXIT_GATHER_OOB` (71) unless `0 <= off` and `off + 64 <= region byte length`. No capability is needed.
  They are pure reads, forbidden in columnar kernels, and require `proof_idx == 0` (always runtime-checked).
- **`MulHiU`** (0x9A) `a, b` → high 64 bits of the unsigned 128-bit product (`mul`).
- **`ByteLoad64`** (0x9B) `slot, off, disp` → the 8 bytes at byte offset `off + disp`, little-endian,
  any alignment. It traps 71 unless `0 ≤ off+disp` and `off+disp+8 ≤ byte length`. It replaces the
  two-load-and-shift idiom for unaligned reads of an i64 region.
- **Window cache (AVX-512 path)**: consecutive byte-mask ops on the same `(slot, offset node)`, with
  only pure scalar nodes between them, reuse the window already in `zmm20` (and its nibbles in
  `zmm21`/`zmm22`). They skip the bounds check and the load.
- **x86-64 code** is AVX2: `vpbroadcastb`, two 32-byte `vpcmpeqb`/`vpminub`, then `vpmovmskb` and a merge,
  ending in `vzeroupper`. For `ByteSetMask64` with a constant set, only the distinct bytes are compared.
  The bit ops use `popcnt`/`tzcnt`/`lzcnt` (BMI1/ABM) and `pclmulqdq`, so the module needs an x86-64-v3
  CPU (Haswell or later). The AArch64 backend rejects these opcodes (`UnsupportedGraph`).
- **AVX-512BW path.** When the compiling CPU has AVX-512BW (or `RUL_SIMD=avx512`), the byte-mask ops use
  `zmm16..zmm19` and `k1`/`k2` only, which the allocator never touches, so no `vzeroupper` is needed:
  `vpbroadcastb zmm,eax` + `vpcmpeqb k1,zmm,[r11]` (Eq), `vpcmpub` (Lt), and for a constant set of 3–8
  bytes a nibble lookup (`vpshufb` on two 16-byte tables stored inline in `.text`, then `vptestmb`). A
  runtime set, or a constant one with fewer than 3 bytes, ORs per-member compares in `k1`.
  `RUL_SIMD=avx2` forces the AVX2 code. The generated code targets the build host, like `-march=native`.
- **Emitter changes** (generic, not tied to the new opcodes):
  - *Spill forwarding*: a load of a spill slot emitted right after the store to that slot becomes a
    register move (or ALU reg-reg form), avoiding a store-to-load forwarding stall. Control-flow nodes
    reset the tracker, since they can bind a label there. `RUL_NO_SPILL_FWD` disables it.
  - *BMI2 shifts*: variable 64-bit shifts use `shlx`/`shrx`/`sarx` when the build host has BMI2, so
    no more `push rcx; mov rcx, n; shl; pop rcx`. `RUL_NO_BMI2` disables it.
  - *Loop fuel in memory*: a `LoopBound` counter lives in a stack slot (`sub qword [rbp+d],1; jnc`)
    instead of a pinned register, which frees a GPR per nesting level for the loop body. Trap 70 is
    unchanged. `RUL_FUEL_REG` restores the register counter.
  - `RUL_MAX_PIN=n` overrides how many hot locals are pinned to registers (default 7, or 5 with calls).
- **Upstream test suite.** 137 tests pass. The 10 that fail are the ISA-freeze checks, which assert exactly
  105 opcodes (there are now 112).
- Text form: `node $m = ByteEqMask64 i64x1 a=<slot> b=$off c=$byte`, `node $n = Popcnt i64x1 a=$x b=0`.
- Touched: `bytecode.rs` (opcodes), `transpiler.rs` (text form), `verifier.rs` (typing, capability gate,
  columnar ban), `engine.rs` (reference semantics, liveness), `aot.rs` (analysis, liveness, x86 emission).
- Test: `vendor/tests_simd/run.sh` checks 200k random cases (all offsets 0..64, random and constant
  operands) against a C reference, plus the bounds trap.
