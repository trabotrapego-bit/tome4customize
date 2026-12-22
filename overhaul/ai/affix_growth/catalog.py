"""Export the in-engine definitions and the independent single/pair sweep."""
import argparse
from collections import Counter, defaultdict
import gzip
from pathlib import Path
from forecast import DEST, read, write


def pool(path):
    return Path(path).stem


def export(rows):
    names, defs, cases, groups = {}, [], [], {}
    for row in rows:
        kind = row[0]
        if kind=="stage":
            groups[row[1]] = [row[2],row[3]]
        if kind not in ("power","ego","addon"):
            continue
        _,path,num,name,position,rarity,low,high,greater,unique,points,source,keywords,themes,w,c,extra=row
        group = pool(path)
        active = int(bool(rarity and low))
        defs.append([kind,group,num,name.strip(),position,active,greater,rarity,low,high,unique,points,
                     source,keywords,themes,w,c,extra,path])
        if kind=="ego":
            names[group,num]=name
    counts = defaultdict(Counter)
    for kind,group,num,name,pos,active,greater,*other in defs:
        if kind=="ego":
            counts[group][pos if active else "inactive"]+=1
            counts[group]["greater"]+=int(greater)*active
    for r in rows:
        if r[0] not in ("blocked","example"):
            continue
        group,i,j = r[1].split("/")
        single = j=="0"
        result = "single" if single else "pair"
        a,b = names[group,i],names.get((group,j),"")
        if r[0]=="blocked":
            result = r[2]
            assert result=="arcane/antimagic" and not single
            item = [groups[group][0],"","","","",""]
        else:
            item = r[2:]
            rolled = item[2].split("|")
            assert a in rolled and (single or b in rolled), (r,a,b)
        cases.append([group,i,j,a.strip(),b.strip(),result,*item])
        counts[group][result]+=1
    summary = []
    for group,(base,mode) in groups.items():
        n=counts[group]
        assert n["prefix"]+n["suffix"]==n["single"]
        assert n["pair"]+n["arcane/antimagic"]==(n["prefix"]*n["suffix"] if mode=="pair" else 0)
        summary.append([group,base,mode,*[n[k] for k in
                        ("inactive","prefix","suffix","greater","single","pair","arcane/antimagic")]])
    write("catalog.csv","kind pool id name position eligible greater rarity low high unique points power_source keywords themes wielder combat dynamic path".split(),defs)
    write("pairs.csv","pool i j first second result base name applied antimagic damtype mods".split(),cases)
    write("pools.csv","pool base rule inactive prefix suffix greater single pair conflict".split(),summary)
    print(Counter((d[0],d[5]) for d in defs),Counter(c[5]for c in cases))


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--capture",type=Path)
    args=p.parse_args()
    source=DEST/"examples.tsv.gz"
    if args.capture:
        data=args.capture.read_bytes()
        assert data.endswith(b"DONE\n")
        source.write_bytes(gzip.compress(data,mtime=0))
    export(read(source))
