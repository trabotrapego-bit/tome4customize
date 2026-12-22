"""Paired control latency and pause tests on a quiet, disposable game."""
import argparse
from statistics import median
import shutil
from time import perf_counter,sleep
from ai import WORK
from mission import Mission
import verify_ai as qa


def run(source,name):
    profile=f"fixture-{qa.STAMP}-io"
    shutil.copytree(WORK/source/"home",WORK/profile/"home")
    (WORK/profile/".disposable").touch()
    with qa.engine(profile,name,True):
        m=Mission(qa.PORT)
        def verify():
            r=qa.ask("observe",map=True)
            for k in ("phase","reason","rev","zone","depth","actions","turn","visible","map"):
                assert r[k]==m.state[k],k
            for k in ("name","x","y","hp","level"):
                assert r["player"][k]==m.state["player"][k],k
        verify()
        assert not m.state["visible"]
        base=m.state["actions"]
        samples={"original":[],"perform":[]}
        for i in range(50):
            for kind in (["original","perform"] if i%2==0 else ["perform","original"]):
                rev=m.state["rev"]
                t=perf_counter()
                if kind=="original":
                    qa.do("act",verb="wait",rev=rev)
                    m.state=m.observe()
                else:m.act("wait")
                samples[kind].append((perf_counter()-t)*1000)
                assert m.state["phase"]=="ready" and m.state["rev"]>rev
                verify()
        assert m.state["actions"]-base==100
        try:qa.ask("perform",rev=rev,order=dict(cmd="act",verb="wait"))
        except RuntimeError as e:assert "stale" in str(e)
        else:raise AssertionError("Accepted repeated order")
        verify()
        qa.do("show",value=True)
        assert qa.read("state")["show"]
        qa.do("show",value=False)
        old=qa.read("state")
        assert not old["show"]
        partial=qa.read("state?since="+old["snapshot"])
        assert partial.get("unchanged") or partial["snapshot"]!=old["snapshot"]
        pauses={}
        for ms,n in ((1,32),(2,64),(4,128),(6,192)):
            readings=[]
            for _ in range(5):
                qa.ask("run",task="wait",sliceMs=ms,burst=n,limit=4000,timeoutMs=8500,stopEnemy=True)
                sleep(.04)
                start=perf_counter()
                s=qa.do("pause")
                readings.append(round((perf_counter()-start)*1000,3))
                assert s["phase"]=="ready" and s["reason"]=="paused"
            pauses[f"{ms}/{n}"]=readings
        new=qa.read("state?since="+old["snapshot"])
        assert not new.get("unchanged") and new["actions"]>old["actions"]
        assert new["recording"] and not new["fault"]
        qa.save_report("commands",dict(profile=profile,medianMs={k:round(median(v),4) for k,v in samples.items()},
            callsPerAction=[3,1],verified=100,staleRejected=True,pauseMs=pauses,
            p90Ms={k:round(sorted(v)[44],4) for k,v in samples.items()},
            maximumPauseMs=max(max(v) for v in pauses.values())))
    qa.integrity(profile)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port",type=int,default=17648)
    qa.PORT=ap.parse_args().port
    if (WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    print(qa.OUT,flush=True)
    run("qa","Sprint")
