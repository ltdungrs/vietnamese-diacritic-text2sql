# -*- coding: utf-8 -*-
# F16 P0b EX evaluator (PREREG D12(4)). Denotation comparison = the pure functions of taoyds/test-suite-sql-eval exec_eval.py
# (Apache-2.0, commit e97acc546ecbee8fa27fa8dbf025ef61493a876c, file sha256 pinned below), loaded by AST without importing the
# module (its parse.py needs sqlparse, which is not installed). Execution: our own read-only SQLite connection with a 30 s
# progress-handler deadline. remove_distinct (sqlparse token filter) is re-implemented as a word-bounded DISTINCT removal outside
# quoted strings. plug_value=False. Single original Spider DB per db_id (the test-suite distilled DBs are not used in P0b).
import ast, hashlib, os, random, re, sqlite3, time
from collections import defaultdict
from itertools import product
from typing import Tuple, List, Set, Any

TSE = r"D:\f16_tools\dl_tseval\test-suite-sql-eval-e97acc546ecbee8fa27fa8dbf025ef61493a876c\exec_eval.py"
TSE_SHA256 = "29d034db28904490c28037537a14fbb0150b6e86cef0049076c0511d6b6b77f7"
FUNCS = ("permute_tuple", "unorder_row", "quick_rej", "multiset_eq", "get_constraint_permutation", "result_eq", "replace_cur_year", "postprocess")
src = open(TSE, "rb").read()
assert hashlib.sha256(src).hexdigest() == TSE_SHA256
tree = ast.parse(src.decode("utf-8"))
ns = {"Tuple": Tuple, "List": List, "Set": Set, "Any": Any, "product": product, "defaultdict": defaultdict, "random": random, "re": re}
mod = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in FUNCS], type_ignores=[])
exec(compile(mod, TSE, "exec"), ns)
assert all(f in ns for f in FUNCS)
TIMEOUT_S = 30.0
QSPLIT = re.compile(r"('(?:[^']|'')*'|\"(?:[^\"]|\"\")*\")")
SEED = 20261128


def remove_distinct(s):
    parts = QSPLIT.split(s)
    return "".join(p if i % 2 else re.sub(r"(?i)\bdistinct\b", "", p) for i, p in enumerate(parts))


def run(db_path, q):
    q = ns["replace_cur_year"](q)
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.text_factory = lambda b: b.decode(errors="ignore")
    t0 = time.monotonic()
    con.set_progress_handler(lambda: 1 if time.monotonic() - t0 > TIMEOUT_S else 0, 10000)
    try:
        return "result", con.execute(q).fetchall()
    except Exception as e:
        return "exception", repr(e)[:200]
    finally:
        con.close()


def ex_match(db_path, pred, gold, keep_distinct=False):
    p, g = ns["postprocess"](pred), ns["postprocess"](gold)
    if not keep_distinct:
        p, g = remove_distinct(p), remove_distinct(g)
    order_matters = "order by" in g.lower()
    gf, gd = run(db_path, g)
    assert gf != "exception", (gold, gd)
    if not p.strip():
        return 0, "empty"
    pf, pd = run(db_path, p)
    if pf == "exception":
        return 0, "exec_error"
    random.seed(SEED)
    return (1, "match") if ns["result_eq"](gd, pd, order_matters=order_matters) else (0, "mismatch")
