# -*- coding: utf-8 -*-
# F16 G4' EX scoring (PREREG D12(5)-(6), unchanged evaluator p0b_exec_eval.py). CPU only, no model call.
# usage: python -I g4p_score.py M1 [M4 ...]  -> g4p_flags_<M>.csv (text-free: call_id, ex, ex_strict, status, sql_sha256). Resumable.
import os, sys, csv, json, datetime, hashlib
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))
sys.path.insert(0, os.path.join(HERE, "..", "p0a"))
import p0a_common as C
DB = r"D:\f16_data\spider\spider_data\database"
GOLD = None


def init():
    global GOLD, E
    import p0b_exec_eval as E_
    E = E_
    dev = C.load("with_original_value_dev_vi.json")
    GOLD = {i: (d["db_id"], d["query"]) for i, d in enumerate(dev)}


def score(job):
    cid, item_set, idx, sql = job
    db, q = GOLD[int(idx)]
    p = os.path.join(DB, db, db + ".sqlite")
    try:
        ex, status = E.ex_match(p, sql, q)
        exs = E.ex_match(p, sql, q, keep_distinct=True)[0]
    except AssertionError:
        ex, exs, status = 0, 0, "gold_error"
    return cid, ex, exs, status, hashlib.sha256(sql.encode("utf-8")).hexdigest()


if __name__ == "__main__":
    man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8"))}
    for m in sys.argv[1:]:
        out = os.path.join(HERE, f"g4p_flags_{m}.csv")
        done = set()
        if os.path.exists(out):
            done = {r["call_id"] for r in csv.DictReader(open(out, encoding="utf-8"))}
        jobs = []
        for line in open(os.path.join(HERE, "gen_text", f"g4p_gen_{m}.jsonl"), encoding="utf-8"):
            g = json.loads(line)
            if g["call_id"] in done:
                continue
            r = man[g["call_id"]]
            assert r["item_set"] == "T1"
            jobs.append((g["call_id"], r["item_set"], r["idx"], g["sql"]))
        print("SCORE", m, "todo", len(jobs), "done", len(done), datetime.datetime.now().isoformat(timespec="seconds"), flush=True)
        new = not os.path.exists(out)
        with open(out, "a", newline="", encoding="utf-8") as f, Pool(4, initializer=init) as pool:
            w = csv.writer(f)
            if new:
                w.writerow(["call_id", "ex", "ex_strict", "status", "sql_sha256"])
            for k, row in enumerate(pool.imap(score, jobs, chunksize=8)):
                w.writerow(row)
                if k % 500 == 0:
                    f.flush()
                    print("  progress", m, k, datetime.datetime.now().isoformat(timespec="seconds"), flush=True)
        print("SCORE_DONE", m, datetime.datetime.now().isoformat(timespec="seconds"), flush=True)
