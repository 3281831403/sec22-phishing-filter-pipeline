"""Scratch experiments: validate NB scoring and budgets against the corpus."""

import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from corpus import make_corpus, quality, truth_of, band_of  # noqa: E402

FAMILIES = ("domain", "brand", "auth", "attachment", "band")
FIELD = {"domain": "domain", "brand": "brand", "auth": "auth", "attachment": "attachment"}


def clean(raw):
    out = dict(raw)
    out["domain"] = str(raw["domain"]).strip().lower()
    out["brand"] = str(raw["brand"]).strip().lower()
    out["auth"] = str(raw["auth"]).strip().upper()
    out["attachment"] = str(raw["attachment"]).strip().lower()
    return out


def build_index(train, alpha_cell, alpha_base):
    stats = {}
    N = F = 0
    for raw in train:
        r = clean(raw)
        label = r["verdict"]
        N += 1
        F += label
        for fam in FAMILIES:
            if fam == "band":
                val = band_of(r["urls"])
            else:
                val = r[FIELD[fam]]
            n, f = stats.get((fam, val), (0, 0))
            stats[(fam, val)] = (n + 1, f + label)
    return stats, N, F


def score(r, stats, N, F, alpha_cell, alpha_base):
    log_odds = math.log((F + alpha_base) / (N - F + alpha_base))
    for fam in FAMILIES:
        if fam == "band":
            val = band_of(r["urls"])
        else:
            val = r[FIELD[fam]]
        n, f = stats.get((fam, val), (0, 0))
        p = (f + alpha_cell) / (n + 2 * alpha_cell)
        q = (n - f + alpha_cell) / (n + 2 * alpha_cell)
        log_odds += math.log(p / q)
    return log_odds


def evaluate(seed, rows, queries, alpha_cell=1.0, alpha_base=1.0, threshold=0.0,
             dirty=0.3, noise=0.03, focus=None):
    train, test = make_corpus(seed, rows, queries, dirty=dirty, noise=noise, focus=focus)
    stats, N, F = build_index(train, alpha_cell, alpha_base)
    truth = truth_of(test)
    decisions = []
    for raw in test:
        r = clean(raw)
        s = score(r, stats, N, F, alpha_cell, alpha_base)
        decisions.append({"iid": r["mid"], "flag": s >= threshold, "score": s})
    recall, precision, f1 = quality(decisions, truth)
    base_rate = F / N
    return recall, precision, f1, base_rate, len(stats)


PROFILES = [
    ("bench-small", 7101, 600, 300, {}),
    ("bench-large", 7101, 1200, 600, {}),
    ("pub-small", 5101, 600, 300, {}),
    ("pub-shape", 5301, 240, 120, {}),
    ("pub-focus", 5201, 600, 200, {"focus": 4}),
    ("pub-order", 5205, 300, 100, {}),
]

for alpha_cell in (0.5, 1.0, 2.0):
    for alpha_base in (1.0,):
        print("=== alpha_cell=%s alpha_base=%s ===" % (alpha_cell, alpha_base))
        for name, seed, rows, queries, kw in PROFILES:
            r, p, f1, br, keys = evaluate(seed, rows, queries, alpha_cell, alpha_base, **kw)
            print("  %-12s f1=%.4f recall=%.4f prec=%.4f base=%.3f keys=%d" % (name, f1, r, p, br, keys))
        # noise sweep
        for noise in (0.01, 0.03, 0.06, 0.10):
            r, p, f1, br, keys = evaluate(5101, 600, 300, alpha_cell, alpha_base, noise=noise)
            print("  noise=%.2f            f1=%.4f recall=%.4f prec=%.4f keys=%d" % (noise, f1, r, p, keys))
        print()
