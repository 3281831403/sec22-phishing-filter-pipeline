import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, truth_of, quality
import phishpipe
tr,te=make_corpus(7101,600,300)
p=phishpipe.Pipeline();p.ingest(tr)
blob=p.snapshot()
# restore into a fresh pipeline and keep ingesting + querying
q=phishpipe.Pipeline().restore(blob)
print("restored entries:",q.index.entries(),"totals:",q.index.totals())
extra,_=make_corpus(7102,300,0)
q.ingest(extra)
print("after more ingest entries:",q.index.entries(),"(closed vocab -> 54)")
hits=q.query(te)
_,_,f1=quality(hits,truth_of(te))
print("query after restore works, f1=%.4f"%f1)
# restored snapshot of the base model equals original
q2=phishpipe.Pipeline().restore(blob)
print("base snapshot stable after restore:",q2.snapshot()==blob)
# restore with a different cache capacity keeps capacity
q3=phishpipe.Pipeline(cache_capacity=4).restore(blob)
q3.query(te[:10])
print("restored cap respected:",len(q3.cache.entries())<=4)
