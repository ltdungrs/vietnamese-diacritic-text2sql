# -*- coding: utf-8 -*-
# F16 H6 classifier validation (PREREG D24): build the single-rater annotation file for the 200 blind call_ids.
# Columns: call_id, question (Vietnamese, exactly as given to the model = the OFULL prompt line), predicted_sql, gold_sql,
# schema_excerpt (CREATE TABLE blocks of the prompt for tables named in gold or prediction; whole schema if none match),
# user_class (EMPTY), user_note (EMPTY). The automatic class is NOT read and NOT written (blind).
# Output is private (dataset text + model generations, licence unclear): private/annotation_user.csv, gitignored.
# Refuses to overwrite an existing file (it may hold human labels). Writes annotation_user.csv.sha256 next to this script (committed).
# usage: D:\f16_tools\venv_prompts\Scripts\python.exe -I make_annotation_file.py
import os, re, sys, csv, json, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
RAW = os.path.join(TOPIC, "evidence", "adm_q2", "data_inventory_raw")
OUT_DIR = os.path.join(HERE, "private")
OUT = os.path.join(OUT_DIR, "annotation_user.csv")
Q_RE = re.compile(r"^-- Question \(Vietnamese\): (.*)$", re.M)
TBL_RE = re.compile(r"((?:-- table: [^\n]*\n)?CREATE TABLE (\S+) \(.*?\n\);)", re.S)


def excerpt(prompt, gold, pred):
    schema = prompt.split("/* 3 sample rows")[0]
    blocks = TBL_RE.findall(schema)
    assert blocks, "no CREATE TABLE in prompt"
    text = (gold + " " + pred).lower()
    keep = [b for b, name in blocks if re.search(r"(?<![\w])" + re.escape(name.strip('"`[]').lower()) + r"(?![\w])", text)]
    return "\n".join(keep or [b for b, _ in blocks])


def main():
    if os.path.exists(OUT):
        sys.exit(f"REFUSED: {OUT} exists (may hold human labels); delete it by hand to regenerate")
    ids = [x for x in open(os.path.join(HERE, "sample_200_call_ids.txt"), encoding="utf-8").read().split("\n") if x]
    assert len(ids) == 200 and len(set(ids)) == 200
    want = set(ids)
    prompts = {}
    for line in open(os.path.join(GRID, "gen_text", "g4p_prompts.jsonl"), encoding="utf-8"):
        d = json.loads(line)
        if d["call_id"] in want:
            prompts[d["call_id"]] = d["prompt"]
    preds = {}
    for m in sorted({c.split("|")[0] for c in ids}):
        for line in open(os.path.join(GRID, "gen_text", f"g4p_gen_{m}.jsonl"), encoding="utf-8"):
            d = json.loads(line)
            if d["call_id"] in want:
                preds[d["call_id"]] = d.get("sql") or ""
    dev = json.load(open(os.path.join(RAW, "with_original_value_dev_vi.json"), encoding="utf-8"))
    man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, "g4p_manifest.csv"), encoding="utf-8"))}
    assert set(prompts) == want and set(preds) == want, (len(prompts), len(preds))
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, lineterminator="\r\n")
        w.writerow(["call_id", "question", "predicted_sql", "gold_sql", "schema_excerpt", "user_class", "user_note"])
        for c in ids:
            idx = int(c.split("|")[4][2:])
            q = Q_RE.findall(prompts[c])
            assert len(q) == 1, c
            assert int(man[c]["idx"]) == idx and dev[idx]["db_id"] == man[c]["db_id"], c
            gold = dev[idx]["query"]
            w.writerow([c, q[0].strip(), preds[c], gold, excerpt(prompts[c], gold, preds[c]), "", ""])
    h = hashlib.sha256(open(OUT, "rb").read()).hexdigest()
    with open(os.path.join(HERE, "annotation_user.csv.sha256"), "w", encoding="utf-8", newline="\n") as f:
        f.write(f"{h}  annotation_user.csv\n")
    print(f"wrote {OUT} rows=200 sha256={h} (user_class/user_note empty; automatic class not included)")


if __name__ == "__main__":
    main()
