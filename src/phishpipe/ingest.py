"""Intake: turn raw phishing mail rows into canonical observations.

Contract
--------
``SCHEMA``
    The canonical key tuple, in order: mid, ts, domain, brand, auth,
    attachment, urls, verdict.  ``CODES1``, ``CODES2`` and ``CODES3`` are the
    accepted code sets.

``normalize_record(raw, meter=None) -> dict``
    Returns a fresh mapping with the keys in :data:`SCHEMA`, strings stripped
    and folded into the canonical case.  Raises :class:`Rejected` when the row
    is missing a field, carries a value outside the accepted sets, or breaks a
    numeric bound.

``ingest_batch(rows, meter=None) -> {"accepted": [record, ...],
"rejected": [{"index": int, "reason": str}, ...]}``
    Normalises every row once.
"""

from __future__ import annotations

SCHEMA = ("mid", "ts", "domain", "brand", "auth", "attachment", "urls", "verdict")
CODES1 = frozenset({"none", "paypal", "microsoft", "bank", "crypto", "aws"})
CODES2 = frozenset({"PASS", "SOFTFAIL", "FAIL", "NONE"})
CODES3 = frozenset({"none", "pdf", "zip", "exe"})
MAX_TIME = 4_102_444_800
MAX_NUM = 100
MAX_STR = 64

# Canonical folding rules per string field.
_LOWER = frozenset({"mid", "domain", "brand", "attachment"})
_UPPER = frozenset({"auth"})
_SETS = {"brand": CODES1, "auth": CODES2, "attachment": CODES3}


class Rejected(ValueError):
    """Raised when a raw row cannot be turned into a canonical observation."""


def bump(meter, key, n=1):
    """Add ``n`` to ``meter[key]`` when a meter is supplied."""
    if meter is not None:
        meter[key] = meter.get(key, 0) + n


def _clean_str(value, name):
    if not isinstance(value, str):
        raise Rejected("bad:" + name)
    value = value.strip()
    if not value or len(value) > MAX_STR:
        raise Rejected("bad:" + name)
    if name in _LOWER:
        return value.lower()
    return value.upper()


def normalize_record(raw, meter=None):
    """Check the shape of one raw row and canonicalise its fields."""
    if not isinstance(raw, dict):
        bump(meter, "ingest_ops", len(SCHEMA))
        raise Rejected("not-a-mapping")
    out = {}
    for name in SCHEMA:
        bump(meter, "ingest_ops")
        if name not in raw:
            raise Rejected("missing:" + name)
        value = raw[name]
        if name in _SETS or name in ("domain", "mid"):
            value = _clean_str(value, name)
            allowed = _SETS.get(name)
            if allowed is not None and value not in allowed:
                raise Rejected("bad:" + name)
        elif name == "ts":
            if not isinstance(value, int) or isinstance(value, bool) or value <= 0 or value > MAX_TIME:
                raise Rejected("bad:" + name)
        elif name == "urls":
            if not isinstance(value, int) or isinstance(value, bool) or value < 0 or value > MAX_NUM:
                raise Rejected("bad:" + name)
        elif name == "verdict":
            if not isinstance(value, int) or isinstance(value, bool) or value not in (0, 1):
                raise Rejected("bad:" + name)
        out[name] = value
    return out


def ingest_batch(rows, meter=None):
    """Normalise a batch of raw rows, keeping the ones that parse."""
    accepted = []
    rejected = []
    for position, raw in enumerate(rows):
        try:
            accepted.append(normalize_record(raw, meter))
        except Rejected as exc:
            rejected.append({"index": position, "reason": str(exc)})
    return {"accepted": accepted, "rejected": rejected}
