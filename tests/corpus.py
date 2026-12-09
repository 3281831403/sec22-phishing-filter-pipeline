"""Deterministic phishing mail corpus used by the acceptance checks.

The corpus is generated from a seed only, so every check that names the same
seed and sizes sees exactly the same rows.
"""

import random

TOKENS = tuple("d%03d.example" % index for index in range(36))
CODES1 = ("none", "paypal", "microsoft", "bank", "crypto", "aws")
CODES2 = ("PASS", "SOFTFAIL", "FAIL", "NONE")
CODES3 = ("none", "pdf", "zip", "exe")
WATCH_CODES1 = frozenset({"microsoft", "paypal"})
RISK_CODES2 = frozenset({"FAIL", "SOFTFAIL"})
RISK_CODES3 = frozenset({"exe", "zip"})
BAND_EDGES = ((2, 6, 15))
NUMS = ((1, 4, 9, 12, 20, 40))
TOP_BAND = "u3"


def band_of(number):
    for position, edge in enumerate(BAND_EDGES):
        if number < edge:
            return "u" + str(position)
    return "u3"


def _row(rnd, position, tokens, watched, dirty, noise):
    token = tokens[rnd.randrange(len(tokens))]
    c1 = rnd.choice(CODES1)
    c2 = rnd.choice(CODES2)
    c3 = rnd.choice(CODES3)
    number = rnd.choice(NUMS)
    points = (
        int(c1 in WATCH_CODES1)
        + int(c2 in RISK_CODES2)
        + int(c3 in RISK_CODES3)
        + int(band_of(number) == TOP_BAND)
        + int(watched[token])
    )
    label = 1 if points >= 3 else 0
    if rnd.random() < noise:
        label ^= 1
    token_raw = token.upper() if rnd.random() < dirty else token
    c1_raw = " " + c1.upper() + " " if rnd.random() < dirty else c1
    c2_raw = c2.lower() if rnd.random() < dirty else c2
    c3_raw = c3.upper() if rnd.random() < dirty else c3
    return {
        "mid": "mid%05d" % position,
        "ts": 1_700_000_000 + position,
        "domain": token_raw,
        "brand": c1_raw,
        "auth": c2_raw,
        "attachment": c3_raw,
        "urls": number,
        "verdict": label,
    }


def make_corpus(seed, rows, queries, dirty=0.3, noise=0.03, focus=None):
    """Return ``(training_rows, query_rows)`` for one seed.

    ``focus`` limits the query rows to the first ``focus`` tokens, which
    produces a warm, repetitive query stream.
    """
    rnd = random.Random(seed)
    tokens = list(TOKENS)
    watched = {token: position % 4 == 0 for position, token in enumerate(tokens)}
    train = [_row(rnd, position, tokens, watched, dirty, noise) for position in range(rows)]
    query_tokens = tokens[:focus] if focus else tokens
    test = [_row(rnd, position + rows, query_tokens, watched, dirty, noise)
            for position in range(queries)]
    return train, test


def truth_of(rows):
    return {row["mid"]: row["verdict"] for row in rows}


def quality(decisions, truth):
    """Return ``(recall, precision, f1)`` of the flag column."""
    tp = fp = fn = 0
    for hit in decisions:
        wanted = truth.get(hit["iid"], 0)
        if hit["flag"] and wanted:
            tp += 1
        elif hit["flag"]:
            fp += 1
        elif wanted:
            fn += 1
    recall = tp / (tp + fn) if tp + fn else 0.0
    precision = tp / (tp + fp) if tp + fp else 0.0
    f1 = 0.0 if recall + precision == 0.0 else 2.0 * recall * precision / (recall + precision)
    return recall, precision, f1


def malformed_rows(count, seed=9001):
    """Rows that a strict reader must refuse."""
    out = []
    for position in range(count):
        kind = position % 6
        row = {
            "mid": "m%05d" % position,
            "ts": 1_700_000_000 + position,
            "domain": TOKENS[position % 20],
            "brand": CODES1[0],
            "auth": CODES2[0],
            "attachment": CODES3[0],
            "urls": 88,
            "verdict": 1,
        }
        if kind == 0:
            del row["domain"]
        elif kind == 1:
            row["auth"] = "PURPLE"
        elif kind == 2:
            row["urls"] = -5
        elif kind == 3:
            row["verdict"] = "yes"
        elif kind == 4:
            row["attachment"] = "dns-tunnel"
        else:
            row["ts"] = 0
        out.append(row)
    return out
