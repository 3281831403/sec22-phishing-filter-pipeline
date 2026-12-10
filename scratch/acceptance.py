"""Comprehensive acceptance checks covering every budget in the task spec."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

from corpus import make_corpus, malformed_rows, quality, truth_of  # noqa: E402

import phishpipe  # noqa: E402

PASS = []
FAIL = []


def check(name, ok, detail=""):
    (PASS if ok else FAIL).append(name)
    print("%-46s %s %s" % (name, "OK  " if ok else "FAIL", detail))


# 1. Quality floors across the four named profiles.
quality_cases = [
    ("large 1200/600 f1>=0.862", 7101, 1200, 600, {}, 0.862),
    ("small 600/300 f1>=0.839", 7101, 600, 300, {}, 0.839),
    ("low-noise f1>=0.893", 5101, 600, 300, {"noise": 0.01}, 0.893),
    ("noisy f1>=0.785", 5101, 600, 300, {"noise": 0.05}, 0.785),
]
for name, seed, rows, q, kw, floor in quality_cases:
    train, test = make_corpus(seed, rows, q, **kw)
    out = phishpipe.run(train, test, truth_of(test))
    _, _, f1 = quality(out["decisions"], truth_of(test))
    check(name, f1 >= floor, "f1=%.4f" % f1)

# 2. Metering and snapshot size at small/large.
for name, rows, q, qcap, icap, bytecap in (
        ("small meters", 600, 300, 1745, 5670, 1591),
        ("large meters", 1200, 600, 3320, 11340, 1591)):
    pipe = phishpipe.Pipeline()
    train, test = make_corpus(7101, rows, q)
    pipe.ingest(train)
    pipe.query(test)
    m = pipe.metrics()
    size = len(pipe.snapshot())
    check(name + " query_ops<=%d" % qcap, m["query_ops"] <= qcap, str(m["query_ops"]))
    check(name + " ingest_ops<=%d" % icap, m["ingest_ops"] <= icap, str(m["ingest_ops"]))
    check(name + " bytes<=%d" % bytecap, size <= bytecap, str(size))

# 3. Repetitive-domain stream cap 1119 (focus=4).
pipe = phishpipe.Pipeline()
train, test = make_corpus(5201, 600, 200, focus=4)
pipe.ingest(train)
pipe.query(test)
check("focus stream query_ops<=1119", pipe.metrics()["query_ops"] <= 1119,
      str(pipe.metrics()["query_ops"]))

# 4. Snapshot growth after a second batch <=1593.
pipe = phishpipe.Pipeline()
train, _ = make_corpus(7101, 1200, 0)
pipe.ingest(train)
size1 = len(pipe.snapshot())
more, _ = make_corpus(7102, 1200, 0)
pipe.ingest(more)
size2 = len(pipe.snapshot())
check("snapshot after 2nd batch <=1593", size2 <= 1593, "%d -> %d" % (size1, size2))

# 5. 10x scale.
pipe = phishpipe.Pipeline()
train, test = make_corpus(7101, 12000, 6000)
pipe.ingest(train)
pipe.query(test)
m = pipe.metrics()
size = len(pipe.snapshot())
check("10x query_ops<=31670", m["query_ops"] <= 31670, str(m["query_ops"]))
check("10x ingest_ops<=113400", m["ingest_ops"] <= 113400, str(m["ingest_ops"]))
check("10x bytes<=1715", size <= 1715, str(size))
_, _, f1 = quality(pipe._hits, truth_of(test))
check("10x f1>=0.862", f1 >= 0.862, "f1=%.4f" % f1)

# 6. Cache/index agreement and residency.
pipe = phishpipe.Pipeline()
train, test = make_corpus(5201, 600, 200, focus=4)
pipe.ingest(train)
pipe.query(test)
cached = pipe.cache.entries()
gaps = sum(1 for fam, val, n, f in cached
           if (n, f) != (pipe.index.examine(fam, val)["n"],
                         pipe.index.examine(fam, val)["f"]))
check("cache residents 1..64", 1 <= len(cached) <= 64, str(len(cached)))
check("cache/index counters agree", gaps == 0, "gaps=%d" % gaps)
check("index entries ==54", pipe.index.entries() == 54, str(pipe.index.entries()))

# 7. Cache capacity 0/1 and staleness after growth.
for cap in (0, 1):
    p = phishpipe.Pipeline(cache_capacity=cap)
    tr, te = make_corpus(5201, 300, 50)
    p.ingest(tr)
    p.query(te)
    check("capacity=%d residents<=1" % cap, len(p.cache.entries()) <= 1,
          str(len(p.cache.entries())))
# staleness: an entry cached before more ingest must not be served stale.
p = phishpipe.Pipeline(cache_capacity=64)
tr, te = make_corpus(5201, 300, 40)
p.ingest(tr)
p.query(te)
fam0, val0, n0, f0 = p.cache.entries()[0]
extra, _ = make_corpus(5202, 300, 0)
p.ingest(extra)
served = p.cache.lookup(fam0, val0)
check("stale entry not served after growth", served is None, str(served))

# 8. Snapshot round trip byte-exact.
p = phishpipe.Pipeline()
tr, _ = make_corpus(5201, 400, 0)
p.ingest(tr)
blob = p.snapshot()
q = phishpipe.Pipeline().restore(blob)
check("round-trip snapshot byte-exact", q.snapshot() == blob,
      "%d vs %d" % (len(q.snapshot()), len(blob)))
check("round-trip cells identical", q.index.cells() == p.index.cells())

# 9. Order independence: bytes and decisions identical.
train, test = make_corpus(5205, 300, 100)
truth = truth_of(test)
a = phishpipe.run(train, test, truth)
b = phishpipe.run(list(reversed(train)), test, truth)
check("snapshot order-independent", a["snapshot"] == b["snapshot"])
check("decisions order-independent",
      {h["iid"]: h["flag"] for h in a["decisions"]}
      == {h["iid"]: h["flag"] for h in b["decisions"]})

# 10. Malformed: all rejected, no state change, ingest of 180 mixed rows cap.
p = phishpipe.Pipeline()
bad = malformed_rows(300)
before = p.index.entries()
res = p.ingest(bad)
check("300 malformed all rejected", res["rejected"] == 300 and res["accepted"] == 0)
check("malformed leave no index state", p.index.entries() == before)
# mixed 180 bad rows budget
p2 = phishpipe.Pipeline()
p2.ingest(malformed_rows(180))
check("180 malformed ingest_ops<=2026", p2.metrics()["ingest_ops"] <= 2026,
      str(p2.metrics()["ingest_ops"]))

# 11. Bad query rows skipped without disturbing the rest.
p = phishpipe.Pipeline()
tr, te = make_corpus(5201, 300, 100)
p.ingest(tr)
mixed_queries = te[:50] + malformed_rows(20)
hits = p.query(mixed_queries)
check("bad queries skipped, good ones answered", len(hits) == 50, str(len(hits)))
check("queries_rejected counted", p.metrics().get("queries_rejected", 0) == 20,
      str(p.metrics().get("queries_rejected")))

# 12. Report has all 22 FIELDS plus bytes; self-consistent.
out = phishpipe.run(train, test, truth)
rep = out["report"]
missing = [f for f in phishpipe.report.FIELDS if f not in rep]
check("22 report FIELDS present", len(phishpipe.report.FIELDS) == 22 and not missing,
      "n=%d missing=%s" % (len(phishpipe.report.FIELDS), missing))
check("bytes extra key present", "bytes" in rep)
check("report.bytes == len(snapshot)", rep["bytes"] == len(out["snapshot"]))
check("f1 self-consistent", abs(rep["f1"] - quality(out["decisions"], truth)[2]) < 1e-9)
check("confusion totals add up",
      rep["true_positives"] + rep["false_positives"]
      + rep["false_negatives"] + rep["true_negatives"] == len(out["decisions"]))

print("\n%d passed, %d failed" % (len(PASS), len(FAIL)))
if FAIL:
    print("FAILURES:", FAIL)
    sys.exit(1)
