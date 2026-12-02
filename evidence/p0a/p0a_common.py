# -*- coding: utf-8 -*-
import json, os, random, re, unicodedata, hashlib

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(HERE, "..", "adm_q2", "data_inventory_raw")
TEXT = os.path.join(HERE, "items_text")
SEED = 20261128
N_T1 = 200
QUOTE_RE = re.compile(r'"[^"]+"|“[^”]+”|‘[^’]+’|(?<![\w])\'[^\']+\'(?![\w])')
SQL_STR_RE = re.compile(r'"([^"]*)"|\'([^\']*)\'')
SQL_NUM_RE = re.compile(r'(?<![\w.])\d+(?:\.\d+)?(?![\w.])')


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load(name):
    with open(os.path.join(RAW, name), encoding="utf-8") as f:
        return json.load(f)


def nfc(s):
    return unicodedata.normalize("NFC", s)


def strip_full(s):
    d = unicodedata.normalize("NFD", s)
    d = "".join(c for c in d if unicodedata.category(c) != "Mn")
    return nfc(d.replace("đ", "d").replace("Đ", "D"))


def fold(s):
    return strip_full(s).casefold()


def core(w):
    i, j = 0, len(w)
    while i < j and not w[i].isalnum():
        i += 1
    while j > i and not w[j - 1].isalnum():
        j -= 1
    return w[i:j]


def sample_t1(dev):
    by = {}
    for i, it in enumerate(dev):
        by.setdefault(it["db_id"], []).append(i)
    n = len(dev)
    raw = {db: N_T1 * len(v) / n for db, v in by.items()}
    quota = {db: int(x) for db, x in raw.items()}
    rest = N_T1 - sum(quota.values())
    for db in sorted(by, key=lambda d: (-(raw[d] - quota[d]), d))[:rest]:
        quota[db] += 1
    rng = random.Random(SEED)
    picked = []
    for db in sorted(by):
        idx = sorted(by[db])
        rng.shuffle(idx)
        picked += idx[: quota[db]]
    return sorted(picked), quota


def gold_literals(query):
    lits = [a or b for a, b in SQL_STR_RE.findall(query)]
    q2 = SQL_STR_RE.sub(" ", query)
    lits += SQL_NUM_RE.findall(q2)
    return [l for l in lits if l.strip()]


def mark_phrases(fwords, phrases, mask, label):
    for ph in phrases:
        pw = [p for p in (core(x) for x in fold(ph).split()) if p]
        L = len(pw)
        if not L:
            continue
        for s in range(len(fwords) - L + 1):
            if fwords[s:s + L] == pw:
                for k in range(s, s + L):
                    mask[k].add(label)


def relevant_mask(question, query, table):
    words = question.split()
    fwords = [core(fold(w)) for w in words]
    mask = [set() for _ in words]
    spans = [m.span() for m in QUOTE_RE.finditer(question)]
    pos = 0
    for k, w in enumerate(words):
        st = question.index(w, pos)
        en = st + len(w)
        pos = en
        for a, b in spans:
            if st < b and en > a and core(w):
                mask[k].add("quote")
    mark_phrases(fwords, gold_literals(query), mask, "literal")
    glosses = list(table["table_names"]) + [c for _, c in table["column_names"] if c != "*"]
    mark_phrases(fwords, glosses, mask, "gloss")
    return [sorted(m) for m in mask]
