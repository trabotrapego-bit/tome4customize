"""Compare two diagnostic journals, showing context at the first mismatch.
Usage: compare_rng.py path/to/run-1/rng.tsv path/to/run-2/rng.tsv
The numeric journal ordinal is a Lua call ordinal, not the native SFMT word index.
"""
import argparse
from itertools import zip_longest
from pathlib import Path

p=argparse.ArgumentParser()
p.add_argument("control", type=Path)
p.add_argument("candidate",type=Path)
p.add_argument("--skip-display",action="store_true")
p.add_argument("--context",type=int,default=5)
a=p.parse_args()
def rows(path):
    result=[]
    for line in path.read_text().splitlines():
        fields=line.split("\t")
        if len(fields)<4 or fields[0] not in ("RNG","LOTTERY"):continue
        if a.skip_display and fields[2]=="display":continue
        fields[3] = "#" # ordinals are not semantic values
        result.append(fields)
    return result
x,y=rows(a.control),rows(a.candidate)
for n,(l,r) in enumerate(zip_longest(x,y)):
    if l!=r:
        print(f"first divergence event {n+1} / {len(x)} vs {len(y)}")
        for label,rows_ in (("control",x),("candidate",y)):
            print(label)
            for i in range(max(0,n-a.context),min(len(rows_),n+a.context+1)):
                print(">>" if i==n else "  ",i+1,"\t".join(rows_[i]))
        raise SystemExit(1)
print(f"all {len(x)} journal events equal")
