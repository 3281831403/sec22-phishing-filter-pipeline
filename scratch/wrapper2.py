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
def keyvals(r):
    return [(fam, band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]) for fam in FAMILIES]
def build(train):
    stats={};cleaned=[];allkeys=set()
    for raw in train:
        r=clean(raw);cleaned.append(r)
        kv=keyvals(r)
        for k in kv:allkeys.add(k)
        for k in kv:
            n,f=stats.get(k,(0,0));stats[k]=(n+1,f+r["verdict"])
    cand=sorted(allkeys,key=lambda k:(stats[k][1]/stats[k][0]),reverse=True)
    # precompute per-row key membership for speed
    rowsets=[frozenset(keyvals(r)) for r in cleaned]
    labels=[r["verdict"] for r in cleaned]
    return cleaned,cand,rowsets,labels
def f1_for(rowsets,labels,risky,cut):
    rs=frozenset(risky);tp=fp=fn=0
    for ks,y in zip(rowsets,labels):
        flag=sum(1 for k in ks if k in rs)>=cut
        if flag and y:tp+=1
        elif flag:fp+=1
        elif y:fn+=1
    prec=tp/(tp+fp) if tp+fp else 0.0
    rec=tp/(tp+fn) if tp+fn else 0.0
    return 2*prec*rec/(prec+rec) if prec+rec else 0.0
def select(cleaned,cand,rowsets,labels):
    risky=set();best=0.0;bestcut=3
    def bestcut_for(rs):
        bc,bv=3,0.0
        for cut in range(1,6):
            v=f1_for(rowsets,labels,rs,cut)
            if v>bv:bv,bc=v,cut
        return bv,bc
    for k in cand:
        trial=risky|{k}
        v,cut=bestcut_for(trial)
        if v>=best:
            best,bestcut,risky=v,cut,trial
    return frozenset(risky),bestcut,best
def ev(seed,rows,queries,**kw):
    train,test=make_corpus(seed,rows,queries,**kw)
    cleaned,cand,rowsets,labels=build(train)
    risky,cut,trainf1=select(cleaned,cand,rowsets,labels)
    truth=truth_of(test)
    dec=[{"iid":r["mid"],"flag":sum(1 for k in keyvals(clean(r)) if k in risky)>=cut} for r in test]
    r_,p,f1=quality(dec,truth)
    nfam={}
    for fam,val in risky:nfam[fam]=nfam.get(fam,0)+1
    return f1,r_,p,len(risky),cut,nfam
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
    f1,r,p,nk,cut,nfam=ev(seed,rows,q,**kw2)
    print("%-12s f1=%.4f r=%.3f p=%.3f |risky|=%d cut=%d %s %s"%(name,f1,r,p,nk,cut,nfam,"" if f1>=floor else "FAIL<%.3f"%floor))
