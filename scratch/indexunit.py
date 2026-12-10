import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from phishpipe.index import Index, band_of, key_of, FAMILIES
# band_of matches corpus edges
cases=[(0,"u0"),(1,"u0"),(2,"u1"),(5,"u1"),(6,"u2"),(14,"u2"),(15,"u3"),(40,"u3")]
print("band_of:",all(band_of(u)==b for u,b in cases),[band_of(u) for u,_ in cases])
# add + examine + totals + revision
idx=Index()
rec={"domain":"d000.example","brand":"paypal","auth":"FAIL","attachment":"exe","urls":20,"verdict":1}
for _ in range(3):idx.add(rec)
rec0=dict(rec,verdict=0,domain="d001.example")
idx.add(rec0)
print("entries (5 families x distinct):",idx.entries())
print("examine paypal:",idx.examine("brand","paypal"),"(expect n4 f3)")
print("totals:",idx.totals(),"(expect n4 f3)")
print("revision:",idx.revision,"(expect 4)")
print("examine unseen:",idx.examine("brand","nope"),"(expect zeros)")
print("keys sorted:",idx.keys()[:3])
# dump/load round trip
blob=idx.dump()
idx2=Index.load(blob)
print("roundtrip cells:",idx2.cells()==idx.cells())
print("roundtrip totals:",idx2.totals()==idx.totals())
print("roundtrip dump byte-equal:",idx2.dump()==blob)
# meter accounting
m={}
idx.add(rec,m)
print("index_ops per add = 5:",m.get("index_ops")==5)
m2={}
idx.examine("brand","paypal",m2)
print("examine bumps index_probes:",m2.get("index_probes")==1)
