import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, malformed_rows
import phishpipe
from phishpipe import ingest, index, cache, query

# empty pipeline
p=phishpipe.Pipeline()
print("empty snapshot:",len(p.snapshot()),p.snapshot()[:4])
print("empty restore:",phishpipe.Pipeline().restore(p.snapshot()).snapshot()==p.snapshot())
print("empty query:",p.query([]))
print("empty report keys present:",all(k in p.report() for k in phishpipe.report.FIELDS))

# query before any training
tr,te=make_corpus(1,10,5)
p=phishpipe.Pipeline()
hits=p.query(te)
print("query-before-train answered:",len(hits),"all flag false:",all(not h["flag"] for h in hits))

# only malformed ingest
p=phishpipe.Pipeline()
r=p.ingest(malformed_rows(10))
print("all-malformed:",r,"entries",p.index.entries(),"snapshot",len(p.snapshot()))

# unknown domain value in query (not seen in training)
tr,te=make_corpus(2,100,20)
p=phishpipe.Pipeline();p.ingest(tr)
te2=[dict(r,domain="UNKNOWN.Example") for r in te]
hits=p.query(te2)
print("unknown-value queries answered:",len(hits))

# non-dict row
p=phishpipe.Pipeline()
r=p.ingest([None,"string",123,["x"],{"mid":"m1"}])
print("junk rows rejected:",r)

# bool verdict / bool urls rejected
tr2=[{"mid":"m%d"%i,"ts":1700000000+i,"domain":"d000.example","brand":"none",
      "auth":"PASS","attachment":"none","urls":1,"verdict":True} for i in range(3)]
p=phishpipe.Pipeline()
r=p.ingest(tr2)
print("bool verdict rejected count:",r["rejected"],"(expect 3)")

# ts=0 and ts too large
bad_ts=[{"mid":"m","ts":0,"domain":"d","brand":"none","auth":"PASS","attachment":"none","urls":1,"verdict":0},
        {"mid":"m2","ts":9999999999,"domain":"d","brand":"none","auth":"PASS","attachment":"none","urls":1,"verdict":0}]
p=phishpipe.Pipeline();print("bad ts rejected:",p.ingest(bad_ts)["rejected"])

# dirty normalisation: same logical row different casing -> same index keys
rows=[
 {"mid":"a","ts":1700000000,"domain":"D000.EXAMPLE","brand":" PAYPAL ","auth":"fail","attachment":"EXE","urls":20,"verdict":1},
 {"mid":"b","ts":1700000001,"domain":"d000.example","brand":"paypal","auth":"FAIL","attachment":"exe","urls":20,"verdict":1},
]
p=phishpipe.Pipeline();p.ingest(rows)
print("dirty-fold entries (expect no casing dup):",p.index.entries())
print("examine paypal n=2:",p.index.examine("brand","paypal"))

# cache dump/load still works (classmethod retained)
tr,te=make_corpus(3,200,40,focus=4)
p=phishpipe.Pipeline();p.ingest(tr);p.query(te)
blob=p.cache.dump()
c2=cache.Cache.load(blob,p.index)
print("cache dump/load entries:",len(c2.entries()),"==",len(p.cache.entries()))

# index dump/load via classmethod directly
blob=p.index.dump()
idx2=index.Index.load(blob)
print("index load cells equal:",idx2.cells()==p.index.cells(),"entries",idx2.entries())
