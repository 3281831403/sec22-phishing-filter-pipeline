import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src"))
from phishpipe.ingest import normalize_record
# the four dirty transformations from corpus._row
cases=[
 ({"domain":"D003.EXAMPLE"},"domain","d003.example"),
 ({"brand":" PAYPAL "},"brand","paypal"),
 ({"auth":"softfail"},"auth","SOFTFAIL"),
 ({"attachment":"ZIP"},"attachment","zip"),
]
base={"mid":"m","ts":1700000000,"domain":"d000.example","brand":"none",
      "auth":"PASS","attachment":"none","urls":1,"verdict":0}
allok=True
for override,field,expect in cases:
    r=dict(base);r.update(override)
    got=normalize_record(r)[field]
    ok=got==expect;allok&=ok
    print("%-22s -> %s expect %s %s"%(list(override)[0],got,expect,"OK" if ok else "FAIL"))
print("all normalizations correct:",allok)
# whitespace-only string rejected
try:
    normalize_record(dict(base,domain="   "));print("blank domain: FAIL (leaked)")
except Exception:print("blank domain rejected: OK")
# non-string non-int rejected
try:
    normalize_record(dict(base,urls=1.5));print("float urls: FAIL")
except Exception:print("float urls rejected: OK")
# extra keys are tolerated (only SCHEMA copied)
out=normalize_record(dict(base,extra="ignored"))
print("extra key tolerated, schema-only:",set(out)==set(__import__("phishpipe.ingest",fromlist=["SCHEMA"]).SCHEMA))
