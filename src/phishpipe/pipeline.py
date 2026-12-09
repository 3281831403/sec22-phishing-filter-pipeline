"""Pipeline: the entry point that wires intake, index, cache, query, report.

Contract
--------
``Pipeline()``
    Empty model.

``Pipeline.ingest(rows) -> {"accepted": int, "rejected": int}``
    Normalises a batch once, refuses every malformed row without touching
    the model, and folds the accepted observations into the index.  The
    front cache is invalidated because the counters changed.

``Pipeline.query(rows) -> [hit, ...]``
    One decision per accepted query row; malformed rows are skipped and
    counted in ``queries_rejected``.

``Pipeline.snapshot() -> bytes``
    One byte string for the whole model state, independent of ingest order
    and round-trippable through :meth:`Pipeline.load_snapshot`.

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


class Pipeline:
    """Model state for one observation corpus."""

    def __init__(self, cache_capacity=cache_module.DEFAULT_CAPACITY):
        self._index = index_module.Index()
        self._cache = cache_module.Cache(self._index, cache_capacity)
        self._meter = {}
        self._hits = []

    @property
    def index(self):
        return self._index

    @property
    def cache(self):
        return self._cache

    def ingest(self, rows):
        """Normalise once, then fold only the accepted rows into the index."""
        rows = list(rows)
        batch = ingest.ingest_batch(rows, self._meter)
        for record in batch["accepted"]:
            self._index.add(record, self._meter)
        if batch["accepted"]:
            self._cache.invalidate()
        ingest.bump(self._meter, "rows_seen", len(rows))
        ingest.bump(self._meter, "accepted", len(batch["accepted"]))
        ingest.bump(self._meter, "rejected", len(batch["rejected"]))
        return {"accepted": len(batch["accepted"]),
                "rejected": len(batch["rejected"])}

    def query(self, rows):
        """Score every well-formed row; malformed rows are skipped."""
        rows = list(rows)
        accepted = []
        rejected = 0
        for raw in rows:
            try:
                accepted.append(ingest.normalize_record(raw))
            except ingest.Rejected:
                rejected += 1
        self._hits = query_module.decide(
            self._index, self._cache, accepted, self._meter)
        ingest.bump(self._meter, "queries_seen", len(rows))
        ingest.bump(self._meter, "queries_answered", len(accepted))
        ingest.bump(self._meter, "queries_rejected", rejected)
        return self._hits

    def metrics(self):
        return dict(self._meter)

    def snapshot(self):
        """Order-independent serialisation of every model counter."""
        return self._index.dump()

    @classmethod
    def load_snapshot(cls, data, cache_capacity=cache_module.DEFAULT_CAPACITY):
        """Rebuild a pipeline whose :meth:`snapshot` equals ``data``."""
        pipe = cls(cache_capacity=cache_capacity)
        pipe._index = index_module.Index.load(data)
        pipe._cache = cache_module.Cache(pipe._index, cache_capacity)
        return pipe

    def report(self, truth=None):
        metrics = dict(self._meter)
        metrics["entries"] = self._index.entries()
        return report_module.build(self._hits, truth, metrics)


def run(rows, queries, truth=None):
    """Ingest a batch, answer the queries and summarise one run."""
    pipe = Pipeline()
    pipe.ingest(rows)
    hits = pipe.query(queries)
    summary = pipe.report(truth)
    snapshot = pipe.snapshot()
    summary["bytes"] = len(snapshot)
    return {"decisions": hits, "report": summary,
            "snapshot": snapshot}
