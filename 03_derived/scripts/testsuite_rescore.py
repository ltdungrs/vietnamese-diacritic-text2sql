# -*- coding: utf-8 -*-
# F16 test-suite (distilled-DB) re-scoring of the stored grid SQL. CPU only, no model call, evidence/grid is read-only.
# Comparison = official taoyds/test-suite-sql-eval exec_eval.eval_exec_match semantics (commit e97acc546ecb, functions loaded
# by AST through evidence/p0b/p0b_exec_eval.py, file sha256 asserted there): postprocess, remove_distinct (keep_distinct=False),
# plug_value=False, order matters iff gold has ORDER BY, bag-semantics result_eq, prediction must match gold on EVERY .sqlite file
# in database/<db_id>/ (sorted names, stop at first failure). Deviation (DEVIATION_DRAFT.txt): the official code asserts that gold
# executes on every test DB; here a test DB on which gold errors or exceeds the 30 s deadline is dropped for that item and counted.
# usage: python -I testsuite_rescore.py --tsdb D:\f16_tools\testsuite_db\database --spider-db D:\f16_data\spider\spider_data\database
#        --out <03_derived/testsuite> [--sources M1 M2 M3 M4 M1f1a] [--workers 4]
import argparse, csv, datetime, hashlib, json, math, os, random, sys, time
from collections import defaultdict
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
sys.path.insert(0, os.path.join(TOPIC, "evidence", "p0b"))
sys.path.insert(0, os.path.join(TOPIC, "evidence", "p0a"))
import p0a_common as C  # noqa: E402

E = None
TSDB = None


def init(tsdb):
    global E, TSDB
    import p0b_exec_eval as E_
    E = E_
    TSDB = tsdb


def classify(flag, den):
    if flag != "exception":
        return "ok"
    return "timeout" if "interrupted" in den else "error"


def score_item(job):
    idx, db_id, gold, preds = job
    g = E.ns["postprocess"](gold)
    g = E.remove_distinct(g)
    order_matters = "order by" in g.lower()
    d = os.path.join(TSDB, db_id)
    dbs = sorted(b for b in os.listdir(d) if ".sqlite" in b)
    gden, n_gerr, n_gto = [], 0, 0
    for b in dbs:
        f, den = E.run(os.path.join(d, b), g)
        c = classify(f, den)
        if c == "ok":
            gden.append((b, den))
        elif c == "timeout":
            n_gto += 1
        else:
            n_gerr += 1
    out = {}
    for psql in preds:
        p = E.remove_distinct(E.ns["postprocess"](psql))
        if not gden:
            out[psql] = (0, "gold_unscorable", "")
            continue
        if not p.strip():
            out[psql] = (0, "empty", "")
            continue
        res = (1, "match", "")
        for b, gd in gden:
            f, pd = E.run(os.path.join(d, b), p)
            c = classify(f, pd)
            if c != "ok":
                res = (0, "exec_timeout" if c == "timeout" else "exec_error", b)
                break
            random.seed(E.SEED)
            if not E.ns["result_eq"](gd, pd, order_matters=order_matters):
                res = (0, "mismatch", b)
                break
        out[psql] = res
    return idx, len(dbs), len(gden), n_gerr, n_gto, out


def mcnemar_exact(b, c):
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def sha_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tsdb", required=True)
    ap.add_argument("--spider-db", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--sources", nargs="+", default=["M1", "M2", "M3", "M4", "M1f1a"])
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--max-items", type=int, default=0, help="smoke test only: score the first N items")
    a = ap.parse_args()
    t0 = time.time()
    print("START", datetime.datetime.now().isoformat(timespec="seconds"), "tsdb", a.tsdb, flush=True)
    dev = C.load("with_original_value_dev_vi.json")
    gold = {i: (x["db_id"], x["query"]) for i, x in enumerate(dev)}

    calls = []
    for s in a.sources:
        ex = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, f"g4p_flags_{s}.csv"), encoding="utf-8"))}
        seen = set()
        for line in open(os.path.join(GRID, "gen_text", f"g4p_gen_{s}.jsonl"), encoding="utf-8"):
            g = json.loads(line)
            cid = g["call_id"]
            assert cid not in seen, cid
            seen.add(cid)
            model, arm, level, run, item = cid.split("|")
            assert item.startswith("T1")
            sh = hashlib.sha256(g["sql"].encode("utf-8")).hexdigest()
            assert ex[cid]["sql_sha256"] == sh, cid
            calls.append((s, cid, model, arm, level, run, int(item[2:]), g["sql"], int(ex[cid]["ex"]), sh))
        assert seen == set(ex), s
        print("LOADED", s, len(seen), flush=True)

    used_db = sorted({gold[c[6]][0] for c in calls})
    print("\n== test-suite DB inventory (db_ids used by the grid) ==")
    n_files = 0
    for db in used_db:
        fs = sorted(b for b in os.listdir(os.path.join(a.tsdb, db)) if ".sqlite" in b)
        n_files += len(fs)
        orig_ts = os.path.join(a.tsdb, db, db + ".sqlite")
        orig_sp = os.path.join(a.spider_db, db, db + ".sqlite")
        same = os.path.exists(orig_ts) and sha_file(orig_ts) == sha_file(orig_sp)
        print(f"{db:28s} files={len(fs):3d} original_in_suite={os.path.exists(orig_ts)} identical_to_D9_copy={same}")
    print("db_ids", len(used_db), "sqlite files", n_files, flush=True)

    byidx = defaultdict(set)
    for c in calls:
        byidx[c[6]].add(c[7])
    jobs = [(i, gold[i][0], gold[i][1], sorted(byidx[i])) for i in sorted(byidx)]
    if a.max_items:
        jobs = jobs[:a.max_items]
        keep = {j[0] for j in jobs}
        calls = [c for c in calls if c[6] in keep]
    print("items", len(jobs), "unique (item, sql) pairs", sum(len(j[3]) for j in jobs), "calls", len(calls), flush=True)
    res = {}
    with Pool(a.workers, initializer=init, initargs=(a.tsdb,)) as pool:
        for k, r in enumerate(pool.imap_unordered(score_item, jobs, chunksize=1)):
            res[r[0]] = r
            if k % 100 == 0:
                print("  progress", k, round(time.time() - t0, 1), "s", flush=True)
    t_score = time.time() - t0

    os.makedirs(a.out, exist_ok=True)
    rows = defaultdict(list)
    for s, cid, model, arm, level, run, idx, sql, ex, sh in calls:
        _, n_db, n_used, n_gerr, n_gto, out = res[idx]
        ts, st, fdb = out[sql]
        rows[s].append((cid, ts, st, ex, n_db, n_used, n_gerr, n_gto, fdb, sh))
    for s in a.sources:
        with open(os.path.join(a.out, f"ts_flags_{s}.csv"), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["call_id", "ts", "ts_status", "ex", "n_db", "n_db_used", "n_gold_error", "n_gold_timeout", "first_fail_db", "sql_sha256"])
            w.writerows(rows[s])

    print("\n== gold execution on test-suite DBs (per item, T1 items used by the grid) ==")
    it = [res[i] for i in sorted(res)]
    print("items", len(it), "items with >=1 dropped test DB (gold error/timeout)", sum(1 for r in it if r[3] + r[4] > 0),
          "dropped DB instances: gold_error", sum(r[3] for r in it), "gold_timeout", sum(r[4] for r in it),
          "items gold_unscorable (no usable DB)", sum(1 for r in it if r[2] == 0))
    print("test DBs per item: min", min(r[1] for r in it), "max", max(r[1] for r in it), "total item-DB pairs", sum(r[1] for r in it))

    allr = [(s, r) for s in a.sources for r in rows[s]]
    st = defaultdict(int)
    for _, r in allr:
        st[r[2]] += 1
    print("\n== TS status over all calls ==", dict(sorted(st.items())))
    print("cross-check TS=1 & EX=0 (should be 0 when the original DB is in the suite):", sum(1 for _, r in allr if r[1] == 1 and r[3] == 0))
    print("EX=1 & TS=0 (EX false positives caught by the test suite):", sum(1 for _, r in allr if r[1] == 0 and r[3] == 1))

    cell = defaultdict(lambda: [0, 0, 0])
    per = {}
    for s, cid, model, arm, level, run, idx, sql, ex, sh in calls:
        ts = res[idx][5][sql][0]
        k = (model, arm, level, run)
        cell[k][0] += 1
        cell[k][1] += ex
        cell[k][2] += ts
        per[(model, arm, level, run, idx)] = (ex, ts)
    print("\n== TS accuracy per cell (model x arm x level x run), T1 ==")
    for k in sorted(cell):
        n, e, t = cell[k]
        print(f"{k[0]} {k[1]:5s} {k[2]:6s} {k[3]}: n={n:4d} EX={e:4d}/{n} = {e / n:.4f}  TS={t:4d}/{n} = {t / n:.4f}  EX-TS={(e - t) / n:.4f}")

    print("\n== RQ1: F0, r0, O0 vs OFULL, paired on T1 items; drop = acc(O0) - acc(OFULL); exact McNemar two-sided ==")
    for m in sorted({c[2] for c in calls}):
        ids = sorted(i for (mm, ar, lv, rn, i) in per if (mm, ar, lv, rn) == (m, "F0", "O0", "r0") and (m, "F0", "OFULL", "r0", i) in per)
        if not ids:
            continue
        n = len(ids)
        for j, name in ((0, "EX"), (1, "TS")):
            a0 = sum(per[(m, "F0", "O0", "r0", i)][j] for i in ids)
            a1 = sum(per[(m, "F0", "OFULL", "r0", i)][j] for i in ids)
            b = sum(1 for i in ids if per[(m, "F0", "O0", "r0", i)][j] == 1 and per[(m, "F0", "OFULL", "r0", i)][j] == 0)
            c = sum(1 for i in ids if per[(m, "F0", "O0", "r0", i)][j] == 0 and per[(m, "F0", "OFULL", "r0", i)][j] == 1)
            print(f"{m} {name}: n={n} O0={a0}/{n}={a0 / n:.4f} OFULL={a1}/{n}={a1 / n:.4f} drop={(a0 - a1) / n:.4f} "
                  f"({a0 - a1} items) discordant b(O0 only)={b} c(OFULL only)={c} p_exact={mcnemar_exact(b, c):.3g}")
    print(f"\nWALL_CLOCK rescore_s={t_score:.1f} total_s={time.time() - t0:.1f} workers={a.workers}")
    print("END", datetime.datetime.now().isoformat(timespec="seconds"))


if __name__ == "__main__":
    main()
