# current index snapshot 955 bytes for 54 cells. Adding a learned-model block:
# one bitmap over 54 cells = 7 bytes + header. Well within 1715.
# But learning happens at query time, not ingest. Two options:
#  A) learn lazily on first query, persist chosen keys into index, include in snapshot
#  B) snapshot taken before any query has no model yet (current public tests snapshot after query in run())
# Check: in run(), snapshot() is called AFTER query(). So model is learned.
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus
import phishpipe
tr,te=make_corpus(7101,600,300)
# snapshot WITHOUT query (ingest only)
p=phishpipe.Pipeline();p.ingest(tr)
print("ingest-only snapshot bytes:",len(p.snapshot()))
p.query(te)
print("after-query snapshot bytes:",len(p.snapshot()),"(same - model not currently stored)")
