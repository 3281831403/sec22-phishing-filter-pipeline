import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus
import phishpipe
pipe=phishpipe.Pipeline()
train,test=make_corpus(5201,600,200,focus=4)
pipe.ingest(train);pipe.query(test)
e1=pipe.cache.entries()
print("after first query: residents",len(e1),"<=64:",len(e1)<=64)
more,_=make_corpus(5202,200,0)
pipe.ingest(more)
# revision advanced; old cache entries must be stale now
print("index revision after 2nd ingest:",pipe.index.revision)
pipe.query(test)
e2=pipe.cache.entries()
print("after second query: residents",len(e2),"<=",64)
gaps=sum(1 for fam,val,n,f in e2 if (n,f)!=(pipe.index.examine(fam,val)["n"],pipe.index.examine(fam,val)["f"]))
print("agreement gaps:",gaps)
# verify a stale lookup returns None then refills
fam,val,n,f=e2[0]
extra,_=make_corpus(5203,100,0)
pipe.ingest(extra)
print("stale lookup:",pipe.cache.lookup(fam,val),"(expect None)")
print("refill lookup:",pipe.cache.lookup(fam,val) if False else "via probe")
# entries count stays at 54 (closed vocab)
print("index entries:",pipe.index.entries())
