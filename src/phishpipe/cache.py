"""Read-through store for index counters.

Contract
--------
``Cache(index, capacity=64)``
    Store in front of the index it is bound to.

``lookup(family, value, meter=None) -> {"n": int, "f": int} | None``
    Cached counters, or ``None`` when the entry is absent or stale.  One
    ``query_ops`` unit per call plus ``cache_hits`` / ``cache_misses``.

``store(family, value, stat, meter=None) -> None``
    Puts ``stat`` under ``(family, value)``.

``entries() -> [(family, value, n, f), ...]``
    Current residents in read order.
"""

from __future__ import annotations

import struct
from collections import OrderedDict

from .ingest import bump

DEFAULT_CAPACITY = 64
HEADER = b"PHC1"
_FAMILY_ID = {"domain": 0, "brand": 1, "auth": 2, "attachment": 3, "band": 4}
_FAMILY_NAME = ("domain", "brand", "auth", "attachment", "band")


class Cache:
    """LRU front store of per-key counters, keyed by ``(family, value)``."""

    def __init__(self, index, capacity=DEFAULT_CAPACITY):
        self._index = index
        self._capacity = max(0, int(capacity))
        # key -> (n, f, revision at insertion)
        self._items = OrderedDict()

    def lookup(self, family, value, meter=None):
        """Return fresh cached counters or ``None`` on miss/eviction/staleness."""
        bump(meter, "query_ops")
        key = (family, value)
        slot = self._items.get(key)
        if slot is None or slot[2] != self._index.revision:
            if slot is not None:
                # The index moved on since the entry was cached: retire it.
                del self._items[key]
            bump(meter, "cache_misses")
            return None
        self._items.move_to_end(key)
        bump(meter, "cache_hits")
        return {"n": int(slot[0]), "f": int(slot[1])}

    def store(self, family, value, stat, meter=None):
        """Cache ``stat`` under ``(family, value)`` with LRU eviction."""
        if self._capacity == 0:
            return
        key = (family, value)
        self._items[key] = (int(stat["n"]), int(stat["f"]), self._index.revision)
        self._items.move_to_end(key)
        while len(self._items) > self._capacity:
            self._items.popitem(last=False)

    def peek(self, family, value):
        slot = self._items.get((family, value))
        return None if slot is None else {"n": slot[0], "f": slot[1]}

    def clear(self):
        self._items.clear()

    def entries(self):
        """Resident rows in read (LRU) order; stale rows are filtered out."""
        revision = self._index.revision
        return [
            (family, value, n, f)
            for (family, value), (n, f, stored_at) in self._items.items()
            if stored_at == revision
        ]

    def dump(self, meter=None):
        """Serialise current residents deterministically (sorted by key)."""
        rows = sorted(self.entries(), key=lambda row: (row[0], row[1]))
        out = bytearray(HEADER)
        out += struct.pack(">H", len(rows))
        for family, value, n, f in rows:
            encoded = value.encode("utf-8")
            out += struct.pack(">BBH", _FAMILY_ID[family], len(encoded), n)
            out += struct.pack(">I", f)
            out += encoded
        return bytes(out)

    @classmethod
    def load(cls, data, index, capacity=DEFAULT_CAPACITY):
        """Rebuild a cache from :meth:`dump` output at the current revision."""
        if not data.startswith(HEADER):
            raise ValueError("bad cache header")
        offset = len(HEADER)
        (count,) = struct.unpack_from(">H", data, offset)
        offset += 2
        instance = cls(index, capacity=capacity)
        revision = index.revision
        for _ in range(count):
            family_id, length, n = struct.unpack_from(">BBH", data, offset)
            offset += 4
            f = struct.unpack_from(">I", data, offset)[0]
            offset += 4
            value = data[offset:offset + length].decode("utf-8")
            offset += length
            family = _FAMILY_NAME[family_id]
            instance._items[(family, value)] = (int(n), int(f), revision)
        return instance
