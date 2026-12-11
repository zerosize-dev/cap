# nlb: newline-anchored chunk boundaries for cap_parse_par on string-heavy, pretty-printed docs

Built from par3 (copy of its generators/tools; par3 untouched). Generator: `python3 mkpar3.py out/X.rls [opt=val]; ../tools/build.sh out X out/X.rls`.
Baseline for A/B = `out/libbase3.so` (par3 module built here before any change, gate = density gate).

## Root cause of the fragment failures (verified)
Worker w starts at the first comma found by `prescan(Ns)` assuming the byte at Ns is OUTSIDE a string (func 19, ins0=0).  On gsoc / semanticscholar /
twitter the nominal boundary lies INSIDE a string value (true state 1 at all 3 boundaries of all three docs; `st.py`), so prescan starts at a comma that is
inside the string (or finds the wrong "outside" comma), the fragment parser then parses string text as JSON -> parse error (status 2 -> reason -112 on
worker 1) or the start comma differs from the stop comma of the previous fragment (-2, twitter).  Not a key/value ambiguity, not the virtual frames:
with the exact string state the fragments parse and stitch fine.  Strings are 60-90% of the bytes in these docs, so a random boundary is inside a string with p~0.7 per boundary.

## Fix: newline anchoring (func 30 `snap`)
A raw 0x0A can not occur inside a valid JSON string, so a boundary placed right after '\n' has exact state "outside".  After bounds (func 29) / static table,
`snap(L,K)` moves each B_j (j=1..K-1) forward to just after the next '\n' within `snapw`=16384 bytes (word-at-a-time zero-byte detect), unless that squeezes a chunk below mg.
Prescan/stop logic unchanged (prescan with ins0=0 is now exact; the stitch check start==prev still verifies everything, so an invalid doc where the
'\n' was really inside a string still errors in the fragment that contains it -> sequential fallback gives cap_parse's error).
Snap only runs if the sampler saw newlines (slot5[3]) or chunk size is forced (sweeps).  Forced 4-way chunks now succeed: gsoc, semanticscholar, twitter, citm all mode=1.
Remaining legitimate failures: a boundary with no newline within 16 KB (minified docs) and string values > 16 KB straddling a boundary (prescan/copy window WIN).
