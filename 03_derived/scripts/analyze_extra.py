# -*- coding: utf-8 -*-
# F16 analyses pre-registered but not computed by evidence/grid/g4p_analyze.py (gap list: 04_manuscript/METRIC_IDS_PLANNED.md section H).
# Definitions: PREREG_P0a_N3.md (D10, D11, D11a, D18, D19), admission round 1 §5.4, round 2 §R.5/§R.6, round 3 hypothesis block.
# Read-only on evidence/grid (manifest, flags, calls CSV, gen_text jsonl). CPU only, one process, no model call, no download.
# Every place where the pre-registration does not fix a choice is tagged AMBIGUITY <id> in stdout and in the JSON; nothing is chosen silently:
# each ambiguous quantity is computed under every listed reading and the reading used by make_metrics.py is named "reading_used".
# usage: python -I analyze_extra.py --out <dir> [--partial] [--frag-engine hf|llama|both] [--frag-llama-items N] [--skip-h6]
import os, sys, csv, json, math, argparse, collections, subprocess, hashlib, datetime
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
sys.path.insert(0, os.path.join(TOPIC, "evidence", "p0a"))
import p0a_common as C

B, SEED, MODELS = 10000, 20261128, ("M1", "M2", "M3", "M4")
LEVELS = ("O0", "OTONE", "OMIX25", "OMIX50", "OFULL")
TOK_DIR = r"D:\f16_models\tok"
LLAMA_TOKENIZE = r"D:\f16_tools\llama-b12843-cuda12.4\llama-tokenize.exe"
AMBIG = {}
OUT = {}


def amb(key, text):
    AMBIG[key] = text
    print(f"AMBIGUITY {key}: {text}")


def rec(key, value, formula, numerator=None, denominator=None, source=None, ddof=None, **extra):
    OUT[key] = {"value": value, "formula": formula, "numerator": numerator, "denominator": denominator,
                "source_file": source, "ddof": ddof, **extra}


def mcnemar(a, b):
    n10, n01 = int(((a == 1) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n = n10 + n01
    if n == 0:
        return n10, n01, 1.0
    k = min(n10, n01)
    return n10, n01, min(1.0, 2 * sum(math.comb(n, j) for j in range(k + 1)) / 2 ** n)


def holm(ps):
    order = sorted(range(len(ps)), key=lambda i: ps[i])
    adj, run = [0.0] * len(ps), 0.0
    for r, i in enumerate(order):
        run = max(run, min(1.0, (len(ps) - r) * ps[i]))
        adj[i] = run
    return adj


def load_ex():
    man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, "g4p_manifest.csv"), encoding="utf-8"))}
    EX, DB, SRC = {}, {}, []
    for m in MODELS + ("M1f1a",):
        p = os.path.join(GRID, f"g4p_flags_{m}.csv")
        if not os.path.exists(p):
            continue
        SRC.append(os.path.relpath(p, TOPIC))
        for r in csv.DictReader(open(p, encoding="utf-8")):
            c = man[r["call_id"]]
            EX[(c["model"], c["arm"], c["level"], c["run"], int(c["idx"]))] = int(r["ex"])
            DB[int(c["idx"])] = c["db_id"]
    return man, EX, DB, SRC


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--partial", action="store_true", help="dry-run on an incomplete grid: every output is stamped PARTIAL, never citable")
    ap.add_argument("--frag-engine", default="both", choices=("hf", "llama", "both"))
    ap.add_argument("--frag-llama-items", type=int, default=0, help="0 = all 1034 items (pre-registered engine, ~1 s/call)")
    ap.add_argument("--skip-h6", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    status = "PARTIAL (dry-run on an incomplete grid; NOT citable)" if a.partial else "FINAL"
    print("STATUS", status, "| run_utc", datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"))
    man, EX, DB, SRC = load_ex()
    have = sorted({k[0] for k in EX})
    T1 = sorted({k[4] for k in EX})
    print("MODELS_SCORED", have, "calls", len(EX), "T1 items", len(T1), "flag files", SRC)
    rng = np.random.default_rng(SEED)
    dbs = sorted(set(DB[i] for i in T1))
    db_of = np.array([dbs.index(DB[i]) for i in T1])
    IDX_B = rng.integers(0, len(T1), size=(B, len(T1)))
    CL_B = rng.integers(0, len(dbs), size=(B, len(dbs)))
    SF = rng.choice([-1.0, 1.0], size=(B, len(T1)))
    groups = [np.where(db_of == g)[0] for g in range(len(dbs))]

    def has(m, arm, lvl, run="r0"):
        return all((m, arm, lvl, run, i) in EX for i in T1)

    def vec(m, arm, lvl, run="r0"):
        return np.array([EX[(m, arm, lvl, run, i)] for i in T1], dtype=float)

    def boot(d):
        bs = d[IDX_B].mean(axis=1)
        return float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))

    def cboot(d):
        out = np.array([d[np.concatenate([groups[g] for g in CL_B[b]])].mean() for b in range(B)])
        return float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))

    def signflip(d):
        return float((np.sum(np.abs((SF * d).mean(axis=1)) >= abs(d.mean())) + 1) / (B + 1))

    # ---------------------------------------------------------------- H5 family
    print("\n== H5 family (round 2 R.6 'Holm over 3' + D10(i) '+1 per restorer'; round 3: H5a/H5b pooled over 4 models, H5c M1-only) ==")
    amb("A-H5-1", "Round 3 says H5a/H5b are 'pooled over 4 models at O0/OFULL'. It is not fixed whether this is one test per hypothesis at OFULL "
        "(F1b/F1b' at O0 are D11 copies of OFULL, so F2@O0 vs restorer@O0 compares an O0 linking arm with an OFULL-input restorer) or one test per level. "
        "Reading R1 (used): OFULL only, family = {H5a-F1b, H5a-F1bp, H5b, H5c-F1b, H5c-F1bp} = 5 tests. Reading R2: O0 and OFULL, family = 10 tests. Both printed.")
    amb("A-H5-2", "The pooled test statistic is not named for H5 (H1 names exact McNemar; H4 names a GLMM, implemented in g4p_analyze.py as a sign-flip test on the "
        "per-item model-mean difference). Reading P1 (used, mirrors the H4 implementation): per-item mean over the 4 models of EX(a)-EX(b), two-sided "
        "sign-flip permutation, B=10000, seed 20261128. Reading P2: exact McNemar on discordant pairs summed over the 4 models (treats model-item pairs as "
        "independent). Both printed; no GLMM is fitted for H5 (none named).")
    amb("A-H5-3", "H5c 'F1b vs F1a' level not stated; F1a has its own O0 and OFULL cells while F1b@O0 is a copy. Reading R1 uses OFULL; R2 adds O0.")
    amb("A-H5-4", "Direction: all hypotheses are pre-registered two-sided (R.6); differences are reported as EX(first-named arm) - EX(second-named arm).")

    def pooled(arm_a, arm_b, lvl_a, lvl_b, models):
        ok = [m for m in models if has(m, arm_a, lvl_a) and has(m, arm_b, lvl_b)]
        if len(ok) < len(models):
            return None, ok
        D = np.stack([vec(m, arm_a, lvl_a) - vec(m, arm_b, lvl_b) for m in ok])
        d = D.mean(axis=0)
        n10 = sum(int(((vec(m, arm_a, lvl_a) == 1) & (vec(m, arm_b, lvl_b) == 0)).sum()) for m in ok)
        n01 = sum(int(((vec(m, arm_a, lvl_a) == 0) & (vec(m, arm_b, lvl_b) == 1)).sum()) for m in ok)
        n = n10 + n01
        p2 = 1.0 if n == 0 else min(1.0, 2 * sum(math.comb(n, j) for j in range(min(n10, n01) + 1)) / 2 ** n)
        lo, hi = boot(d)
        clo, chi = cboot(d)
        per = {m: {"diff": float((vec(m, arm_a, lvl_a) - vec(m, arm_b, lvl_b)).mean()),
                   "p_mcnemar": mcnemar(vec(m, arm_a, lvl_a), vec(m, arm_b, lvl_b))[2]} for m in ok}
        return {"diff": float(d.mean()), "ci_lo": lo, "ci_hi": hi, "cidb_lo": clo, "cidb_hi": chi, "p_P1_signflip": signflip(d),
                "p_P2_mcnemar_summed": p2, "n10": n10, "n01": n01, "n_items": len(T1), "models": ok, "per_model": per}, ok

    def single(m, arm_a, arm_b, lvl_a, lvl_b):
        if not (has(m, arm_a, lvl_a) and has(m, arm_b, lvl_b)):
            return None, []
        x, y = vec(m, arm_a, lvl_a), vec(m, arm_b, lvl_b)
        n10, n01, p = mcnemar(x, y)
        lo, hi = boot(x - y)
        return {"diff": float((x - y).mean()), "ci_lo": lo, "ci_hi": hi, "p_P1_signflip": p, "p_P2_mcnemar_summed": p, "p_exact_mcnemar": p,
                "n10": n10, "n01": n01, "n_items": len(T1), "models": [m]}, [m]

    def resolve_lvl(arm, lvl):
        return "OFULL" if arm in ("F1b", "F1bp") else lvl

    tests = {}
    for lvl in ("OFULL", "O0"):
        for arm in ("F1b", "F1bp"):
            tests[f"h5a_{arm.lower()}_{lvl.lower()}"] = ("pooled", "F2", arm, lvl, resolve_lvl(arm, lvl))
        tests[f"h5b_{lvl.lower()}"] = ("pooled", "F2", "F1c", lvl, lvl)
        for arm in ("F1b", "F1bp"):
            tests[f"h5c_{arm.lower()}_{lvl.lower()}"] = ("M1", arm, "F1a", resolve_lvl(arm, lvl), lvl)
    res = {}
    for key, (kind, x, y, lx, ly) in tests.items():
        r, ok = pooled(x, y, lx, ly, MODELS) if kind == "pooled" else single("M1", x, y, lx, ly)
        tag = "" if ly == lx else f" ({x}@{lx} vs {y}@{ly}: restorer O0 cell = D11 copy of OFULL)"
        if r is None:
            print(f"{key}: MISSING cells ({x}@{lx} vs {y}@{ly}); models complete: {ok}{tag}")
            continue
        res[key] = r
        print(f"{key}: EX({x})-EX({y}) = {r['diff']:+.4f} 95%CI paired[{r['ci_lo']:+.4f},{r['ci_hi']:+.4f}]"
              + (f" DB-cluster[{r['cidb_lo']:+.4f},{r['cidb_hi']:+.4f}]" if "cidb_lo" in r else "")
              + f" | P1 p={r['p_P1_signflip']:.4g} P2 p={r['p_P2_mcnemar_summed']:.4g} | n10={r['n10']} n01={r['n01']} models={r['models']}{tag}")
        rec(key, r["diff"], f"EX({x}@{lx}) - EX({y}@{ly}), mean over T1 items" + (" and over 4 models" if kind == "pooled" else ", M1"),
            numerator=r["n10"] - r["n01"], denominator=r["n_items"] * len(r["models"]), source=SRC, ddof=None,
            **{q: v for q, v in r.items() if q != "diff"})
    for fam, keys in (("R1_OFULL_5", ["h5a_f1b_ofull", "h5a_f1bp_ofull", "h5b_ofull", "h5c_f1b_ofull", "h5c_f1bp_ofull"]),
                      ("R2_BOTH_10", [k for k in tests])):
        for pk in ("p_P1_signflip", "p_P2_mcnemar_summed"):
            miss = [k for k in keys if k not in res]
            if miss:
                print(f"H5 family {fam} {pk}: INCOMPLETE, missing {miss} -> no Holm-adjusted value (never substituted)")
                continue
            adj = holm([res[k][pk] for k in keys])
            for k, v in zip(keys, adj):
                print(f"H5 Holm {fam} {pk} {k}: {v:.4g}")
                OUT[k].setdefault("holm", {})[f"{fam}|{pk}"] = v
    OUT["_h5_reading_used"] = {"value": "family R1_OFULL_5, statistic P1 (sign-flip) for pooled tests, exact McNemar for H5c",
                               "formula": "see AMBIGUITY A-H5-1..4", "numerator": None, "denominator": None, "source_file": None, "ddof": None}

    # ---------------------------------------------------------------- F1a harm (D18) + flags
    print("\n== F1a (D18): harm on intact input EX(F1a@O0) - EX(F0@O0), M1; restore flags (reported, never used to exclude) ==")
    if has("M1", "F1a", "O0") and has("M1", "F0", "O0"):
        x, y = vec("M1", "F1a", "O0"), vec("M1", "F0", "O0")
        n10, n01, p = mcnemar(x, y)
        lo, hi = boot(x - y)
        print(f"f1a_m1_harm: {(x - y).mean():+.4f} CI[{lo:+.4f},{hi:+.4f}] McNemar p={p:.4g} (F1a-only {n10}, F0-only {n01}) [descriptive; D18 names no test]")
        rec("f1a_m1_harm", float((x - y).mean()), "EX(M1,F1a,O0) - EX(M1,F0,O0) over 1034 T1 items", numerator=n10 - n01, denominator=len(T1),
            source=SRC, ddof=None, ci_lo=lo, ci_hi=hi, p_mcnemar=p)
    else:
        print("f1a_m1_harm: MISSING (g4p_flags_M1f1a.csv absent or incomplete; F1a pass not finished/scored)")
    cp = os.path.join(GRID, "g4p_calls_M1f1a.csv")
    if os.path.exists(cp):
        rows = [r for r in csv.DictReader(open(cp, encoding="utf-8")) if r["step"] == "restore"]
        for lvl in ("O0", "OFULL"):
            rr = [r for r in rows if r["level"] == lvl]
            fl = {"worddrop": sum(int(r["word_drop"]) for r in rr), "edit": sum(int(r["edit"]) for r in rr), "empty": sum(r["status"] == "empty" for r in rr)}
            print(f"F1a restore flags {lvl}: n={len(rr)} {fl}")
            for k, v in fl.items():
                rec(f"f1a_flag_{k}_{lvl.lower()}", v, f"count of F1a restore rows at {lvl} with flag {k}", numerator=v, denominator=len(rr),
                    source=os.path.relpath(cp, TOPIC), ddof=None)
            if len(rr) == len(T1) and has("M1", "F1a", lvl):
                bad = {int(r["idx"]) for r in rr if int(r["word_drop"]) or int(r["edit"]) or r["status"] == "empty"}
                keep = [j for j, i in enumerate(T1) if i not in bad]
                print(f"  sensitivity (labelled, not confirmatory) EX(F1a@{lvl}) excluding {len(bad)} flagged items = {vec('M1', 'F1a', lvl)[keep].mean():.4f}")
    else:
        print("F1a restore flags: MISSING (g4p_calls_M1f1a.csv absent)")

    # ---------------------------------------------------------------- noise floor (fallback; g4p_analyze.py derives its pilot set from F1b items,
    # which became all 1034 after D15, so its noise block prints nothing). The 200 noise items are taken from the manifest r1 rows.
    print("\n== Noise floor fallback: F0 r0-r2 on the items that have r1 in the manifest ==")
    NOISE = sorted({int(r["idx"]) for r in man.values() if r["run"] == "r1" and r["item_set"] == "T1" and r["model"] == "M1"})
    for m in have:
        for lvl in ("O0", "OFULL"):
            if not all((m, "F0", lvl, r, i) in EX for r in ("r0", "r1", "r2") for i in NOISE):
                continue
            R = [np.array([EX[(m, "F0", lvl, r, i)] for i in NOISE], dtype=float) for r in ("r0", "r1", "r2")]
            k = int(sum(len({R[0][j], R[1][j], R[2][j]}) > 1 for j in range(len(NOISE))))
            dmax = max(abs((R[i] - R[j]).mean()) for i, j in ((0, 1), (0, 2), (1, 2)))
            print(f"noise {m} {lvl}: flips {k}/{len(NOISE)} = {k / len(NOISE):.4f}; max |dEX| = {dmax:.4f}")
            rec(f"noise_{m.lower()}_{lvl.lower()}", k / len(NOISE), "items whose EX is not constant over r0-r2 / noise items", numerator=k,
                denominator=len(NOISE), source=SRC, ddof=None, dex_max=float(dmax))

    # ---------------------------------------------------------------- tokenizer fragmentation
    print("\n== Tokenizer fragmentation (round 1 §5.4; round 2 R.5): question tokens per level and model, ratio vs O0 ==")
    amb("A-FRAG-1", "'fragmentation ratio vs O0' is not defined as a ratio of totals or a mean of per-item ratios. Reading T (used): "
        "sum_items tok(level) / sum_items tok(O0). Reading I: mean over items of tok(level)/tok(O0). Both printed; tokens per whitespace word also printed.")
    amb("A-FRAG-2", "Unit = the question string alone (round 1: 'tokens per question'), no chat template, no BOS (--no-bos / add_special_tokens=False). "
        "Level texts = s2_levels.json (D15(2) generator; O0 = NFC whitespace-collapsed question).")
    amb("A-FRAG-3", "Pre-registered engine = llama.cpp llama-tokenize on the GGUF vocab (~1 s per call incl. vocab load, 20,680 calls for 4x5x1034). "
        "HF tokenizer.json of the D3 files is an alternative already on disk; it is used only if per-item token-id agreement with llama-tokenize is 100% "
        "on the checked items, and the agreement count is reported. Final numbers must come from the llama engine or carry that agreement as a declared deviation.")
    lv = json.load(open(os.path.join(C.TEXT, "s2_levels.json"), encoding="utf-8"))
    items = sorted(int(i) for i in lv)
    pins = json.load(open(os.path.join(GRID, "g4p_pins.json"), encoding="utf-8"))
    tok = {}
    if a.frag_engine in ("hf", "both"):
        from tokenizers import Tokenizer
        for m in MODELS:
            t = Tokenizer.from_file(os.path.join(TOK_DIR, m, "tokenizer.json"))
            tok[("hf", m)] = {(i, L): t.encode(lv[str(i)][L], add_special_tokens=False).ids for i in items for L in LEVELS}
    if a.frag_engine in ("llama", "both"):
        cache_p = os.path.join(a.out, "frag_llama_cache.jsonl")
        cache = {}
        if os.path.exists(cache_p):
            for line in open(cache_p, encoding="utf-8"):
                r = json.loads(line)
                cache[(r["m"], r["i"], r["L"])] = r["ids"]
        sub = items if a.frag_llama_items <= 0 else items[:: max(1, len(items) // a.frag_llama_items)][: a.frag_llama_items]
        env = dict(os.environ, CUDA_VISIBLE_DEVICES="-1")
        flags = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        with open(cache_p, "a", encoding="utf-8") as cf:
            for m in MODELS:
                for i in sub:
                    for L in LEVELS:
                        if (m, i, L) in cache:
                            continue
                        pr = subprocess.run([LLAMA_TOKENIZE, "-m", pins[m]["path"], "--stdin", "--ids", "--no-bos", "--log-disable"],
                                            input=lv[str(i)][L].encode("utf-8"), capture_output=True, env=env, creationflags=flags, timeout=120)
                        line = [x for x in pr.stdout.decode("utf-8", "replace").splitlines() if x.strip().startswith("[")]
                        assert pr.returncode == 0 and line, (m, i, L, pr.stderr[-300:])
                        ids = json.loads(line[-1])
                        cache[(m, i, L)] = ids
                        cf.write(json.dumps({"m": m, "i": i, "L": L, "ids": ids}) + "\n"); cf.flush()
        for m in MODELS:
            tok[("llama", m)] = {(i, L): cache[(m, i, L)] for i in sub for L in LEVELS if (m, i, L) in cache}
    if a.frag_engine == "both":
        for m in MODELS:
            ll, hf = tok[("llama", m)], tok[("hf", m)]
            agree = sum(ll[k] == hf[k] for k in ll)
            print(f"ENGINE AGREEMENT {m}: llama-tokenize vs HF tokenizer.json identical id sequences {agree}/{len(ll)}")
            rec(f"frag_engine_agree_{m.lower()}", agree / len(ll) if ll else None, "identical token-id sequences llama-tokenize vs HF / checked",
                numerator=agree, denominator=len(ll), source="llama-tokenize b12843 + D:/f16_models/tok", ddof=None)
    eng = "llama" if a.frag_engine == "llama" or (a.frag_engine == "both" and a.frag_llama_items <= 0) else "hf"
    print(f"FRAGMENTATION engine used for the table: {eng}" + ("" if eng == "llama" else " (see A-FRAG-3; requires 100% agreement above)"))
    words = {(i, L): len(lv[str(i)][L].split()) for i in items for L in LEVELS}
    for m in MODELS:
        T = tok[(eng, m)]
        its = sorted({i for i, _ in T})
        base = sum(len(T[(i, "O0")]) for i in its)
        for L in LEVELS:
            tot = sum(len(T[(i, L)]) for i in its)
            per = float(np.mean([len(T[(i, L)]) / len(T[(i, "O0")]) for i in its]))
            tpw = tot / sum(words[(i, L)] for i in its)
            print(f"frag {m} {L}: tokens={tot} ratio_T={tot / base:.4f} ratio_I={per:.4f} tok/word={tpw:.4f} items={len(its)}")
            rec(f"frag_{m.lower()}_{L.lower()}", tot / base, f"sum tok({L}) / sum tok(O0), question only, engine {eng}", numerator=tot,
                denominator=base, source="evidence/p0a/items_text/s2_levels.json (gitignored) + tokenizer", ddof=None, ratio_I=per, tok_per_word=tpw,
                n_items=len(its))

    # ---------------------------------------------------------------- H6 error attribution
    print("\n== H6 (round 2 R.6; classes round 1 §5.4): omission-induced errors, schema vs value vs structure (sqlglot) ==")
    amb("A-H6-1", "'Omission-induced error' is not operationalised. Reading E1 (used): F0 items with EX=1 at O0 and EX=0 at OFULL (the H1 O0-only "
        "discordant items), class taken from the OFULL prediction. Reading E2: all OFULL errors vs all O0 errors (class-share shift). Both printed.")
    amb("A-H6-2", "R.6 contrasts 'schema-class' with 'value/comprehension-class', but the round 1 §5.4 classes are schema / value / structure; "
        "'comprehension' has no sqlglot class. Reported: shares of all three classes plus 'unparsable'; no class is relabelled as comprehension.")
    amb("A-H6-3", "No null value or threshold is pre-registered for 'concentrated'. Reported: share of schema-class among omission-induced errors with "
        "item-bootstrap 95% CI (B=10000), per model and pooled; no verdict is printed.")
    amb("A-H6-4", "Class rules need details not fixed: table set = lower-cased sqlglot Table names; column set = lower-cased unqualified Column names "
        "(aliases not resolved); literal multiset = sqlglot Literal values as text (strings case-sensitive, numbers as written); a prediction that "
        "sqlglot (read='sqlite') cannot parse, or an empty prediction, is class 'unparsable' (not one of the three).")
    amb("A-H6-5", "The 200-error manual audit (two native-speaker co-authors, Cohen's kappa) is user-held. Sampling pool not fixed; this script writes a "
        "text-free list of 200 call_ids drawn with seed 20261128 from pooled E1 errors (or all if fewer).")
    if a.skip_h6:
        print("H6: SKIPPED by flag")
    else:
        try:
            import sqlglot
            from sqlglot import exp
        except ImportError:
            sqlglot = None
            print("H6: BLOCKED - python package sqlglot (MIT, named by round 1 §5.4) is not installed and installing it needs a download; "
                  "no substitute parser is used. Needs user OK for a portable install (pip install --target D:\\f16_tools\\pylib sqlglot).")
        if sqlglot is not None:
            dev = C.load("with_original_value_dev_vi.json")

            def feats(sql):
                if not sql or not sql.strip():
                    return None
                try:
                    t = sqlglot.parse_one(sql, read="sqlite")
                except Exception:
                    return None
                if t is None:
                    return None
                tabs = frozenset(x.name.lower() for x in t.find_all(exp.Table))
                cols = frozenset(x.name.lower() for x in t.find_all(exp.Column))
                lits = collections.Counter(str(x.this) for x in t.find_all(exp.Literal))
                return tabs, cols, lits

            def cls(pred, gold):
                fp, fg = feats(pred), feats(gold)
                if fp is None:
                    return "unparsable"
                assert fg is not None, "gold SQL must parse"
                if fp[0] != fg[0] or fp[1] != fg[1]:
                    return "schema"
                if fp[2] != fg[2]:
                    return "value"
                return "structure"
            gsql = {i: dev[i]["query"] for i in T1}
            CLS = {}
            for m in have:
                gp = os.path.join(GRID, "gen_text", f"g4p_gen_{m}.jsonl")
                for line in open(gp, encoding="utf-8"):
                    g = json.loads(line)
                    c = man[g["call_id"]]
                    if c["arm"] in ("F0", "F2", "F1b", "F1bp", "F1c") and c["level"] in ("O0", "OFULL") and c["run"] == "r0":
                        k = (c["model"], c["arm"], c["level"], int(c["idx"]))
                        if EX.get((c["model"], c["arm"], c["level"], "r0", int(c["idx"]))) == 0:
                            CLS[k] = cls(g["sql"], gsql[int(c["idx"])])
            cats = ("schema", "value", "structure", "unparsable")
            pool_rows = []
            for m in have:
                if not (has(m, "F0", "O0") and has(m, "F0", "OFULL")):
                    continue
                e1 = [i for i in T1 if EX[(m, "F0", "O0", "r0", i)] == 1 and EX[(m, "F0", "OFULL", "r0", i)] == 0]
                cnt = collections.Counter(CLS[(m, "F0", "OFULL", i)] for i in e1)
                pool_rows += [(m, i, CLS[(m, "F0", "OFULL", i)]) for i in e1]
                e2o = collections.Counter(CLS[(m, "F0", "O0", i)] for i in T1 if EX[(m, "F0", "O0", "r0", i)] == 0)
                e2f = collections.Counter(CLS[(m, "F0", "OFULL", i)] for i in T1 if EX[(m, "F0", "OFULL", "r0", i)] == 0)
                print(f"H6 E1 {m}: n={len(e1)} " + " ".join(f"{c}={cnt[c]}" for c in cats)
                      + f" | E2 O0 errors {dict(e2o)} OFULL errors {dict(e2f)}")
                rec(f"h6_{m.lower()}_e1", {c: cnt[c] for c in cats}, "class counts of F0 items EX(O0)=1, EX(OFULL)=0", numerator=None,
                    denominator=len(e1), source=SRC + [f"evidence/grid/gen_text/g4p_gen_{m}.jsonl (gitignored)"], ddof=None,
                    e2_o0=dict(e2o), e2_ofull=dict(e2f))
                for arm in ("F2", "F1b", "F1bp", "F1c"):
                    if not has(m, arm, "OFULL"):
                        continue
                    fixed = collections.Counter(CLS[(m, "F0", "OFULL", i)] for i in T1
                                                if EX[(m, "F0", "OFULL", "r0", i)] == 0 and EX[(m, arm, "OFULL", "r0", i)] == 1)
                    print(f"  repaired by {arm}@OFULL (F0@OFULL error class): {dict(fixed)}  [C2 prediction: question-side vs linking-side arms differ; descriptive]")
                    OUT[f"h6_{m.lower()}_e1"].setdefault("repaired_by", {})[arm] = dict(fixed)
            if pool_rows:
                pos = {i: j for j, i in enumerate(T1)}
                sch = np.zeros(len(T1)); tot = np.zeros(len(T1))
                for m, i, c in pool_rows:
                    tot[pos[i]] += 1; sch[pos[i]] += c == "schema"
                share = sch.sum() / tot.sum()
                bs = sch[IDX_B].sum(axis=1) / np.maximum(tot[IDX_B].sum(axis=1), 1)
                lo, hi = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
                print(f"H6 pooled E1 over {sorted({r[0] for r in pool_rows})}: schema share = {int(sch.sum())}/{int(tot.sum())} = {share:.4f} "
                      f"item-bootstrap 95%CI[{lo:.4f},{hi:.4f}] (no verdict, A-H6-3)")
                rec("h6_pooled_schema_share", float(share), "schema-class / all E1 errors pooled over models", numerator=int(sch.sum()),
                    denominator=int(tot.sum()), source=SRC, ddof=None, ci_lo=lo, ci_hi=hi)
                r2 = np.random.default_rng(SEED)
                pick = sorted(r2.choice(len(pool_rows), size=min(200, len(pool_rows)), replace=False).tolist())
                ap_ = os.path.join(a.out, "h6_manual_audit_sample.csv")
                with open(ap_, "w", newline="", encoding="utf-8") as f:
                    w = csv.writer(f, lineterminator="\n")
                    w.writerow(["model", "idx", "db_id", "call_id", "auto_class"])
                    for j in pick:
                        m, i, c = pool_rows[j]
                        w.writerow([m, i, DB[i], f"{m}|F0|OFULL|r0|T1{i}", c])
                print("H6 manual-audit sample written:", os.path.relpath(ap_, TOPIC), len(pick), "rows (annotation is user-held)")

    # ---------------------------------------------------------------- test-suite accuracy: requirements only
    print("\n== Test-suite accuracy (round 1 §5.4, round 2 R.5): NOT computed (pending user decision) ==")
    print("Needs: (1) the distilled test-suite databases of taoyds/test-suite-sql-eval (Google Drive 'testsuitedatabases', a download, not on disk); "
          "(2) running exec_eval.py's multi-DB comparison (plug_value=False, keep_distinct=False as D12(6)) per call over the extracted SQL already in "
          "gen_text, CPU only; (3) a new dated deviation fixing how gold_error/timeout per test DB is counted. Round 3 (DKE comparison) also asks for the RQ1 "
          "drop under both evaluators. If dropped, it must be declared as a deviation before Results are written.")
    OUT["_status"] = status
    OUT["_ambiguities"] = AMBIG
    with open(os.path.join(a.out, "analyze_extra.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(OUT, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("\nWROTE", os.path.relpath(os.path.join(a.out, "analyze_extra.json"), TOPIC))
    print("DONE")


if __name__ == "__main__":
    main()
