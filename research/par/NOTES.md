# cap_parse_par: one document on up to 4 threads

Files: cap_par.rls (final module), mkpar.py + gen_par.py + rb.py + base0.rls (generator:
`python3 mkpar.py OUT.rls`), cmppar.c (equivalence checker), rbpar.c (bench), gen_docs.py (random doc generator).
Base pin: ../core2/cap_core2.rls (the old src/cap.rls), NOT core3: the fragment parser is derived from the
core2 generator. Tapes of core2 and core3 are bit-identical, so the reference is the same. cap_parse (func 12) is unchanged.
Header is `cap TASK|DIVERGE|FFI`. libc memcpy/memmove/madvise(POPULATE_WRITE) via ffi, data movement only.

## ABI
`cap_parse_par(src buf_ro, stack buf_mut, tape buf_mut, lenx, src_addr, tape_addr)`; same as cap_parse plus:
- lenx = len | knob<<32 (knob 0 = default policy; else forced chunk size, test only; bit30 = runtime weights).
- src_addr/tape_addr: raw addresses of the caller buffers (workers cannot see pinned buffers, they memcpy/memmove by address).
- tape must have >= 2*L + 1536 words (L = number of tape words the doc needs... i.e. cap_parse's tape + 1536 scratch),
  else the sequential path runs. Stack is the usual 2048 words; debug: stack[2040] = 0 seq / 1 par / 2 fallback, stack[2041] = reason.
- Default policy: K=1 below 256 KiB, 2 below 512 KiB, 3 below 1 MiB, else 4 threads.

## Design
Chunk starts at nominal 70/135/198 /256 of the doc (weights tuned; main gets the biggest share since it
needs no copy-in). Worker w>=1: spawn, copy its chunk in with memcpy (positions stay absolute, no patching),
prescan for the first `,` outside a string at >= nominal start (quote/escape aware), parse as a *fragment* in a virtual
frame stack (frame kind unknown until a closer/colon-after-string settles it; unmatched closers become dummy START
slots, unmatched openers are exported). Worker w-1 stops at the first comma token >= N_w without consuming it; main
verifies stop == next start (this subsumes speculation/parity check). Stitch (on main, ~5 us) simulates the global
frame stack over the exported closer/opener lists, checks kinds/depth/limits/EOF, computes bases (prefix sum). Workers
then patch container links (+base) and memmove their records into the caller tape; main fixes cross-fragment links.
ANY doubt (status, mismatch, limit MAXM=48 closers, 64 relative depth, MAXPL, tape scratch) -> discard, run cap::parse.

## Cost breakdown (canada, K=4, prof build)
spawn ~0.2 ms (serial, ~70 us each), worker copy-in 0.15-0.25, parse 0.8-1.0 (page faults inflate it; madvise populate helps a bit),
stitch 5 us, patch+copy-out ~0.1, join/teardown 0.2-0.3. Total ~1.55-1.85 ms vs 3.2 ms sequential.
Negative results: THP regions (no gain, noisy), K=2/3 on canada (worse than 4), giving the last worker more (worse).

## Numbers (4 vCPU, 1 s medians, rbpar; run with no other jobs visible in top, load avg decaying from my own earlier runs 1.3)
| file | simdjson | cap_parse 1 core | cap_parse_par | path |
|---|---|---|---|---|
| canada | 1.33 GB/s 1.66 ms | 0.70 GB/s 3.23 ms | 1.22 GB/s 1.84 ms (best runs 1.55-1.6) | par |
| marine_ik | 1.36 / 2.2 ms | 0.62 / 4.8 ms | 0.96 / 3.11 ms | par |
| mesh | 1.38 / ~0.52 ms | 0.60 / 1.21 ms | 0.71 / 1.02 ms | par |
| citm_catalog | 4.48 | 1.89 / 0.92 ms | 1.50 / 1.16 ms | par, SLOWER |
| gsoc-2018 | 5.05 | 2.54 / 1.31 ms | 0.88 / 3.80 ms | fallback (reason -1) |
| twitter | - | 1.34 / 0.47 ms | 0.46 / 1.38 ms | fallback (-2) |
| numbers | - | 0.66 / 229 us | 0.65 (below threshold, seq) | seq |
Fallback rate on the 7 real files: 2/7 fall back (gsoc, twitter), 1 sequential by size; 0 of 516/312/984/792 timed
iterations on the par files fell back. A fallback costs 2-3x (wasted par work + sequential).

## Correctness evidence (cap_parse_par vs cap_parse, tape words + result, poisoned tape): 0 mismatches everywhere
- jsontestsuite + bench/data/small, forced-chunk sweep (boundaries at ~every offset): 322 files, 4326 runs.
- core/out/fuzz1 (4864 files, 256k runs), fuzz2 (6000 files, 1.44M runs), fuzz3 (6000 files, 1.44M runs).
- gen_docs.py random valid + mutated docs: 4500 files, 842k runs; plus a -t7 sweep.
- Default-knob on all 23 bench/data files, identical. Repeated 300x on canada/mesh/marine_ik (3 files each, all par, 0 fallback)
  and 30x on six large files: no mismatch, no hang.
Many sweep runs fall back (forced tiny chunks defeat speculation / sync); the safety net is what guarantees equality there.
I did not separately prove that every worker status-2 on a valid doc is legitimate (tiny chunks inside strings/escapes
are the expected cause); correctness does not depend on it.

## Verdict
Beats simdjson only marginally/noisily on canada (1.55-1.85 ms vs 1.66); does not beat it on marine_ik or mesh;
string-heavy files (citm, gsoc, twitter) lose. Only worthwhile for large, number-dominated docs; the default policy is size-only,
so a caller should not use it blindly on string-heavy input.
