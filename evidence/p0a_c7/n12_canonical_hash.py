# -*- coding: utf-8 -*-
"""F16 N-12: timing-free canonical sha256 of a gitignored per-item text log, so a third party who regenerates the log from
MultiSpider + the pinned models can verify it without the log being redistributed. Canonical form: for each item (sorted by idx),
every field whose name does not end in _wall_ms/_cpu_ms, json.dumps(sort_keys=True, ensure_ascii=False, separators=(",",":")),
UTF-8. Usage: python -I n12_canonical_hash.py <log.json> [<log.json> ...]"""
import json, sys, hashlib
for p in sys.argv[1:]:
    items = sorted(json.load(open(p, encoding="utf-8")), key=lambda x: x["idx"])
    canon = [{k: v for k, v in it.items() if not (k.endswith("_wall_ms") or k.endswith("_cpu_ms"))} for it in items]
    b = json.dumps(canon, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    print("CANONICAL_SHA256", p.replace("\\", "/").split("/")[-1], "n", len(items), "fields", sorted(canon[0]), hashlib.sha256(b).hexdigest())
