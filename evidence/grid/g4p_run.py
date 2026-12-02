# -*- coding: utf-8 -*-
# F16 grid G4' driver (D11, D12, D13). One model per invocation, resumable, chunked. NEVER start without the user's go (GRID_GO.txt).
# usage: python -I g4p_run.py <llama-server.exe> --model M1 [--chunk-size 500] [--max-calls N] [--max-minutes N] [--wait-lock-minutes N] [--dry-run]
# --dry-run: no lock, no server, no GPU; prints the plan. Real run: gate -> pins -> GPU_LOCK F16 -> server (-fa on) -> chunks -> release (finally).
import os, sys, csv, json, time, subprocess, datetime, urllib.request, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "p0b"))

A = sys.argv


def arg(name, default=None, cast=str):
    return cast(A[A.index(name) + 1]) if name in A else default


SERVER = A[1]
MODEL = arg("--model")
CHUNK = arg("--chunk-size", 500, int)
MAX_CALLS = arg("--max-calls", None, int)
MAX_MIN = arg("--max-minutes", None, float)
WAIT_MIN = arg("--wait-lock-minutes", 0, float)
DRY = "--dry-run" in A
BREAK_EVEN = 9.45
PORT = 8716
N_PREDICT = 512
NGL_LADDER = [99, 24, 20, 16]
PY = sys.executable
LOCK = [PY, "-I", os.path.join(HERE, "..", "p0b", "gpu_lock_f16.py")]
GEN = os.path.join(HERE, "gen_text")
FIELDS = ["call_id", "chunk", "model", "arm", "level", "run", "item_set", "idx", "prompt_sha256", "hf_tokens", "tokens_evaluated", "prompt_n",
          "tokens_cached", "prompt_ms", "predicted_n", "predicted_ms", "wall_s", "stop_type", "truncated", "out_sha256", "sql_sha256"]
assert MODEL in ("M1", "M2", "M3", "M4"), "--model required"


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def post(path, body, timeout=600):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def healthy():
    try:
        return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5)).get("status") == "ok"
    except Exception:
        return False


def start_server(gguf, ngl, logf):
    args = [SERVER, "-m", gguf, "--host", "127.0.0.1", "--port", str(PORT), "-c", "4096", "-np", "1", "-ngl", str(ngl), "-t", "4", "-tb", "4",
            "-b", "2048", "-ub", "512", "--seed", str(SEED), "-fa", "on", "-fit", "off", "-cram", "0", "--no-webui"]
    print("SERVER_CMD", " ".join(args), flush=True)
    if healthy():
        raise RuntimeError(f"port {PORT} already serves a model (another F16 run is active): refusing to start, no call made")
    p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, cwd=os.path.dirname(SERVER))
    for _ in range(300):
        if p.poll() is not None:
            return p, False
        if healthy():
            return p, True
        time.sleep(1)
    return p, False


def stop(p):
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(30)
        except subprocess.TimeoutExpired:
            p.kill()


def gen(prompt, n_predict=N_PREDICT):
    body = {"prompt": prompt, "n_predict": n_predict, "temperature": 0.0, "top_k": 1, "top_p": 1.0, "min_p": 0.0, "repeat_penalty": 1.0,
            "seed": SEED, "cache_prompt": True, "stream": False}
    t0 = time.perf_counter()
    r = post("/completion", body)
    return r, time.perf_counter() - t0


def fa_lines(path):
    out = []
    for l in open(path, encoding="utf-8", errors="replace"):
        ll = l.lower()
        if "flash" in ll or "fattn" in ll or "offload" in ll:
            out.append(l.strip())
    return out


def plan():
    ov = os.path.join(HERE, "g4p_unblock_s2.csv")
    s2 = {r["call_id"] for r in csv.DictReader(open(ov, encoding="utf-8"))} if os.path.exists(ov) else set()
    rows = [r for r in csv.DictReader(open(os.path.join(HERE, "g4p_manifest.csv"), encoding="utf-8"))
            if r["model"] == MODEL and (r["status"] == "ready_now" or r["call_id"] in s2)]
    done = set()
    cp = os.path.join(HERE, f"g4p_calls_{MODEL}.csv")
    if os.path.exists(cp):
        done = {r["call_id"] for r in csv.DictReader(open(cp, encoding="utf-8"))}
    todo = [r for r in rows if r["call_id"] not in done]
    return rows, todo, cp


def main():
    rows, todo, cp = plan()
    print("RUN_UTC", now(), MODEL, "ready", len(rows), "done", len(rows) - len(todo), "todo", len(todo), "chunk", CHUNK, flush=True)
    prompts = {}
    for store in ("g4p_prompts.jsonl", "g4p_prompts_s2.jsonl"):
        if not os.path.exists(os.path.join(GEN, store)):
            continue
        for l in open(os.path.join(GEN, store), encoding="utf-8"):
            r = json.loads(l)
            if r["call_id"].startswith(MODEL + "|"):
                prompts[r["call_id"]] = r
    missing = [r["call_id"] for r in todo if r["call_id"] not in prompts]
    assert not missing, f"prompt store lacks {len(missing)} ready calls, e.g. {missing[:3]}; run g4p_build_prompts.py"
    pin = json.load(open(os.path.join(HERE, "g4p_pins.json")))[MODEL]
    assert pin, f"no pinned GGUF for {MODEL}: pin path+sha256 in a dated deviation first"
    h = sha256_file(pin["path"])
    print("GGUF", MODEL, os.path.basename(pin["path"]), h, "OK" if h == pin["sha256"] else "MISMATCH")
    assert h == pin["sha256"]
    for ex in pin.get("extra", []):
        he = sha256_file(ex["path"])
        print("GGUF_EXTRA", MODEL, os.path.basename(ex["path"]), he, "OK" if he == ex["sha256"] else "MISMATCH")
        assert he == ex["sha256"]
    print("SERVER_EXE_SHA256", sha256_file(SERVER))
    if not todo:
        print("NOTHING_TO_DO")
        return
    import p0b_common as P
    logp = os.path.join(GEN, f"g4p_server_{MODEL}.txt")
    logf = open(logp, "a", encoding="utf-8")
    cf = open(cp, "a", newline="", encoding="utf-8")
    cw = csv.DictWriter(cf, fieldnames=FIELDS)
    if os.path.getsize(cp) == 0:
        cw.writeheader()
    tf = open(os.path.join(GEN, f"g4p_gen_{MODEL}.jsonl"), "a", encoding="utf-8")
    srv = None
    t_start = time.perf_counter()
    try:
        for ngl in NGL_LADDER:
            srv, ok = start_server(pin["path"], ngl, logf)
            if ok:
                break
            stop(srv)
            print("SERVER_FAILED ngl", ngl, flush=True)
        else:
            raise RuntimeError("server did not start at any ngl")
        logf.flush()
        fl = fa_lines(logp)[-12:]
        print("SERVER_UP", MODEL, "ngl", ngl, "FA/offload lines in log:", len(fl), flush=True)
        for l in fl:
            print("  LOG", l[:200], flush=True)
        bad = [l for l in fl if "flash" in l.lower() and any(w in l.lower() for w in ("disabled", "= 0", "off"))]
        assert not bad, f"flash attention reported disabled despite -fa on: {bad}"
        for _ in range(2):
            gen("-- warm-up\nSELECT 1;", 8)
        by_chunk = collections.OrderedDict()
        for r in todo:
            by_chunk.setdefault(r["chunk"], []).append(r)
        n_done = 0
        for ck, rs in by_chunk.items():
            ws = []
            t_ck = time.perf_counter()
            for r in rs:
                pr = prompts[r["call_id"]]
                res, wall = gen(pr["prompt"])
                tm = res.get("timings", {})
                out = res.get("content", "")
                sql = P.extract_sql(out)
                cw.writerow({"call_id": r["call_id"], "chunk": ck, "model": MODEL, "arm": r["arm"], "level": r["level"], "run": r["run"], "item_set": r["item_set"],
                             "idx": r["idx"], "prompt_sha256": pr["sha256"], "hf_tokens": pr["hf_tokens"], "tokens_evaluated": res.get("tokens_evaluated"),
                             "prompt_n": tm.get("prompt_n"), "tokens_cached": res.get("tokens_cached"), "prompt_ms": tm.get("prompt_ms"),
                             "predicted_n": tm.get("predicted_n"), "predicted_ms": tm.get("predicted_ms"), "wall_s": round(wall, 4),
                             "stop_type": res.get("stop_type"), "truncated": res.get("truncated"), "out_sha256": P.sha(out), "sql_sha256": P.sha(sql)})
                tf.write(json.dumps({"call_id": r["call_id"], "out": out, "sql": sql}, ensure_ascii=False) + "\n")
                cf.flush(); tf.flush()
                ws.append(wall)
                n_done += 1
                if MAX_CALLS and n_done >= MAX_CALLS:
                    break
            mean = sum(ws) / len(ws)
            print(f"CHUNK_DONE {ck} n={len(ws)} mean_s_per_call={mean:.3f} wall_s={time.perf_counter() - t_ck:.1f} utc={now()}", flush=True)
            if mean > BREAK_EVEN:
                print(f"STOP chunk mean {mean:.3f} > G4' break-even {BREAK_EVEN}: return the decision to the coordinator", flush=True)
                break
            if MAX_CALLS and n_done >= MAX_CALLS:
                break
            if MAX_MIN and (time.perf_counter() - t_start) / 60 >= MAX_MIN:
                print("STOP max-minutes reached (resumable)", flush=True)
                break
        print("RUN_END", now(), "calls this run", n_done, flush=True)
    finally:
        stop(srv)
        logf.close(); cf.close(); tf.close()


def sha256_file(p):
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


SEED = 20261128

if __name__ == "__main__":
    if DRY:
        rows, todo, cp = plan()
        chunks = collections.Counter(r["chunk"] for r in todo)
        print("DRY_RUN", MODEL, "ready", len(rows), "todo", len(todo), "chunks", len(chunks), "first", list(chunks.items())[:3])
        pin = json.load(open(os.path.join(HERE, "g4p_pins.json")))[MODEL]
        print("pin", "OK" if pin else "MISSING (no pinned GGUF; needs a dated deviation + download)")
        print("GRID_GO.txt", "present" if os.path.exists(os.path.join(HERE, "GRID_GO.txt")) else "ABSENT (real run refuses to start)")
        sys.exit(0)
    go = os.path.join(HERE, "GRID_GO.txt")
    if not os.path.exists(go) or not all(k in open(go, encoding="utf-8").read() for k in ("C8_SCORED", "GO_GRID=G4p")):
        print("REFUSED: evidence/grid/GRID_GO.txt must exist with the lines C8_SCORED=<result> and GO_GRID=G4p (written by the coordinator after the user's go)")
        sys.exit(4)
    deadline = time.time() + WAIT_MIN * 60
    while True:
        a = subprocess.run(LOCK + ["acquire"], capture_output=True, text=True)
        print(a.stdout.strip(), flush=True)
        if a.returncode == 0:
            break
        if time.time() >= deadline:
            print("GPU_LOCK_NOT_ACQUIRED rc", a.returncode)
            sys.exit(3)
        time.sleep(120)
    try:
        main()
    finally:
        r = subprocess.run(LOCK + ["release"], capture_output=True, text=True)
        print(r.stdout.strip(), flush=True)
