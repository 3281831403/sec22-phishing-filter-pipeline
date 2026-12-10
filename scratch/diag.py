import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import (make_corpus, band_of, TOKENS, WATCH_CODES1, RISK_CODES2,
                    RISK_CODES3, TOP_BAND)
FAMILIES=("domain","brand","auth","attachment","band")
FIELD={"domain":"domain","brand":"brand","auth":"auth","attachment":"attachment"}
TRUE_RISKY={
 "domain":frozenset(t for i,t in enumerate(TOKENS) if i%4==0),
 "brand":set(x.lower() for x in WATCH_CODES1),
 "auth":set(x for x in RISK_CODES2),
 "attachment":set(x.lower() for x in RISK_CODES3),
 "band":{TOP_BAND},
}
def clean(raw):
    out=dict(raw)
    out["domain"]=str(raw["domain"]).strip().lower()
    out["brand"]=str(raw["brand"]).strip().lower()
    out["auth"]=str(raw["auth"]).strip().upper()
    out["attachment"]=str(raw["attachment"]).strip().lower()
    return out
for noise in (0.03,0.05,0.10):
    train,_=make_corpus(5101,600,0,noise=noise)
    stats={}
    for raw in train:
        r=clean(raw);label=r["verdict"]
        for fam in FAMILIES:
            val=band_of(r["urls"]) if fam=="band" else r[FIELD[fam]]
            n,f=stats.get((fam,val),(0,0));stats[(fam,val)]=(n+1,f+label)
    print("=== noise",noise)
    for fam in FAMILIES:
        vals=sorted(((f/n,n,f,val) for (f2,val),(n,f) in stats.items() if f2==fam),reverse=True)
        tr=TRUE_RISKY[fam]
        line=[]
        for rate,n,f,val in vals:
            mark="*" if val in tr else " "
            line.append("%s%s:%.3f(%d/%d)"%(mark,val,rate,f,n))
        print(" ",fam," ".join(line))
