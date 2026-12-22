"""Test archive latency and readback on separate copies of one approved save."""
import argparse
from statistics import median
import hashlib
import json
import os
import time
import zipfile
import verify_ai as qa
from build_ai import CANDIDATE
from checkpoints import atomic,locate,now
from paired import extract,public_state,trial_path
from expedition import Expedition

def grade(folder,label,level,n,baseline):
    profile=f"trial-save{level}-{qa.STAMP}"
    extract(folder,label,profile)
    name=json.loads((trial_path(folder,profile)/"source.json").read_text("utf8"))["character"]
    os.environ["TOME_AI_SAVE_LEVEL"]=str(level)
    os.environ["TOME_AI_PROFILE_BUILD"]="1"
    stamp=time.perf_counter()
    rows=[]
    with qa.engine(profile,baseline["name"],True) as initial:
        cold=time.perf_counter()-stamp
        a=Expedition(trial_path(folder,profile),qa.PORT)
        path=qa.WORK/profile/"home/T-Engine/4.0/tome/save"/name/"game.teag"
        def verify():
            v=json.loads(json.dumps(public_state(a)))
            assert v==baseline,[k for k in v if v[k]!=baseline[k]]
        verify()
        for i in range(n+1):
            prev=path.stat().st_mtime_ns
            start=time.perf_counter()
            r=qa.do("save",rev=a.state["rev"])
            elapsed=time.perf_counter()-start
            assert r["reason"]=="saved" and r["phase"]=="ready" and not r.get("fault")
            assert prev!=path.stat().st_mtime_ns
            a.m.state=a.m.observe()
            assert a.state["turn"]==initial["turn"] and a.state["actions"]==initial["actions"]
            with zipfile.ZipFile(path) as z:
                assert z.testzip() is None
                count=len(z.namelist())
                raw=sum(f.file_size for f in z.infolist())
                method=sorted({f.compress_type for f in z.infolist()})
            rows.append(dict(seconds=round(elapsed,6),bytes=path.stat().st_size,raw=raw,
                             method=method,entries=count,warmup=i==0))
        verify()
    with qa.engine(profile,baseline["name"],True):
        a=Expedition(trial_path(folder,profile),qa.PORT)
        verify()
    qa.integrity(profile)
    times=[x["seconds"] for x in rows[1:]]
    result=dict(profile=profile,level=level,median=median(times),worst=max(times),min=min(times),cold=cold,
                bytes=median(r["bytes"] for r in rows[1:]),fields=len(baseline),readback=True,samples=rows)
    print(now(),profile,result["median"],result["bytes"],result["fields"],flush=True)
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch")
    p.add_argument("snapshot")
    p.add_argument("--n",type=int,default=7)
    p.add_argument("--levels",type=int,choices=(0,1,4),nargs="+",default=[4,1,0])
    args=p.parse_args()
    folder,_=locate(args.batch)
    qa.OUT.mkdir(parents=True,exist_ok=False)
    qa.PORT=17647
    output=folder/"save-benchmarks"/(qa.STAMP+".json")
    output.parent.mkdir(exist_ok=True)
    expected=json.loads((folder/"campaign"/"restore-check.json").read_text("utf8"))
    with zipfile.ZipFile(folder/"saves"/(args.snapshot+".zip")) as z:
        sig=json.loads(z.read("manifest.json"))["signature"]
    assert expected["identical"] and sig==expected["copied"]["signature"]
    data=dict(entrance=sig,exe=hashlib.sha256(CANDIDATE.read_bytes()).hexdigest(),when=now().isoformat(),tests=[],
              offline=True,host=hashlib.sha256((qa.HERE/"ai.py").read_bytes()).hexdigest())
    print(output,flush=True)
    for level in args.levels:
        data["tests"].append(grade(folder,args.snapshot,level,args.n,expected["restored"]))
        atomic(output,data)
