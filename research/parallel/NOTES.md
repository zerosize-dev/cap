# Track: parallel (multi-core cap via TaskSpawn) -- NOTES

Machine: 4 vCPU Xeon 2.3 GHz (1 thread/core), shared VM.  Rul 1.2.0.  All numbers medians, built with
`research/tools/build.sh out NAME src/NAME.rls`; drivers in `src/d*.c` (gcc -O2 ... -ldl).

## 1. Facts about Rul concurrency (source cites: /home/user/rul-lang/rul)

* Caps: `TaskSpawn/TaskJoin/ChanSend/ChanRecv` need `CAP_TASK|CAP_DIVERGE` (src/verifier.rs:4729-4732; docs/rul_isa_card_v1.md:18,24,189-203).
  Non-blocking `ChanTrySend/TryRecv`, `SysCpuCount`, `TaskSelf` need only TASK.  `cap_parse` itself must stay CAP_NONE; a separate export is fine.
* **They ARE allowed inside a `--shared` library c_export.**  Verified: t1.rls (spawn/join in c_export) builds and runs.
  In ET_DYN mode workers are real `pthread_create`/`pthread_join` threads (libpthread import; docs isa_card:201, src/aot.rs:2154, 8012-8126, 14726).
  (Static ET_EXEC uses raw SYS_clone, aot.rs:8193-8253.)  Needs libpthread.so.0 at load time (ldd shows it).
* Worker = "share-nothing 1:1".  Worker Func must touch no Input/Output regions, no `pre=leased`, no `pre=owned` on `min_len>0`
  regions (src/verifier.rs:10234-10270).  A worker starts with a zeroed region table (own r15 block): it must `RegionNew` its own
  regions (slots are program-wide, so it can reuse cap's slot numbers 0/1/2 and call the unmodified `cap::parse` -- verified, see 3.4).
* Worker args: <=4 i64 (TaskSpawn b,c + CallArg), return: one i64 (TaskJoin).  Handles are generation-tagged, max 64 live tasks (bytecode.rs:411).
* Worker stack/memory: each spawn does mmap(4K metadata block) + mmap(8 MiB+4K stack, `MAX_STACK_UNITS*8+4096`, aot.rs:8008) + mprotect guard
  (strace: `mmap 8392704`), plus pthread's own stack.  Page-fault cost of fresh region memory is paid on every spawn.
* **No shared regions.**  Regions move between threads only via region channels (`chan N cap=C kind=region:i64 max=M`): ChanSend copies the
  (base,len,cap) descriptor to the ring and zeroes the sender's slot -- zero-copy ownership transfer (aot.rs:6869-6960).
  But c_export caller buffers are *pinned*: `emit_sc_check_not_pinned_reg` traps (exit 74) on ChanSend/Recv/Move/Drop of them in shared-lib mode
  (aot.rs:8795-8806, 6876, 7028); the verifier also forces c_export buf_mut to `pre=owned post=owned` (verifier.rs:2421), i.e. cannot be moved.
  => **a worker can NOT read the caller's input buffer nor write the caller's tape.**  Only the thread running the c_export can.
  Workaround found (see 3.2): pass raw addresses as plain i64 args and let workers call libc `memcpy`/`memmove` through a `worker_safe=true`
  FFI import (`cap FFI`, `ffi 0 lib="libc.so.6" sym="memcpy" params=ptr_mut,i64,i64 ret=i64 worker_safe=true`; FfiBuf ptr_mut takes I64 regions,
  `len` is in *elements*; ptr_ro needs a U8 region).  This is libc copying, not parsing, but it bypasses the ABI's buffer contract
  (caller must pass `(int64_t)ptr`) and needs FFI cap -- a policy call for the lead.
* **No persistent worker pool across C ABI calls.**  Each c_export call mmaps a fresh metadata block + 8 MiB stack and on return the epilogue
  closes all channels, joins every live worker and unmaps `shared_conc` (aot.rs:20782-20830, 6402-6418).  Workers, channels, regions all die per call.
* `pol=multicore` (ExecPolicy::MultiCore) only affects the Tier-2 *interpreter* tile engine (engine.rs:9600-10117); aot.rs has no reference to
  it (grep) => irrelevant for AOT/shared libs.  The only multicore mechanism for AOT is TaskSpawn.

## 2. Measurements (sources: src/t1.rls t3.rls t2(gen_t2.py) t4(gen_t4.py) par_full(gen_par_full.py))

| item | result |
|---|---|
| C ABI call into empty export, `cap NONE` (and cap_parse("[1,2]")) | **6.5 us** (d4.c; = 2 mmap + mprotect + 2 munmap per call, strace) |
| same, lib built with `cap TASK|DIVERGE` | **9.2 us** |
| spawn+join 1 worker (trivial body, in a loop of 2000) | **48.9 us** |
| spawn+join 3 workers (spawned back-to-back, then joined) | **115.5 us** (~38 us marginal/worker; spawns are serial on the caller) |
| 4 workers (par_full1..4 minus kernel, rough) | ~150 us |
| channel RTT, blocking ChanSend/ChanRecv (futex) | **23-24 us** per round trip |
| channel RTT, spin on ChanTryRecv (both sides) | **1.3 us** per round trip (burns a core) |
| libc memcpy 2.25 MB warm (plain C, 1 thread) | 15 GB/s |
| worker copy-in (RegionNew + FFI memcpy from raw caller address) + XOR scan, 3 MB, 1..4 workers, scan-only increment | 18.7 / 42.9 / 68.4 / 88.7 GB/s aggregate (chunks fit L2 => ~linear: 4 cores do scale on this VM) |
| copy-in + copy-out through workers, 2.25 MB (t4) | 1 w: 933 us, 2 w: 628, 3 w: 521, 4 w: 756 (noisy; fresh-page first touch ~1.3 us/4K page dominates, ~2.2 GB/s per worker) |
| 0.63 MB copy-in+out | 347 / 313 / 262 / 373 us (1..4 workers) |
| tiny (32 KB) spawn+copy of 1/2/3/4 workers | 79 / 96 / 220(noise) / 270 us |

### Kernel scaling with the REAL parser (par_full.rls = src/cap.rls + workers, each worker parses the WHOLE doc)
Each worker: RegionNew slots 0/1/2 (src, stack, tape 2*len+2 words), libc memcpy of the doc in, RegionLease, `Call cap::parse` (unmodified), drop.
Result words verified equal to the serial parser for every worker.  (rows = total wall us)

| file | serial cap_parse | 1 worker | 2 workers | 3 workers | 4 workers (each does 100% of the work) |
|---|---|---|---|---|---|
| twitter 631 KB | 832 (0.759 GB/s) | 1303 | 1459 | 1685 | 1913 |
| citm 1727 KB | 1887 (0.915) | 2789 | 2991 | 3181 | 3479 |
| canada 2251 KB | 5300 (0.425) | 7199 | 7252 | 7673 | 7717 |

=> parse compute scales essentially perfectly to 4 vCPU (canada: 4x the total work in +7% wall); the penalty is the *non-compute* part:
1 worker is 0.47 ms (twitter) / 0.90 ms (citm) / 1.90 ms (canada) slower than the same parse on caller buffers = spawn (49 us) + copy-in +
first-touch page faults of the worker's src and tape regions (~0.5-0.85 ns per input byte).  That cost is paid once per call, divides by W
only if the fault work parallelises (it mostly does: 4 workers cost only +0.5-0.7 ms more wall than 1 for 4x the pages).

## 3. Design of a parallel parse scheme

### 3.1 Phases (2-phase speculative, Pison/parse_many style, adapted to share-nothing workers)
0. c_export `cap_parse_par(src_buf_ro, stack_buf_mut, tape_buf_mut, len, src_addr_i64, tape_addr_i64)`; main spawns W-1 (or W) workers up front.
1. Each worker w: RegionNew src chunk (+ small overlap/pad), `memcpy` chunk in from `src_addr + off_w`.  Main parses chunk 0 in place (no copy).
2. Boundary choice: end of chunk = first `,` / newline after the nominal split point.  In-string ambiguity:
   * speculate "out of string" at chunk start (true for ~100% of boundaries in number-heavy files canada/mesh/marine_ik, *false* up to
     ~50-60% of the time in string-heavy twitter/citm);
   * each worker counts unescaped quotes while parsing (cap's string loop already visits every quote) => parity of chunk; main folds parities
     (O(W)) and a chunk whose assumed state was wrong is re-parsed (serially, rare) -- or run a cheap parallel parity pre-pass (phase 1.5, ~0.3 ns/B/core,
     one spin-channel barrier ~1.3 us) to make the speculation exact.
3. Fragment parser (needs a new core: cap::parse assumes document root): a depth-relative PDA.  Emits tape records with chunk-local indices;
   unmatched closers at the start / unmatched openers at the end are listed.  KEY-vs-STRING decided locally (string followed by ':').
   Validation of nesting across boundaries (`]` vs `}`) is done in the stitch from the lists of unmatched tokens.  Cost of stitch is O(#boundary-crossing
   containers) = O(W * depth) -- negligible.
4. Barrier (spin ChanTryRecv, 1.3 us): main prefix-sums tape sizes, sends each worker its global tape base + source byte base.
5. Each worker patches its own tape (add base to byte offsets/matching indices: ~2 ops/record, in worker memory) and `memmove`s it into the caller's
   tape at `tape_addr + 8*base` (FFI, raw address).  Main patches the few cross-chunk OBJ/ARR start/end links and element counts directly in the caller tape.
6. Join, return total tape words.

### 3.2 Why the copies are unavoidable (share-nothing + pinned buffers) -- see section 1.  Raw-address FFI memcpy is the only door.
### 3.3 Cost model (src/model.py).  T = ABI 9 + spawn(W) + (copy-in+tape first-touch)/W + parse/(W*1.07) + copy-out + stitch.
Constants: spawn(4)=150 us, first-touch/copy-in overhead from par_full (above), copy-out ~0.06 ns/B, stitch 20 us + 0.045 ns/B.  W=4.

| file | simdjson | cap 4w, cap/core as today | cap 4w if per-core 2x faster |
|---|---|---|---|
| twitter | 130 us (4.86 GB/s) | 573 us (1.10 GB/s) = 0.23x | 462 us = 0.28x |
| citm | 382 us (4.52) | 1078 us (1.60) = 0.35x | 826 us = 0.46x |
| canada | 1717 us (1.31) | 2296 us (0.98) = 0.75x | 1587 us (1.42) = 1.08x |
| mesh (approx size) | 557 us (1.30) | 907 us (0.80) = 0.61x | 658 us = 0.85x |
| marine_ik (approx size) | 2247 us (1.33) | 3137 us (0.95) = 0.72x | 2132 us (1.40) = 1.05x |

(Serial cap today is 0.15-0.33x of simdjson; 4-way parallelism lifts it to 0.23-0.75x.)
Break-even per-core speed (4 workers): canada ~0.72 GB/s (cap now 0.43), marine_ik ~0.7 (now 0.40), mesh ~0.9 (now 0.39).
Small/string-heavy files cannot win at any per-core speed: fixed parallel cost (ABI 9 + spawn 150 + faults/copies >= ~0.3 ms) exceeds
simdjson's *total* time for twitter (130 us), github_events, gsoc, citm (382 us) -- they are dead on arrival.

### 3.4 Prototype status
Built and run: (a) spawn/join, channels, bandwidth scan, copy-in/out (t1-t4), (b) the unmodified cap::parse running inside workers on
worker-local regions fed by FFI memcpy from the caller address (par_full, results validated).  NOT built: the fragment parser (item 3.1.3),
stitch, speculation check -- a multi-week rewrite of cap's 2900-line core, and the model says it only pays off for >~2 MB number-heavy files
and only if per-core speed first improves ~1.7-2x.

## 4. Verdict
* Technically possible with stock Rul: TaskSpawn works in `--shared` c_exports (pthreads), the real parser runs in workers, compute scales ~4x on 4 vCPU.
* Practical blockers: (1) share-nothing + pinned c_export buffers => every byte must be copied in and the tape copied out, via a libc-memcpy
  FFI hack taking raw pointers as i64 (policy question; breaks the buf_ro/buf_mut contract), (2) no persistent pool: each call pays
  6.5-9 us ABI + ~40 us per spawned worker + fresh-page faults (~0.5-0.85 ns/input byte), (3) a fragment/speculative parser must be written from scratch.
* Result: parallel cap can beat simdjson only on the few big number-heavy files (canada, marine_ik; mesh marginal), and only if single-core
  cap gets ~1.7-2x faster first; with today's cap the model gives 0.72-0.75x of simdjson there and 0.23-0.35x on twitter/citm.
  Recommendation: do NOT pursue as the primary route; revisit as a late add-on for >=2 MB number-heavy inputs after single-core work.
  Single-core improvements transfer directly (the model is linear in per-core speed).
