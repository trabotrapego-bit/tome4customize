"""Time the desktop panel stop path during real exploration in a trial copy."""
import argparse
import json
from statistics import median
import time
from urllib.request import Request,urlopen
import verify_ai as qa
from paired import Expedition,extract,trial_path,fingerprint,safe,digest,public_state
from checkpoints import atomic,locate


def panel(cmd,session,rev):
    data=json.dumps(dict(cmd=cmd,session=session,rev=rev)).encode()
    req=Request(f"http://127.0.0.1:{qa.PORT}/api/panel",data=data,
                headers={"X-AI-Panel":"1","Content-Type":"application/json"})
    with urlopen(req,timeout=4) as res:return json.load(res)


def check(root,save):
    profile="trial-pause-"+qa.STAMP
    extract(root,save,profile)
    trial=trial_path(root,profile)
    name=json.loads((trial/"source.json").read_text("utf8"))["character"]
    report=dict(profile=profile,save=save,version=fingerprint(),samples=[])
    dest=root/"performance"/("pause-"+qa.STAMP+".json")
    dest.parent.mkdir(exist_ok=True)
    with qa.engine(profile,name,True):
        a=Expedition(trial,qa.PORT)
        report["start"]=digest(public_state(a))
        a.prepare()
        start=time.monotonic()
        for i in range(10):
            if time.monotonic()-start>8:break
            state=qa.read("state")
            if state["phase"]!="ready" or not state["recording"]:break
            if i:resp=panel("resume",state["session"],state["rev"])
            else:resp=qa.ask("run",task="floor",rev=state["rev"],timeoutMs=1500,**a.policy["battle"])
            time.sleep(.032+.009*(i%4))
            active=qa.read("state")
            if active["phase"]!="running":
                report["stop"]=active["reason"]
                break
            t=time.perf_counter()
            ans=panel("pause",state["session"],resp["rev"])
            replied=time.perf_counter()
            settled=qa.ask("wait",rev=ans["rev"],timeout=2)
            end=time.perf_counter()
            assert settled["done"] and settled["phase"]=="ready" and settled["reason"]=="paused",settled
            time.sleep(.08)
            after=qa.ask("observe")
            assert after["actions"]==settled["actions"] and after["rev"]==ans["rev"]
            report["samples"].append(dict(ackMs=round((replied-t)*1000,3),settledMs=round((end-t)*1000,3),
                                          actions=settled["actions"],extraWhilePaused=after["actions"]-settled["actions"]))
            atomic(dest,report)
        if report["samples"]:
            times=[s["settledMs"] for s in report["samples"]]
            report.update(medianMs=median(times),maxMs=max(times))
        if len(report["samples"])==10:
            last=qa.read("state")
            req=panel("step",last["session"],last["rev"])
            step=qa.ask("wait",rev=req["rev"],timeout=2)
            report["step"]=step["actions"]-last["actions"]
            assert step["done"] and report["step"]==1,step
        atomic(dest,report)
        print(dest,report,flush=True)
    qa.integrity(profile)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("save")
    ap.add_argument("--port",type=int,default=17649)
    args=ap.parse_args()
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    check(locate(args.batch)[0],safe(args.save))
