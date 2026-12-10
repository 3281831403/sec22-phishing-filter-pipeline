import math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "tests"))
from corpus import make_corpus, truth_of, band_of
FAMILIES = ("domain","brand","auth","attachment","band")
FIELD = {"domain":"domain","brand":"brand","auth":"auth","attachment":"attachment"}
def clean(raw):
    out=dict(raw)
    out["domain"]=str(raw["domain"]).strip().lower()
    out["brand"]=str(raw["brand"]).strip().lower()
    out["auth"]=str(raw["auth"]).strip().upper()
    out["attachment"]=str(raw["attachment"]).strip().lower()
    return out
train,test=make_corpus(5101,600,300)
stats={};N=F=0
for raw in train:
    r=clean(raw);label=r["verdict"];N+=1;F+=label
    for fam in FAMILIES:
        val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
        n,f=stats.get((fam,val),(0,0));stats[(fam,val)]=(n+1,f+label)
a=1.0
base=math.log((F+a)/(N-F+a))
print("base logodds",base,"N",N,"F",F)
for fam in FAMILIES:
    vals=sorted(v for (f2,v) in stats if f2==fam)
    for v in vals:
        n,f=stats[(fam,v)]
        p=(f+a)/(n+2*a);q=(n-f+a)/(n+2*a)
        print(fam,v,"n=%d f=%d"%(n,f),"logodds=%.3f"%math.log(p/q))
# scores of first 10 test
for raw in test[:10]:
    r=clean(raw);s=base
    parts=[]
    for fam in FAMILIES:
        val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
        n,f=stats[(fam,val)]
        p=(f+a)/(n+2*a);q=(n-f+a)/(n+2*a)
        lo=math.log(p/q);s+=lo;parts.append("%s:%s=%.2f"%(fam,val,lo))
    print(r["mid"],"truth",r["verdict"],"score %.3f"%s,parts)
