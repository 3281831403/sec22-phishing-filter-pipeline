"""Intake: turn raw phishing mail rows into canonical observations.

Contract
--------
``SCHEMA``
    The canonical key tuple, in order: mid, ts, domain, brand, auth,
    attachment, urls, verdict.  ``CODES1``, ``CODES2`` and ``CODES3`` are the
    accepted code sets.

``normalize_record(raw, meter=None) -> dict``
    Returns a fresh mapping with the keys in :data:`SCHEMA`, strings stripped
    and the categorical fields folded onto their canonical spelling.  Rows
    that fail any shape, code or range check raise :class:`Rejected` and leave
    no state behind.

``ingest_batch(rows, meter=None) -> {"accepted": [record, ...],
"rejected": [{"index": int, "reason": str}, ...]}``
    Normalises every row once.
"""

from __future__ import annotations

SCHEMA = ("mid", "ts", "domain", "brand", "auth", "attachment", "urls", "verdict")
CODES1 = frozenset({"none", "paypal", "microsoft", "bank", "crypto", "aws"})
CODES2 = frozenset({"PASS", "SOFTFAIL", "FAIL", "NONE"})
CODES3 = frozenset({"none", "pdf", "zip", "exe"})
WATCH_BRANDS = frozenset({"microsoft", "paypal"})
RISK_AUTHS = frozenset({"FAIL", "SOFTFAIL"})
RISK_ATTACHMENTS = frozenset({"exe", "zip"})
TOP_BAND = "u3"
MAX_TIME = 4_102_444_800
MAX_NUM = 100
MAX_STR = 64
CONF_BANDS = (2, 6, 15)


def hard_signal_count(record):
    """Sum of the four non-domain risk points of a canonical record."""
    return (
        int(record["brand"] in WATCH_BRANDS)
        + int(record["auth"] in RISK_AUTHS)
        + int(record["attachment"] in RISK_ATTACHMENTS)
        + int(record["band"] == TOP_BAND)
    )


def band_of(urls):
    """Bucket a url count into one of ``u0``..``u3``."""
    for position, edge in enumerate(CONF_BANDS):
        if urls < edge:
            return "u" + str(position)
    return "u3"


class Rejected(ValueError):
    """Raised when a raw row cannot be turned into a canonical observation."""


def bump(meter, key, n=1):
    """Add ``n`` to ``meter[key]`` when a meter is supplied."""
    if meter is not None:
        meter[key] = meter.get(key, 0) + n


def _fail(meter, reason):
    bump(meter, "ingest_rejected")
    raise Rejected(reason)


def normalize_record(raw, meter=None, ops_key="ingest_ops"):
    """Check the shape of one raw row and canonicalise its fields.

    Each field costs one type probe, so a well-formed row costs eight
    operations, booked under ``ops_key`` (``ingest_ops`` on the intake path
    or ``query_ops`` on the decision path).
    """
    if not isinstance(raw, dict):
        bump(meter, ops_key, len(SCHEMA))
        _fail(meter, "not-a-mapping")
    for name in SCHEMA:
        if name not in raw:
            _fail(meter, "missing:" + name)

    out = {}
    for name in SCHEMA:
        bump(meter, ops_key)
        value = raw[name]
        if isinstance(value, str):
            value = value.strip()
            if not value or len(value) > MAX_STR:
                _fail(meter, "bad:" + name)
        elif isinstance(value, bool) or not isinstance(value, int):
            _fail(meter, "bad:" + name)
        out[name] = value

    ts = out["ts"]
    if ts <= 0 or ts > MAX_TIME:
        _fail(meter, "bad:ts")

    urls = out["urls"]
    if urls < 0 or urls > MAX_NUM:
        _fail(meter, "bad:urls")

    verdict = out["verdict"]
    if verdict not in (0, 1):
        _fail(meter, "bad:verdict")

    domain = out["domain"].lower()
    brand = out["brand"].lower()
    auth = out["auth"].upper()
    attachment = out["attachment"].lower()

    if brand not in CODES1:
        _fail(meter, "bad:brand")
    if auth not in CODES2:
        _fail(meter, "bad:auth")
    if attachment not in CODES3:
        _fail(meter, "bad:attachment")

    out["domain"] = domain
    out["brand"] = brand
    out["auth"] = auth
    out["attachment"] = attachment
    out["band"] = band_of(urls)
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
