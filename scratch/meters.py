import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus
import phishpipe
for rows,q in ((600,300),(1200,600)):
    p=phishpipe.Pipeline()
    tr,te=make_corpus(7101,rows,q)
    p.ingest(tr);p.query(te)
    m=p.metrics()
    print("rows=%d q=%d"%(rows,q))
    for k in sorted(m):
        if k!="entries":print("  %-16s %d"%(k,m[k]))
    # expected:
    # query_ops = 54 (learn probes) + 5*q (per-decision probes)
    print("  expect query_ops =",54+5*q)
    print("  cache hits+misses =",m.get("cache_hits",0)+m.get("cache_misses",0),
          "== query_ops?",m.get("cache_hits",0)+m.get("cache_misses",0)==m["query_ops"])
