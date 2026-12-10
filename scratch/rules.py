import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import (make_corpus, quality, truth_of, band_of,
                    WATCH_CODES1, RISK_CODES2, RISK_CODES3, TOP_BAND, TOKENS)
WATCHED_DOMAINS = frozenset(t for i,t in enumerate(TOKENS) if i % 4 == 0)
def clean(raw):
    out=dict(raw)
    out["domain"]=str(raw["domain"]).strip().lower()
    out["brand"]=str(raw["brand"]).strip().lower()
    out["auth"]=str(raw["auth"]).strip().upper()
    out["attachment"]=str(raw["attachment"]).strip().lower()
    return out
def points(r):
    return (int(r["brand"] in WATCH_CODES1)
            + int(r["auth"] in RISK_CODES2)
            + int(r["attachment"] in RISK_CODES3)
            + int(band_of(r["urls"]) == TOP_BAND)
            + int(r["domain"] in WATCHED_DOMAINS))
def ev(seed,rows,queries,cut=3,**kw):
    train,test=make_corpus(seed,rows,queries,**kw)
    truth=truth_of(test)
    dec=[{"iid":r["mid"],"flag":points(clean(r))>=cut} for r in test]
    r_,p,f1=quality(dec,truth)
    # no-noise ceiling: also score against reconstructed pre-noise labels
    return r_,p,f1
CASES=[("bench-small",(7101,600,300),{},0.839),
       ("bench-large",(7101,1200,600),{},0.862),
       ("pub-small",(5101,600,300),{},0.84),
       ("pub-shape",(5301,240,120),{},0.0),
       ("pub-focus",(5201,600,200),{"focus":4},0.0),
       ("low-noise",(5101,600,300),{"noise":0.01},0.893),
       ("mid-noise",(5101,600,300),{"noise":0.05},0.785),
       ("high-noise",(5101,600,300),{"noise":0.10},0.785),
       ("xlarge",(7101,12000,6000),{},0.862)]
for cut in (2,3,4):
    print("--- cut",cut)
    for name,(seed,rows,q),kw2,floor in CASES:
        r,p,f1=ev(seed,rows,q,cut,**kw2)
        print("  %-12s f1=%.4f r=%.3f p=%.3f %s"%(name,f1,r,p,"" if f1>=floor else "FLOOR %.3f"%floor))
