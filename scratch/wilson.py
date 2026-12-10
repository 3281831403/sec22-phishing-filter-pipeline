import sys, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, quality, truth_of, band_of
FAMILIES=("domain","brand","auth","attachment","band")
FIELD={"domain":"domain","brand":"brand","auth":"auth","attachment":"attachment"}
Z=1.96
def wilson_lb(f,n):
    if n==0:return 0.0
    phat=f/n
    den=1+Z*Z/n
    center=phat+Z*Z/(2*n)
    margin=Z*math.sqrt((phat*(1-phat)+Z*Z/(4*n))/n)
    return (center-margin)/den
def clean(raw):
    out=dict(raw)
    out["domain"]=str(raw["domain"]).strip().lower()
    out["brand"]=str(raw["brand"]).strip().lower()
    out["auth"]=str(raw["auth"]).strip().upper()
    out["attachment"]=str(raw["attachment"]).strip().lower()
    return out
def keyvals(r):
    return [(fam, band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]) for fam in FAMILIES]
def build(train):
    stats={};cleaned=[];allkeys=set()
    for raw in train:
        r=clean(raw);cleaned.append(r)
        for k in keyvals(r):
            allkeys.add(k);n,f=stats.get(k,(0,0));stats[k]=(n+1,f+r["verdict"])
    cand=sorted(allkeys,key=lambda k:(-wilson_lb(stats[k][1],stats[k][0]),k))
    rowsets=[frozenset(keyvals(r)) for r in cleaned]
    labels=[r["verdict"] for r in cleaned]
    return cand,rowsets,labels
def f1_for(rowsets,labels,risky,cut=3):
    rs=frozenset(risky);tp=fp=fn=0
    for ks,y in zip(rowsets,labels):
        flag=sum(1 for k in ks if k in rs)>=cut
        if flag and y:tp+=1
        elif flag:fp+=1
        elif y:fn+=1
    prec=tp/(tp+fp) if tp+fp else 0.0
    rec=tp/(tp+fn) if tp+fn else 0.0
    return 2*prec*rec/(prec+rec) if prec+rec else 0.0
def select(rowsets,labels,cand):
    risky=set();best=-1.0
    for k in cand:
        trial=risky|{k};v=f1_for(rowsets,labels,trial)
        if v>=best:best,risky=v,trial
    return frozenset(risky)
def ev(seed,rows,queries,**kw):
    train,test=make_corpus(seed,rows,queries,**kw)
    cand,rowsets,labels=build(train)
    risky=select(rowsets,labels,cand)
    truth=truth_of(test)
    dec=[{"iid":r["mid"],"flag":sum(1 for k in keyvals(clean(r)) if k in risky)>=3} for r in test]
    r_,p,f1=quality(dec,truth)
    nfam={}
    for fam,val in risky:nfam[fam]=nfam.get(fam,0)+1
    return f1,r_,p,len(risky),nfam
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
for name,(seed,rows,q),kw2,floor in CASES:
    f1,r,p,nk,nfam=ev(seed,rows,q,**kw2)
    print("%-12s f1=%.4f r=%.3f p=%.3f |risky|=%d %s %s"%(name,f1,r,p,nk,nfam,"" if f1>=floor else "FAIL<%.3f"%floor))

def sweep_seeds():
    import itertools
    print("\n=== seed sweep ===")
    configs = [
        ("600/300 n3", 600, 300, 0.03, 0.839, None),
        ("1200/600 n3", 1200, 600, 0.03, 0.862, None),
        ("600/300 n1", 600, 300, 0.01, 0.893, None),
        ("600/300 n5", 600, 300, 0.05, 0.785, None),
        ("600/300 n10", 600, 300, 0.10, 0.785, None),
        ("focus4", 600, 200, 0.03, 0.0, 4),
    ]
    for label, rows, q, noise, floor, focus in configs:
        worst = 9.0
        worst_seed = None
        fails = 0
        for seed in range(4000, 4040):
            f1, r_, p_, nk, nfam = ev(seed, rows, q, noise=noise, focus=focus)
            if f1 < worst:
                worst, worst_seed = f1, seed
            if f1 < floor:
                fails += 1
        print("  %-14s worst f1=%.4f (seed %d) floor=%.3f fails=%d/40"
              % (label, worst, worst_seed, floor, fails))

sweep_seeds()
