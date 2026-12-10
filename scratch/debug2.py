import math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT / "tests"))
from corpus import make_corpus, quality, truth_of, band_of
FAMILIES = ("domain","brand","auth","attachment","band")
FIELD = {"domain":"domain","brand":"brand","auth":"auth","attachment":"attachment"}
def clean(raw):
    out=dict(raw)
    out["domain"]=str(raw["domain"]).strip().lower()
    out["brand"]=str(raw["brand"]).strip().lower()
    out["auth"]=str(raw["auth"]).strip().upper()
    out["attachment"]=str(raw["attachment"]).strip().lower()
    return out
def build(train,a=1.0):
    stats={};N=F=0
    for raw in train:
        r=clean(raw);label=r["verdict"];N+=1;F+=label
        for fam in FAMILIES:
            val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
            n,f=stats.get((fam,val),(0,0));stats[(fam,val)]=(n+1,f+label)
    return stats,N,F
def scores(test,stats,N,F,a=1.0):
    base=math.log((F+a)/(N-F+a));out=[]
    for raw in test:
        r=clean(raw);s=base
        for fam in FAMILIES:
            val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
            n,f=stats.get((fam,val),(0,0))
            p=(f+a)/(n+2*a);q=(n-f+a)/(n+2*a);s+=math.log(p/q)
        out.append({"iid":r["mid"],"score":s,"truth":r["verdict"]})
    return out
for seed,rows,queries,name in [(7101,600,300,"small"),(7101,1200,600,"large"),(5101,600,300,"pub")]:
    train,test=make_corpus(seed,rows,queries)
    stats,N,F=build(train);sc=scores(test,stats,N,F)
    truth=truth_of(test)
    vals=sorted(h["score"] for h in sc)
    lo,hi=vals[0],vals[-1]
    best=(0,None)
    t=lo
    cand=[]
    while t<=hi:
        dec=[{"iid":h["iid"],"flag":h["score"]>=t} for h in sc]
        r,p,f1=quality(dec,truth)
        cand.append((f1,t,r,p))
        t+=0.05
    cand.sort(reverse=True)
    print(name,"best f1=%.4f at t=%.2f (r=%.3f p=%.3f)"%cand[0])
    # also show f1 at a few thresholds
    for t0 in (-3.5,-3.0,-2.5,-2.0):
        dec=[{"iid":h["iid"],"flag":h["score"]>=t0} for h in sc]
        r,p,f1=quality(dec,truth)
        print("   t=%.1f f1=%.4f r=%.3f p=%.3f"%(t0,f1,r,p))
