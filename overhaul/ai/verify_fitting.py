"""Check isolated same-save equipment projections against actual ToME sheet changes."""
import argparse
import json
from statistics import median
import time
import verify_ai as qa
from checkpoints import atomic,locate
from paired import Expedition,digest,extract,fingerprint,safe,trial_path
from save_points import verify


def check_compact(view):
    args=dict(rev=view["rev"],recycleReplaced=False,compact=True)
    reduced=qa.ask("simulate",**args)
    alerts=qa.ask("simulate",**args,overweightOnly=True)
    assert alerts["checked"]==len(view["items"])
    assert [o["ref"] for o in alerts["items"]]==[o["ref"] for o in reduced["items"] if o.get("overBy")]
    for o,c in zip(view["items"],reduced["items"],strict=True):
        changes={k:[reduced["before"][k],y] for k,y in c.get("after",{}).items()}
        common=reduced.get("shared",{}).get(c["slot"],{})
        changes.update(common.get("changes",{}))
        assert c.get("replaces",common.get("replaces"))==o["replaces"]
        changes.update(c.get("changes",{}))
        assert o["changes"]==changes and o["ref"]==c["ref"] and o.get("position")==c.get("position")
        f=o["forecast"]
        assert c["load"]==[f["load"],f["maxLoad"]] and c.get("overBy",0)==f["overBy"]
        assert c.get("keep",c["load"][0])==f["keep"] and c.get("retire")==f["retire"]
    return [len(json.dumps(d,ensure_ascii=False,separators=(",",":")).encode()) for d in (view,reduced,alerts)]


def measure(save,attribute,index):
    source=verify(root/"saves"/(safe(save)+".zip"))
    name=source["character"]
    profile=f"trial-fitting{index}-{qa.STAMP}"
    extract(root,save,profile)
    with qa.engine(profile,name,True):
        b=qa.ask("growth-state",fit="sheet")
        assert b["phase"]=="ready" and not b["unsafe"] and b.get("sheet")
        times=[]
        for i in range(8):
            begin=time.perf_counter()
            view=qa.ask("simulate",rev=b["rev"],recycleReplaced=False)
            times.append(round((time.perf_counter()-begin)*1000,3))
            assert view["spentActions"]==0 and view["rev"]==b["rev"]
            if i:assert digest(view)==initial
            else:initial=digest(view)
        items=view["items"]
        sizes=check_compact(view)
        multi=[o for o in items if "position" in o]
        print("bytes",sizes,"multi",[(o["slot"],o["ref"],o["position"],o["replace"]) for o in multi],flush=True)
        assert items and all(not o.get("partial") for o in items)
        assert all(not any(z in k for z in ("self.","__","inven.","uid.")) for o in items for k in o["changes"])
        assert digest(b)==digest(qa.ask("growth-state",fit="sheet"))
        review=qa.ask("growth",full=True,rev=b["rev"])
        def apply(o):
            return qa.ask("growth",op="apply",rev=b["rev"],ticket=review["ticket"],wear=[o["ref"]],recycleReplaced=False)
        blocked=[]
        for o in items:
            if "ammunition" in o.get("conditional",[]):
                assert o["changes"].get("launcherReady",[0,0])[1]==0
                assert o["changes"].get("weaponDamage",[0,0])[1]==0
            if o["forecast"]["overBy"] and "position" not in o:
                stop=apply(o)
                assert stop.get("stop")=="predicted-overload" and stop["overload"]==o
                assert not stop["spentActions"] and digest(b)==digest(qa.ask("growth-state",fit="sheet"))
                blocked.append(o["name"])
        def change(o):
            a,z=o["changes"][attribute]
            return abs(z-a)
        if attribute=="multi":
            match=next(o for o in multi if not o["forecast"]["overBy"] and (o["position"]==1 or not o["replace"]))
        else:
            match=max((o for o in items if attribute in o["changes"] and not o["forecast"]["overBy"] and "position" not in o),key=change)
        assert qa.ask("simulate",ref=match["ref"],rev=b["rev"],recycleReplaced=False)["items"]==[o for o in items if o["ref"]==match["ref"]]
        if attribute=="multi" and match["replace"]:
            new=next(x for x in b["player"]["gear"] if x.get("ref")==match["ref"])
            a=Expedition(trial_path(root,profile),qa.PORT)
            a.act("wear",index=new["index"],expect=new["name"])
        else:
            receipt=apply(match)
        after=qa.ask("growth-state",fit="sheet")
        if attribute=="multi":
            actual=after["player"]
            assert any(o["worn"] and o["ref"]==match["ref"] and o["index"]==match["position"] for o in actual["gear"])
            if match["replace"]:
                receipt=dict(worn=[dict(match,actual=[actual["load"],actual["maxLoad"]])],spentActions=after["actions"]-b["actions"])
        worn,=receipt["worn"]
        expected=match["forecast"]
        assert worn["actual"]==[expected["load"],expected["maxLoad"]] and not worn.get("deviations"),worn
        assert worn["changes"]==match["changes"] and not worn.get("recycled")
        assert any(o["worn"] and o["ref"]==match["ref"] for o in after["player"]["gear"])
        diff={k:[round(b["sheet"].get(k,0),4),round(after["sheet"].get(k,0),4)]
              for k in b["sheet"].keys()|after["sheet"].keys()
              if abs(b["sheet"].get(k,0)-after["sheet"].get(k,0))>.0001}
        assert all(match["changes"].get(k)==v for k,v in diff.items()),(match,diff)
        for invalid in [dict(rev=b["rev"]),dict(ref=-1),dict(op="apply"),dict(compact=1),dict(overweightOnly="no")]:
            try:qa.ask("simulate",**invalid)
            except RuntimeError:pass
            else:raise AssertionError(invalid)
        assert digest(after)==digest(qa.ask("growth-state",fit="sheet"))
        result=dict(save=save,signature=source["signature"],profile=profile,hero=b["player"]["descriptor"]["subclass"],
                    candidates=len(items),multi=multi,bytes=sizes,measurementsMs=times,medianMs=round(median(times),3),readOnly=True,
                    intercepted=blocked,attribute=attribute,worn=worn,actualChanges=diff,actions=receipt["spentActions"],
                    stop=receipt.get("stop"))
    qa.integrity(profile)
    return result


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--case",nargs=2,action="append",metavar=("SAVE","ATTRIBUTE"),required=True)
    parser.add_argument("--port",type=int,default=17649)
    args=parser.parse_args()
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():parser.error("Port in use")
    qa.OUT.mkdir(parents=True)
    root,_=locate(args.batch)
    target=root/"equipment"/("fitting-"+qa.STAMP+".json")
    target.parent.mkdir(exist_ok=True)
    report=dict(version=fingerprint(),samples=[])
    print(target,flush=True)
    for i,(save,attribute) in enumerate(args.case):
        result=measure(save,attribute,i)
        assert fingerprint()==report["version"]
        report["samples"].append(result)
        atomic(target,report)
        print(result["hero"],result["candidates"],result["medianMs"],result["worn"]["actual"],
              len(result["actualChanges"]),len(result["intercepted"]),result["stop"],flush=True)
    print("PASS",len(report["samples"]))
