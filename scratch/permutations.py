import random, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, truth_of
import phishpipe
train,test=make_corpus(5205,400,120)
truth=truth_of(test)
base=phishpipe.run(train,test,truth)
base_blob=base["snapshot"]
base_flags={h["iid"]:h["flag"] for h in base["decisions"]}
ok_blob=ok_dec=ok_digest=True
for seed in range(20):
    rnd=random.Random(seed)
    shuffled=train[:]
    rnd.shuffle(shuffled)
    out=phishpipe.run(shuffled,test,truth)
    if out["snapshot"]!=base_blob:ok_blob=False
    if {h["iid"]:h["flag"] for h in out["decisions"]}!=base_flags:ok_dec=False
    if out["report"]["digest"]!=base["report"]["digest"]:ok_digest=False
print("20 random permutations:")
print("  snapshot byte-identical:",ok_blob)
print("  decisions identical:",ok_dec)
print("  digest identical:",ok_digest)
# also interleave two batches in different orders
a,_=make_corpus(1,300,0);b,_=make_corpus(2,300,0)
p1=phishpipe.Pipeline();p1.ingest(a);p1.ingest(b)
p2=phishpipe.Pipeline();p2.ingest(b);p2.ingest(a)
p3=phishpipe.Pipeline();p3.ingest(a+b)
print("batch-order independence:",p1.snapshot()==p2.snapshot()==p3.snapshot())
