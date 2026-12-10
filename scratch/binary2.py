import sys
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
        r=clean(raw);label=r["verdict"];N+=1;F+=label;cleaned.append(r)
        for fam in FAMILIES:
            val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
            n,f=stats.get((fam,val),(0,0));stats[(fam,val)]=(n+1,f+label)
    base=F/N
    # smoothed empirical rate; risky if above base
    risky=frozenset(k for k,(n,f) in stats.items() if (f+a)/(n+2*a) > base)
    return risky,cleaned
def nsignals(r,risky):
    return sum(1 for fam in FAMILIES
               if (fam, band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]) in risky)
def calibrate(cleaned,risky):
    counts=sorted((nsignals(r,risky),r["verdict"]) for r in cleaned)
    m=len(counts);tp=fp=0;k=m;best=(-1,0);total_pos=sum(l for _,l in counts)
    while k>0:
        t=counts[k-1][0]
        while k>0 and counts[k-1][0]==t:
            k-=1
            if counts[k][1]:tp+=1
            else:fp+=1
        fn=total_pos-tp
        prec=tp/(tp+fp) if tp+fp else 0.0
        rec=tp/(tp+fn) if tp+fn else 0.0
        f1=2*prec*rec/(prec+rec) if prec+rec else 0.0
        if f1>best[0]:best=(f1,t)
    return best[1]
def ev(seed,rows,queries,a,**kw):
    train,test=make_corpus(seed,rows,queries,**kw)
    risky,cleaned=build(train,a);cut=calibrate(cleaned,risky)
    truth=truth_of(test)
    dec=[{"iid":r["mid"],"flag":nsignals(clean(r),risky)>=cut} for r in test]
    r_,p,f1=quality(dec,truth);return f1,r_,p,cut
CASES=[("bench-small",(7101,600,300),{},0.839),
       ("bench-large",(7101,1200,600),{},0.862),
       ("pub-small",(5101,600,300),{},0.84),
       ("pub-shape",(5301,240,120),{},0.0),
       ("pub-focus",(5201,600,200),{"focus":4},0.0),
       ("pub-order",(5205,300,100),{},0.0),
       ("low-noise",(5101,600,300),{"noise":0.01},0.893),
       ("mid-noise",(5101,600,300),{"noise":0.05},0.785),
       ("high-noise",(5101,600,300),{"noise":0.10},0.785),
       ("xlarge",(7101,12000,6000),{},0.862)]
for a in (1.0,2.0,4.0,8.0):
    print("=== alpha",a)
    for name,(seed,rows,q),kw2,floor in CASES:
        f1,r,p,cut=ev(seed,rows,q,a,**kw2)
        print("  %-12s f1=%.4f r=%.3f p=%.3f cut=%d %s"%(name,f1,r,p,cut,"" if f1>=floor else "FAIL<%.3f"%floor))
