import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus
import phishpipe
from phishpipe import index as idx
train,test=make_corpus(5205,300,100)
p1=phishpipe.Pipeline();p1.ingest(train)
p2=phishpipe.Pipeline();p2.ingest(list(reversed(train)))
# cells must be identical
c1=p1.index.cells();c2=p2.index.cells()
print("cells equal:",c1==c2)
# signatures multiset
s1=sorted(p1.index.signatures());s2=sorted(p2.index.signatures())
print("sig multiset equal:",s1==s2, len(s1), len(s2))
# code tables: mapping value->code may differ by order
for fam in idx.FAMILIES:
    t1=p1.index._codes[fam];t2=p2.index._codes[fam]
    if t1!=t2:
        print("CODE TABLE DIFF",fam)
        print(" fwd:",t1)
        print(" rev:",t2)
d1=p1.snapshot();d2=p2.snapshot()
print("snapshot equal:",d1==d2,len(d1),len(d2))
for i,(a,b) in enumerate(zip(d1,d2)):
    if a!=b:
        print("first diff at",i,a,b)
        print("ctx1",d1[i-8:i+8])
        print("ctx2",d2[i-8:i+8])
        break
