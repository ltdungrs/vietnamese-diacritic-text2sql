# -*- coding: utf-8 -*-
"""F16 D11: grid ladder re-derived for the D10 design (both restorers confirmatory), with the O0-reuse rule. CPU, no model.
Cell enumeration of G4 follows adm_q2_r3/recost_r3_stdout.txt verbatim; the script asserts it reproduces 60,980 first."""
NT, M, CAP = 1284, 4, 160.0
def g4(restorers, reuse):
    per_item = 4 + 2                        # F0 x {O0,OMIX50,OTONE,OFULL}; F2 x {O0,OFULL}
    per_item += 2                           # F1c (MT) x {O0,OFULL}: MT input is NOT stripped, distinct prompts
    per_item += restorers * (1 if reuse else 2)   # F1b/F1b' x {O0,OFULL}; under D7 restorer input at O0 == OFULL
    calls = M * NT * per_item
    calls += NT                             # M1 only: F0 x OMIX25 (H2)
    calls += NT * 4                         # M1 only: F1a x {O0,OFULL} = 2 gens + 2 restore calls (F1a is not a D7 restorer)
    calls += 200 * 2 * 1 * 4 * 2            # repeats 200 x {O0,OFULL} x F0 x 4 models x 2
    return calls
base = g4(1, False)
assert base == 60980, base
print("G4 round 3 (F1b only, no reuse) =", base, "-> matches recost_r3 60980")
for r, u, lab in ((2, False, "G4+D10, no reuse"), (2, True, "G4'+D10 with O0-reuse (D11 choice)")):
    c = g4(r, u); print(f"{lab}: calls={c} break-even={CAP*3600/c:.2f} s/call")
f1a_all = 3 * NT * 4
g3 = g4(2, True) + f1a_all
print(f"G3' = G4' + F1a on M2-M4: calls={g3} break-even={CAP*3600/g3:.2f} s/call (round 3: 76388, 7.54)")
pilot_reuse = 2 * 200 * (2 + 2 + 2) + 200 * 3
verify = 200
print(f"P0b pilot under D11: M1,M4 x 200 x [F0,F2 x {{O0,OFULL}} + F1b,F1b' x OFULL] + M1 k=3 O0/F0 = {pilot_reuse}; "
      f"+ reuse-verification M1 x F1b x O0 x 200 = {verify}; total {pilot_reuse+verify}")
print("G2+/G1+ (exploratory expansions): every extra restorer cell they contain collapses under reuse and F1b' M1-only cells are "
      "subsumed by the all-model F1b' arm, so their call counts can only fall vs round 3 (101416, 123244) when F1b at OFULL is the "
      "shared generation; keeping the round-3 thresholds 5.68 / 4.67 s/call is therefore conservative.")
