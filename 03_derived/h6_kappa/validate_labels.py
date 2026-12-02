# -*- coding: utf-8 -*-
# F16 PREREG D24: validate the sole rater's label file BEFORE kappa_compute.py. Text-free output only (column names, counts, call_ids);
# never prints question/SQL text and never edits, fills or normalises a label.
# Checks: column set; 200 rows; call_ids == sample_200_call_ids.txt (same order) == private/annotation_user.csv (as generated, sha256
# committed); no duplicate call_id; every user_class exactly one of the 4 classes (blank, case/space variants and other values reported).
# usage: python -I validate_labels.py private/<label file>.csv   (writes validate_labels_stdout.txt)
import csv, hashlib, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
CLASSES = ("schema", "value", "structure", "unparsable")
path = sys.argv[1]
out = []
rows = list(csv.DictReader(open(path, encoding="utf-8-sig", newline="")))
cols = list(rows[0].keys()) if rows else []
ids = [x for x in open(os.path.join(HERE, "sample_200_call_ids.txt"), encoding="utf-8").read().splitlines() if x]
gen = os.path.join(HERE, "private", "annotation_user.csv")
gen_ids = [r["call_id"] for r in csv.DictReader(open(gen, encoding="utf-8-sig", newline=""))]
sha_gen = hashlib.sha256(open(gen, "rb").read()).hexdigest()
sha_committed = open(os.path.join(HERE, "annotation_user.csv.sha256"), encoding="utf-8").read().split()[0]
lab = [r["call_id"] for r in rows]
raw = [r.get("user_class") for r in rows]
blank = [c for c, v in zip(lab, raw) if not (v or "").strip()]
exact = [v for v in raw if v in CLASSES]
variant = [(c, v) for c, v in zip(lab, raw) if v not in CLASSES and (v or "").strip().lower() in CLASSES]
other = [(c, v) for c, v in zip(lab, raw) if (v or "").strip() and (v or "").strip().lower() not in CLASSES]
out.append("file=%s columns=%s" % (os.path.relpath(path, HERE).replace("\\", "/"), cols))
out.append("rows=%d unique_call_ids=%d" % (len(rows), len(set(lab))))
out.append("call_ids == sample_200_call_ids.txt (order): %s ; == private/annotation_user.csv (order): %s" % (lab == ids, lab == gen_ids))
out.append("annotation_user.csv sha256 == committed annotation_user.csv.sha256 (blind file untouched): %s" % (sha_gen == sha_committed))
out.append("user_class exact-valid=%d blank=%d case/space-variant=%d other-invalid=%d" % (len(exact), len(blank), len(variant), len(other)))
out.append("class counts (exact): " + ", ".join("%s=%d" % (k, exact.count(k)) for k in CLASSES))
if blank: out.append("BLANK call_ids: %s" % blank)
if variant: out.append("VARIANT (not changed): %s" % variant)
if other: out.append("INVALID (not changed): %s" % other)
ok = len(rows) == 200 and lab == ids == gen_ids and len(exact) == 200
out.append("RESULT %s" % ("PASS" if ok else "FAIL - no label filled or changed; user must fix"))
print("\n".join(out))
open(os.path.join(HERE, "validate_labels_stdout.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
sys.exit(0 if ok else 1)
