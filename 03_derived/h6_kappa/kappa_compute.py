# -*- coding: utf-8 -*-
# F16 H6 manual audit: unweighted Cohen's kappa between rater1_class and rater2_class (nominal classes, README.txt).
# kappa = (p_o - p_e) / (1 - p_e); p_o = observed agreement; p_e = sum_k p1(k) * p2(k) (each rater's own marginals).
# 95% CI: item bootstrap, B=10,000, numpy default_rng(20261128). Refuses to run on an incomplete or invalid file (no imputation).
# usage: python -I kappa_compute.py --selftest           (SYNTHETIC fixtures only; no human label involved)
#        python -I kappa_compute.py annotation_template.csv   (only after both raters have filled every row)
import sys, csv, numpy as np

CLASSES = ("schema", "value", "structure", "unparsable")
B, SEED = 10000, 20261128


def kappa(r1, r2):
    n = len(r1)
    assert n == len(r2) and n > 0
    po = sum(a == b for a, b in zip(r1, r2)) / n
    pe = sum((r1.count(k) / n) * (r2.count(k) / n) for k in set(r1) | set(r2))
    return (po - pe) / (1 - pe) if pe < 1 else float("nan"), po, pe


def boot_ci(r1, r2):
    idx = np.random.default_rng(SEED).integers(0, len(r1), size=(B, len(r1)))
    ks = np.array([kappa([r1[i] for i in row], [r2[i] for i in row])[0] for row in idx])
    ks = ks[~np.isnan(ks)]
    return float(np.percentile(ks, 2.5)), float(np.percentile(ks, 97.5)), int(len(ks))


def selftest():
    # SYNTHETIC fixture 1: textbook 2x2 table (yes/yes 20, yes/no 5, no/yes 10, no/no 15): p_o=0.70, p_e=0.50, kappa=0.40
    r1 = ["schema"] * 25 + ["value"] * 25
    r2 = ["schema"] * 20 + ["value"] * 5 + ["schema"] * 10 + ["value"] * 15
    k, po, pe = kappa(r1, r2)
    assert abs(po - 0.70) < 1e-12 and abs(pe - 0.50) < 1e-12 and abs(k - 0.40) < 1e-12, (k, po, pe)
    # SYNTHETIC fixture 2: perfect agreement over 4 classes -> 1.0; symmetry kappa(a,b) == kappa(b,a)
    r = ["schema", "value", "structure", "unparsable"] * 5
    assert kappa(r, r)[0] == 1.0
    assert abs(kappa(r1, r2)[0] - kappa(r2, r1)[0]) < 1e-12
    # SYNTHETIC fixture 3: independent raters with identical uniform marginals -> p_o = p_e = 0.25, kappa = 0
    a = [c for c in CLASSES for _ in range(4)]
    b = CLASSES * 4
    k3, po3, pe3 = kappa(a, b)
    assert abs(po3 - 0.25) < 1e-12 and abs(pe3 - 0.25) < 1e-12 and abs(k3) < 1e-12, (k3, po3, pe3)
    lo, hi, nb = boot_ci(r1, r2)
    assert lo < 0.40 < hi
    print(f"SELFTEST PASS (SYNTHETIC fixtures only): fixture1 kappa={k:.4f} p_o={po:.2f} p_e={pe:.2f} boot95%CI[{lo:.4f},{hi:.4f}] B_valid={nb}; "
          f"fixture2 kappa=1.0; fixture3 kappa={k3:.4f}")


def main(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    bad = [r["call_id"] for r in rows if r["rater1_class"].strip() not in CLASSES or r["rater2_class"].strip() not in CLASSES]
    if bad:
        sys.exit(f"REFUSED: {len(bad)} of {len(rows)} rows lack a valid label from both raters (allowed {CLASSES}); first: {bad[:3]}")
    r1 = [r["rater1_class"].strip() for r in rows]
    r2 = [r["rater2_class"].strip() for r in rows]
    k, po, pe = kappa(r1, r2)
    lo, hi, nb = boot_ci(r1, r2)
    print(f"n={len(rows)} cohen_kappa={k:.4f} p_o={po:.4f} p_e={pe:.4f} item-boot95%CI[{lo:.4f},{hi:.4f}] (B={B}, valid {nb})")
    for c in CLASSES:
        print(f"  {c}: rater1={r1.count(c)} rater2={r2.count(c)}")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        selftest()
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit(__doc__ or "usage: kappa_compute.py --selftest | <annotation csv>")
