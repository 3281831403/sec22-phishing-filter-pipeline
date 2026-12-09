"""Verdict scoring: decide which observations are worth a hit.

The score combines four deterministic risk signals with a domain profile
learned only from the rows where the domain signal can actually swing the
decision (the other four signals summing to two).  Every counter the score
relies on is read through the front cache, so the cache and the index always
answer the same numbers.

Contract
--------
``score_record(index, cache, record, meter=None) -> (float, [[family, value], ...])``
    The score of one canonical record together with the five keys it used.

``decide(index, cache, records, meter=None) -> [{"iid", "flag", "score",
"keys"}, ...]``
    One entry per accepted input record.
"""

from __future__ import annotations

from .index import FAMILIES, FIELD
from .ingest import WATCH_BRANDS, RISK_AUTHS, RISK_ATTACHMENTS, TOP_BAND

SCORE_CUTOFF = 2.2
DOMAIN_SCALE = 0.25
NEUTRAL_RATE = 0.5


def hard_signals(record):
    """The four non-domain risk points of one canonical record."""
    return (
        int(record["brand"] in WATCH_BRANDS),
        int(record["auth"] in RISK_AUTHS),
        int(record["attachment"] in RISK_ATTACHMENTS),
        int(record["band"] == TOP_BAND),
    )


def domain_weight(index, domain):
    """Shrunk positive rate of the domain on the two-signal decision band."""
    n2, f2 = index.profile(domain)
    if not n2:
        # An unseen domain carries no learned evidence: stay neutral rather
        # than guessing, so an empty model never flags on its prior.
        rate = index.prior() if index.entries() else NEUTRAL_RATE
    else:
        rate = (f2 + 1.0) / (n2 + 2.0)
    lifted = (rate - index.prior()) / DOMAIN_SCALE if index.entries() else 0.0
    if lifted <= 0.0:
        return 0.0
    if lifted >= 1.0:
        return 1.0
    return lifted


def score_record(index, cache, record, meter=None):
    """Score one canonical record; every counter comes through the cache."""
    keys = [[family, record[FIELD[family]]] for family in FAMILIES]
    for family, value in keys:
        cache.lookup(family, value, meter)
    if not index.entries():
        return 0.0, keys
    points = sum(hard_signals(record))
    score = float(points) + domain_weight(index, record["domain"])
    return score, keys


def decide(index, cache, records, meter=None):
    """Flag every record whose score crosses the cutoff."""
    hits = []
    for record in records:
        score, keys = score_record(index, cache, record, meter)
        hits.append({
            "iid": record.get("mid"),
            "flag": score >= SCORE_CUTOFF,
            "score": score,
            "keys": keys,
        })
    return hits
