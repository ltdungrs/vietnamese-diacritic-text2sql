# -*- coding: utf-8 -*-
# F16 D15(1): F1b and F1b' D7 restorer outputs on the 834 T1 dev items outside the 200-item pilot. CPU only, 4 threads, no SQL.
# Re-uses the C7 code verbatim (model loading, yammdd, peterhung, d7) by executing c7_run_restorers.py up to its item loop.
# Output (gitignored, holds question text): ../p0a/items_text/s2_restorer_items.jsonl, one line per item, resumable.
import os, sys, json, time, datetime
HERE = os.path.dirname(os.path.abspath(__file__))
C7 = os.path.join(HERE, "..", "p0a_c7", "c7_run_restorers.py")
src = open(C7, encoding="utf-8").read().split('p = os.path.join(C.TEXT, "p0a_items.json")')[0]
g = {"__file__": C7, "__name__": "c7_lib"}
exec(compile(src, C7, "exec"), g)
C, yammdd, peterhung, d7 = g["C"], g["yammdd"], g["peterhung"], g["d7"]
dev = C.load("with_original_value_dev_vi.json")
pilot, _ = C.sample_t1(dev)
rest = [i for i in range(len(dev)) if i not in set(pilot)]
print("ITEMS total", len(dev), "pilot", len(pilot), "to restore", len(rest), flush=True)
assert len(rest) == 834
out = os.path.join(HERE, "..", "p0a", "items_text", "s2_restorer_items.jsonl")
done = set()
if os.path.exists(out):
    done = {json.loads(l)["idx"] for l in open(out, encoding="utf-8")}
print("resume: done", len(done), flush=True)
with open(out, "a", encoding="utf-8", newline="\n") as f:
    for n, i in enumerate(rest):
        if i in done:
            continue
        q0 = " ".join(C.nfc(dev[i]["question"]).split())
        it = {"idx": i, "db_id": dev[i]["db_id"], "O0": q0, "OFULL": C.strip_full(q0)}
        for name, fn in (("F1b_D7_OFULL", lambda: d7(peterhung, it["OFULL"])), ("F1bp_D7_OFULL", lambda: d7(yammdd, it["OFULL"]))):
            t0, c0 = time.perf_counter(), time.process_time()
            it[name], it[name + "_recase"] = fn()
            it[name + "_wall_ms"] = round((time.perf_counter() - t0) * 1000, 2)
            it[name + "_cpu_ms"] = round((time.process_time() - c0) * 1000, 2)
        f.write(json.dumps(it, ensure_ascii=False) + "\n")
        f.flush()
        if n % 50 == 0:
            print("progress", n, datetime.datetime.now(datetime.timezone.utc).isoformat(), flush=True)
print("DONE", datetime.datetime.now(datetime.timezone.utc).isoformat(), flush=True)
