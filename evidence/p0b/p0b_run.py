# -*- coding: utf-8 -*-
# F16 P0b GPU pilot driver (PREREG D11 + D11a + D12). 3,200 generation calls, llama-server, batch 1, greedy, seed 20261128.
# Must be started only after gates (a)-(c); acquires GPU_LOCK F16 itself and always releases it (try/finally).
# usage: python -I p0b_run.py <llama-server.exe> [--smoke]
import os, sys, json, csv, time, subprocess, datetime, urllib.request, hashlib
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import p0b_common as P

SERVER = sys.argv[1]
SMOKE = "--smoke" in sys.argv
PY = sys.executable
LOCK = [PY, "-I", os.path.join(HERE, "gpu_lock_f16.py")]
GGUF = {"M1": (r"D:\f16_models\gguf\M1\qwen2.5-coder-7b-instruct-q4_k_m.gguf", "509287f78cb4d4cf6b3843734733b914b2c158e43e22a7f4bf5e963800894d3c"),
        "M4": (r"D:\f16_models\gguf\M4\Phi-4-mini-instruct-Q4_K_M.gguf", "88c00229914083cd112853aab84ed51b87bdf6b9ce42f532d8c85c7c63b1730a")}
PASSES = {"M1": [("F0", "O0", "r0"), ("F1b", "OFULL", "r0"), ("F0", "OFULL", "r0"), ("F2", "O0", "r0"), ("F2", "OFULL", "r0"),
                 ("F1bp", "OFULL", "r0"), ("F1b", "O0", "reuse"), ("F0", "O0", "r1"), ("F0", "O0", "r2"), ("F0", "O0", "r3")],
          "M4": [("F0", "O0", "r0"), ("F1b", "OFULL", "r0"), ("F0", "OFULL", "r0"), ("F2", "O0", "r0"), ("F2", "OFULL", "r0"),
                 ("F1bp", "OFULL", "r0")]}
NGL_LADDER = [99, 24, 20, 16]
PORT = 8716
N_PREDICT = 512
FIELDS = ["model", "arm", "level", "run", "idx", "db_id", "order", "prompt_sha256", "hf_tokens", "tokens_evaluated", "prompt_n",
          "tokens_cached", "prompt_ms", "predicted_n", "predicted_ms", "wall_s", "stop_type", "truncated", "out_sha256", "sql_sha256"]


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def post(path, body, timeout=600):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=timeout))


def healthy():
    try:
        return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/health", timeout=5)).get("status") == "ok"
    except Exception:
        return False


def start_server(m, ngl, logf):
    args = [SERVER, "-m", GGUF[m][0], "--host", "127.0.0.1", "--port", str(PORT), "-c", "4096", "-np", "1", "-ngl", str(ngl),
            "-t", "4", "-tb", "4", "-b", "2048", "-ub", "512", "--seed", str(P.SEED), "-fa", "auto", "-fit", "off", "-cram", "0", "--no-webui"]
    print("SERVER_CMD", " ".join(args), flush=True)
    p = subprocess.Popen(args, stdout=logf, stderr=subprocess.STDOUT, cwd=os.path.dirname(SERVER))
    for _ in range(240):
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
    body = {"prompt": prompt, "n_predict": n_predict, "temperature": 0.0, "top_k": 1, "top_p": 1.0, "min_p": 0.0,
            "repeat_penalty": 1.0, "seed": P.SEED, "cache_prompt": True, "stream": False}
    t0 = time.perf_counter()
    r = post("/completion", body)
    return r, time.perf_counter() - t0


def smi():
    return subprocess.run(["nvidia-smi", "--query-gpu=memory.used,temperature.gpu,clocks.sm,power.draw", "--format=csv,noheader"],
                          capture_output=True, text=True).stdout.strip()


def main():
    print("RUN_UTC", now(), "SMOKE" if SMOKE else "PILOT")
    prompts = json.load(open(os.path.join(P.GEN, "prompts.json"), encoding="utf-8"))
    items, _ = P.load_items()
    os.makedirs(P.GEN, exist_ok=True)
    for m, (path, want) in GGUF.items():
        h = P.C.sha256_file(path)
        print("GGUF", m, os.path.basename(path), h, "OK" if h == want else "MISMATCH")
        assert h == want
    print("SERVER_EXE_SHA256", P.C.sha256_file(SERVER))
    calls_csv = os.path.join(HERE, "p0b_calls_smoke.csv" if SMOKE else "p0b_calls.csv")
    done = set()
    if os.path.exists(calls_csv):
        for r in csv.DictReader(open(calls_csv, encoding="utf-8")):
            done.add((r["model"], r["arm"], r["level"], r["run"], r["idx"]))
    cf = open(calls_csv, "a", newline="", encoding="utf-8")
    cw = csv.DictWriter(cf, fieldnames=FIELDS)
    if not done:
        cw.writeheader()
    tf = open(os.path.join(P.GEN, "gen_smoke.jsonl" if SMOKE else "gen.jsonl"), "a", encoding="utf-8")
    for m, passes in PASSES.items():
        if SMOKE:
            passes = passes[:1]
        logf = open(os.path.join(P.GEN, f"server_{m}{'_smoke' if SMOKE else ''}.txt"), "a", encoding="utf-8")
        srv = None
        try:
            for ngl in NGL_LADDER:
                srv, ok = start_server(m, ngl, logf)
                if ok:
                    break
                stop(srv)
                print("SERVER_FAILED ngl", ngl, flush=True)
            else:
                raise RuntimeError("server did not start at any ngl")
            pr_ = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/props", timeout=30))
            print("SERVER_UP", m, "ngl", ngl, "build_info", pr_.get("build_info"), "total_slots", pr_.get("total_slots"), flush=True)
            for _ in range(2):
                gen("-- warm-up\nSELECT 1;", 8)
            print("WARMUP_DONE", m, "smi", smi(), flush=True)
            for arm, lvl, run in passes:
                sel = items[:5] if SMOKE else items
                t_pass = time.perf_counter()
                for order, it in enumerate(sel):
                    key = (m, arm, lvl, run, str(it["idx"]))
                    if key in done:
                        continue
                    pr = prompts[f"{m}|{arm}|{lvl}|{it['idx']}"]
                    r, wall = gen(pr["prompt"])
                    tm = r.get("timings", {})
                    out = r.get("content", "")
                    sql = P.extract_sql(out)
                    cw.writerow({"model": m, "arm": arm, "level": lvl, "run": run, "idx": it["idx"], "db_id": it["db_id"], "order": order,
                                 "prompt_sha256": pr["sha256"], "hf_tokens": pr["hf_tokens"], "tokens_evaluated": r.get("tokens_evaluated"),
                                 "prompt_n": tm.get("prompt_n"), "tokens_cached": r.get("tokens_cached"), "prompt_ms": tm.get("prompt_ms"),
                                 "predicted_n": tm.get("predicted_n"), "predicted_ms": tm.get("predicted_ms"), "wall_s": round(wall, 4),
                                 "stop_type": r.get("stop_type"), "truncated": r.get("truncated"), "out_sha256": P.sha(out), "sql_sha256": P.sha(sql)})
                    tf.write(json.dumps({"model": m, "arm": arm, "level": lvl, "run": run, "idx": it["idx"], "out": out, "sql": sql}, ensure_ascii=False) + "\n")
                    cf.flush(); tf.flush()
                print(f"PASS_DONE {m} {arm} {lvl} {run} n={len(sel)} wall_s={time.perf_counter() - t_pass:.1f} smi={smi()} utc={now()}", flush=True)
        finally:
            stop(srv)
            logf.close()
    cf.close(); tf.close()
    print("ALL_DONE", now())


if __name__ == "__main__":
    a = subprocess.run(LOCK + ["acquire"], capture_output=True, text=True)
    print(a.stdout.strip(), flush=True)
    if a.returncode != 0:
        print("GPU_LOCK_NOT_ACQUIRED rc", a.returncode)
        sys.exit(3)
    try:
        main()
    finally:
        r = subprocess.run(LOCK + ["release"], capture_output=True, text=True)
        print(r.stdout.strip(), flush=True)
