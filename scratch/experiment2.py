"""Validate self-calibrated NB: threshold picked from TRAINING scores only."""

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from corpus import make_corpus, quality, truth_of, band_of  # noqa: E402

FAMILIES = ("domain", "brand", "auth", "attachment", "band")
FIELD = {"domain": "domain", "brand": "brand", "auth": "auth", "attachment": "attachment"}
ALPHA = 1.0


def clean(raw):
    out = dict(raw)
    out["domain"] = str(raw["domain"]).strip().lower()
    out["brand"] = str(raw["brand"]).strip().lower()
    out["auth"] = str(raw["auth"]).strip().upper()
    out["attachment"] = str(raw["attachment"]).strip().lower()
    return out


def build(train):
    stats = {}
    N = F = 0
    cleaned = []
    for raw in train:
        r = clean(raw)
        label = r["verdict"]
        N += 1
        F += label
        cleaned.append(r)
        for fam in FAMILIES:
            val = band_of(r["urls"]) if fam == "band" else r[FIELD[fam]]
            n, f = stats.get((fam, val), (0, 0))
            stats[(fam, val)] = (n + 1, f + label)
    return stats, N, F, cleaned


def logodds(r, stats, N, F):
    s = math.log((F + ALPHA) / (N - F + ALPHA))
    for fam in FAMILIES:
        val = band_of(r["urls"]) if fam == "band" else r[FIELD[fam]]
        n, f = stats.get((fam, val), (0, 0))
        p = (f + ALPHA) / (n + 2 * ALPHA)
        q = (n - f + ALPHA) / (n + 2 * ALPHA)
        s += math.log(p / q)
    return s


def calibrate(cleaned, stats, N, F):
    """Pick the threshold that maximises F1 on the training rows themselves.

    Rows are sorted by score ascending.  Flag rule is ``score >= t``; at a
    candidate threshold equal to the score at position k, the flagged set is
    the suffix [k:].  We walk k down from the end, extending the flagged set
    one distinct score at a time and updating the confusion counters.
    """
    scored = sorted((logodds(r, stats, N, F), r["verdict"]) for r in cleaned)
    m = len(scored)
    total_pos = sum(label for _, label in scored)
    tp = fp = 0
    k = m
    best_f1 = -1.0
    best_t = 0.0
    while k > 0:
        t = scored[k - 1][0]
        while k > 0 and scored[k - 1][0] == t:
            k -= 1
            if scored[k][1]:
                tp += 1
            else:
                fp += 1
        fn = total_pos - tp
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        if f1 > best_f1:
            best_f1 = f1
            best_t = t
    return best_t


def evaluate(seed, rows, queries, **kw):
    train, test = make_corpus(seed, rows, queries, **kw)
    stats, N, F, cleaned = build(train)
    t = calibrate(cleaned, stats, N, F)
    truth = truth_of(test)
    dec = []
    for raw in test:
        r = clean(raw)
        s = logodds(r, stats, N, F)
        dec.append({"iid": r["mid"], "flag": s >= t, "score": s})
    recall, precision, f1 = quality(dec, truth)
    return recall, precision, f1, t, len(stats)


CASES = [
    ("bench-small", dict(seed=7101, rows=600, queries=300), 0.839),
    ("bench-large", dict(seed=7101, rows=1200, queries=600), 0.862),
    ("pub-small", dict(seed=5101, rows=600, queries=300), 0.84),
    ("pub-shape", dict(seed=5301, rows=240, queries=120), 0.0),
    ("pub-focus", dict(seed=5201, rows=600, queries=200, focus=4), 0.0),
    ("pub-order", dict(seed=5205, rows=300, queries=100), 0.0),
    ("low-noise", dict(seed=5101, rows=600, queries=300, noise=0.01), 0.893),
    ("mid-noise", dict(seed=5101, rows=600, queries=300, noise=0.05), 0.785),
    ("high-noise", dict(seed=5101, rows=600, queries=300, noise=0.10), 0.785),
    ("xlarge", dict(seed=7101, rows=12000, queries=6000), 0.862),
]

for name, kw, floor in CASES:
    r, p, f1, t, keys = evaluate(**kw)
    flag = "OK " if f1 >= floor else "FAIL"
    print("%-12s %s f1=%.4f floor=%.3f recall=%.3f prec=%.3f t=%.3f keys=%d"
          % (name, flag, f1, floor, r, p, t, keys))
