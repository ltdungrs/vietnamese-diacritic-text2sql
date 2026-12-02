# -*- coding: utf-8 -*-
# F16 P0b evaluator self-test (CPU): gold-vs-gold must match on all 200 items; a write must fail on the read-only connection.
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import p0b_common as P, p0b_exec_eval as E
items, _ = P.load_items()
ok = sum(E.ex_match(os.path.join(P.DB, it["db_id"], it["db_id"] + ".sqlite"), it["gold"], it["gold"])[0] for it in items)
print("GOLD_VS_GOLD", ok, "/", len(items))
it = items[0]; db = os.path.join(P.DB, it["db_id"], it["db_id"] + ".sqlite")
print("READ_ONLY_WRITE_ATTEMPT", E.run(db, "CREATE TABLE zz_probe(a)"))
print("REMOVE_DISTINCT", repr(E.remove_distinct("SELECT DISTINCT name FROM t WHERE x = 'distinct'")))
print("WRONG_PRED", E.ex_match(db, "SELECT 1", it["gold"]))
