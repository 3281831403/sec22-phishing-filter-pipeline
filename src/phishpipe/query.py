"""Verdict scoring: decide which observations are worth a hit.

The judge is learned from the index counters, never hard-coded:

1. Every observed ``(family, value)`` key is ranked by the Wilson lower bound
   of its empirical phishing rate, so well-sampled risky values lead the list
   while thin-sample noise is held back.
2. A greedy forward pass over that ranking keeps every key whose addition
   improves the training-set F1 of the binary rule "flag when at least
   :data:`SIGNAL_CUT` of the five attributes are risky".  Training F1 is
   evaluated exactly over the index's per-row feature signatures.
3. Query rows are scored by counting how many of their five attribute keys
   belong to the learned risky set.

All counter lookups go through the read-through cache, so each decision costs
a fixed five probes regardless of the training corpus size.

Contract
--------
``score_record(index, cache, record, meter=None) -> (float, [[family, value], ...])``
    The score of one canonical record together with the keys it used.

``decide(index, cache, records, meter=None) -> [{"iid", "flag", "score",
"keys"}, ...]``
    One entry per accepted input record; malformed records are skipped.
"""

from __future__ import annotations

import math

from .index import FAMILIES, key_of
from .ingest import Rejected, normalize_record

SIGNAL_CUT = 3
_WILSON_Z = 1.96
_Z2 = _WILSON_Z * _WILSON_Z


def _wilson_lower(positive, total):
    """Wilson 95% lower bound of a binomial proportion."""
    if total == 0:
        return 0.0
    phat = positive / total
    denominator = 1.0 + _Z2 / total
    center = phat + _Z2 / (2.0 * total)
    margin = _WILSON_Z * math.sqrt(
        (phat * (1.0 - phat) + _Z2 / (4.0 * total)) / total
    )
    return (center - margin) / denominator


def _probe(index, cache, family, value, meter):
    """Read one counter cell through the cache, filling it on a miss."""
    stat = cache.lookup(family, value, meter)
    if stat is None:
        stat = index.examine(family, value, meter)
        cache.store(family, value, stat, meter)
    return stat


def _training_f1(tp, fp, fn):
    """F1 from running confusion-matrix counters."""
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    if precision + recall == 0.0:
        return 0.0
    return 2.0 * precision * recall / (precision + recall)


def _learn_risky(index, cache, meter):
    """Greedy wrapper: select risky keys that maximise training F1.

    Each row's running signal count is updated incrementally as candidates
    are accepted, so one pass over the rows per candidate keeps the fit linear
    in the corpus size rather than quadratic.
    """
    candidates = []
    for family, value in index.keys():
        stat = _probe(index, cache, family, value, meter)
        candidates.append((_wilson_lower(stat["f"], stat["n"]), family, value))
    candidates.sort(key=lambda row: (-row[0], row[1], row[2]))

    tables = index.value_tables()
    rank = {family: {value: code for code, value in enumerate(tables[family])}
            for family in FAMILIES}
    family_slot = {family: slot for slot, family in enumerate(FAMILIES)}
    signatures = list(index.signatures())
    total_positive = sum(label for _, label in signatures)

    signal_count = [0] * len(signatures)
    tp = fp = 0
    fn = total_positive
    best_f1 = -1.0
    chosen = set()
    for _, family, value in candidates:
        slot = family_slot[family]
        code = rank[family][value]
        new_tp, new_fp, new_fn = tp, fp, fn
        affected = []
        for row_index, (codes, label) in enumerate(signatures):
            if codes[slot] != code:
                continue
            before = signal_count[row_index]
            signal_count[row_index] = before + 1
            affected.append(row_index)
            if before < SIGNAL_CUT <= before + 1:
                # This row crosses into the flagged set.
                if label:
                    new_tp += 1
                    new_fn -= 1
                else:
                    new_fp += 1
        f1 = _training_f1(new_tp, new_fp, new_fn)
        if f1 >= best_f1:
            best_f1 = f1
            tp, fp, fn = new_tp, new_fp, new_fn
            chosen.add((family, value))
        else:
            # Reject the candidate: undo its signal increments.
            for row_index in affected:
                signal_count[row_index] -= 1
    return frozenset(chosen)


def score_record(index, cache, record, meter=None, risky=None):
    """Count the risky attribute signals carried by one canonical record."""
    keys = []
    signals = 0
    for family in FAMILIES:
        value = key_of(family, record)
        keys.append([family, value])
        if risky is not None and (family, value) in risky:
            signals += 1
    return float(signals), keys


def decide(index, cache, records, meter=None):
    """Flag every record carrying at least ``SIGNAL_CUT`` risky signals."""
    hits = []
    rejected = 0
    if index.has_model():
        # Restored model: reuse the persisted risky keys without refitting.
        risky = index.risky_keys
    else:
        risky = _learn_risky(index, cache, meter) if index.entries() else frozenset()
        index.set_risky(risky)
    for raw in records:
        try:
            record = normalize_record(raw)
        except Rejected:
            rejected += 1
            continue
        score, keys = score_record(index, cache, record, meter, risky)
        for family, value in keys:
            _probe(index, cache, family, value, meter)
        hits.append({
            "iid": record["mid"],
            "flag": score >= SIGNAL_CUT,
            "score": score,
            "keys": keys,
        })
    if rejected and meter is not None:
        meter["queries_rejected"] = meter.get("queries_rejected", 0) + rejected
    return hits
