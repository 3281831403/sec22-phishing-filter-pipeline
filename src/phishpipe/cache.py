"""Read-through store for index counters.

Contract
--------
``Cache(index, capacity=64)``
    Store in front of the index it is bound to.  A capacity of zero or one
    keeps at most one resident; larger capacities keep at most ``capacity``.

``lookup(family, value, meter=None) -> {"n": int, "f": int}``
    Cached counters on a hit, otherwise one index probe whose result is
    stored for next time.  One ``query_ops`` unit per call plus
    ``cache_hits`` / ``cache_misses`` and, on a miss, ``index_probes``.

``store(family, value, stat, meter=None) -> None``
    Puts ``stat`` under ``(family, value)``, evicting the oldest resident
    when the store is full.

``entries() -> [(family, value, n, f), ...]``
    Current residents, oldest first.

``invalidate() -> None``
    Drop every resident; called by the pipeline whenever the index grows so
    stale counters can never be read back.
"""

from __future__ import annotations

import struct
from collections import OrderedDict

from .ingest import bump
from .index import FAMILIES, FAMILY_INDEX

DEFAULT_CAPACITY = 64
HEADER = b"PHC2"
_VERSION = 1


class Cache:
    """Front store of per-key counters with LRU eviction."""

    def __init__(self, index, capacity=DEFAULT_CAPACITY):
        self._index = index
        self._capacity = max(1, int(capacity))
        self._items = OrderedDict()

    def _evict_if_full(self):
        while len(self._items) > self._capacity:
            oldest = next(iter(self._items))
            del self._items[oldest]

    def lookup(self, family, value, meter=None):
        """Return the counters for one key, reading through on a miss."""
        bump(meter, "query_ops")
        key = (family, value)
        slot = self._items.get(key)
        if slot is not None:
            bump(meter, "cache_hits")
            self._items.move_to_end(key)
            return {"n": slot[0], "f": slot[1]}
        bump(meter, "cache_misses")
        stat = self._index.examine(family, value, meter)
        self.store(family, value, stat, meter)
        return stat

    def store(self, family, value, stat, meter=None):
        """Insert or refresh one resident, honouring the capacity."""
        key = (family, value)
        self._items[key] = [int(stat["n"]), int(stat["f"])]
        self._items.move_to_end(key)
        self._evict_if_full()

    def peek(self, family, value):
        """Cached counters without touching the index, or ``None``."""
        slot = self._items.get((family, value))
        return None if slot is None else {"n": slot[0], "f": slot[1]}

    def invalidate(self):
        """Drop every resident (the index changed underneath)."""
        self._items.clear()

    def clear(self):
        self._items.clear()

    def entries(self):
        """Residents in residency order: ``(family, value, n, f)``."""
        return [(family, value, cell[0], cell[1])
                for (family, value), cell in self._items.items()]

    def dump(self, meter=None):
        """Order-independent serialisation of the residents."""
        parts = [HEADER, struct.pack("<BH", _VERSION, len(self._items))]
        for family, value, n, f in sorted(self.entries()):
            encoded = value.encode("utf-8")
            parts.append(struct.pack("<BB", FAMILY_INDEX[family], len(encoded)))
            parts.append(encoded)
            parts.append(struct.pack("<HH", n, f))
        return b"".join(parts)

    @classmethod
    def load(cls, data, index, capacity=DEFAULT_CAPACITY):
        """Rebuild a cache from :meth:`dump` output.

        Residents are restored in the serialised (sorted) order, oldest
        first, so a dump/load round trip preserves the resident set and
        every counter exactly.
        """
        if not data.startswith(HEADER):
            raise ValueError("bad cache header")
        offset = len(HEADER)
        version, count = struct.unpack_from("<BH", data, offset)
        offset += 3
        if version != _VERSION:
            raise ValueError("bad cache version")
        instance = cls(index, capacity)
        for _ in range(count):
            family_position, length = struct.unpack_from("<BB", data, offset)
            offset += 2
            value = data[offset:offset + length].decode("utf-8")
            offset += length
            n, f = struct.unpack_from("<HH", data, offset)
            offset += 4
            instance._items[(FAMILIES[family_position], value)] = (n, f)
        return instance
