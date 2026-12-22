"""Interleave the same game state, archive each variant before shutdown and reload its exact bytes."""
import argparse
from itertools import permutations
from statistics import median
import time
import zipfile
import verify_ai as qa
from checkpoints import now,atomic,locate,read
from save_points import snapshot
from paired import extract,trial_path,public_state,digest,fingerprint,Expedition


def verify(folder,label,name):
    qa.OUT.mkdir(parents=True,exist_ok=False)
    path=folder/"save-benchmarks"/(qa.STAMP+"-pipe.json")
    path.parent.mkdir(exist_ok=True)
    profile="trial-savepipe-"+qa.STAMP
    extract(folder,label,profile)
    cases=("stock","batch","shared")
    orders=list(permutations(cases))
    copies={}
    rows=[]
    report=dict(when=now().isoformat(),version=fingerprint(),profile=profile,rows=rows,readback={},
                snapshot=read(trial_path(folder,profile)/"source.json"))
    root=qa.WORK/profile/"home/T-Engine/4.0/tome/save"/report["snapshot"]["character"]
    print(path,flush=True)
    with qa.engine(profile,name,True):
        a=Expedition(trial_path(folder,profile),qa.PORT)
        start=public_state(a)
        report["fields"]=len(start)
        report["start"]=digest(start)
        for idx,order in enumerate([cases]+orders):
            for mode in order:
                assert report["version"]==fingerprint()
                prev=(root/"game.teag").stat().st_mtime_ns
                before=time.perf_counter()
                result=qa.do("save",rev=a.state["rev"],saveProbe=mode)
                seconds=time.perf_counter()-before
                assert result["reason"]=="saved" and result["phase"]=="ready"
                assert (root/"game.teag").stat().st_mtime_ns!=prev
                a.m.state=a.m.observe(True)
                timing=a.state["saveTiming"]
                assert timing["mode"]==mode and timing["objects"]>0
                assert report["start"]==digest(public_state(a)) and not a.state["actions"]
                sizes={}
                for archive in (root/"game.teag",root.parent/"world.teaw"):
                    with zipfile.ZipFile(archive) as z:
                        assert z.testzip() is None and "main" in z.namelist()
                        sizes[archive.name]=[len(z.namelist()),sum(v.file_size for v in z.infolist()),archive.stat().st_size]
                rows.append(dict(round=idx,ms=round(seconds*1000,3),files=sizes,
                                 **{k:round(v,3) if isinstance(v,float) else v for k,v in timing.items()}))
                print(idx,mode,rows[-1]["ms"],[rows[-1][key] for key in ("queue","collect","encode","extraGC","write","objects")],flush=True)
                if idx==len(orders):
                    tag="pipe-"+mode+"-"+qa.STAMP
                    copies[mode]=tag
                    report["readback"][mode]=dict(copy=tag,signature=snapshot(folder,profile,tag)["signature"])
                atomic(path,report)
    qa.integrity(profile)
    report["medians"]={mode:{key:round(median(r[key] for r in rows if r["mode"]==mode and r["round"]),3)
        for key in ("ms","queue","collect","encode","extraGC","write","objects")} for mode in cases}
    for mode in cases:
        check="trial-read-"+mode+"-"+qa.STAMP
        extract(folder,copies[mode],check)
        with qa.engine(check,name,True):
            data=public_state(Expedition(trial_path(folder,check),qa.PORT))
            assert digest(data)==report["start"]
            report["readback"][mode].update(identical=True,profile=check)
        qa.integrity(check)
        atomic(path,report)
    print(report["medians"],flush=True)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("batch","save","name"):ap.add_argument(key)
    ap.add_argument("--port",type=int,default=17647)
    args=ap.parse_args()
    qa.PORT=args.port
    verify(locate(args.batch)[0],args.save,args.name)
