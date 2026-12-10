import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"src")); sys.path.insert(0, str(ROOT/"tests"))
sys.path.insert(0, str(ROOT/"scratch"))
from wilson import ev
# margin sweep at the exact floors named in the spec, many seeds
print("=== exact-floor configs, 60 seeds each ===")
configs = [
    ("small 600/300 n3 floor .839", 600,300,0.03,0.839,None),
    ("large 1200/600 n3 floor .862", 1200,600,0.03,0.862,None),
    ("low-noise n1 floor .893", 600,300,0.01,0.893,None),
    ("noisy n5 floor .785", 600,300,0.05,0.785,None),
]
for label,rows,q,noise,floor,focus in configs:
    vals=[]
    for seed in range(3000,3060):
        f1,*_=ev(seed,rows,q,noise=noise)
        vals.append(f1)
    vals.sort()
    print("  %-32s min=%.4f p10=%.4f median=%.4f floor=%.3f margin_min=%.4f fails=%d"
          %(label, vals[0], vals[6], vals[30], floor, vals[0]-floor, sum(1 for v in vals if v<floor)))
# small training sets (robustness of wrapper when data is thin)
print("=== thin training ===")
for rows in (60,120,240,300):
    vals=[]
    for seed in range(3000,3030):
        f1,*_=ev(seed,rows,100,noise=0.03)
        vals.append(f1)
    vals.sort()
    print("  rows=%-4d min=%.4f median=%.4f"%(rows,vals[0],vals[15]))
# dirty sweep
print("=== dirty sweep ===")
for dirty in (0.0,0.3,0.6,1.0):
    vals=[]
    for seed in range(3000,3030):
        f1,*_=ev(seed,600,300,noise=0.03,dirty=dirty)
        vals.append(f1)
    vals.sort()
    print("  dirty=%.1f min=%.4f median=%.4f"%(dirty,vals[0],vals[15]))
