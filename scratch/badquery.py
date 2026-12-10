import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, malformed_rows
import phishpipe
tr,te=make_corpus(5201,400,100)
p=phishpipe.Pipeline();p.ingest(tr)
clean_hits=p.query(te)
# interleave malformed rows among good ones in every position
mixed=[]
for i,r in enumerate(te):
    mixed.append(r)
    if i%3==0: mixed.append(malformed_rows(1)[0])
p2=phishpipe.Pipeline();p2.ingest(tr)
mixed_hits=p2.query(mixed)
print("good answered despite bad interleaving:",len(mixed_hits)==len(te))
same={h["iid"]:(h["flag"],h["score"]) for h in clean_hits}=={h["iid"]:(h["flag"],h["score"]) for h in mixed_hits}
print("good decisions unchanged by bad rows:",same)
print("queries_rejected:",p2.metrics()["queries_rejected"],"(expect",len(mixed)-len(te),")")
print("queries_answered:",p2.metrics()["queries_answered"],"(expect",len(te),")")
