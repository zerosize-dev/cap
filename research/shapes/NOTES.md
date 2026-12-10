# Layout-predicted specialized number parsing (research/shapes)

Deliverable: `cap_shapes.rls` (drop-in for src/cap.rls, same exports/ABI, Rul 1.2 stock, CAP_NONE).
Generator: `gen_shapes.py` (uses `gen_core3.py`, `rb.py`); `python3 gen_shapes.py OUT.rls [opt=val..]`, `./mk.sh NAME [opts]` builds out/NAME/libNAME.so.
Defaults (final): `gate=0 nmin=13 ncand=3 skip=1 zmax=0` -> decimals with 13..18 total digits, I<=4 int digits, F<=17.

## Design
- Layout = (I int digits, F frac digits, z = leading-zero-frac class; sign-independent, 'e' forms fall to the general path via the caller's edef).
- Predictor: move-to-front list of 3 layout ids in stack[1024] (8 bits each), parked list in [1025], hold in [1026]. Initialised in func 12 after the capacity check.
- func 11 (num_fast) entry: if list != 0, loop over candidates; BrTable on candidate id to GENERATED code per layout:
  3 aligned windows, structure checks (dot at I, lead byte, terminator non-digit), digit-chunk non-digit flags, constant-shift SWAR cascades,
  Clinger / double-double with constant P=10^F, 1/P, 2^Mx folded; range check on the scaled mantissa elided when provable at generation time; EL fallback reused.
  Any failed check -> next candidate; none -> unchanged general path, whose end (`upd`) re-inserts the exact layout (MTF).
- After an int the list is "parked" (skipped) because int/decimal class is very predictable (P(dec|dec)=.89, P(dec|int)=.09).
- Bit-exact because conversion algorithms/guards are those of cap; all checks are conservative (miss => general path).

## Measured model
Hit saves ~28-32 cycles on a long decimal; failed attempt costs ~24 cycles (mispredicts): chain only pays if first-candidate hit >= ~55%.
Callgrind Ir/number, 100k same-layout numbers (incl ~110 main loop): (2,15) 523->370, (1,6) 404->285, (1,12) 445->313, 0.dddddd 423->285; int layouts no gain (224) -> dropped.
Synthetic 100%-hit rbench GB/s: 15-digit 0.69->0.96, 6-digit 0.42->0.62.
Offline hit stats (MTF3 coverage 94-100% on repetitive files; canada top layout (2,15) 78%; first-position hit: canada ~.78, numbers ~.67, marine/mesh decimals ~.36-.40 (hence nmin filter)).

## Per-file results (rbench GB/s, interleaved median of 5, load ~0.9; noise ~ +-3%)
| file | base | shapes | delta |
|---|---|---|---|
| canada | 0.695 | 0.876 | +26.0% |
| numbers | 0.668 | 0.840 | +25.7% |
| marine_ik | 0.598 | 0.587 | -1.8% |
| mesh | 0.602 | 0.612 | +1.7% |
| mesh.pretty | 0.704 | 0.707 | +0.4% |
| citm_catalog | 1.983 | 1.927 | -2.8% (Ir/B 9.87->10.06) |
| twitter | 1.362 | 1.343 | -1.4% |
| gsoc-2018 | 2.519 | 2.627 | +4.3% (noise) |
Earlier run: github_events -1.1%, update-center +0.6%, random +0.4%.
Ir/B base->shapes: canada 29.02->23.66, marine 31.68->32.86, mesh 36.36->36.21, numbers 32.44->25.99, citm 9.87->10.06, twitter 13.15->13.19.

## Code size
src/cap.rls 8.3k lines/420 KB, ~8k nodes; cap_shapes.rls 12.4k lines/647 KB; .so 70 KB -> 107 KB. With all 78 layouts (nmin=1,zmax=2): ~20k nodes, .so 164-181 KB, and slower on short-decimal files (marine -11%, mesh -4%): i-cache/mispredict cost is real.

## Negative results
- Int layouts: no gain. Gated/confidence variants (s7-s9): lose to ungated (upd/parking overhead). Single candidate + retry: loses. I/z-slot gating: slower.
- All layouts incl. short decimals: marine_ik -10%, mesh.pretty -7%; hence nmin=13. zero-lead z=1,2 layouts hurt mesh.pretty (-5%) -> zmax=0.
- ip=1/P perturbation is NOT detected by tests (double-double self-corrects); Mx+1 likewise equivalent. Mutating P in the Clinger/dd path is caught.

## Correctness (all vs src/cap.rls: tape + result code identical, 0 mismatches)
- chk.sh (bench/data, small, jsontestsuite, fuzz*, big, rnd, tiny, ws): 25491 files, 0 mismatches (final and all-layouts builds).
- gen_layout_tests.py: 116 layout families (I 1..4, F 1..17, z classes), 40k numbers each x 3 seeds (random digits, all 9s, 10^k, 0/9 mixes, near-halfway of adjacent doubles +-1 ulp-of-last-digit, signs) ~14M numbers; plus ~250k short docs per seed with odd terminators (`, ] e5 E-3 .5 .. x`) at buffer end via cmpmany: 0 mismatches.
- numbers/gen_rand.py corpora (rand0-5, randp0-5, rando, randmid): 0 mismatches.
- Bug found by corpus: marine_ik "1,1,1]" taken as 1.1 when dot check was removed; restored dot-byte check.
- Mutation test (P scaled by 1+2^-52 for (2,15)) is caught by both layout and canada files.
