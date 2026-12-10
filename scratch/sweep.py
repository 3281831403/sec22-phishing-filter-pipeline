import math, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, quality, truth_of, band_of
FAMILIES=("domain","brand","auth","attachment","band")
FIELD={"domain":"domain","brand":"brand","auth":"auth","attachment":"attachment"}
def clean(raw):
    out=dict(raw)
    out["domain"]=str(raw["domain"]).strip().lower()
    out["brand"]=str(raw["brand"]).strip().lower()
    out["auth"]=str(raw["auth"]).strip().upper()
    out["attachment"]=str(raw["attachment"]).strip().lower()
    return out
def build(train,a):
    stats={};N=F=0;cleaned=[]
    for raw in train:
        r=clean(raw);label=r["verdict"];N+=1;F+=1 if label else 0;cleaned.append(r)
        for fam in FAMILIES:
            val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
            n,f=stats.get((fam,val),(0,0));stats[(fam,val)]=(n+1,f+label)
    return stats,N,F,cleaned
def lo(r,stats,N,F,a):
    s=math.log((F+a)/(N-F+a))
    for fam in FAMILIES:
        val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
        n,f=stats.get((fam,val),(0,0))
        p=(f+a)/(n+2*a);q=(n-f+a)/(n+2*a);s+=math.log(p/q)
    return s
def calibrate(cleaned,stats,N,F,a):
    scored=sorted((lo(r,stats,N,F,a),r["verdict"]) for r in cleaned)
    m=len(scored);tp=fp=0;k=m;best=(-1,0.0);total_pos=sum(l for _,l in scored)
    while k>0:
        t=scored[k-1][0]
        while k>0 and scored[k-1][0]==t:
            k-=1
            if scored[k][1]:tp+=1
            else:fp+=1
        fn=total_pos-tp
        prec=tp/(tp+fp) if tp+fp else 0.0
        rec=tp/(tp+fn) if tp+fn else 0.0
        f1=2*prec*rec/(prec+rec) if prec+rec else 0.0
        if f1>best[0]:best=(f1,t)
    return best[1]
def ev(seed,rows,queries,a,**kw):
    train,test=make_corpus(seed,rows,queries,**kw)
    stats,N,F,cleaned=build(train,a);t=calibrate(cleaned,stats,N,F,a)
    truth=truth_of(test)
    dec=[{"iid":clean(r)["mid"],"flag":lo(clean(r),stats,N,F,a)>=t} for r in test]
    r_,p,f1=quality(dec,truth);return f1
CASES=[("bench-small",(7101,600,300),{},0.839),
       ("bench-large",(7101,1200,600),{},0.862),
       ("pub-small",(5101,600,300),{},0.84),
       ("low-noise",(5101,600,300),{"noise":0.01},0.893),
       ("mid-noise",(5101,600,300),{"noise":0.05},0.785),
       ("high-noise",(5101,600,300),{"noise":0.10},0.785)]
for a in (0.1,0.25,0.5,1.0,2.0,4.0):
    line=["a=%-4s"%a]
    for name,(seed,rows,q),kw,floor in CASES:
        f1=ev(seed,rows,q,a,**kw)
        line.append("%s:%.4f%s"%(name,f1,"" if f1>=floor else "!"))
    print(" ".join(line))
