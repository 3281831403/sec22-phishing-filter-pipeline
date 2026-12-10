import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, malformed_rows
import phishpipe
res=[]
def chk(name,cond,detail):res.append((cond,name,detail))
# focus stream 1119
p=phishpipe.Pipeline();tr,te=make_corpus(5201,600,200,focus=4);p.ingest(tr);p.query(te)
chk("focus query_ops<=1119",p.metrics()["query_ops"]<=1119,p.metrics()["query_ops"])
# second batch snapshot 1593 (same closed vocab so size stable)
p=phishpipe.Pipeline();tr,_=make_corpus(7101,1200,0);p.ingest(tr);s1=len(p.snapshot())
b2,_=make_corpus(7102,1200,0);p.ingest(b2);s2=len(p.snapshot())
chk("snapshot<=1591 first",s1<=1591,s1);chk("snapshot<=1593 second",s2<=1593,s2)
# 180 malformed ingest cap 2026
p=phishpipe.Pipeline();p.ingest(malformed_rows(180))
chk("180 bad ingest_ops<=2026",p.metrics()["ingest_ops"]<=2026,p.metrics()["ingest_ops"])
# 1200 ingest cap 11340
p=phishpipe.Pipeline();tr,_=make_corpus(7101,1200,0);p.ingest(tr)
chk("1200 ingest_ops<=11340",p.metrics()["ingest_ops"]<=11340,p.metrics()["ingest_ops"])
# 600-query cap 3320
p=phishpipe.Pipeline();tr,te=make_corpus(7101,1200,600);p.ingest(tr);p.query(te)
chk("600 query_ops<=3320",p.metrics()["query_ops"]<=3320,p.metrics()["query_ops"])
# 10x
p=phishpipe.Pipeline();tr,te=make_corpus(7101,12000,6000);p.ingest(tr);p.query(te);m=p.metrics()
chk("10x query<=31670",m["query_ops"]<=31670,m["query_ops"])
chk("10x ingest<=113400",m["ingest_ops"]<=113400,m["ingest_ops"])
chk("10x bytes<=1715",len(p.snapshot())<=1715,len(p.snapshot()))
allok=True
for cond,name,detail in res:
    print(("OK  " if cond else "FAIL"),name,detail);allok&=cond
print("ALL BUDGETS:",allok)
