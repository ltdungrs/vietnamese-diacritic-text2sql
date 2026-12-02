# -*- coding: utf-8 -*-
# F16 H4, the pre-registered pooled GLMM (round 2 O-08 / R.6; estimator and coding fixed in PREREG D22 before this script existed).
# Model: binomial, logit link, EX ~ ortho * fix * model + (1|question) + (1|db), model fixed (sum-to-zero), ortho 0/1 (OFULL=1), fix 0/1 (F2=1).
# Data: T1 1034 items, run r0, ortho in {O0, OFULL}, fix in {F0, F2}, models M1-M4.
# Test: two-sided Wald z on the ortho:fix coefficient (= log-odds interaction averaged over the 4 models), 95% Wald CI.
# Estimator: Laplace-approximation maximum likelihood (lme4 glmer nAGQ=1 criterion, spherical u ~ N(0, I), b = Lambda u),
#   joint optimisation over (beta, sigma_question, sigma_db); SEs from the numerical Hessian of the Laplace deviance over (beta, theta).
#   Validated first on a simulated data set with the same design and known parameters (--sim). statsmodels BinomialBayesMixedGLM.fit_vb
#   is printed as a labelled cross-check only (variational Bayes, not ML).
# usage: python -I h4_glmm.py --out <dir>      (CPU only, no download, read-only on evidence/grid)
import os, sys, csv, json, math, time, argparse, datetime
import numpy as np
from scipy import optimize, stats

HERE = os.path.dirname(os.path.abspath(__file__))
TOPIC = os.path.abspath(os.path.join(HERE, "..", ".."))
GRID = os.path.join(TOPIC, "evidence", "grid")
MODELS, SEED = ("M1", "M2", "M3", "M4"), 20261128


def design(ortho, fix, model):
    S = np.zeros((len(model), 3))
    for k in range(3):
        S[:, k] = (model == k).astype(float) - (model == 3).astype(float)
    o, f = ortho.astype(float), fix.astype(float)
    of = o * f
    cols = [np.ones_like(o), o, f, of] + [S[:, k] for k in range(3)] + [S[:, k] * o for k in range(3)] \
        + [S[:, k] * f for k in range(3)] + [S[:, k] * of for k in range(3)]
    names = ["(Intercept)", "ortho", "fix", "ortho:fix"] + [f"model[S.{m}]" for m in MODELS[:3]] \
        + [f"ortho:model[S.{m}]" for m in MODELS[:3]] + [f"fix:model[S.{m}]" for m in MODELS[:3]] \
        + [f"ortho:fix:model[S.{m}]" for m in MODELS[:3]]
    return np.column_stack(cols), names


class LaplaceGLMM:
    def __init__(self, y, X, q, d):
        self.y, self.X, self.q, self.d = y.astype(float), X, q, d
        self.nq, self.nd = int(q.max()) + 1, int(d.max()) + 1
        self.dq = np.zeros(self.nq, dtype=int)
        self.dq[q] = d
        self.u = np.zeros(self.nq + self.nd)
        self.nevals = 0

    def _eta(self, beta, th, u):
        return self.X @ beta + th[0] * u[:self.nq][self.q] + th[1] * u[self.nq:][self.d]

    def _solve(self, w, th, g):
        """Exact solve of H x = g, H = Lambda Z'WZ Lambda + I, and log|H|. Questions are nested in DBs (each question has one db), so the
        question block A and the DB Schur complement S = D - B'A^-1 B are both diagonal; no approximation."""
        nq = self.nq
        wq = np.bincount(self.q, w, nq)
        A = th[0] ** 2 * wq + 1.0
        b = th[0] * th[1] * wq
        S = th[1] ** 2 * np.bincount(self.d, w, self.nd) + 1.0 - np.bincount(self.dq, b * b / A, self.nd)
        xd = (g[nq:] - np.bincount(self.dq, b * g[:nq] / A, self.nd)) / S
        xq = (g[:nq] - b * xd[self.dq]) / A
        return np.concatenate([xq, xd]), float(np.sum(np.log(A)) + np.sum(np.log(S)))

    def deviance(self, par):
        self.nevals += 1
        beta, th = par[:-2], np.abs(par[-2:])
        u = self.u.copy()
        for it in range(100):
            eta = self._eta(beta, th, u)
            mu = 1.0 / (1.0 + np.exp(-eta))
            r = self.y - mu
            g = np.concatenate([th[0] * np.bincount(self.q, r, self.nq), th[1] * np.bincount(self.d, r, self.nd)]) - u
            step, _ = self._solve(mu * (1 - mu), th, g)
            u = u + step
            if np.max(np.abs(step)) < 1e-10:
                break
        else:
            raise RuntimeError("inner Newton did not converge")
        self.u = u
        eta = self._eta(beta, th, u)
        ll = float(np.sum(self.y * eta - np.logaddexp(0.0, eta)))
        mu = 1.0 / (1.0 + np.exp(-eta))
        _, logdet = self._solve(mu * (1 - mu), th, np.zeros_like(u))
        return -2.0 * ll + float(u @ u) + logdet

    def fit(self, beta0):
        par0 = np.concatenate([beta0, [1.0, 0.5]])
        f = lambda p: self.deviance(p)

        def grad(p):
            g, h = np.zeros_like(p), 1e-5
            for i in range(len(p)):
                e = np.zeros_like(p); e[i] = h
                g[i] = (f(p + e) - f(p - e)) / (2 * h)
            return g
        bounds = [(None, None)] * len(beta0) + [(0.0, None), (0.0, None)]
        res = optimize.minimize(f, par0, jac=grad, method="L-BFGS-B", bounds=bounds,
                                options={"maxiter": 500, "ftol": 1e-13, "gtol": 1e-6})
        p = res.x
        n, h = len(p), 1e-3
        Hs = np.zeros((n, n))
        f0 = f(p)
        for i in range(n):
            for j in range(i, n):
                ei = np.zeros(n); ei[i] = h
                ej = np.zeros(n); ej[j] = h
                if i == j:
                    v = (f(p + ei) - 2 * f0 + f(p - ei)) / h ** 2
                else:
                    v = (f(p + ei + ej) - f(p + ei - ej) - f(p - ei + ej) + f(p - ei - ej)) / (4 * h * h)
                Hs[i, j] = Hs[j, i] = v
        cov = np.linalg.inv(Hs / 2.0)
        f(p)
        return res, p, cov, f0


def wald(p, cov, k):
    est, se = float(p[k]), float(math.sqrt(cov[k, k]))
    z = est / se
    return est, se, z, float(2 * stats.norm.sf(abs(z))), est - 1.959963984540054 * se, est + 1.959963984540054 * se


def load():
    man = {r["call_id"]: r for r in csv.DictReader(open(os.path.join(GRID, "g4p_manifest.csv"), encoding="utf-8"))}
    rows, src = [], []
    for m in MODELS:
        p = os.path.join(GRID, f"g4p_flags_{m}.csv")
        src.append(os.path.relpath(p, TOPIC).replace("\\", "/"))
        for r in csv.DictReader(open(p, encoding="utf-8")):
            c = man[r["call_id"]]
            if c["model"] == m and c["arm"] in ("F0", "F2") and c["level"] in ("O0", "OFULL") and c["run"] == "r0":
                rows.append((MODELS.index(m), int(c["level"] == "OFULL"), int(c["arm"] == "F2"), int(c["idx"]), c["db_id"], int(r["ex"])))
    return rows, src


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    t0 = time.time()
    print("H4 GLMM | run_utc", datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
          "| numpy", np.__version__, "| scipy", __import__("scipy").__version__)
    rows, src = load()
    arr = np.array([(r[0], r[1], r[2], r[3], r[5]) for r in rows])
    dbs = sorted({r[4] for r in rows})
    items = sorted(set(arr[:, 3].tolist()))
    qi = np.searchsorted(np.array(items), arr[:, 3])
    di = np.array([dbs.index(r[4]) for r in rows])
    model, ortho, fix, y = arr[:, 0], arr[:, 1], arr[:, 2], arr[:, 4]
    cells = {(m, o, f): int(((model == m) & (ortho == o) & (fix == f)).sum()) for m in range(4) for o in (0, 1) for f in (0, 1)}
    print(f"DATA rows={len(y)} items={len(items)} dbs={len(dbs)} cells={len(cells)} min_cell={min(cells.values())} max_cell={max(cells.values())} EX_mean={y.mean():.4f}")
    assert len(y) == 16544 and len(items) == 1034 and len(dbs) == 20 and set(cells.values()) == {1034}
    X, names = design(ortho, fix, model)
    k = names.index("ortho:fix")

    print("\n== VALIDATION on simulated data (same design, known parameters, seed 20261128) ==")
    rng = np.random.default_rng(SEED)
    btrue = np.zeros(X.shape[1]); btrue[:4] = [1.0, -0.8, 0.1, 0.25]; btrue[4:7] = [0.3, -0.2, 0.1]
    sq, sd = 2.0, 0.6
    eta = X @ btrue + sq * rng.standard_normal(len(items))[qi] + sd * rng.standard_normal(len(dbs))[di]
    ysim = (rng.random(len(y)) < 1 / (1 + np.exp(-eta))).astype(float)
    ts = time.time()
    gs = LaplaceGLMM(ysim, X, qi, di)
    res, p, cov, dev = gs.fit(np.zeros(X.shape[1]))
    zs = [(p[i] - btrue[i]) / math.sqrt(cov[i, i]) for i in range(X.shape[1])]
    print(f"SIM converged={res.success} msg={res.message} deviance={dev:.4f} evals={gs.nevals} wall={time.time() - ts:.1f}s")
    print(f"SIM sigma_question true={sq} est={abs(p[-2]):.4f} se={math.sqrt(cov[-2, -2]):.4f}; sigma_db true={sd} est={abs(p[-1]):.4f} se={math.sqrt(cov[-1, -1]):.4f}")
    print(f"SIM ortho:fix true={btrue[k]} est={p[k]:.4f} se={math.sqrt(cov[k, k]):.4f}; max |(est-true)/se| over 16 fixed effects = {max(abs(z) for z in zs):.3f}")
    sim_ok = res.success and max(abs(z) for z in zs) < 3.5 and abs(abs(p[-2]) - sq) < 3 * math.sqrt(cov[-2, -2])
    print("SIM recovery check (all |z|<3.5 and sigma_question within 3 SE):", "PASS" if sim_ok else "FAIL")
    if not sim_ok:
        sys.exit("validation failed: no real fit reported")

    print("\n== H4 REAL FIT (pre-registered GLMM, PREREG D22(b)) ==")
    tr = time.time()
    g = LaplaceGLMM(y, X, qi, di)
    res, p, cov, dev = g.fit(np.zeros(X.shape[1]))
    print(f"FIT converged={res.success} msg={res.message} laplace_deviance={dev:.4f} evals={g.nevals} wall={time.time() - tr:.1f}s")
    print(f"sigma_question={abs(p[-2]):.4f} (se {math.sqrt(cov[-2, -2]):.4f})  sigma_db={abs(p[-1]):.4f} (se {math.sqrt(cov[-1, -1]):.4f})")
    for i, nm in enumerate(names):
        e, se, z, pv, lo, hi = wald(p, cov, i)
        print(f"  {nm:24s} {e:+.4f} se={se:.4f} z={z:+.3f} p={pv:.4g}")
    e, se, z, pv, lo, hi = wald(p, cov, k)
    print(f"H4 (confirmatory): ortho:fix log-OR averaged over 4 models = {e:+.4f}, 95% Wald CI [{lo:+.4f},{hi:+.4f}], "
          f"OR = {math.exp(e):.4f} [{math.exp(lo):.4f},{math.exp(hi):.4f}], z={z:+.3f}, two-sided p={pv:.4g}")
    out = {}
    base = {"source_file": src, "ddof": None, "script": "03_derived/scripts/h4_glmm.py", "prereg": "PREREG_P0a_N3.md D22(b); round 2 O-08 / R.6",
            "estimator": "Laplace ML (glmer nAGQ=1 criterion), Wald z from numerical Hessian over (beta, theta)", "n_rows": int(len(y)),
            "n_items": len(items), "n_db": len(dbs)}
    out["h4_glmm_logor"] = {"value": e, "formula": "ortho:fix coefficient, EX ~ ortho*fix*model(sum) + (1|question) + (1|db), binomial logit",
                            "numerator": None, "denominator": None, **base}
    out["h4_glmm_se"] = {"value": se, "formula": "sqrt(diag(inv(Hessian(laplace_deviance)/2)))[ortho:fix]", "numerator": None, "denominator": None, **base}
    out["h4_glmm_ci_lo"] = {"value": lo, "formula": "logOR - 1.959964*se", "numerator": None, "denominator": None, **base}
    out["h4_glmm_ci_hi"] = {"value": hi, "formula": "logOR + 1.959964*se", "numerator": None, "denominator": None, **base}
    out["h4_glmm_or"] = {"value": math.exp(e), "formula": "exp(logOR)", "numerator": None, "denominator": None, **base,
                         "ci_lo": math.exp(lo), "ci_hi": math.exp(hi)}
    out["h4_glmm_z"] = {"value": z, "formula": "logOR / se", "numerator": e, "denominator": se, **base}
    out["h4_glmm_p"] = {"value": pv, "formula": "2*(1-Phi(|z|)), two-sided Wald", "numerator": None, "denominator": None, **base}
    out["h4_glmm_sigma_question"] = {"value": float(abs(p[-2])), "formula": "SD of (1|question) intercepts", "numerator": None, "denominator": None, **base}
    out["h4_glmm_sigma_db"] = {"value": float(abs(p[-1])), "formula": "SD of (1|db) intercepts", "numerator": None, "denominator": None, **base}
    out["h4_glmm_converged"] = {"value": bool(res.success), "formula": "scipy L-BFGS-B success flag", "numerator": None, "denominator": None, **base,
                                "laplace_deviance": dev}
    print("\n  per-model ortho:fix log-OR (descriptive, R.6; linear combinations of the same fit):")
    for mi, m in enumerate(MODELS):
        c = np.zeros(len(p)); c[k] = 1.0
        for j in range(3):
            c[names.index(f"ortho:fix:model[S.{MODELS[j]}]")] = 1.0 if j == mi else (-1.0 if mi == 3 else 0.0)
        est, sev = float(c @ p), float(math.sqrt(c @ cov @ c))
        pm = float(2 * stats.norm.sf(abs(est / sev)))
        print(f"  {m}: {est:+.4f} se={sev:.4f} 95%CI[{est - 1.959964 * sev:+.4f},{est + 1.959964 * sev:+.4f}] p={pm:.4g} (descriptive)")
        out[f"h4_glmm_{m.lower()}_logor_desc"] = {"value": est, "formula": "ortho:fix + model-specific ortho:fix:model sum contrast (descriptive)",
                                                   "numerator": None, "denominator": None, **base, "se": sev, "p": pm}

    print("\n== CROSS-CHECK (labelled, not the H4 test): statsmodels BinomialBayesMixedGLM.fit_vb, same design ==")
    tc = time.time()
    try:
        import statsmodels
        from scipy import sparse
        from statsmodels.genmod.bayes_mixed_glm import BinomialBayesMixedGLM
        Zq = sparse.csr_matrix((np.ones(len(y)), (np.arange(len(y)), qi)), shape=(len(y), len(items)))
        Zd = sparse.csr_matrix((np.ones(len(y)), (np.arange(len(y)), di)), shape=(len(y), len(dbs)))
        Z = sparse.hstack([Zq, Zd]).tocsr()
        ident = np.array([0] * len(items) + [1] * len(dbs))
        mod = BinomialBayesMixedGLM(y.astype(float), X, Z, ident, fe_p=10.0, vcp_p=2.0)
        r = mod.fit_vb()
        print(f"statsmodels {statsmodels.__version__}: ortho:fix posterior mean {r.fe_mean[k]:+.4f} sd {r.fe_sd[k]:.4f}; "
              f"SD(question) {math.exp(r.vcp_mean[0]):.4f} SD(db) {math.exp(r.vcp_mean[1]):.4f}; wall={time.time() - tc:.1f}s")
        out["h4_glmm_crosscheck_vb_logor"] = {"value": float(r.fe_mean[k]), "formula": "statsmodels BinomialBayesMixedGLM.fit_vb posterior mean, fe_p=10, vcp_p=2 (cross-check only)",
                                              "numerator": None, "denominator": None, **base, "sd": float(r.fe_sd[k])}
    except Exception as ex:
        print("cross-check failed:", type(ex).__name__, ex)
    print("SENSITIVITY (per D21(a)): item-level DiD sign-flip test from evidence/grid/g4p_analyze_stdout.txt (not recomputed here).")
    with open(os.path.join(a.out, "h4_glmm.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, sort_keys=True)
    print("WROTE", os.path.relpath(os.path.join(a.out, "h4_glmm.json"), TOPIC))
    print(f"WALL_CLOCK_S {time.time() - t0:.1f} (time.time() around main; ended {datetime.datetime.now().astimezone().isoformat(timespec='seconds')})")


if __name__ == "__main__":
    main()
