import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import malformed_rows
from phishpipe.ingest import normalize_record, Rejected
kinds=["missing domain","bad auth PURPLE","negative urls","string verdict",
       "bad attachment dns-tunnel","ts=0"]
rows=malformed_rows(60)
rejected_kinds=set()
for i,row in enumerate(rows):
    try:
        normalize_record(row)
        print("LEAK at",i,kinds[i%6]);
    except Rejected:
        rejected_kinds.add(i%6)
print("all 6 kinds rejected:",sorted(rejected_kinds)==list(range(6)))
# counts at 60, 120, 180, 300
import phishpipe
for n in (60,120,180,300):
    p=phishpipe.Pipeline()
    r=p.ingest(malformed_rows(n))
    print("n=%d rejected=%d accepted=%d entries=%d"%(n,r["rejected"],r["accepted"],p.index.entries()))
# valid boundary rows accepted
base={"mid":"m","ts":1700000000,"domain":"d000.example","brand":"none",
      "auth":"PASS","attachment":"none","urls":0,"verdict":0}
ok=[]
for urls in (0,100):
    r=dict(base,urls=urls);ok.append(normalize_record(r)["urls"]==urls)
for ts in (1,4102444800):
    r=dict(base,ts=ts);ok.append(normalize_record(r)["ts"]==ts)
print("boundary urls 0/100 and ts 1/max accepted:",all(ok))
# just-outside rejected
out=[]
for r in (dict(base,urls=101),dict(base,ts=4102444801),dict(base,ts=0),dict(base,urls=-1)):
    try:normalize_record(r);out.append(False)
    except Rejected:out.append(True)
print("just-outside values rejected:",all(out))
