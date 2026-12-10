import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, truth_of, quality
import phishpipe
tr,te=make_corpus(7101,600,300)
p=phishpipe.Pipeline();p.ingest(tr);hits_before=p.query(te)
blob=p.snapshot()
q=phishpipe.Pipeline().restore(blob)
hits_after=q.query(te)
fb={h["iid"]:h["flag"] for h in hits_before}
fa={h["iid"]:h["flag"] for h in hits_after}
print("decisions identical after restore:",fb==fa)
print("after-restore flagged count:",sum(fa.values()),"vs before:",sum(fb.values()))
