import sys, math
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, quality, truth_of, band_of
FAMILIES=("domain","brand","auth","attachment","band")
FIELD={"domain":"domain","brand":"brand","auth":"attachment" and "brand","auth":"auth","attachment":"attachment"}
Z=1.96; Z2=Z*Z
def wilson(f,n):
    if n==0:return 0.0
    p=f/n;den=1+Z2/n
    return (p+Z2/(2*n)-Z*math.sqrt((p*(1-p)+Z2/(4*n))/n))/den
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
    N=len(cleaned);F=sum(r["verdict"] for r in cleaned)
    cand=sorted(allkeys,key=lambda k:(-wilson(stats[k][1],stats[k][0]),k))
    return stats,cand,cleaned,N,F
# exact per-row training F1 (reference)
def f1_exact(cleaned,risky,cut=3):
    rs=frozenset(risky);tp=fp=fn=0
    for r in cleaned:
        flag=sum(1 for k in keyvals(r) if k in rs)>=cut
        y=r["verdict"]
        if flag and y:tp+=1
        elif flag:fp+=1
        elif y:fn+=1
    pr=tp/(tp+fp) if tp+fp else 0;rc=tp/(tp+fn) if tp+fn else 0
    return 2*pr*rc/(pr+rc) if pr+rc else 0
# aggregate estimate: per-family independent Bernoulli signals
def f1_agg(stats,cleaned,N,F,risky,cut=3):
    # P(signal=1 | class) per family, from per-key rates weighted by class counts
    # build per-family: for positive class, prob each row's key risky
    # use: among positive rows, fraction whose family-value is risky = sum risky f / F
    # among negative rows = sum risky (n-f) / (N-F)
    rp=sum(stats[k][1] for k in risky)            # risky positive sightings
    rn=sum(stats[k][0]-stats[k][1] for k in risky)
    # per-family split needed for distribution of signal count; assume one rate
    # model each family separately
    fam_rp={fam:0 for fam in FAMILIES};fam_rn={fam:0 for fam in FAMILIES}
    for k in risky:
        fam=k[0];n,f=stats[k]
        fam_rp[fam]+=f; fam_rn[fam]+=n-f
    # distribution of #signals via convolution of per-family Bernoulli probs
    def convolve(counts_by_class, total):
        if total==0:return [0.0]*(len(FAMILIES)+1)
        probs=[counts_by_class[fam]/total for fam in FAMILIES]
        dist=[1.0]
        for p in probs:
            nd=[0.0]*(len(dist)+1)
            for i,v in enumerate(dist):
                nd[i]+=v*(1-p);nd[i+1]+=v*p
            dist=nd
        return dist
    pos_dist=convolve(fam_rp,F)
    neg_dist=convolve(fam_rn,N-F)
    tp=F*sum(pos_dist[cut:]); fn=F*sum(pos_dist[:cut])
    fp=(N-F)*sum(neg_dist[cut:]); tn=(N-F)*sum(neg_dist[:cut])
    pr=tp/(tp+fp) if tp+fp else 0;rc=tp/(tp+fn) if tp+fn else 0
    return 2*pr*rc/(pr+rc) if pr+rc else 0
def select(cleaned,stats,cand,N,F,agg):
    risky=set();best=-1.0
    fn=f1_agg if agg else f1_exact
    for k in cand:
        trial=risky|{k}
        v=fn(stats,cleaned,N,F,trial) if agg else fn(cleaned,trial)
        if v>=best:best,risky=v,trial
    return frozenset(risky)
def ev(seed,rows,q,agg,**kw):
    train,test=make_corpus(seed,rows,q,**kw)
    stats,cand,cleaned,N,F=build(train)
    risky=select(cleaned,stats,cand,N,F,agg)
    truth=truth_of(test)
    dec=[{"iid":r["mid"],"flag":sum(1 for k in keyvals(clean(r)) if k in risky)>=3} for r in test]
    r_,p,f1=quality(dec,truth)
    nf={}
    for fam,val in risky:nf[fam]=nf.get(fam,0)+1
    return f1,len(risky),nf
CASES=[("bench-small",(7101,600,300),{},0.839),
       ("bench-large",(7101,1200,600),{},0.862),
       ("pub-small",(5101,600,300),{},0.84),
       ("low-noise",(5101,600,300),{"noise":0.01},0.893),
       ("mid-noise",(5101,600,300),{"noise":0.05},0.785),
       ("high-noise",(5101,600,300),{"noise":0.10},0.785),
       ("xlarge",(7101,12000,6000),{},0.862)]
for agg in (False,True):
    print("=== aggregate" if agg else "=== exact per-row")
    for name,(seed,rows,q),kw2,floor in CASES:
        f1,nk,nf=ev(seed,rows,q,agg,**kw2)
        print("  %-12s f1=%.4f |risky|=%d %s %s"%(name,f1,nk,nf,"" if f1>=floor else "FAIL<%.3f"%floor))
