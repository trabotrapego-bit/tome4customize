"""Recompute candidate diagnostics from closed test copies only."""
import argparse
from ai import WORK
from checkpoints import atomic,locate,read
from seed_audit import history,first_delta


def call_sites(sample):
    rows=[[] for _ in sample["batches"]]
    path=WORK/sample["profile"]/"stderr.log"
    for line in path.read_text("utf8",errors="replace").splitlines():
        if not line.startswith("AI-RNG "):continue
        _,epoch,cursor,kind,*stack=line.split()
        i=int(epoch)-1
        # The trace can continue during idle display after a result was sent.
        if 0<=i<len(rows) and int(cursor)<sample["batches"][i]["draws"]:
            rows[i].append([int(cursor),kind,*stack])
    return rows


def audit(folder):
    reports=[]
    for category in ("vision","draws"):
        for path in sorted((folder/category).glob("*.json")):
            r=read(path)
            samples=r["samples"]
            report=dict(file=path.name,category=category,source=r["version"],binary=r["binary"],
                        snapshot=r["signature"],policy=r["policy"],limit=r["visionActions"],pairs=[])
            reports.append(report)
            if len(samples)%2:report["unpaired"]=samples[-1]["profile"]
            for i in range(0,len(samples)-1,2):
                x,y=sorted(samples[i:i+2],key=lambda v:v["arm"])
                assert (x["arm"],y["arm"])==("A","B") and x.get("ambient")==y.get("ambient")
                n=i//(4 if r.get("ambientPairs") or r.get("displayPairs") else 2)
                a,left=history(x,r["seed"],n)
                b,right=history(y,r["seed"],n)
                assert left[0]["seed"]==right[0]["seed"]
                pair=dict(seed=left[0]["seed"],ambient=x.get("ambient"),sample=[x["profile"],y["profile"]],
                          sharedDisplay=x.get("sharedDisplay"),
                          stops=[x["result"],y["result"]],actions=[x["actions"],y["actions"]],
                          outcomes=[len(a),len(b)],sameEvents=first_delta(a,b) is None,
                          publicMatch=x["public"]==y["public"],strict=left==right,
                          pickups=[x["pickups"],y["pickups"]],terrain=[x["known"],y["known"]],
                          wall=[x["wall"],y["wall"]],visionMs=[s.get("cost",{}).get("detail",{}).get("npcVision") for s in (x,y)],
                          draws=[[v["draws"] for v in side] for side in (left,right)])
                report["pairs"].append(pair)
                if category=="draws":
                    logs=[call_sites(s) for s in (x,y)]
                    pair["traceLimitPerBatch"]=512
                    pair["ambientChecks"]=[sum("/mod/class/GameState.lua:906" in line for batch in l for line in batch)
                                           for l in logs]
                    dif=[]
                    for j,(l,m) in enumerate(zip(*logs)):
                        k=first_delta(l,m)
                        if k is not None:
                            dif.append(dict(batch=j+1,call=k+1,sites=[v[k][:4] if k<len(v) else None for v in (l,m)]))
                    pair["firstSiteChanges"]=dif
            if r.get("ambientPairs") or r.get("displayPairs"):
                flag="ambient" if r.get("ambientPairs") else "sharedDisplay"
                for i in range(0,len(report["pairs"])-1,2):
                    x,y=report["pairs"][i:i+2]
                    assert x["seed"]==y["seed"] and x[flag]!=y[flag]
    atomic(folder/"probe-audit.json",reports)
    return reports


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch")
    for r in audit(locate(p.parse_args().batch)[0]):
        print(r["category"],r["file"],len(r["pairs"]),"partial" if r.get("unpaired") else "")
        for item in r["pairs"]:
            print(item["seed"],item["ambient"],item["actions"],item["sameEvents"],item["publicMatch"],
                  item["strict"],item.get("ambientChecks"),item["draws"])
