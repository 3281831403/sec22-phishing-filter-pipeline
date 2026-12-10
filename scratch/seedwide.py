import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
from corpus import make_corpus, quality, truth_of
import phishpipe
configs = [
    ("small n3 .839",600,300,0.03,0.3,0.839),
    ("large n3 .862",1200,600,0.03,0.3,0.862),
    ("lownoise .893",600,300,0.01,0.3,0.893),
    ("noisy .785",600,300,0.05,0.3,0.785),
    ("dirty1 .839",600,300,0.03,1.0,0.839),
    ("dirty0 .839",600,300,0.03,0.0,0.839),
]
for label,rows,q,noise,dirty,floor in configs:
    vals=[]
    for seed in range(1000,1060):
        tr,te=make_corpus(seed,rows,q,noise=noise,dirty=dirty)
        out=phishpipe.run(tr,te,truth_of(te))
        vals.append(quality(out["decisions"],truth_of(te))[2])
    vals.sort()
    print("%-16s min=%.4f p10=%.4f med=%.4f floor=%.3f margin=%.4f fails=%d"
          %(label,vals[0],vals[6],vals[30],floor,vals[0]-floor,sum(v<floor for v in vals)))
