import sys, random
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, truth_of, quality
import phishpipe
tr,te=make_corpus(7101,1200,600)
truth=truth_of(te)
# fit then snapshot
p=phishpipe.Pipeline();p.ingest(tr);hits=p.query(te)
risky_before=set(p.index.risky_keys)
blob=p.snapshot()
q=phishpipe.Pipeline().restore(blob)
print("risky keys survive restore:",set(q.index.risky_keys)==risky_before,"n=%d"%len(risky_before))
print("restored has_model:",q.index.has_model())
# byte-exact re-dump
print("re-dump byte-identical:",q.snapshot()==blob,"size",len(blob))
# decisions + scores identical after restore
hits2=q.query(te)
same_dec=[(h["flag"],h["score"]) for h in hits]==[(h["flag"],h["score"]) for h in hits2]
print("flag+score identical:",same_dec)
# snapshot size still bounded at 10x
tr10,te10=make_corpus(7101,12000,6000)
p10=phishpipe.Pipeline();p10.ingest(tr10);p10.query(te10)
print("10x snapshot bytes:",len(p10.snapshot()),"<=1715:",len(p10.snapshot())<=1715)
# order independence still holds including model bitmap
base=phishpipe.run(tr,te,truth)
ok=all(phishpipe.run(list(random.Random(s).sample(tr,len(tr))),te,truth)["snapshot"]==base["snapshot"] for s in range(10))
print("order-independent with model block:",ok)
# ingest after restore invalidates stale model and refits
extra,_=make_corpus(7102,200,0)
q.ingest(extra)
print("model invalidated by new ingest:",not q.index.has_model())
hits3=q.query(te)
print("refit works, decisions:",len(hits3),"f1=%.4f"%quality(hits3,truth)[2])
