"""Pipeline: the entry point that wires intake, index, cache, query, report.

Contract
--------
``Pipeline()``
    Empty model.

``Pipeline.ingest(rows) -> {"accepted": int, "rejected": int}``
    Normalises a batch once and folds the accepted observations into the
    index.  Refused rows never touch the index or its dimensions.

``Pipeline.query(rows) -> [hit, ...]``
    One decision per accepted query row; malformed rows are skipped and
    counted under ``queries_rejected``.

``Pipeline.snapshot() -> bytes`` / ``Pipeline.restore(data)``
    One deterministic byte string for the whole model state.

``Pipeline.metrics() -> dict``
    Counter mapping.

``Pipeline.report(truth=None) -> dict``
    :func:`report.build` over the last decisions.
"""

from __future__ import annotations

from . import cache as cache_module
from . import index as index_module
from . import ingest
from . import query as query_module
from . import report as report_module

HEADER = b"PHP1"


class Pipeline:
    """Model state for one observation corpus."""

    def __init__(self, cache_capacity=cache_module.DEFAULT_CAPACITY):
        self._index = index_module.Index()
        self._cache = cache_module.Cache(self._index, capacity=cache_capacity)
        self._meter = {}
        self._hits = []

    @property
    def index(self):
        return self._index

    @property
    def cache(self):
        return self._cache

    def ingest(self, rows):
        """Normalise once, fold accepted rows into the index, meter the rest."""
        rows = list(rows)
        batch = ingest.ingest_batch(rows, self._meter)
        for record in batch["accepted"]:
            self._index.add(record, self._meter)
        ingest.bump(self._meter, "rows_seen", len(rows))
        ingest.bump(self._meter, "accepted", len(batch["accepted"]))
        ingest.bump(self._meter, "rejected", len(batch["rejected"]))
        return {"accepted": len(batch["accepted"]),
                "rejected": len(batch["rejected"])}

    def query(self, rows):
        """Learn the risky set once, then decide each well-formed query row."""
        rows = list(rows)
        self._hits = query_module.decide(self._index, self._cache, rows, self._meter)
        ingest.bump(self._meter, "queries_seen", len(rows))
        ingest.bump(self._meter, "queries_answered", len(self._hits))
        return self._hits

    def metrics(self):
        counters = dict(self._meter)
        counters["entries"] = self._index.entries()
        return counters

    def snapshot(self):
        """Deterministic model bytes: the index counter cells.

        The cache is a derivable read-through layer, so it is not stored; a
        restored pipeline starts with an empty cache that fills on demand.
        """
        return HEADER + self._index.dump()

    def restore(self, data):
        """Rebuild the model from :meth:`snapshot` output (byte-exact)."""
        if not data.startswith(HEADER):
            raise ValueError("bad pipeline header")
        capacity = self._cache._capacity
        self._index = index_module.Index.load(data[len(HEADER):])
        self._cache = cache_module.Cache(self._index, capacity=capacity)
        self._hits = []
        return self

    def report(self, truth=None):
        return report_module.build(self._hits, truth, self.metrics(),
                                   snapshot_bytes=len(self.snapshot()))


def run(rows, queries, truth=None):
    """Ingest a batch, answer the queries and summarise one run."""
    pipe = Pipeline()
    pipe.ingest(rows)
    hits = pipe.query(queries)
    snapshot = pipe.snapshot()
    summary = report_module.build(hits, truth, pipe.metrics(),
                                  snapshot_bytes=len(snapshot))
    return {"decisions": hits, "report": summary, "snapshot": snapshot}
