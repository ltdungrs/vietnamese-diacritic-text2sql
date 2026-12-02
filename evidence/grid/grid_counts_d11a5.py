# -*- coding: utf-8 -*-
# F16 D11a(5): exact call counts of G4', G3', G2+', G1+' under D10 (F1b and F1b' confirmatory on all 4 models) + D11 reuse
# (a D7 restorer cell is one generation per model/item whatever the level, because its input is strip(question) = OFULL).
# Arithmetic only. First reproduces the round-3 / D11 counts (asserted), then the D10+reuse counts. Cell definitions: adm_q2_r3/recost_r3.py.
NT, M, CAP = 1284, 4, 160.0
S_POOLED, S_CONS, S_T2X3 = 1.325, 1.499, 4.497


def total(cells_per_model_item, m1_per_item, repeats):
    return M * NT * cells_per_model_item + NT * m1_per_item + repeats


# round-3 definitions (cells counted as gens + restore calls), verbatim from recost_r3.py
R3 = {"G4": total(4 + 2 + 2 + 2 + 0, 1 + 2 + 2, 200 * 2 * 1 * M * 2),
      "G3": total(4 + 2 + 2 + 2 + 2 + 2, 1, 200 * 2 * 1 * M * 2),
      "G2+": total(8 + 6 + 2, 2 + 2 + 4 + 2, 200 * 2 * 2 * M * 2),
      "G1+": total(8 + 9 + 3, 2 + 3 + 4 + 2, 200 * 2 * 2 * M * 2)}
assert R3 == {"G4": 60980, "G3": 76388, "G2+": 101416, "G1+": 123244}, R3
D10 = {"G4+D10 no reuse": total(4 + 2 + 2 + 4, 1 + 2 + 2, 3200)}
assert D10["G4+D10 no reuse"] == 71252

# D10 + reuse. Per model and item, generation/restore calls:
#   F0 x levels, F2 x levels (distinct prompts per level); F1a x levels (gen) + F1a restore calls (one per level);
#   F1c x levels (MT input not stripped, distinct); F1b x 1, F1b' x 1 (D7 restorers: one generation at OFULL, all levels copy it).
# M1 only: OMIX25 x {F0,F2}, F3 x 4 levels, Hoa-style x {F0,F2} where present; F1b' is no longer M1-only.
def per_model(f0, f2, f1a_levels, f1c_levels):
    return f0 + f2 + 2 * f1a_levels + f1c_levels + 1 + 1


G = {
    "G4'": total(4 + 2 + 2 + 2, 1 + 2 * 2, 3200),
    "G3'": total(4 + 2 + 2 + 2, 1 + 2 * 2, 3200) + 3 * NT * 4,
    "G2+'": total(per_model(4, 4, 2, 2), 2 + 4 + 2, 6400),
    "G1+'": total(per_model(4, 4, 3, 3), 2 + 4 + 2, 6400),
}
# G4' check: F0x4 + F2x2 + F1c x2 + F1b,F1b' x1 each = 10 per model-item; M1 extras: OMIX25 F0 (1) + F1a x2 (2 gens + 2 restore = 4) = 5
assert G["G4'"] == 60980 and G["G3'"] == 76388, G
print("ROUND-3 / D11 COUNTS REPRODUCED:", R3, D10)
print(f"cap {CAP} GPU-h; s/call: pooled {S_POOLED}, conservative {S_CONS}, T2-schema 3x conservative {S_T2X3}")
print(f"{'grid':8s} {'calls':>8s} {'break-even s/call':>18s} {'GPU-h pooled':>13s} {'GPU-h cons.':>12s} {'GPU-h 3x':>9s}   round-3 count")
r3 = {"G4'": 60980, "G3'": 76388, "G2+'": 101416, "G1+'": 123244}
for k, n in G.items():
    print(f"{k:8s} {n:8d} {CAP * 3600 / n:18.2f} {n * S_POOLED / 3600:13.1f} {n * S_CONS / 3600:12.1f} {n * S_T2X3 / 3600:9.1f}   {r3[k]} (delta {n - r3[k]:+d})")
print("NOTES: G1+'/G2+' fall below the round-3 counts because each F1b cell collapses to one generation per model (-2 resp. -1 per item-model) "
      "and F1b' (all models, one generation) replaces the M1-only F1b' x 3/2 levels; F1a restore calls stay (F1a is not a D7 restorer). "
      "The D11 ladder thresholds 4.67/5.68 were kept as conservative; the exact break-evens above are 5.04 / 5.83 s/call.")
