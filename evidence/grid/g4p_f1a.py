# -*- coding: utf-8 -*-
# F16 F1a runner (PREREG D18-DRAFT + D18-APPROVED). M1 only, levels O0/OFULL, 1034 T1 items. Step 1: same-model diacritic restoration
# (n_predict 128); step 2: F0 SQL prompt with the restored question (n_predict 512). Resumable (per-call jsonl), GPU_LOCK F16.
# usage: python -I g4p_f1a.py <llama-server.exe> [--wait-lock-minutes N]
import os, sys, csv, json, time, subprocess, datetime, re
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))
import p0b_common as P
import p0a_common as C
from transformers import AutoTokenizer

SERVER = sys.argv[1]
WAIT = float(sys.argv[sys.argv.index("--wait-lock-minutes") + 1]) if "--wait-lock-minutes" in sys.argv else 0
PORT, SEED = 8716, 20261128
GEN = os.path.join(HERE, "gen_text")
LOCK = [sys.executable, "-I", os.path.join(HERE, "..", "p0b", "gpu_lock_f16.py")]
SYSTEM_R = "You are a Vietnamese text editor."
USER_R = ("Restore the missing Vietnamese diacritics (tone marks, vowel marks and the letter đ) in the question below. Do not translate it, "
          "do not answer it, and do not add, remove or reorder words. Keep numbers, punctuation, quoted values and capitalisation as they are. "
          "Return only the restored question on one line.\nQuestion: {question}")
PREFIX = re.compile(r"^\s*(question|câu hỏi)\s*:\s*", re.I)
assert "D18-APPROVED" in open(os.path.join(HERE, "..", "..", "PREREG_P0a_N3.md"), encoding="utf-8").read(), "F1a not approved"
pin = json.load(open(os.path.join(HERE, "g4p_pins.json")))["M1"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def post(body, timeout=600):
    import urllib.request
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/completion", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def healthy():
    import urllib.request
    try:
        return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5)).get("status") == "ok"
    except Exception:
        return False


def gen(prompt, n):
    body = {"prompt": prompt, "n_predict": n, "temperature": 0.0, "top_k": 1, "top_p": 1.0, "min_p": 0.0, "repeat_penalty": 1.0,
            "seed": SEED, "cache_prompt": True, "stream": False}
    t0 = time.perf_counter()
    r = post(body)
    return r, time.perf_counter() - t0


def clean(out, source):
    lines = [l for l in out.strip().splitlines() if l.strip()]
    if not lines:
        return source, "empty"
    s = PREFIX.sub("", lines[0].strip()).strip().strip("`\"'“”‘’").strip()
    if not s:
        return source, "empty"
    return P.d10(C.nfc(s), source), "ok"


def words_fold(x):
    return [C.fold(w) for w in P.resp(x).split()]


def main():
    dev = C.load("with_original_value_dev_vi.json")
    tables = {t["db_id"]: t for t in C.load("with_original_value_tables_vi.json")}
    tok = AutoTokenizer.from_pretrained(os.path.join(P.TOK, "M1"))
    items = sorted(range(len(dev)), key=lambda i: (dev[i]["db_id"], i))
    rp, sp = os.path.join(GEN, "g4p_f1a_restore_M1.jsonl"), os.path.join(GEN, "g4p_gen_M1f1a.jsonl")
    cp = os.path.join(HERE, "g4p_calls_M1f1a.csv")
    rdone = {json.loads(l)["call_id"]: json.loads(l) for l in open(rp, encoding="utf-8")} if os.path.exists(rp) else {}
    sdone = {json.loads(l)["call_id"] for l in open(sp, encoding="utf-8")} if os.path.exists(sp) else set()
    print("RUN_UTC", now(), "restore done", len(rdone), "sql done", len(sdone), flush=True)
    import hashlib
    hh = hashlib.sha256()
    with open(pin["path"], "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            hh.update(b)
    print("GGUF M1", hh.hexdigest(), "OK" if hh.hexdigest() == pin["sha256"] else "MISMATCH", flush=True)
    assert hh.hexdigest() == pin["sha256"]
    logf = open(os.path.join(GEN, "g4p_server_M1_f1a.txt"), "a", encoding="utf-8")
    args = [SERVER, "-m", pin["path"], "--host", "127.0.0.1", "--port", str(PORT), "-c", "4096", "-np", "1", "-ngl", "99", "-t", "4", "-tb", "4",
            "-b", "2048", "-ub", "512", "--seed", str(SEED), "-fa", "on", "-fit", "off", "-cram", "0", "--no-webui"]
    print("SERVER_CMD", " ".join(args), flush=True)
    assert not healthy(), "port already serves a model (another F16 run is active): refusing to start"
    srv = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, cwd=os.path.dirname(SERVER))
    try:
        for _ in range(300):
            if srv.poll() is not None or healthy():
                break
            time.sleep(1)
        assert healthy(), "server did not start"
        print("SERVER_UP", flush=True)
        for _ in range(2):
            gen("-- warm-up\nSELECT 1;", 8)
        cf = open(cp, "a", newline="", encoding="utf-8")
        cw = csv.writer(cf)
        if os.path.getsize(cp) == 0:
            cw.writerow(["call_id", "step", "level", "idx", "prompt_sha256", "prompt_n", "tokens_cached", "prompt_ms", "predicted_n", "predicted_ms",
                         "wall_s", "stop_type", "out_sha256", "status", "word_drop", "edit"])
        rf, sf = open(rp, "a", encoding="utf-8"), open(sp, "a", encoding="utf-8")
        for lvl in ("O0", "OFULL"):
            ws = []
            for i in items:
                cid = f"M1|F1a_restore|{lvl}|r0|T1{i}"
                if cid in rdone:
                    continue
                q0 = " ".join(C.nfc(dev[i]["question"]).split())
                src = q0 if lvl == "O0" else C.strip_full(q0)
                s = tok.apply_chat_template([{"role": "system", "content": SYSTEM_R}, {"role": "user", "content": USER_R.format(question=src)}],
                                            tokenize=False, add_generation_prompt=True)
                res, wall = gen(s, 128)
                tm = res.get("timings", {})
                restored, st = clean(res.get("content", ""), src)
                wd = int(len(restored.split()) < len(src.split()))
                ed = int(words_fold(restored) != words_fold(src))
                rec = {"call_id": cid, "idx": i, "level": lvl, "source": src, "out": res.get("content", ""), "restored": restored, "status": st}
                rf.write(json.dumps(rec, ensure_ascii=False) + "\n"); rf.flush()
                rdone[cid] = rec
                cw.writerow([cid, "restore", lvl, i, P.sha(s), tm.get("prompt_n"), res.get("tokens_cached"), tm.get("prompt_ms"), tm.get("predicted_n"),
                             tm.get("predicted_ms"), round(wall, 4), res.get("stop_type"), P.sha(res.get("content", "")), st, wd, ed]); cf.flush()
                ws.append(wall)
            if ws:
                print(f"RESTORE_DONE {lvl} n={len(ws)} mean_s_per_call={sum(ws) / len(ws):.3f} utc={now()}", flush=True)
        for lvl in ("O0", "OFULL"):
            ws = []
            for i in items:
                cid = f"M1|F1a|{lvl}|r0|T1{i}"
                if cid in sdone:
                    continue
                r = rdone[f"M1|F1a_restore|{lvl}|r0|T1{i}"]
                it = {"idx": i, "db_id": dev[i]["db_id"], "Q": r["restored"]}
                t = tables[it["db_id"]]
                u = P.TEMPLATE.format(schema=P.schema_text(t), rows=P.sample_rows(t), hints="", question=r["restored"])
                s = tok.apply_chat_template([{"role": "system", "content": P.SYSTEM}, {"role": "user", "content": u}], tokenize=False, add_generation_prompt=True)
                res, wall = gen(s, 512)
                tm = res.get("timings", {})
                out = res.get("content", "")
                sql = P.extract_sql(out)
                sf.write(json.dumps({"call_id": cid, "out": out, "sql": sql}, ensure_ascii=False) + "\n"); sf.flush()
                cw.writerow([cid, "sql", lvl, i, P.sha(s), tm.get("prompt_n"), res.get("tokens_cached"), tm.get("prompt_ms"), tm.get("predicted_n"),
                             tm.get("predicted_ms"), round(wall, 4), res.get("stop_type"), P.sha(out), "", "", ""]); cf.flush()
                ws.append(wall)
                if len(ws) % 500 == 0:
                    print(f"SQL_PROGRESS {lvl} {len(ws)} mean_s_per_call={sum(ws) / len(ws):.3f} utc={now()}", flush=True)
            if ws:
                print(f"SQL_DONE {lvl} n={len(ws)} mean_s_per_call={sum(ws) / len(ws):.3f} utc={now()}", flush=True)
        rows = list(rdone.values())
        for lvl in ("O0", "OFULL"):
            rr = [x for x in rows if x["level"] == lvl]
            print(f"FLAGS {lvl}: n={len(rr)} word_drop={sum(len(x['restored'].split()) < len(x['source'].split()) for x in rr)} "
                  f"edit={sum(words_fold(x['restored']) != words_fold(x['source']) for x in rr)} empty={sum(x['status'] == 'empty' for x in rr)}", flush=True)
        print("RUN_END", now(), flush=True)
    finally:
        if srv.poll() is None:
            srv.terminate()
            try:
                srv.wait(30)
            except subprocess.TimeoutExpired:
                srv.kill()


if __name__ == "__main__":
    deadline = time.time() + WAIT * 60
    while True:
        a = subprocess.run(LOCK + ["acquire"], capture_output=True, text=True)
        print(a.stdout.strip(), flush=True)
        if a.returncode == 0:
            break
        if time.time() >= deadline:
            print("GPU_LOCK_NOT_ACQUIRED", flush=True)
            sys.exit(3)
        time.sleep(120)
    try:
        main()
    finally:
        print(subprocess.run(LOCK + ["release"], capture_output=True, text=True).stdout.strip(), flush=True)
