# -*- coding: utf-8 -*-
# F16 H6 classifier validation (PREREG D24): agreement between the SOLE human rater (column user_class of
# private/annotation_user.csv) and the HIDDEN automatic sqlglot class (03_derived/h6_manual_audit_sample.csv, column auto_class).
# This is a VALIDATION OF THE H6 AUTOMATIC CLASSIFIER, NOT inter-rater reliability.
# kappa = (p_o - p_e) / (1 - p_e) (unweighted Cohen); p_o = raw agreement; p_e = sum_k p_user(k) * p_auto(k).
# 95% CI: item bootstrap, B=10,000, numpy default_rng(20261128). Also prints the 4x4 confusion matrix (rows user, cols auto).
# Refuses to run while any user_class is empty or invalid (no imputation). Writes h6_classifier_agreement.json next to this script.
# usage: python -I kappa_compute.py --selftest                        (SYNTHETIC fixtures only; no human label involved)
#        python -I kappa_compute.py private/annotation_user.csv       (only after every row is labelled)
import os, sys, csv, json, numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
AUTO = os.path.join(HERE, "..", "h6_manual_audit_sample.csv")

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
    rows = list(csv.DictReader(open(path, encoding="utf-8-sig")))
    bad = [r["call_id"] for r in rows if (r.get("user_class") or "").strip() not in CLASSES]
    if bad:
        sys.exit(f"REFUSED: {len(bad)} of {len(rows)} rows lack a valid user_class (allowed {CLASSES}); first: {bad[:3]}")
    ids = [x for x in open(os.path.join(HERE, "sample_200_call_ids.txt"), encoding="utf-8").read().splitlines() if x]
    if [r["call_id"] for r in rows] != ids:
        sys.exit("REFUSED: call_ids differ from sample_200_call_ids.txt (rows edited, reordered or removed)")
    auto = {r["call_id"]: r["auto_class"].strip() for r in csv.DictReader(open(AUTO, encoding="utf-8"))}
    assert set(auto) == set(ids) and all(v in CLASSES for v in auto.values())
    u = [r["user_class"].strip() for r in rows]
    a = [auto[c] for c in ids]
    k, po, pe = kappa(u, a)
    lo, hi, nb = boot_ci(u, a)
    print("H6 CLASSIFIER VALIDATION (single human rater vs automatic sqlglot class; NOT inter-rater reliability)")
    print(f"n={len(rows)} cohen_kappa={k:.4f} raw_agreement={100 * po:.1f}% p_e={pe:.4f} item-boot95%CI[{lo:.4f},{hi:.4f}] (B={B}, valid {nb})")
    cm = {cu: {ca: sum(1 for x, y in zip(u, a) if x == cu and y == ca) for ca in CLASSES} for cu in CLASSES}
    print("confusion matrix (rows = user_class, cols = auto_class):")
    print("  " + " " * 12 + "".join(f"{c:>12}" for c in CLASSES) + f"{'total':>8}")
    for cu in CLASSES:
        print(f"  {cu:<12}" + "".join(f"{cm[cu][ca]:>12}" for ca in CLASSES) + f"{sum(cm[cu].values()):>8}")
    print(f"  {'total':<12}" + "".join(f"{a.count(ca):>12}" for ca in CLASSES) + f"{len(a):>8}")
    out = {"h6_classifier_agreement_kappa": k, "h6_classifier_agreement_kappa_ci_lo": lo, "h6_classifier_agreement_kappa_ci_hi": hi,
           "h6_classifier_agreement_pct": 100 * po, "n": len(rows), "p_e": pe, "bootstrap_B": B, "bootstrap_valid": nb, "seed": SEED,
           "confusion_rows_user_cols_auto": cm, "source_labels": os.path.relpath(path, HERE).replace("\\", "/"),
           "note": "validation of the H6 automatic classifier against one human rater (PREREG D24); not inter-rater reliability"}
    with open(os.path.join(HERE, "h6_classifier_agreement.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        selftest()
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        sys.exit("usage: kappa_compute.py --selftest | private/annotation_user.csv")
