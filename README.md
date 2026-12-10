# cap — a zero-allocation JSON tape parser in Rul

`src/cap.rls` is a `cap NONE` Rul v1.2 module, hand-written in `.rls` text. It parses JSON
into a simdjson-style tape inside caller-owned buffers, and is exported through Rul's C ABI as
`cap_parse`. It does no allocation, needs no capabilities, and every loop is statically
bounded. `rul check` verifies the whole module.

## Using it

```bash
rul link --shared -o cap.rl src/cap.rls
```

```bash
rul build --shared --header cap.h -o libcap.so cap.rl
```

```c
rul_abi_result_t cap_parse(const rul_slice_t *src,   /* A0: i64 words, read-only            */
                           rul_slice_mut_t *stack,   /* A2: >= 2048 i64 words (depth stack) */
                           rul_slice_mut_t *tape,    /* A3: >= 2 * len i64 words            */
                           int64_t len);             /* input length in bytes               */
```

- **Input (A0)**: the bytes, little-endian in u64 words, at least `(len >> 3) + 2` words long.
  Bytes from `len` to the end of the last word must be zero (`ERR_PADDING` otherwise).
  `len` must be 1 to 16,777,200.
- **Result**: `status != 0` is a Rul trap or ABI error. Otherwise `bits` holds either the
  number of tape words used (≥ 2, always even), or `-(pos << 8 | code)`.
- **Error codes**: 1 SYNTAX, 2 UTF8, 3 MAX_DEPTH (> 1024 nesting), 4 UNCLOSED, 5 NUMBER,
  6 STRING, 7 EMPTY, 8 PADDING, 9 CAPACITY. `pos` is the byte offset of the offending
  token.

Two read-only accessors work on a parsed tape (same `src`; `tape` is the words `cap_parse` filled):

```c
/* Decode KEY/STRING record `rec` (escapes, \uXXXX, surrogate pairs) into out.
   Returns bytes written; -1 rec is not a string/key record; -2 out shorter than the raw span
   (decoded <= raw, so a raw-length buffer always suffices).  Unpaired surrogates -> U+FFFD. */
rul_abi_result_t cap_unescape(const rul_slice_t *src, const rul_slice_t *tape,
                              rul_slice_mut_t *out /* u8 */, int64_t rec);
/* Value record index of the first member of object record `obj` whose *decoded* key equals
   key[0..klen).  -1 no such member; -2 obj is not an object start; -3 bad klen.
   Escaped keys are compared by streaming decode, without a buffer. Nested containers are skipped
   in O(1) through their backpatched end index. */
rul_abi_result_t cap_find_key(const rul_slice_t *src, const rul_slice_t *tape,
                              const rul_slice_t *key /* u8 */, int64_t obj, int64_t klen);
```

### Tape (two u64 words per record)

Word 0 holds the tag in bits 63:56, aux in bits 55:48 and a 48-bit value. Word 1 is the
payload.

| tag | record | value | payload |
|---|---|---|---|
| 1 / 3 | `{` / `[` start | index of the matching end record | member / element count |
| 2 / 4 | `}` / `]` end | index of the matching start record | 0 |
| 5 / 6 | key / string | offset of the first content byte | raw byte length (escapes not decoded) |
| 7 | number | offset of the number's first byte | i64 / u64 / f64 bits |
| 8 / 9 | bool / null | 1 = true, 0 = false / 0 | 0 |

- **String aux**: bit 0 is set when the raw span contains a backslash escape, so a
  consumer decodes it lazily, and only when needed.
- **Number aux**: 0 = i64, 1 = u64 (above i64::MAX), 2 = f64. Integers beyond u64 or below
  i64::MIN become f64, as in serde_json. `-0` is f64 −0.0.
- **Inexact flag**: aux bit 3 marks an f64 from a mantissa with more than 19 significant
  digits whose truncation was ambiguous. Such a value is within 1 ULP, and the exact value
  can be reparsed from the source span. With bit 3 clear, every f64 is correctly rounded.

## Design

The module is a single fused pass with SWAR on u64 words, not the two-stage SIMD design.
The Rul 1.2 ISA has no byte-SIMD, movemask, tzcnt, popcnt or clmul; its vector lanes are
f64/mask only. The SWAR stage-1 structural classifier alone ran at 1.53 GB/s. Building and
consuming a separate structural index (A1) cost more than scanning while parsing, so there
is no A1.

- **Strings**: one aligned word per step. Exact zero-byte tests flag `"`, `\`, control bytes
  and non-ASCII bytes. The first flagged byte is found via
  `((iso >> 7) * 0x0001020304050607) >> 56`.
- **UTF-8 runs**: validated by `utf8_run`. It checks four 2-byte sequences per SWAR test
  (Cyrillic, Greek, …), and uses the RFC 3629 table for the rest.
- **Whitespace**: a single space is skipped inline. Longer runs go 8 bytes per step.
- **Numbers**: `num_fast` handles the common shape `-?int(.frac)?` with ≤ 19 significant
  digits:
  - SWAR 8-digit chunks via simdjson's multiply cascade.
  - Floats go through an all-integer Clinger path: `w / 10^k` in f64, then exact bit
    extraction through `trunc(d · 2^M)`, because the ISA has no f64↔i64 bitcast.
  - When that path can't take a value, it falls back to Eisel-Lemire (fast_float's
    table).
  - Exponents, leading zeros, long mantissas and all errors go to the general
    `parse_number`.
  - Loads are arranged so the next chunk address never waits on the current chunk's digit
    count. That removes the latency chain that dominated numbers.json.
- **Structure**: a VALUE loop, plus an AFTER loop for `,`, closing brackets and EOF.
  Container frames sit on the A2 stack, and start/end records are backpatched on close.
- **Loop bounds**: every loop is an outer `LoopBound(64)` × inner `LoopBound(1M)` pair with a
  re-armed step budget. That is how a statically bounded program covers 16 MB inputs.

### Not yet done from the original spec

- A big-decimal fallback that would make the inexact case above exact.

## Tests

Run `cargo test --release` in `harness/`:

| suite | what |
|---|---|
| `jsontestsuite` | nst/JSONTestSuite: 95 `y_` equal to serde_json, 188 `n_` rejected, 35 `i_` pinned. Lone-surrogate escapes are accepted (RFC grammar). The input must be UTF-8. |
| `unit` | Exact tape layout; integer and float edge cases; every error code with its position; depth limit; inputs that cross every loop's step budget (9 MB strings, 1.5 M elements, 9 M-digit numbers); all word alignments; the C-ABI buffer contract. |
| `differential` | Random documents, byte mutations, numbers and serde round-trips against serde_json. `CAP_FUZZ_ITERS` sets the count (default 20 k per test; also run at 200 k). |
| `access` | `cap_unescape` on every string of random, JSONTestSuite and corpus documents vs a reference decoder and serde_json; `cap_find_key` on every key (first-occurrence, prefix/extension near misses, escaped spellings, error codes, 300 k-member objects, 3 MB strings). |
| `corpus` | Each `bench/data` file must equal serde_json at several alignments. |

## Benchmark

Run `tools/fetch_corpus.sh` once. Then, in `harness/`:

```bash
cargo bench --features simdjson -- ../bench/data 1.0
```

The `simdjson` feature needs `SIMDJSON_DIR` pointing at a simdjson checkout, for its
singleheader. The bench compares against:
- the Rul stdlib `json_tape` (driven zero-copy through `bench/baseline/json_tape_cabi.rls`);
- simdjson DOM (C++);
- simd-json, sonic-rs and serde_json (Rust).

Full table: [bench/RESULTS.md](bench/RESULTS.md).

**Against json_tape:** cap is 1.06×–1.83× faster on every file json_tape can parse. cap also
converts every number to i64/u64/f64, which json_tape does not, and it accepts inputs above
json_tape's 512 KiB limit.

**Against the native parsers:** cap runs at 0.15–0.35× simdjson C++, roughly 0.4–0.6× simd-json
and sonic-rs, and 1.5–4× serde_json. Each `cap_parse` call also pays a fixed C-ABI entry cost of
about 5 µs.
