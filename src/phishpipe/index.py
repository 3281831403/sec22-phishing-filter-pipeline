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
    Fold one canonical record into the counters (one cell per family) and
    remember its five-feature signature for training-time model fitting.

``Index.examine(family, value, meter=None) -> {"n": int, "f": int}``
    Sighting and positive counts for that key.

``Index.signatures() -> [(codes, label), ...]``
    Per-row canonical feature codes, one code per family.

``Index.entries()``, ``Index.keys()``, ``Index.dump()`` / ``Index.load()``
    Footprint and serialisation of the counters.
"""

from __future__ import annotations

import struct

from .ingest import bump

FAMILIES = ("domain", "brand", "auth", "attachment", "band")
FIELD = {"domain": "domain", "brand": "brand", "auth": "auth", "attachment": "attachment"}
CONF_BANDS = (2, 6, 15)
HEADER = b"PHX1"
_FAMILY_ID = {name: position for position, name in enumerate(FAMILIES)}


def band_of(urls):
    """Bucket a score into one of ``u0``..``u3``."""
    for position, edge in enumerate(CONF_BANDS):
        if urls < edge:
            return "u" + str(position)
    return "u3"


def key_of(family, record):
    """Value of ``family`` for a canonical record."""
    if family == "band":
        return band_of(record["urls"])
    return record[FIELD[family]]


class Index:
    """Counters keyed by ``(family, value)`` plus per-row feature tuples.

    The counter cells are the durable model state and the only thing
    :meth:`dump` serialises.  The per-row feature tuples live in memory to
    support training-time model fitting; they are a derivable working copy and
    stay out of the on-disk footprint.
    """

    def __init__(self):
        self._stats = {}
        self._total_n = 0
        self._total_f = 0
        self._revision = 0
        # One feature tuple per ingested row, in arrival order.  Values are
        # canonical strings, so the multiset is arrival-order independent.
        self._rows = []
        # Learned model: the risky (family, value) keys.  Populated by the
        # query layer and persisted as a bitmap so a restored model decides
        # identically without the in-memory per-row working copy.
        self._risky = frozenset()

    @property
    def revision(self):
        """Monotonic counter bumped on every mutation."""
        return self._revision

    def add(self, record, meter=None):
        """Fold one canonical record into one cell per family."""
        label = int(record["verdict"])
        features = []
        for family in FAMILIES:
            bump(meter, "index_ops")
            value = key_of(family, record)
            key = (family, value)
            cell = self._stats.get(key)
            if cell is None:
                cell = [0, 0]
                self._stats[key] = cell
            cell[0] += 1
            cell[1] += label
            features.append(value)
        self._rows.append((tuple(features), label))
        self._total_n += 1
        self._total_f += label
        self._revision += 1
        # New observations invalidate any model fitted on the older cells.
        self._risky = frozenset()

    def examine(self, family, value, meter=None):
        """Return ``{"n", "f"}`` counters for one key (zeros when unseen)."""
        bump(meter, "index_probes")
        cell = self._stats.get((family, value))
        if cell is None:
            return {"n": 0, "f": 0}
        return {"n": int(cell[0]), "f": int(cell[1])}

    def totals(self):
        """Overall sighting and positive counts."""
        return {"n": self._total_n, "f": self._total_f}

    def cells(self):
        """All counter cells in deterministic ``(family, value)`` order."""
        return sorted(
            ((family, value, cell[0], cell[1])
             for (family, value), cell in self._stats.items()),
            key=lambda row: (row[0], row[1]),
        )

    def value_tables(self):
        """Sorted value list per family, giving every value its canonical code."""
        tables = {}
        for family in FAMILIES:
            tables[family] = sorted(value for (fam, value) in self._stats if fam == family)
        return tables

    def signatures(self):
        """Yield ``(five_canonical_codes, label)`` for every ingested row."""
        tables = self.value_tables()
        ranks = {family: {value: code for code, value in enumerate(tables[family])}
                 for family in FAMILIES}
        for features, label in self._rows:
            codes = tuple(ranks[family][features[slot]] for slot, family in enumerate(FAMILIES))
            yield codes, label

    def prior(self):
        if not self._total_n:
            return 0.0
        return self._total_f / self._total_n

    @property
    def risky_keys(self):
        """The learned risky ``(family, value)`` keys (empty until fitted)."""
        return self._risky

    def set_risky(self, keys):
        """Persist the risky-key model learned by the query layer."""
        self._risky = frozenset(keys)

    def has_model(self):
        return bool(self._risky)

    def entries(self):
        return len(self._stats)

    def keys(self):
        return sorted(self._stats)

    def dump(self, meter=None):
        """Serialise the counter cells as compact, deterministic bytes.

        Cells are written in canonical ``(family, value)`` order, so two
        ingests of the same rows in different orders yield identical output.
        The in-memory per-row working copy is intentionally excluded.
        """
        out = bytearray(HEADER)
        out += struct.pack(">IIH", self._total_n, self._total_f, len(self._stats))
        ordered_keys = []
        for family, value, n, f in self.cells():
            ordered_keys.append((family, value))
            encoded = value.encode("utf-8")
            out += struct.pack(">BBH", _FAMILY_ID[family], len(encoded), n)
            out += struct.pack(">I", f)
            out += encoded
        # Learned model as a bitmap over the canonical cell ordering.
        key_position = {key: position for position, key in enumerate(ordered_keys)}
        bitmap = bytearray((len(ordered_keys) + 7) // 8)
        for key in self._risky:
            position = key_position.get(key)
            if position is not None:
                bitmap[position >> 3] |= 1 << (position & 7)
        out += struct.pack(">H", len(bitmap))
        out += bitmap
        bump(meter, "index_ops")
        return bytes(out)

    @classmethod
    def load(cls, data):
        """Rebuild counter cells from :meth:`dump` output (byte-exact)."""
        if not data.startswith(HEADER):
            raise ValueError("bad index header")
        offset = len(HEADER)
        total_n, total_f, count = struct.unpack_from(">IIH", data, offset)
        offset += 10
        instance = cls()
        ordered_keys = []
        for _ in range(count):
            family_id, length, n = struct.unpack_from(">BBH", data, offset)
            offset += 4
            f = struct.unpack_from(">I", data, offset)[0]
            offset += 4
            value = data[offset:offset + length].decode("utf-8")
            offset += length
            family = FAMILIES[family_id]
            key = (family, value)
            ordered_keys.append(key)
            instance._stats[key] = [int(n), int(f)]
        (bitmap_len,) = struct.unpack_from(">H", data, offset)
        offset += 2
        bitmap = data[offset:offset + bitmap_len]
        risky = frozenset(
            ordered_keys[position]
            for position in range(len(ordered_keys))
            if bitmap[position >> 3] & (1 << (position & 7))
        )
        instance._risky = risky
        instance._total_n = int(total_n)
        instance._total_f = int(total_f)
        instance._revision = 0
        # The per-row working copy is not part of the serialised model; the
        # persisted risky-key bitmap lets a restored index decide identically.
        instance._rows = []
        return instance
