# -*- coding: utf-8 -*-
# F16: build 03_derived/metrics.json (flat {id: preformatted string}, the contract of 05_build/mdtex.py) from the stdout of
# evidence/grid/g4p_analyze.py, 03_derived/<out>/analyze_extra.json and the pre-grid stdout files named in 04_manuscript/METRIC_IDS_PLANNED.md.
# Nobody types a value: every id is parsed or computed here. Full provenance (raw value, formula, numerator, denominator, source_file, ddof)
# goes to metrics_provenance.json next to metrics.json. Planned ids that cannot be resolved are listed in metrics_missing.json;
# without --partial the script exits 1 if any non-deferred id is missing (no substitution, e.g. no Bonferroni bound for a Holm id).
# Only ids in PENDING_HUMAN (human-labelled, e.g. h6_classifier_agreement_kappa) may stay missing in FINAL mode; they are reported, never filled.
# usage: python -I make_metrics.py [--analyze PATH] [--extra PATH] [--out PATH] [--partial]
import os, re, sys, csv, json, glob, argparse

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, ".."))
EV = os.path.join(TOPIC, "evidence")
GRID = os.path.join(EV, "grid")
MODELS = ("M1", "M2", "M3", "M4")
LV = {"O0": "o0", "OTONE": "otone", "OMIX25": "omix25", "OMIX50": "omix50", "OFULL": "ofull"}
ARM = {"F0": "f0", "F2": "f2", "F1b": "f1b", "F1bp": "f1bp", "F1c": "f1c", "F1a": "f1a"}
NUM, PROV, NOTES = {}, {}, []
# PENDING_HUMAN: planned ids whose value can only come from a human step. They are NEVER written to metrics.json (no placeholder, no fake
# value); FINAL mode tolerates exactly these ids as missing and lists them under "pending_human" in metrics_missing.json. Any other missing
# planned id still fails FINAL. When the step is done, the id is produced by its script and drops out of this list automatically.
_PH_NOTE = ("PENDING-HUMAN (PREREG D24): validation of the H6 automatic classifier, NOT inter-rater reliability; the user (sole rater) labels "
            "03_derived/h6_kappa/private/annotation_user.csv (gitignored) blind to the automatic class; 03_derived/h6_kappa/kappa_compute.py "
            "computes Cohen's kappa (user vs automatic sqlglot class), item-bootstrap CI, raw agreement and confusion matrix; no labels exist on 2026-12-02")
PENDING_HUMAN = {i: _PH_NOTE for i in ("h6_classifier_agreement_kappa", "h6_classifier_agreement_kappa_ci_lo", "h6_classifier_agreement_kappa_ci_hi",
                                       "h6_classifier_agreement_pct")}
DEFERRED = {}  # ts_* left this list on 2026-12-02: produced from 03_derived/testsuite (PREREG D23)


def rel(p):
    return os.path.relpath(p, TOPIC).replace("\\", "/")


def pct(x):
    return f"{100 * x:.1f}"


def pp(x):
    return f"{100 * x:+.1f}"


def F(s):
    # S2 round-2 fix 1: any value that feeds a formatted pct/pp/CI id must carry >= 6 decimals (no rounding of an already-rounded string)
    s = str(s)
    if "." in s and "e" not in s.lower():
        assert len(s.split(".")[1]) >= 6, f"value {s} has < 6 decimals: double-rounding risk"
    return float(s)


def pv(p):
    return "<0.001" if p < 0.001 else f"{p:.3g}"


def put(i, s, raw, src, formula, num=None, den=None, ddof=None):
    assert i not in NUM, f"duplicate id {i}"
    NUM[i] = s
    PROV[i] = {"value": raw, "formatted": s, "formula": formula, "numerator": num, "denominator": den, "source_file": src, "ddof": ddof}


def lines(p):
    return open(p, encoding="utf-8", errors="replace").read().splitlines() if os.path.exists(p) else []


def parse_analyze(p):
    L = lines(p)
    src = rel(p)
    if not L:
        NOTES.append(f"analyze stdout missing: {src}")
        return
    blk = None
    r0_n, n_pilot = set(), set()
    for ln in L:
        if ln.startswith("== "):
            blk = ln
        m = re.match(r"MODELS_SCORED \[(.*)\] calls scored (\d+)", ln)
        if m:
            put("calls_scored", m.group(2), int(m.group(2)), src, "count of scored calls")
            if len([x for x in m.group(1).split(",") if x.strip()]) < 4:
                NOTES.append("g4p_analyze stdout covers fewer than 4 models")
        m = re.match(r"gold_error calls .*: (\d+)", ln)
        if m:
            put("gold_error_calls", m.group(1), int(m.group(1)), src, "calls whose gold SQL fails to execute")
        m = re.match(r"TOTAL measured generation time = ([\d.]+) GPU-h", ln)
        if m:
            put("gpu_hours_total", m.group(1), float(m.group(1)), src, "sum of client wall s / 3600")
        m = re.match(r"(M\d): calls=(\d+) mean=([\d.]+) median=([\d.]+) p95=([\d.]+)", ln)
        if m and blk and blk.startswith("== Timing"):
            k = m.group(1).lower()
            put(f"sec_per_call_mean_{k}", m.group(3), float(m.group(3)), src, "mean client wall s/call", den=int(m.group(2)))
            put(f"sec_per_call_p95_{k}", m.group(5), float(m.group(5)), src, "95th percentile client wall s/call", den=int(m.group(2)))
        m = re.match(r"(M\d) (\S+)\s+(\S+)\s+(r\d): n=\s*(\d+) EX=\s*(\d+)/(\d+) = ([\d.]+)\s+strict=([\d.]+)", ln)
        if m:
            mo, arm, lvl, run, n, k, n2, v, s = m.groups()
            if run == "r0":
                r0_n.add(int(n))
                i = f"{mo.lower()}_{ARM[arm]}_{LV[lvl]}"
                assert abs(int(k) / int(n2) - F(v)) < 1e-9, (i, k, n2, v)
                put(f"ex_{i}", pct(int(k) / int(n2)), int(k) / int(n2), src, "EX = k/n (from integer counts)", int(k), int(n2))
                put(f"exk_{i}", k, int(k), src, "k of EX=k/n", int(k), int(n2))
                put(f"exstrict_{i}", pct(F(s)), float(s), src, "strict EX (DISTINCT kept)", None, int(n2))
            elif run == "r1":
                n_pilot.add(int(n))
        m = re.match(r"(M\d): EX O0=([\d.]+) OFULL=([\d.]+) delta=([-+\d.]+) \(pp [-+\d.]+\) 95%CI paired\[([-+\d.]+),([-+\d.]+)\] "
                     r"DB-cluster\[([-+\d.]+),([-+\d.]+)\] \| discordant O0-only=(\d+) OFULL-only=(\d+) psi=([\d.]+) \| p_exact=([\d.e+-]+)", ln)
        if m:
            k = m.group(1).lower()
            o0, of, d, lo, hi, clo, chi, n10, n01, psi, p = m.groups()[1:]
            put(f"h1_{k}_ex_o0", pct(F(o0)), float(o0), src, "EX F0@O0")
            put(f"h1_{k}_ex_ofull", pct(F(of)), float(of), src, "EX F0@OFULL")
            put(f"h1_{k}_delta_pp", pp(F(d)), float(d), src, "EX(OFULL)-EX(O0)", int(n01) - int(n10), None)
            for nm, x in (("ci_lo", lo), ("ci_hi", hi), ("cidb_lo", clo), ("cidb_hi", chi)):
                put(f"h1_{k}_{nm}", pp(F(x)), float(x), src, "bootstrap B=10000 percentile 2.5/97.5")
            put(f"h1_{k}_n10", n10, int(n10), src, "O0-only correct")
            put(f"h1_{k}_n01", n01, int(n01), src, "OFULL-only correct")
            put(f"h1_{k}_psi", pct(F(psi)), float(psi), src, "(n10+n01)/n", int(n10) + int(n01), None)
            put(f"h1_{k}_p", pv(float(p)), float(p), src, "exact McNemar two-sided")
        m = re.match(r"H1 Holm-adjusted (M\d): ([\d.e+-]+)", ln)
        if m:
            put(f"h1_{m.group(1).lower()}_p_holm", pv(float(m.group(2))), float(m.group(2)), src, "Holm over 4 models")
        if ln.startswith("H1 family incomplete"):
            NOTES.append("H1 Holm ids NOT produced: analyze printed the Bonferroni-4 bound (family incomplete); no substitution")
        m = re.match(r"(M\d) F0 (O0|OFULL): EX not constant over r0-r2 = (\d+)/(\d+) = ([\d.]+); dEX\(run_i-run_j\) (\{.*\})", ln)
        if m:
            k, lvl = m.group(1).lower(), LV[m.group(2)]
            dex = max(abs(F(x)) for x in re.findall(r"'([-+\d.]+)'", m.group(6)))
            put(f"noise_{k}_{lvl}_flip", pct(F(m.group(5))), float(m.group(5)), src, "items EX not constant r0-r2 / n", int(m.group(3)), int(m.group(4)))
            put(f"noise_{k}_{lvl}_flipk", m.group(3), int(m.group(3)), src, "k")
            put(f"noise_{k}_{lvl}_dex_max", f"{100 * dex:.1f}", dex, src, "max |dEX(run_i-run_j)| in pp")
        m = re.match(r"\s+H3 (M\d): EX\(OTONE\)-EX\(OFULL\) = ([-+\d.]+) CI\[([-+\d.]+),([-+\d.]+)\] McNemar p=([\d.e+-]+) \(OTONE-only (\d+), OFULL-only (\d+)\)", ln)
        if m:
            k = m.group(1).lower()
            d, lo, hi, p, n10, n01 = m.groups()[1:]
            put(f"h3_{k}_delta_pp", pp(F(d)), float(d), src, "EX(OTONE)-EX(OFULL)", int(n10) - int(n01), None)
            put(f"h3_{k}_ci_lo", pp(F(lo)), float(lo), src, "paired bootstrap")
            put(f"h3_{k}_ci_hi", pp(F(hi)), float(hi), src, "paired bootstrap")
            put(f"h3_{k}_p", pv(float(p)), float(p), src, "exact McNemar two-sided")
            put(f"h3_{k}_n10", n10, int(n10), src, "OTONE-only correct")
            put(f"h3_{k}_n01", n01, int(n01), src, "OFULL-only correct")
        m = re.match(r"\s+H2 M1: steps (\{.*?\}); monotone non-increasing: (True|False); .* = ([-+\d.]+), sign-flip p=([\d.e+-]+)", ln)
        if m:
            st = {LV[a] + LV[b]: c for a, b, c in re.findall(r"'(\w+)->(\w+)': '([-+\d.]+)'", m.group(1))}
            for kk, v in st.items():
                put(f"h2_m1_step_{kk}", pp(F(v)), float(v), src, "EX step between adjacent levels")
            put("h2_m1_monotone", "holds" if m.group(2) == "True" else "does not hold", m.group(2), src, "all steps <= 0")
            put("h2_m1_trend", pp(F(m.group(3))), float(m.group(3)), src, "linear contrast 0/.25/.5/1 centred (post-D15 analysis choice, labelled)")
            put("h2_m1_p", pv(float(m.group(4))), float(m.group(4)), src, "sign-flip B=10000")
        m = re.match(r"models \[(.*)\]: DiD=([-+\d.]+) 95%CI paired\[([-+\d.]+),([-+\d.]+)\] DB-cluster\[([-+\d.]+),([-+\d.]+)\] sign-flip p=([\d.e+-]+)", ln)
        if m:
            ms = [x for x in m.group(1).replace("'", "").split(", ") if x]
            put("h4_models_pooled", str(len(ms)), len(ms), src, "models pooled")
            if len(ms) != 4:
                NOTES.append(f"H4 pooled over {len(ms)} models, pre-registration needs 4")
            for nm, x in zip(("h4_did_pp", "h4_ci_lo", "h4_ci_hi", "h4_cidb_lo", "h4_cidb_hi"), m.groups()[1:6]):
                put(nm, pp(F(x)), float(x), src, "DiD (F2-F0@OFULL)-(F2-F0@O0) pooled")
            put("h4_p", pv(float(m.group(7))), float(m.group(7)), src, "sign-flip B=10000")
        m = re.match(r"\s+(M\d): F2-F0 @O0=([-+\d.]+) @OFULL=([-+\d.]+) DiD=([-+\d.]+); recovered share of OFULL loss = ([-\d.na]+); McNemar F2 vs F0 @OFULL p=([\d.e+-]+)", ln)
        if m:
            k = m.group(1).lower()
            put(f"h4_{k}_gain_o0_pp", pp(F(m.group(2))), float(m.group(2)), src, "EX(F2@O0)-EX(F0@O0)")
            put(f"h4_{k}_gain_ofull_pp", pp(F(m.group(3))), float(m.group(3)), src, "EX(F2@OFULL)-EX(F0@OFULL)")
            put(f"h4_{k}_did_pp", pp(F(m.group(4))), float(m.group(4)), src, "per-model DiD")
            if m.group(5) != "nan":
                put(f"h4_{k}_recovered", pct(F(m.group(5))), float(m.group(5)), src, "(F2-F0@OFULL)/(F0@O0-F0@OFULL)")
            put(f"h4_{k}_p_f2f0_ofull", pv(float(m.group(6))), float(m.group(6)), src, "exact McNemar F2 vs F0 @OFULL")
        m = re.match(r"(M\d) (F1b|F1bp): n=(\d+) EX=([\d.]+) \| claim\(iv\) .*? = ([-+\d.]+) CI\[([-+\d.na]+),([-+\d.na]+)\] \| recovery vs F0@OFULL ([-+\d.]+) \| "
                     r"H5a F2-\S+ @OFULL ([-+\d.]+) McNemar p=([\d.e+-]+)", ln)
        if m:
            k, a = m.group(1).lower(), ARM[m.group(2)]
            put(f"rest_{k}_{a}_ex", pct(F(m.group(4))), float(m.group(4)), src, "EX restorer@OFULL", None, int(m.group(3)))
            put(f"rest_{k}_{a}_harm_pp", pp(F(m.group(5))), float(m.group(5)), src, "harm of the strip-then-restore pipeline applied to intact input = EX(restorer@O0 copy)-EX(F0@O0) (D11a(1))")
            if "nan" not in (m.group(6), m.group(7)):
                put(f"rest_{k}_{a}_harm_ci_lo", pp(F(m.group(6))), float(m.group(6)), src, "paired bootstrap")
                put(f"rest_{k}_{a}_harm_ci_hi", pp(F(m.group(7))), float(m.group(7)), src, "paired bootstrap")
            put(f"rest_{k}_{a}_recovery_pp", pp(F(m.group(8))), float(m.group(8)), src, "EX(restorer@OFULL)-EX(F0@OFULL)")
            put(f"h5a_{k}_{a}_diff_pp", pp(F(m.group(9))), float(m.group(9)), src, "EX(F2@OFULL)-EX(restorer@OFULL), per model")
            put(f"h5a_{k}_{a}_p", pv(float(m.group(10))), float(m.group(10)), src, "exact McNemar per model (descriptive; H5a confirmatory test is pooled)")
    if r0_n:
        if len({n for n in r0_n}) != 1:
            NOTES.append(f"r0 cells disagree on n: {sorted(r0_n)} (some cells incomplete)")
        put("n_t1", str(max(r0_n)), max(r0_n), src, "n of r0 T1 cells (max; assert all equal in final)")
    if n_pilot:
        put("n_pilot", str(max(n_pilot)), max(n_pilot), src, "n of r1 noise cells")


def parse_extra(p):
    if not os.path.exists(p):
        NOTES.append(f"analyze_extra json missing: {rel(p)}")
        return
    X = json.load(open(p, encoding="utf-8"))
    src = rel(p)
    if X.get("_status", "").startswith("PARTIAL"):
        NOTES.append("analyze_extra.json is PARTIAL")
    # H5 family: reading used = R1_OFULL_5 with statistic P1 for pooled H5a/H5b, exact McNemar for H5c (AMBIGUITY A-H5-1..4, see analyze_extra)
    for key, pid, pfx in (("h5a_f1b_ofull", "h5a_f1b", "h5a_f1b"), ("h5a_f1bp_ofull", "h5a_f1bp", "h5a_f1bp"), ("h5b_ofull", "h5b", "h5b"),
                          ("h5c_f1b_ofull", "h5c_m1_f1b", "h5c_m1_f1b"), ("h5c_f1bp_ofull", "h5c_m1_f1bp", "h5c_m1_f1bp")):
        r = X.get(key)
        if not r:
            continue
        put(f"{pfx}_diff_pp", pp(r["value"]), r["value"], src + "#" + key, r["formula"], r["numerator"], r["denominator"])
        put(f"{pfx}_ci_lo", pp(r["ci_lo"]), r["ci_lo"], src + "#" + key, "paired bootstrap B=10000")
        put(f"{pfx}_ci_hi", pp(r["ci_hi"]), r["ci_hi"], src + "#" + key, "paired bootstrap B=10000")
        put(f"{pfx}_p", pv(r["p_P1_signflip"]), r["p_P1_signflip"], src + "#" + key,
            "exact McNemar = exactly enumerated two-sided sign-flip over questions (single model; 03_derived/h5c_signflip_equiv_stdout.txt)" if pfx.startswith("h5c")
            else "two-sided sign-flip over questions on the 4-model per-question mean difference, Monte Carlo B=10000 (A-H5-2 reading P1)")
        h = r.get("holm", {}).get("R1_OFULL_5|p_P1_signflip")
        if h is not None:
            put(f"{pfx}_p_holm", pv(h), h, src + "#" + key, "Holm over the 5-test H5 family (A-H5-1 reading R1)")
    if X.get("f1a_m1_harm"):
        r = X["f1a_m1_harm"]
        put("f1a_m1_harm_pp", pp(r["value"]), r["value"], src + "#f1a_m1_harm", r["formula"], r["numerator"], r["denominator"])
    for k in ("worddrop", "edit", "empty"):
        for l in ("o0", "ofull"):
            r = X.get(f"f1a_flag_{k}_{l}")
            if r:
                put(f"f1a_flag_{k}_{l}", str(r["value"]), r["value"], src + f"#f1a_flag_{k}_{l}", r["formula"], r["numerator"], r["denominator"])
    for m in MODELS:
        for l in LV.values():
            r = X.get(f"frag_{m.lower()}_{l}")
            if r:
                put(f"frag_{m.lower()}_{l}", f"{r['value']:.3f}", r["value"], src + f"#frag_{m.lower()}_{l}", r["formula"], r["numerator"], r["denominator"])
    r = X.get("h6_pooled_schema_share")
    if r:
        put("h6_pooled_schema_share", pct(r["value"]), r["value"], src + "#h6_pooled_schema_share", r["formula"], r["numerator"], r["denominator"])
        bf = "item bootstrap over pooled E1 errors, B=10000, seed 20261128, percentile 2.5/97.5 (A-H6-3, PREREG D22(a)); post-data reading"
        put("h6_pooled_schema_ci_lo", pct(r["ci_lo"]), r["ci_lo"], src + "#h6_pooled_schema_share", bf)
        put("h6_pooled_schema_ci_hi", pct(r["ci_hi"]), r["ci_hi"], src + "#h6_pooled_schema_share", bf)
        put("h6_pooled_e1_schema", str(r["numerator"]), r["numerator"], src + "#h6_pooled_schema_share", "schema-class E1 errors pooled over M1-M4")
        put("h6_pooled_e1_n", str(r["denominator"]), r["denominator"], src + "#h6_pooled_schema_share", "E1 errors pooled over M1-M4")
    tot = {}
    for m in MODELS:
        k = m.lower()
        r = X.get(f"h6_{k}_e1")
        if r:
            s6 = src + f"#h6_{k}_e1"
            assert sum(r["value"].values()) == r["denominator"], (m, r["value"], r["denominator"])
            put(f"h6_{k}_e1_n", str(r["denominator"]), r["denominator"], s6, "E1 errors (F0 items EX(O0)=1, EX(OFULL)=0) = H1 O0-only discordant count")
            for c, v in r["value"].items():
                put(f"h6_{k}_e1_{c}", str(v), v, s6, r["formula"], v, r["denominator"])
                tot[c] = tot.get(c, 0) + v
            sh = r["value"].get("schema", 0) / r["denominator"]
            put(f"h6_{k}_e1_schema_share", pct(sh), sh, s6, "schema-class / E1 errors (per model, descriptive; no CI computed)", r["value"].get("schema", 0), r["denominator"])
            for e in ("e2_o0", "e2_ofull"):
                for c in ("schema", "value", "structure", "unparsable"):
                    v = r[e].get(c, 0)
                    put(f"h6_{k}_{e}_{c}", str(v), v, s6 + "." + e, f"reading E2 (A-H6-1): class count among all F0 {e[3:].upper()} errors (r0)")
            if f"h1_{k}_n10" in NUM:
                assert int(NUM[f"h1_{k}_n10"]) == r["denominator"], (m, NUM[f"h1_{k}_n10"], r["denominator"])
    if tot and "h6_pooled_e1_n" in NUM:
        assert sum(tot.values()) == int(NUM["h6_pooled_e1_n"]) and tot.get("schema", 0) == int(NUM["h6_pooled_e1_schema"]), tot
        for c, v in sorted(tot.items()):
            if f"h6_pooled_e1_{c}" not in NUM:
                put(f"h6_pooled_e1_{c}", str(v), v, src + "#h6_m1_e1..h6_m4_e1", f"sum over M1-M4 of {c}-class E1 errors")
    # noise floor: only if g4p_analyze printed no noise block (its pilot set is derived from F1b items, all 1034 after D15)
    for m in MODELS:
        for l in ("o0", "ofull"):
            i = f"noise_{m.lower()}_{l}"
            r = X.get(i)
            if r and f"{i}_flip" not in NUM:
                put(f"{i}_flip", pct(r["value"]), r["value"], src + "#" + i, r["formula"] + " [FALLBACK: g4p_analyze noise block empty]", r["numerator"], r["denominator"])
                put(f"{i}_flipk", str(r["numerator"]), r["numerator"], src + "#" + i, "k [FALLBACK]")
                put(f"{i}_dex_max", f"{100 * r['dex_max']:.1f}", r["dex_max"], src + "#" + i, "max |dEX| pp [FALLBACK]")
                NOTES.append(f"{i}: taken from analyze_extra fallback (g4p_analyze.py noise block printed nothing)")


def parse_h4glmm(p):
    # PREREG D22(b): H4 = pre-registered logistic GLMM (Laplace ML), 03_derived/scripts/h4_glmm.py; values carried at full float precision
    if not os.path.exists(p):
        NOTES.append(f"h4_glmm json missing: {rel(p)}")
        return
    X = json.load(open(p, encoding="utf-8"))
    src = rel(p)
    f3 = lambda x: f"{x:+.3f}"
    fmt = {"h4_glmm_logor": f3, "h4_glmm_ci_lo": f3, "h4_glmm_ci_hi": f3, "h4_glmm_crosscheck_vb_logor": f3, "h4_glmm_or": lambda x: f"{x:.3f}",
           "h4_glmm_se": lambda x: f"{x:.3f}", "h4_glmm_z": lambda x: f"{x:+.2f}", "h4_glmm_p": pv, "h4_glmm_sigma_db": lambda x: f"{x:.2f}",
           "h4_glmm_sigma_question": lambda x: f"{x:.2f}", "h4_glmm_converged": lambda x: "yes" if x is True else "NO"}
    for k, r in X.items():
        s = src + "#" + k
        if k in fmt:
            put(k, fmt[k](r["value"]), r["value"], s, r["formula"] + " | " + r.get("estimator", ""), r.get("numerator"), r.get("denominator"), r.get("ddof"))
        elif re.fullmatch(r"h4_glmm_m[1-4]_logor_desc", k):
            put(k, f3(r["value"]), r["value"], s, r["formula"])
            put(k.replace("_logor_desc", "_p_desc"), pv(r["p"]), r["p"], s, "two-sided Wald p of the descriptive per-model contrast")
            put(k.replace("_logor_desc", "_se_desc"), f"{r['se']:.3f}", r["se"], s, "Wald SE of the descriptive per-model contrast")
        else:
            raise AssertionError(f"unmapped h4_glmm key {k}")
    r = X["h4_glmm_logor"]
    for k in ("n_rows", "n_items", "n_db"):
        put(f"h4_glmm_{k}", str(r[k]), r[k], src + "#h4_glmm_logor", f"{k} of the GLMM design")
    assert r["n_rows"] == 16544 and abs(X["h4_glmm_or"]["value"] - __import__("math").exp(r["value"])) < 1e-9
    assert abs(X["h4_glmm_z"]["value"] - r["value"] / X["h4_glmm_se"]["value"]) < 1e-9
    assert X["h4_glmm_ci_lo"]["value"] < r["value"] < X["h4_glmm_ci_hi"]["value"]


def parse_ts(pj, pstd):
    # PREREG D23: test-suite accuracy (secondary, descriptive). Per-call scoring: 03_derived/scripts/testsuite_rescore.py -> ts_flags_*.csv;
    # RQ1 paired item-bootstrap CI (same resampling matrix as H1), per-cell TS and the EX-TS gap: 03_derived/scripts/ts_rq1_boot.py.
    if not os.path.exists(pj):
        NOTES.append(f"ts json missing: {rel(pj)}")
        return
    X = json.load(open(pj, encoding="utf-8"))
    src = rel(pj)
    std = open(pstd, encoding="utf-8").read()
    ss = rel(pstd)
    inv = {v: k for k, v in LV.items()}
    inva = {v: k for k, v in ARM.items()}
    for k, r in X.items():
        s = src + "#" + k
        m = re.fullmatch(r"ts_(m[1-4])_(f0|f2|f1b|f1bp|f1c|f1a)_(o0|otone|omix25|omix50|ofull)", k)
        if m:
            mm, a, l = m.groups()
            put(k, pct(r["value"]), r["value"], s, r["formula"], r["numerator"], r["denominator"])
            put(k.replace("ts_", "tsk_", 1), str(r["numerator"]), r["numerator"], s, "TS=1 calls in cell (r0, T1)", r["numerator"], r["denominator"])
            hit = re.search(rf"^{mm.upper()} {inva[a]:5s} {inv[l]:6s} r0: n=\s*(\d+) EX=\s*(\d+)/\d+ = \S+  TS=\s*(\d+)/", std, re.M)
            assert hit and (int(hit.group(1)), int(hit.group(2)), int(hit.group(3))) == (r["denominator"], r["ex_k"], r["numerator"]), (k, hit and hit.groups())
            ek = f"exk_{mm}_{a}_{l}"
            if ek in NUM:
                assert int(NUM[ek]) == r["ex_k"], (k, NUM[ek], r["ex_k"])
            continue
        m = re.fullmatch(r"ts_rq1_(m[1-4])_(ts|ex)", k)
        if m:
            mm, w = m.groups()
            if w == "ex":
                assert abs(PROV[f"h1_{mm}_delta_pp"]["value"] - r["value"]) < 1e-9 and abs(PROV[f"h1_{mm}_ci_lo"]["value"] - r["ci_lo"]) < 1e-9, k
                continue
            pre = f"ts_rq1_{mm}"
            put(f"{pre}_delta_pp", pp(r["value"]), r["value"], s, r["formula"], r["numerator"], r["denominator"])
            for b in ("ci_lo", "ci_hi", "cidb_lo", "cidb_hi"):
                put(f"{pre}_{b}", pp(r[b]), r[b], s, ("paired item bootstrap" if b.startswith("ci_") else "DB-cluster bootstrap (sensitivity)") + f" B=10000 seed 20261128, {b}")
            put(f"{pre}_p", pv(r["p_exact"]), r["p_exact"], s, "exact McNemar two-sided on TS, F0 r0 O0 vs OFULL", r["n10"], r["n10"] + r["n01"])
            put(f"{pre}_n10", str(r["n10"]), r["n10"], s, "items TS=1 at O0 and TS=0 at OFULL")
            put(f"{pre}_n01", str(r["n01"]), r["n01"], s, "items TS=0 at O0 and TS=1 at OFULL")
            hit = re.search(rf"^{mm.upper()} TS: n=\d+ O0=(\d+)/\d+=\S+ OFULL=(\d+)/\d+=\S+ drop=\S+ \(-?\d+ items\) discordant b\(O0 only\)=(\d+) c\(OFULL only\)=(\d+) p_exact=(\S+)", std, re.M)
            assert hit and [int(x) for x in hit.groups()[:4]] == [r["k_o0"], r["k_ofull"], r["n10"], r["n01"]], (k, hit and hit.groups())
            assert f"{r['p_exact']:.3g}" == hit.group(5), (k, r["p_exact"], hit.group(5))
            continue
        m = re.fullmatch(r"ts_rq1_(m[1-4])_ts_minus_ex", k)
        if m:
            put(f"ts_rq1_{m.group(1)}_ts_minus_ex_pp", pp(r["value"]), r["value"], s, r["formula"], r["numerator"], r["denominator"])
            continue
        if k in ("ts_gap_min", "ts_gap_max"):
            put(k + "_pp", f"{100 * r['value']:.1f}", r["value"], s, r["formula"] + f" (cell {r['cell']})", r["numerator"], r["denominator"])
            continue
        if k in ("ts_gap_n_cells", "ts_ex1_ts0_calls", "ts_ex0_ts1_calls"):
            put(k, str(r["value"]), r["value"], s, r["formula"], r.get("numerator"), r.get("denominator"))
            continue
        raise AssertionError(f"unmapped ts key {k}")
    g = re.search(r"items (\d+) items with >=1 dropped test DB \(gold error/timeout\) (\d+) dropped DB instances: gold_error (\d+) gold_timeout (\d+) "
                  r"items gold_unscorable \(no usable DB\) (\d+)", std)
    for i, v in zip(("ts_items", "ts_items_dropped_db", "ts_gold_error_dbs", "ts_gold_timeout_dbs", "ts_items_unscorable"), g.groups()):
        put(i, v, int(v), ss, "printed by testsuite_rescore.py (D23 counting rule)")
    g = re.search(r"test DBs per item: min (\d+) max (\d+) total item-DB pairs (\d+)", std)
    for i, v in zip(("ts_dbs_per_item_min", "ts_dbs_per_item_max", "ts_item_db_pairs"), g.groups()):
        put(i, v, int(v), ss, "printed by testsuite_rescore.py")
    g = re.search(r"== TS status over all calls == (\{.*\})", std)
    st = json.loads(g.group(1).replace("'", '"'))
    put("ts_calls", str(sum(st.values())), sum(st.values()), ss, "all re-scored calls (M1-M4 + M1f1a, all runs)")
    put("ts_exec_timeout_calls", str(st["exec_timeout"]), st["exec_timeout"], ss, "prediction exceeded 30 s on a retained test DB (scored 0)")
    assert int(NUM["ts_ex1_ts0_calls"]) == int(re.search(r"EX=1 & TS=0 \(EX false positives caught by the test suite\): (\d+)", std).group(1))
    assert int(NUM["ts_ex0_ts1_calls"]) == int(re.search(r"cross-check TS=1 & EX=0 .*?: (\d+)", std).group(1))
    g = re.search(r"WALL_CLOCK rescore_s=(\S+) total_s=(\S+) workers=(\d+)", std)
    put("ts_wall_s", f"{float(g.group(2)):.0f}", float(g.group(2)), ss, "WALL_CLOCK total_s of testsuite_rescore.py (CPU, 4 workers)")


def grab(p, rx, flags=0):
    for ln in lines(p):
        m = re.search(rx, ln, flags)
        if m:
            return m
    return None


def parse_pregrid():
    p = os.path.join(GRID, "s2_levels_stdout.txt")
    m = grab(p, r"eligible words (\d+) stripped OMIX25 (\d+) \(([\d.]+)\) OMIX50 (\d+) \(([\d.]+)\)")
    if m:
        put("lvl_eligible_words", m.group(1), int(m.group(1)), rel(p), "eligible words")
        put("lvl_omix25_stripped", m.group(2), int(m.group(2)), rel(p), "stripped words OMIX25", int(m.group(2)), int(m.group(1)))
        put("lvl_omix50_stripped", m.group(4), int(m.group(4)), rel(p), "stripped words OMIX50", int(m.group(4)), int(m.group(1)))
    p = os.path.join(GRID, "s2_mt_k4_stdout.txt")
    m = grab(p, r"K4_ALL1034 chrF\(MT\(O0\),EN\)=([\d.]+) chrF\(MT\(OFULL\),EN\)=([\d.]+) diff=([-+\d.]+)")
    if m:
        for i, g in zip(("k4_chrf_o0", "k4_chrf_ofull", "k4_chrf_diff"), m.groups()):
            put(i, g, float(g), rel(p), "chrF (sacrebleu)")
    for l in ("O0", "OFULL"):
        m = grab(p, rf"MT TIME {l} wall_ms mean=([\d.]+)")
        if m:
            put(f"mt_ms_mean_{l.lower()}", m.group(1), float(m.group(1)), rel(p), "mean MT wall ms")
    pa, pw, pb = os.path.join(GRID, "s2_build_prompts_stdout.txt"), os.path.join(EV, "p0b", "p0b_preflight_stdout.txt"), os.path.join(EV, "p0a_c7", "c7_score_stdout.txt")
    ma = grab(pa, r"WORD_DROP flags \(non-pilot items.*\): \{(.*)\} of (\d+)")
    mb = grab(pw, r"WORD_DROP flagged before SQL: F1b (\d+) / (\d+); F1b' (\d+) / (\d+)")
    if ma and mb:
        d = {k: int(v) for k, v in re.findall(r"'(\w+)': (\d+)", ma.group(1))}
        for a, pil, den in (("F1b", int(mb.group(1)), int(mb.group(2))), ("F1bp", int(mb.group(3)), int(mb.group(4)))):
            v = d[a] + pil
            put(f"worddrop_{a.lower()}", str(v), v, [rel(pa), rel(pw)], "non-pilot flags + pilot flags (D10(iii)/D12(2)/D15(1))", v, int(ma.group(2)) + den)
    L = lines(pb)
    for row, a in (("F1b_D7_OFULL", "f1b"), ("F1bp_D7_OFULL", "f1bp")):
        for j, ln in enumerate(L):
            if ln.startswith(row + " ") and j + 1 < len(L):
                m = re.search(r"R_sent=([\d.]+) \((\d+)/(\d+)\) R_rel=([\d.]+) \((\d+)/(\d+)\) Q_rel=([\d.]+) \((\d+)/(\d+)\)", L[j + 1])
                if m:
                    put(f"p0a_{a}_rsent", pct(float(m.group(1))), float(m.group(1)), rel(pb), "R_sent", int(m.group(2)), int(m.group(3)))
                    put(f"p0a_{a}_rrel", pct(float(m.group(4))), float(m.group(4)), rel(pb), "R_rel", int(m.group(5)), int(m.group(6)))
                    put(f"p0a_{a}_qrel", pct(float(m.group(7))), float(m.group(7)), rel(pb), "Q_rel", int(m.group(8)), int(m.group(9)))
                break
    NOTES.append("p0a_f1bp_*: C7 row F1bp_D7_OFULL predates the D10(ii) re-split; the re-split variant is in c7_posthoc_resplit_stdout.txt (P-Writer must say which one the prose means)")
    p = os.path.join(EV, "p0a", "p0a_prompt_tokens_stdout.txt")
    rows = [re.search(r"p95=([\d.]+) .*over_3584=(\d+)", ln) for ln in lines(p) if ln.startswith("T1_200 ")]
    rows = [r for r in rows if r]
    if rows:
        mx = max(float(r.group(1)) for r in rows)
        put("prompt_tok_p95_max", f"{mx:.0f}", mx, rel(p), "max p95 over T1_200 rows (models x levels x arms)")
        put("prompt_tok_over_limit", str(sum(int(r.group(2)) for r in rows)), sum(int(r.group(2)) for r in rows), rel(p), "sum over_3584")
    p = os.path.join(EV, "p0b", "p0b_analyze_stdout.txt")
    m = grab(p, r"extracted-SQL agreement \(whitespace-collapsed\) = (\d+)/(\d+) = ([\d.]+)")
    if m:
        put("reuse_agree", pct(float(m.group(3))), float(m.group(3)), rel(p), "SQL identity M1 F1b@O0 vs @OFULL", int(m.group(1)), int(m.group(2)))


def parse_worddrop():
    # D10(iii) word-drop sensitivity (producer S2 fix #4), stdout of evidence/grid/s2_worddrop_sensitivity.py (commit 181ce445).
    # Columns per model x restorer arm at OFULL, r0: EX on all T1 items (confirmatory), EX excluding the items whose restored question lost
    # >= 1 whitespace word (n kept), and EX of F0 at O0 / at OFULL on the same kept items. Ratios are printed with 4 decimals; k = round(v*n)
    # is unique because 1/n > 1e-4 and is asserted to reproduce the printed ratio.
    p = os.path.join(GRID, "s2_worddrop_sensitivity_stdout.txt")
    src = rel(p)
    L = lines(p)
    if not L:
        NOTES.append(f"word-drop sensitivity stdout missing: {src}")
        return
    m = grab(p, r"pilot cross-check vs p0b_preflight_flags\.csv: (\d+)/(\d+) identical")
    if m:
        put("wd_pilot_agree", m.group(1), int(m.group(1)), src, "pilot items whose recomputed flags equal p0b_preflight_flags.csv", int(m.group(1)), int(m.group(2)))
    m = grab(p, r"WORD_DROP flags, all (\d+) T1 items: \{(.*)\} \| pilot (\d+): \{(.*)\}")
    if m:
        al = {k: int(v) for k, v in re.findall(r"'(\w+)': (\d+)", m.group(2))}
        pi = {k: int(v) for k, v in re.findall(r"'(\w+)': (\d+)", m.group(4))}
        for a in ("F1b", "F1bp"):
            k = a.lower()
            put(f"wd_flags_{k}_all", str(al[a]), al[a], src, "items flagged word-drop (D12(2)-form restored question has fewer whitespace words than OFULL)", al[a], int(m.group(1)))
            put(f"wd_flags_{k}_pilot", str(pi[a]), pi[a], src, "flagged items within the 200-item pilot", pi[a], int(m.group(3)))
            if f"worddrop_{k}" in PROV:
                assert PROV[f"worddrop_{k}"]["value"] == al[a], f"worddrop_{k} ({PROV[f'worddrop_{k}']['value']}) != D10(iii) recount ({al[a]})"
    rx = re.compile(r"(M\d) (F1b|F1bp)\s+OFULL\s+([\d.]+)\s+([\d.]+) \((\d+)\)\s+([\d.]+)\s+([\d.]+)")
    n_all = PROV.get("n_t1", {}).get("value")
    for ln in L:
        m = rx.match(ln)
        if not m:
            continue
        mo, a, ex_all, ex_ex, n_ex, f0o, f0f = m.groups()
        i = f"wd_{mo.lower()}_{ARM[a]}"
        n_ex = int(n_ex)

        def kk(v, n):
            k = round(float(v) * n)
            assert abs(k / n - float(v)) < 5e-5, (i, v, n)
            return k
        ka, ke, k0, kf = (kk(ex_all, n_all) if n_all else None), kk(ex_ex, n_ex), kk(f0o, n_ex), kk(f0f, n_ex)
        if n_all:
            put(f"{i}_ex_all", pct(ka / n_all), ka / n_all, src, "EX restorer@OFULL, all T1 items (confirmatory); k recovered from printed ratio", ka, n_all)
            r = PROV.get(f"rest_{mo.lower()}_{ARM[a]}_ex")
            if r:
                assert abs(r["value"] - ka / n_all) < 5e-5, f"{i}_ex_all disagrees with rest_{mo.lower()}_{ARM[a]}_ex"
            put(f"{i}_shift_pp", pp(ke / n_ex - ka / n_all).replace("-0.0", "0.0").replace("+0.0", "0.0"), ke / n_ex - ka / n_all, src, "EX_excl - EX_all of the restorer arm (k/n exact)")
        put(f"{i}_n_excl", str(n_ex), n_ex, src, "T1 items kept after excluding word-drop flagged items", n_ex, n_all)
        put(f"{i}_ex_excl", pct(ke / n_ex), ke / n_ex, src, "EX restorer@OFULL on kept items (D10(iii) sensitivity)", ke, n_ex)
        put(f"{i}_f0o0_excl", pct(k0 / n_ex), k0 / n_ex, src, "EX F0@O0 on the same kept items", k0, n_ex)
        put(f"{i}_f0ofull_excl", pct(kf / n_ex), kf / n_ex, src, "EX F0@OFULL on the same kept items", kf, n_ex)
        put(f"{i}_recovery_excl_pp", pp((ke - kf) / n_ex), (ke - kf) / n_ex, src, "EX(restorer@OFULL) - EX(F0@OFULL) on kept items", ke - kf, n_ex)
    if not grab(p, r"^DONE$"):
        NOTES.append(f"{src} has no DONE line")


def parse_timing():
    # S2 round-5 fix 1: local clock times of the first M1/M4 grid scoring (g4p_score_stdout.txt, datetime.now()) and of the D15 and
    # g4p_analyze.py commits (git log saved to 03_derived/git_timing_stdout.txt, +07:00 = same local clock). Times are taken, not typed.
    ps = os.path.join(GRID, "g4p_score_stdout.txt")
    pg = os.path.join(HERE, "git_timing_stdout.txt")
    L = lines(ps)
    assert L and all(re.match(r"(SCORE \w+ todo \d+ done \d+ |  progress |SCORE_DONE )", x) for x in L), "score stdout carries a non-progress line"
    first = {}
    for x in L:
        m = re.match(r"(SCORE|SCORE_DONE) (M[14]) (?:todo \d+ done (\d+) )?(\S+)$", x)
        if m and (m.group(1), m.group(2)) not in first:
            if m.group(1) == "SCORE":
                assert m.group(3) == "0", "first scoring of %s is not a first pass" % m.group(2)
            first[(m.group(1), m.group(2))] = m.group(4)
    G = lines(pg)
    d15 = next(re.match(r"\w+ (\S+) .*PREREG D15", g).group(1) for g in G if "PREREG D15" in g)
    ana = [re.match(r"^\w{7,} (\S+)$", g) for g in G]
    ana = [m.group(1) for m in ana if m][0]
    assert d15.endswith("+07:00") and ana.endswith("+07:00")
    ts = {k: v for k, v in first.items()}
    day = {v[:10] for v in ts.values()} | {d15[:10], ana[:10]}
    assert len(day) == 1, day
    t = lambda s: s[11:19]
    assert t(ts[("SCORE_DONE", "M1")]) < t(d15) < t(ts[("SCORE_DONE", "M4")]) < t(ana), "timing order changed"
    src = [rel(ps), rel(pg)]
    put("tm_date", day.pop(), None, src, "local date of first grid scoring and of the D15 / g4p_analyze.py commits")
    for (kind, m), v in sorted(ts.items()):
        put(f"tm_{m.lower()}_score_{'end' if kind == 'SCORE_DONE' else 'start'}", t(v), v, rel(ps), f"first {kind} line of {m}")
    put("tm_d15_commit", t(d15), d15, rel(pg), "commit time of first PREREG revision containing D15")
    put("tm_analyze_commit", t(ana)[:5], ana, rel(pg), "first commit of evidence/grid/g4p_analyze.py (HH:MM)")


def parse_hw():
    # hardware facts from read-only system queries captured into 03_derived/hw/ (the grid stdout prints no RAM/VRAM line).
    # RAM = sum of installed DIMM capacities (Win32_PhysicalMemory, bytes) / 2^30; VRAM = nvidia-smi memory.total (MiB) / 1024.
    p = os.path.join(HERE, "hw", "system_ram_stdout.txt")
    caps = [int(m.group(1)) for m in (re.search(r"^DIMM .* Capacity=(\d+)$", ln) for ln in lines(p)) if m]
    if caps:
        gb = sum(caps) / 2 ** 30
        assert gb == int(gb), f"installed RAM {gb} GiB is not integral"
        put("hw_ram_gb", str(int(gb)), int(gb), rel(p), "sum(Win32_PhysicalMemory.Capacity) / 2^30", sum(caps), 2 ** 30)
    p = os.path.join(HERE, "hw", "nvidia_smi_stdout.txt")
    m = grab(p, r"^NVIDIA GeForce GTX 1660 Ti, (\d+) MiB,")
    if m:
        v = int(m.group(1)) / 1024
        assert v == int(v)
        put("hw_vram_gb", str(int(v)), int(v), rel(p), "nvidia-smi memory.total [MiB] / 1024 (GTX 1660 Ti)", int(m.group(1)), 1024)


def parse_constants_and_counts():
    p = os.path.join(EV, "p0b", "p0b_common.py")
    m = grab(p, r"^K_HINTS, FUZZ_MIN, NMAX = (\d+), ([\d.]+), (\d+)")
    if m:
        assert (int(m.group(1)), float(m.group(2)), int(m.group(3))) == (8, 90.0, 4), "DFL constants differ from D12(1)"
        put("dfl_k", m.group(1), int(m.group(1)), rel(p), "D12(1) hints kept")
        put("dfl_fuzzy_threshold", f"{float(m.group(2)):.0f}", float(m.group(2)), rel(p), "D12(1) rapidfuzz ratio threshold")
        put("dfl_ngram_max", m.group(3), int(m.group(3)), rel(p), "D12(1) max n-gram words")
    p = os.path.join(GRID, "g4p_run.py")
    m = grab(p, r"^N_PREDICT = (\d+)")
    if m:
        put("n_predict", m.group(1), int(m.group(1)), rel(p), "D12(4)")
    p = os.path.join(GRID, "g4p_run_M1_stdout.txt")
    m = grab(p, r"SERVER_CMD .* -c (\d+) ")
    if m:
        put("ctx_size", m.group(1), int(m.group(1)), rel(p), "server -c flag")
    p = os.path.join(GRID, "g4p_analyze.py")
    m = grab(p, r"^B, SEED, MODELS = (\d+), (\d+)")
    if m:
        put("bootstrap_b", f"{int(m.group(1)):,}", int(m.group(1)), rel(p), "bootstrap resamples")
    if grab(p, r"np\.percentile\(bs, 2\.5\), np\.percentile\(bs, 97\.5\)"):
        put("ci_level", "95", 95, rel(p), "percentile pair 2.5/97.5")
    man = os.path.join(GRID, "g4p_manifest.csv")
    rows = list(csv.DictReader(open(man, encoding="utf-8")))
    t1 = [r for r in rows if r["item_set"] == "T1"]
    dbs = {r["db_id"] for r in t1}
    assert len(dbs) == 20, f"T1 distinct db_id = {len(dbs)} (expected 20)"
    put("n_t1_dbs", str(len(dbs)), len(dbs), rel(man), "distinct db_id over T1 rows")
    put("n_calls_planned_g4p_t1", f"{len(t1):,}", len(t1), rel(man), "T1 rows in the manifest (D19 removed T2)")
    m = grab(os.path.join(GRID, "g4p_manifest_stdout.txt"), r"G4' calls: (\d+)")
    if m:
        put("n_calls_planned_g4p", f"{int(m.group(1)):,}", int(m.group(1)), rel(os.path.join(GRID, "g4p_manifest_stdout.txt")), "G4' manifest size incl. T2")
    put("n_repeats", str(len({r["run"] for r in t1})), len({r["run"] for r in t1}), rel(man), "distinct runs r0-r2")
    q = sorted(glob.glob(os.path.join(GRID, "quarantine_2026-12-01_lockrace", "*.csv")))
    nq = sum(max(0, len(lines(f)) - 1) for f in q)
    put("n_quarantined", str(nq), nq, [rel(f) for f in q], "data rows in quarantine CSVs (D20)")


ABS_SRC = [f"{h}_{m.lower()}_{s}" for m in MODELS for h, ss in (("h1", ("delta_pp", "ci_lo", "ci_hi", "cidb_lo", "cidb_hi")),
                                                               ("h3", ("delta_pp", "ci_lo", "ci_hi"))) for s in ss]
ABS_SRC += [f"rest_{m.lower()}_{a}_{s}" for m in MODELS for a in ("f1b", "f1bp") for s in ("harm_pp", "harm_ci_lo", "harm_ci_hi")]
ABS_SRC += ["f1a_m1_harm_pp", "h2_m1_step_o0omix25", "h2_m1_step_omix25omix50", "h2_m1_step_omix50ofull"]
ABS_SRC += [f"ts_rq1_{m.lower()}_{s}" for m in MODELS for s in ("delta_pp", "ci_lo", "ci_hi", "cidb_lo", "cidb_hi")]


def add_abs():
    # S2 r2 fix 5 (support): unsigned magnitude of signed pp ids, for prose such as "lowered by X" (no double negatives, no hand-typed numbers).
    # <id>_abs = |raw value| formatted like the source id minus its sign (1 decimal, pp). For a CI bound, <ci_lo>_abs is the magnitude of the
    # lower bound, i.e. the LARGER magnitude when the interval is negative; prose must pair the bounds accordingly.
    for i in ABS_SRC:
        if i in PROV:
            x = PROV[i]["value"]
            put(i + "_abs", f"{abs(100 * x):.1f}", abs(x), PROV[i]["source_file"], "|" + PROV[i]["formula"] + "| (unsigned magnitude of " + i + ")",
                None if PROV[i]["numerator"] is None else abs(PROV[i]["numerator"]), PROV[i]["denominator"])


def parse_h6_validation(p):
    # PREREG D24: single-rater validation of the H6 automatic classifier (user labels vs hidden sqlglot class), NOT inter-rater reliability.
    # Source: 03_derived/h6_kappa/h6_classifier_agreement.json written by h6_kappa/kappa_compute.py from the user's label file
    # (private/, gitignored; its name is recorded in the json as source_labels). Shares are exact ratios of integer counts.
    if not os.path.exists(p):
        NOTES.append(f"h6 classifier validation json missing: {rel(p)} (PENDING-HUMAN)")
        return
    X = json.load(open(p, encoding="utf-8"))
    src = rel(p)
    cm = X["confusion_rows_user_cols_auto"]
    C4 = ("schema", "value", "structure", "unparsable")
    n = sum(cm[u][a] for u in C4 for a in C4)
    agree = sum(cm[c][c] for c in C4)
    assert n == X["n"] == 200 and abs(100 * agree / n - X["h6_classifier_agreement_pct"]) < 1e-9
    f2 = lambda x: f"{x:.2f}"
    put("h6_classifier_agreement_kappa", f2(X["h6_classifier_agreement_kappa"]), X["h6_classifier_agreement_kappa"], src + "#h6_classifier_agreement_kappa",
        "unweighted Cohen kappa, user_class vs auto_class (PREREG D24)", None, n)
    for b in ("lo", "hi"):
        k = f"h6_classifier_agreement_kappa_ci_{b}"
        put(k, f2(X[k]), X[k], src + "#" + k, f"item bootstrap 95% CI {b}, B={X['bootstrap_B']}, seed {X['seed']}")
    put("h6_classifier_agreement_pct", pct(agree / n), agree / n, src + "#confusion_rows_user_cols_auto", "diagonal / n", agree, n)
    put("h6_classifier_agreement_n", str(n), n, src + "#n", "labelled errors (A-H6-5 sample)")
    user_s = sum(cm["schema"][a] for a in C4)
    auto_s = sum(cm[u]["schema"] for u in C4)
    both_s = cm["schema"]["schema"]
    put("h6_val_user_schema_n", str(user_s), user_s, src, "rows the user labelled schema")
    put("h6_val_auto_schema_n", str(auto_s), auto_s, src, "rows the classifier labelled schema")
    put("h6_val_both_schema_n", str(both_s), both_s, src, "rows both labelled schema")
    put("h6_val_user_schema_share", pct(user_s / n), user_s / n, src, "user schema / n", user_s, n)
    put("h6_val_auto_schema_share", pct(auto_s / n), auto_s / n, src, "auto schema / n", auto_s, n)
    put("h6_val_auto_schema_confirmed", pct(both_s / auto_s), both_s / auto_s, src, "both schema / auto schema", both_s, auto_s)
    put("h6_val_user_schema_confirmed", pct(both_s / user_s), both_s / user_s, src, "both schema / user schema", both_s, user_s)
    put("h6_val_auto_schema_disagree_n", str(auto_s - both_s), auto_s - both_s, src, "auto schema rows the user put in another class")
    NOTES.append("h6 classifier validation from " + str(X.get("source_labels")))


def parse_review_20261202(analyze):
    # External pre-submission review 2026-12-02: (6) exact definition of the GPU-time figure, (7a) strict-EX gap, (7c) C8 feasibility count.
    # No new data: every id is parsed from existing stdout or computed from ids already written above.
    src = rel(analyze)
    L = lines(analyze)
    calls = {}
    for ln in L:
        m = re.match(r"(M\d): calls=(\d+) mean=([\d.]+) median=[\d.]+ p95=[\d.]+ sum=([\d.]+) GPU-h", ln)
        if m: calls[m.group(1)] = int(m.group(2))
        m = re.match(r"\s*F1a calls=(\d+) \((\d+) restore \+ (\d+) SQL\) sum=([\d.]+) GPU-h", ln)
        if m:
            put("gpu_hours_f1a", m.group(4), float(m.group(4)), src, "sum of client wall s / 3600 over the F1a calls (restore + SQL), as printed")
            put("calls_f1a", f"{int(m.group(1)):,}", int(m.group(1)), src, "F1a calls (restore + SQL)")
    assert sorted(calls) == list(MODELS), calls
    n = sum(calls.values())
    put("calls_timed_grid", f"{n:,}", n, src, "calls in the per-model timing block (M1-M4, all non-F1a grid calls incl. noise repeats); gpu_hours_total sums these", n, None)
    gaps = []
    for k in NUM:
        if k.startswith("exstrict_"):
            c = k[len("exstrict_"):]
            e, st = PROV["ex_" + c], PROV[k]
            nn = e["denominator"]; assert st["denominator"] == nn
            ks = round(st["value"] * nn)
            assert abs(ks / nn - st["value"]) < 1e-9, (k, st["value"])
            gaps.append(((e["numerator"] - ks) / nn, c))
    lo, hi = min(gaps), max(gaps)
    assert lo[0] >= 0
    put("exstrict_gap_min_pp", f"{100 * lo[0]:.1f}", lo[0], src, "min over cells of EX - strict EX (exact counts)", None, None)
    put("exstrict_gap_max_pp", f"{100 * hi[0]:.1f}", hi[0], src, "max over cells of EX - strict EX (exact counts), cell " + hi[1], None, None)
    put("exstrict_n_cells", str(len(gaps)), len(gaps), src, "cells with a strict EX value")
    c8 = os.path.join(EV, "adm_q2_c8", "c8_score_stdout_2026-11-30.txt")
    m = re.search(r"strict item-level: (\d+)/(\d+)", open(c8, encoding="utf-8").read())
    put("c8_items_ok", m.group(1), int(m.group(1)), rel(c8), "C8 strict item-level: native-speaker-confirmed localized items", int(m.group(1)), int(m.group(2)))
    put("c8_items_n", m.group(2), int(m.group(2)), rel(c8), "C8 items checked (first 50 T2 candidates)")


def parse_beam4():
    # PREREG D10(iv)/N-14: beam-4 restoration-metric sensitivity of F1b' (CPU, OFULL, n=200; evidence/p0a_c7/c7_beam4_sensitivity.py).
    # Text-free counts from c7_beam4_summary.json; the card-example check is parsed from the stdout (boolean only, no text copied).
    pj = os.path.join(EV, "p0a_c7", "c7_beam4_summary.json")
    ps = os.path.join(EV, "p0a_c7", "c7_beam4_sensitivity_stdout.txt")
    if not os.path.exists(pj):
        NOTES.append("beam4 summary missing"); return
    X = json.load(open(pj, encoding="utf-8")); src = rel(pj)
    for arm, key in (("greedy", "greedy__positional_confirmatory"), ("beam4", "beam4__positional_confirmatory")):
        r = X["metrics"][key]; n = r["n"]
        put(f"b4_f1bp_{arm}_sent", str(r["sent"]), r["sent"], src + "#" + key, "sentences restored exactly (R_sent numerator)", r["sent"], n)
        put(f"b4_f1bp_{arm}_rrel", f"{r['rel_ok'] / r['rel_tot']:.3f}", r["rel_ok"] / r["rel_tot"], src + "#" + key, "R_rel = rel_ok / rel_tot", r["rel_ok"], r["rel_tot"])
        put(f"b4_f1bp_{arm}_q", str(r["Q"]), r["Q"], src + "#" + key, "items with >= 1 SQL-relevant token wrong (Q_rel numerator)", r["Q"], n)
        put(f"b4_f1bp_{arm}_worddrop", str(X["word_drop_items_D10iii"][arm]), X["word_drop_items_D10iii"][arm], src, "D10(iii) word-drop items")
    put("b4_n", str(X["metrics"]["beam4__positional_confirmatory"]["n"]), X["metrics"]["beam4__positional_confirmatory"]["n"], src, "pilot items")
    put("b4_identical", str(X["identical_final_text_items"]), X["identical_final_text_items"], src, "items with identical final restored text, greedy vs beam-4")
    card = [l for l in lines(ps) if l.startswith("CARD_EXAMPLE num_beams=4")]
    assert len(card) == 1 and "contains 'dấu'=False" in card[0]
    put("b4_card_fixed", "no", False, rel(ps), "beam-4 output of the model-card example contains the card's word (boolean)")


def planned_missing():
    want = set()
    cells = [(m, "F0", l) for m in MODELS for l in ("O0", "OTONE", "OMIX50", "OFULL")] + [("M1", "F0", "OMIX25")]
    cells += [(m, a, l) for m in MODELS for a in ("F2", "F1c") for l in ("O0", "OFULL")] + [(m, a, "OFULL") for m in MODELS for a in ("F1b", "F1bp")]
    cells += [("M1", "F1a", l) for l in ("O0", "OFULL")]
    for m, a, l in cells:
        for p in ("ex", "exk", "exstrict"):
            want.add(f"{p}_{m.lower()}_{ARM[a]}_{LV[l]}")
    for m in MODELS:
        k = m.lower()
        want |= {f"h1_{k}_{s}" for s in ("ex_o0", "ex_ofull", "delta_pp", "ci_lo", "ci_hi", "cidb_lo", "cidb_hi", "n10", "n01", "psi", "p", "p_holm")}
        want |= {f"noise_{k}_{l}_{s}" for l in ("o0", "ofull") for s in ("flip", "flipk", "dex_max")}
        want |= {f"h3_{k}_{s}" for s in ("delta_pp", "ci_lo", "ci_hi", "p", "n10", "n01")}
        want |= {f"h4_{k}_{s}" for s in ("gain_o0_pp", "gain_ofull_pp", "did_pp", "recovered", "p_f2f0_ofull")}
        want |= {f"sec_per_call_{s}_{k}" for s in ("mean", "p95")}
        want |= {f"frag_{k}_{l}" for l in LV.values()}
        for a in ("f1b", "f1bp"):
            want |= {f"rest_{k}_{a}_{s}" for s in ("ex", "harm_pp", "harm_ci_lo", "harm_ci_hi", "recovery_pp")}
            want |= {f"wd_{k}_{a}_{s}" for s in ("ex_all", "n_excl", "ex_excl", "f0o0_excl", "f0ofull_excl", "shift_pp", "recovery_excl_pp")}
            want |= {f"h5a_{k}_{a}_diff_pp", f"h5a_{k}_{a}_p"}
    want |= {"n_t1", "n_t1_dbs", "n_pilot", "calls_scored", "gold_error_calls", "gpu_hours_total", "n_calls_planned_g4p", "n_quarantined",
             "h2_m1_step_o0omix25", "h2_m1_step_omix25omix50", "h2_m1_step_omix50ofull", "h2_m1_monotone", "h2_m1_trend", "h2_m1_p",
             "h4_did_pp", "h4_ci_lo", "h4_ci_hi", "h4_cidb_lo", "h4_cidb_hi", "h4_p", "h4_models_pooled",
             "h5a_f1b_p_holm", "h5a_f1bp_p_holm", "h5b_diff_pp", "h5b_p", "h5b_p_holm",
             "h5c_m1_f1b_diff_pp", "h5c_m1_f1b_p", "h5c_m1_f1b_p_holm", "h5c_m1_f1bp_diff_pp", "h5c_m1_f1bp_p", "h5c_m1_f1bp_p_holm",
             "f1a_m1_harm_pp", "h6_pooled_schema_share",
             "lvl_eligible_words", "lvl_omix25_stripped", "lvl_omix50_stripped", "k4_chrf_o0", "k4_chrf_ofull", "k4_chrf_diff",
             "mt_ms_mean_o0", "mt_ms_mean_ofull", "worddrop_f1b", "worddrop_f1bp", "prompt_tok_p95_max", "prompt_tok_over_limit", "reuse_agree",
             "dfl_ngram_max", "dfl_fuzzy_threshold", "dfl_k", "hw_ram_gb", "hw_vram_gb", "n_predict", "ctx_size", "n_repeats", "bootstrap_b", "ci_level"}
    want |= {f"f1a_flag_{k}_{l}" for k in ("worddrop", "edit", "empty") for l in ("o0", "ofull")}
    want |= {"wd_pilot_agree"} | {f"wd_flags_{a}_{s}" for a in ("f1b", "f1bp") for s in ("all", "pilot")}
    want |= {f"p0a_{a}_{s}" for a in ("f1b", "f1bp") for s in ("rsent", "rrel", "qrel")}
    want |= {i + "_abs" for i in ABS_SRC}
    # D22(a)/(b): H6 (post-data readings) and the pre-registered H4 GLMM
    want |= {"h6_pooled_schema_ci_lo", "h6_pooled_schema_ci_hi", "h6_pooled_e1_n"} | {f"h6_pooled_e1_{c}" for c in ("schema", "value", "structure", "unparsable")}
    for m in MODELS:
        k = m.lower()
        want |= {f"h6_{k}_e1_{c}" for c in ("n", "schema", "value", "structure", "unparsable", "schema_share")}
        want |= {f"h6_{k}_{e}_{c}" for e in ("e2_o0", "e2_ofull") for c in ("schema", "value", "structure", "unparsable")}
        want |= {f"h4_glmm_{k}_{s}_desc" for s in ("logor", "p", "se")}
    want |= {f"h4_glmm_{s}" for s in ("logor", "or", "se", "z", "p", "ci_lo", "ci_hi", "converged", "crosscheck_vb_logor", "sigma_db", "sigma_question",
                                      "n_rows", "n_items", "n_db")}
    # D23: test-suite accuracy, every r0 cell that has an EX cell, RQ1 under TS, gap range, counting-rule counts
    for m, a, l in cells:
        want |= {f"ts_{m.lower()}_{ARM[a]}_{LV[l]}", f"tsk_{m.lower()}_{ARM[a]}_{LV[l]}"}
    for m in MODELS:
        want |= {f"ts_rq1_{m.lower()}_{s}" for s in ("delta_pp", "ci_lo", "ci_hi", "cidb_lo", "cidb_hi", "p", "n10", "n01", "ts_minus_ex_pp")}
    want |= {"ts_gap_min_pp", "ts_gap_max_pp", "ts_gap_n_cells", "ts_ex1_ts0_calls", "ts_ex0_ts1_calls", "ts_items", "ts_items_dropped_db",
             "ts_gold_error_dbs", "ts_gold_timeout_dbs", "ts_items_unscorable", "ts_dbs_per_item_min", "ts_dbs_per_item_max", "ts_item_db_pairs",
             "ts_calls", "ts_exec_timeout_calls", "ts_wall_s"}
    want |= set(PENDING_HUMAN)
    return sorted(want - set(NUM))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analyze", default=os.path.join(HERE, "g4p_analyze_hiprec_stdout.txt"))  # S2 r2 fix 1: 10-decimal re-print of the frozen g4p_analyze (scripts/g4p_analyze_hiprec.py)
    ap.add_argument("--extra", default=os.path.join(HERE, "analyze_extra.json"))
    ap.add_argument("--glmm", default=os.path.join(HERE, "h4_glmm.json"))
    ap.add_argument("--ts", default=os.path.join(HERE, "testsuite", "ts_rq1_boot.json"))
    ap.add_argument("--ts-stdout", default=os.path.join(HERE, "testsuite", "testsuite_stdout.txt"))
    ap.add_argument("--out", default=os.path.join(HERE, "metrics.json"))
    ap.add_argument("--partial", action="store_true")
    a = ap.parse_args()
    parse_analyze(a.analyze)
    parse_extra(a.extra)
    parse_h4glmm(a.glmm)
    parse_ts(a.ts, a.ts_stdout)
    parse_h6_validation(os.path.join(HERE, "h6_kappa", "h6_classifier_agreement.json"))
    parse_review_20261202(a.analyze)
    parse_beam4()
    parse_pregrid()
    parse_worddrop()
    parse_hw()
    parse_timing()
    parse_constants_and_counts()
    add_abs()
    # S2 r2 fix 1 rule for the ids added 2026-12-02 (h4_glmm_*, h6_*, ts_*, tsk_*): a raw value is an exact integer count (int/bool), or a
    # float carried at full precision (>= 6 decimals in repr), never a re-parsed rounded string
    for i, r in PROV.items():
        if i.startswith(("h4_glmm_", "h6_", "ts_", "tsk_")) and not i.endswith("_abs") and i != "ts_wall_s":  # ts_wall_s = clock reading as printed (0.1 s)
            v = r["value"]
            assert isinstance(v, (int, bool)) or (isinstance(v, float) and "e" not in repr(v) and len(repr(v).split(".")[1]) >= 6) or                 (isinstance(v, float) and "e" in repr(v)) or                 (isinstance(v, float) and r["numerator"] is not None and r["denominator"] and v == r["numerator"] / r["denominator"]), (i, v)
            if i.startswith("tsk_") or i.endswith(("_n10", "_n01", "_n", "_calls")) or re.search(r"_e[12]_(o0_|ofull_)?(schema|value|structure|unparsable)$", i):
                assert isinstance(v, int) and not isinstance(v, bool) and str(v) == r["formatted"], (i, v)
    miss_all = planned_missing()
    pend = [i for i in miss_all if i in PENDING_HUMAN]
    miss = [i for i in miss_all if i not in PENDING_HUMAN]
    out = dict(sorted(NUM.items()))
    if a.partial:
        out["_status"] = "PARTIAL - dry-run on an incomplete grid; NOT citable"
    d = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(d, exist_ok=True)
    json.dump(out, open(a.out, "w", encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    json.dump(dict(sorted(PROV.items())), open(os.path.join(d, os.path.basename(a.out).replace(".json", "_provenance.json")), "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    json.dump({"missing": miss, "pending_human": {i: PENDING_HUMAN[i] for i in pend}, "deferred": DEFERRED, "notes": NOTES}, open(os.path.join(d, os.path.basename(a.out).replace(".json", "_missing.json")), "w",
                                                                              encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    print("STATUS", "PARTIAL" if a.partial else "FINAL", "| ids written", len(NUM), "| planned ids missing", len(miss), "| pending_human", pend)
    for n in NOTES:
        print("NOTE", n)
    print("MISSING", miss)
    if miss and not a.partial:
        print("FAIL: planned ids missing in FINAL mode")
        sys.exit(1)
    print("DONE")


if __name__ == "__main__":
    main()
