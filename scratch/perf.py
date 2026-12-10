import sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, truth_of
import phishpipe
for rows,q in ((1200,600),(12000,6000),(24000,12000)):
    tr,te=make_corpus(7101,rows,q)
    t0=time.perf_counter()
    out=phishpipe.run(tr,te,truth_of(te))
    dt=time.perf_counter()-t0
    print("rows=%-6d q=%-6d time=%.2fs bytes=%d" %(rows,q,dt,len(out["snapshot"])))
