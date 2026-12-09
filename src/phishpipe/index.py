"""Phishing mail filter inventory index: per-key sighting and positive-verdict counters.

Contract
--------
``FAMILIES``
    Ordered tuple of attribute families:
    ``("domain", "brand", "auth", "attachment", "band")``.

``band_of(urls) -> str`` and ``key_of(family, record) -> str``
    Map a canonical observation to the value used for one family.  ``band``
    is derived from ``urls``, every other family reads its own field.

``Index.add(record, meter=None) -> None``
    Fold one canonical record into the counters (one probe per family) and,
    when the four non-domain signals sum to two, into the domain profile.

``Index.examine(family, value, meter=None) -> {"n": int, "f": int}``
    Sighting and positive counts for that key.

``Index.profile(domain) -> (n, f)``
    Sighting and positive counts for that domain restricted to the rows on
    the two-signal band -- the only rows where the domain point decides.

``Index.entries()``, ``Index.keys()``, ``Index.dump()`` / ``Index.load()``
    Footprint and order-independent serialisation of the counters.
"""

from __future__ import annotations

import struct

from .ingest import bump, hard_signal_count

FAMILIES = ("domain", "brand", "auth", "attachment", "band")
FIELD = {"domain": "domain", "brand": "brand", "auth": "auth",
         "attachment": "attachment", "band": "band"}
FAMILY_INDEX = {family: position for position, family in enumerate(FAMILIES)}
HEADER = b"PHX2"
_VERSION = 1


def key_of(family, record):
    """Value of ``family`` for a canonical record."""
    return record[FIELD[family]]


class Index:
    """Counters keyed by ``(family, value)``; each cell holds ``[n, f]``."""

    def __init__(self):
        self._stats = {}
        self._profile = {}

    def add(self, record, meter=None):
        """Fold one canonical record: every family is probed exactly once."""
        label = record.get("verdict", 0)
        for family in FAMILIES:
            bump(meter, "index_ops")
            value = record[FIELD[family]]
            cell = self._stats.get((family, value))
            if cell is None:
                cell = [0, 0]
                self._stats[(family, value)] = cell
            cell[0] += 1
            cell[1] += label
        if hard_signal_count(record) == 2:
            slot = self._profile.get(record["domain"])
            if slot is None:
                slot = [0, 0]
                self._profile[record["domain"]] = slot
            slot[0] += 1
            slot[1] += label

    def examine(self, family, value, meter=None):
        """Sighting and positive counts for one key (zeroes when unseen)."""
        bump(meter, "index_probes")
        cell = self._stats.get((family, value))
        if cell is None:
            return {"n": 0, "f": 0}
        return {"n": int(cell[0]), "f": int(cell[1])}

    def profile(self, domain):
        """Two-band ``(n, f)`` for one domain (zeroes when never seen)."""
        slot = self._profile.get(domain)
        if slot is None:
            return (0, 0)
        return (int(slot[0]), int(slot[1]))

    def prior(self):
        """Empirical positive rate of the indexed observations."""
        total = 0
        positives = 0
        for (family, _value), cell in self._stats.items():
            if family == "domain":
                total += cell[0]
                positives += cell[1]
        if not total:
            return 0.15
        return positives / total

    def entries(self):
        return len(self._stats)

    def keys(self):
        return list(sorted(self._stats))

    def cells(self):
        """Sorted ``(family, value, n, f)`` rows; order-independent by design."""
        return sorted(
            (family, value, cell[0], cell[1])
            for (family, value), cell in self._stats.items()
        )

    def dump(self, meter=None):
        """Serialise counters and profile into one order-independent string."""
        parts = [HEADER, struct.pack("<BBH", _VERSION, len(FAMILIES),
                                    len(self._stats))]
        for family, value, n, f in self.cells():
            encoded = value.encode("utf-8")
            parts.append(struct.pack("<BB", FAMILY_INDEX[family], len(encoded)))
            parts.append(encoded)
            parts.append(struct.pack("<HH", n, f))
        parts.append(struct.pack("<H", len(self._profile)))
        for domain in sorted(self._profile):
            encoded = domain.encode("utf-8")
            n2, f2 = self._profile[domain]
            parts.append(struct.pack("<B", len(encoded)))
            parts.append(encoded)
            parts.append(struct.pack("<HH", n2, f2))
        return b"".join(parts)

    @classmethod
    def load(cls, data):
        """Rebuild an index from :meth:`dump` output (exact round trip)."""
        if not data.startswith(HEADER):
            raise ValueError("bad index header")
        offset = len(HEADER)
        version, family_count, cell_count = struct.unpack_from(
            "<BBH", data, offset)
        offset += 4
        if version != _VERSION or family_count != len(FAMILIES):
            raise ValueError("bad index version")
        instance = cls()
        for _ in range(cell_count):
            family_position, value_length = struct.unpack_from("<BB", data, offset)
            offset += 2
            value = data[offset:offset + value_length].decode("utf-8")
            offset += value_length
            n, f = struct.unpack_from("<HH", data, offset)
            offset += 4
            instance._stats[(FAMILIES[family_position], value)] = [n, f]
        (profile_count,) = struct.unpack_from("<H", data, offset)
        offset += 2
        for _ in range(profile_count):
            (length,) = struct.unpack_from("<B", data, offset)
            offset += 1
            domain = data[offset:offset + length].decode("utf-8")
            offset += length
            n2, f2 = struct.unpack_from("<HH", data, offset)
            offset += 4
            instance._profile[domain] = [n2, f2]
        return instance
