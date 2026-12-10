import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus
import phishpipe
# capacity 1: at most one resident, repeatedly overwritten
p=phishpipe.Pipeline(cache_capacity=1)
tr,te=make_corpus(1,200,20)
p.ingest(tr);p.query(te)
print("cap1 residents:",len(p.cache.entries()),"<=1:",len(p.cache.entries())<=1)
# capacity 0: never stores
p=phishpipe.Pipeline(cache_capacity=0)
p.ingest(tr);p.query(te)
print("cap0 residents:",len(p.cache.entries()),"lookups all miss:",
      p.metrics().get("cache_hits",0)==0,"misses>0:",p.metrics().get("cache_misses",0)>0)
# cap 3 LRU: store/peek/lookup semantics
p=phishpipe.Pipeline(cache_capacity=3)
p.ingest(tr)
p.cache.store("brand","a",{"n":1,"f":0})
p.cache.store("brand","b",{"n":2,"f":1})
p.cache.store("brand","c",{"n":3,"f":2})
p.cache.lookup("brand","a")  # touch a -> b is now LRU
p.cache.store("brand","d",{"n":4,"f":3})  # evict b
ent=[(f,v) for f,v,n,fl in p.cache.entries()]
print("after eviction (b should be gone):",ent)
print("b lookup:",p.cache.lookup("brand","b"),"(expect None)")
print("a lookup served:",p.cache.lookup("brand","a") is not None)
# composite key: same value different family do not collide
p=phishpipe.Pipeline(cache_capacity=8)
p.cache.store("brand","x",{"n":1,"f":0})
p.cache.store("auth","x",{"n":9,"f":9})
print("composite no collision:",p.cache.peek("brand","x"),p.cache.peek("auth","x"))
