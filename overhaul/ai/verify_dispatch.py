"""A/B one identical route on an external client and on the host's local campaign worker."""
import argparse
import contextlib
import io
import json
import sqlite3
import time
from statistics import median
from types import SimpleNamespace
import verify_ai as qa
from checkpoints import now,locate,read,atomic
from paired import extract,trial_path,public_state,fingerprint,digest,clock_ms
from voyage import start_or_resume,Expedition


def trial(folder,spec,onhost):
    idx=len(spec["results"])
    tag=f"trial-dispatch{idx:02d}-{qa.STAMP}"
    extract(folder,spec["save"],tag)
    with qa.engine(tag,spec["name"],True):
        root=trial_path(folder,tag)
        a=Expedition(root,qa.PORT)
        state=public_state(a)
        assert digest(spec.setdefault("start",state))==digest(state)
        assert fingerprint()==spec["version"]
        rev=a.state["rev"]
        polls=0
        start=time.perf_counter()
        sent=clock_ms()
        if onhost:
            response=qa.ask("campaign",op="start",rev=rev,session=a.session,mode="clear",destinations=[])
            while response["running"]:
                time.sleep(.015)
                response=qa.ask("campaign",op="status")
                polls+=1
            wall=time.perf_counter()-start
            assert response["replay"] and not response.get("error"),response
            paths=list((qa.WORK/tag/"expeditions").glob("*/campaign/voyages/"+response["id"]+".json"))
            assert len(paths)==1
            run=read(paths[0],{})
        else:
            args=SimpleNamespace(id="external",port=qa.PORT,sent=sent,to=[],direction=[0,0],end_world=False,
                arrival_only=False,arrive={},orders=[],withdraw=None,hold=False,leave=None,expected_rev=rev)
            with contextlib.redirect_stdout(io.StringIO()):run=start_or_resume(root,args,clock_ms())
            wall=time.perf_counter()-start
        assert run["calls"][0]["build"]==spec["version"]==fingerprint()
        assert not run["waits"]
        areas=run["segments"]
        end=run["last"]
        done=run["result"]=="complete" and end["reason"]=="saved" and all(v.get("first") for v in areas)
    qa.integrity(tag)
    with contextlib.closing(sqlite3.connect((qa.WORK/tag/"battle.sqlite3").as_uri()+"?mode=ro",uri=True)) as con:
        kills=[json.loads(v[0]) for v in con.execute("select data from events where kind='death'")]
        pickups=con.execute("select count(*) from events where kind='pickup'").fetchone()[0]
    result=dict(profile=tag,local=onhost,completed=done,reason=run["result"],polls=polls,wall=round(wall,6),
        internal=run["wall"],gameBatch=run["gameBatch"],calls=run["calls"][0]["requests"],
        actions=end["actions"],pickups=pickups,areas=areas,known=[v.get("known") for v in areas],deaths=run["deaths"],
        kills=len(kills),bosses=[v["name"] for v in kills if v.get("rank",1)>=4])
    print(now(),idx,onhost,result["reason"],result["wall"],result["known"],pickups,result["kills"],result["bosses"],flush=True)
    return result


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    for key in ("batch","save","name"):ap.add_argument(key)
    ap.add_argument("--pairs",type=int,default=3)
    ap.add_argument("--port",type=int,default=17647)
    ap.add_argument("--resume",help="Append to an identical dispatch trial by stem")
    args=ap.parse_args()
    folder,_=locate(args.batch)
    qa.PORT=args.port
    qa.OUT.mkdir(parents=True)
    spec=dict(when=now().isoformat(),version=fingerprint(),save=args.save,name=args.name,results=[])
    out=folder/"dispatch"/(qa.STAMP+".json")
    if args.resume:
        from paired import safe
        out=out.with_name(safe(args.resume)+".json")
        previous=read(out,{})
        assert all(previous[k]==spec[k] for k in ("version","save","name"))
        spec=previous
    out.parent.mkdir(exist_ok=True)
    print(out,flush=True)
    for i in range(args.pairs):
        for offset,onhost in enumerate((bool(i%2),not i%2)):
            if 2*i+offset<len(spec["results"]):
                assert spec["results"][2*i+offset]["local"]==onhost
                continue
            result=trial(folder,spec,onhost)
            spec["results"].append(result)
            atomic(out,spec)
            if result["reason"] in ("time-limit","fault") or result["deaths"]:return
    for local in (False,True):
        rows=[r for r in spec["results"] if r["local"]==local]
        print("Host" if local else "HTTP","Complete",sum(r["completed"] for r in rows),"/",len(rows))
        if any(not r["completed"] for r in spec["results"]):continue
        print("Host" if local else "HTTP",{k:round(median(r[k] for r in rows),4) for k in ("wall","internal","gameBatch","actions","pickups")})


if __name__=="__main__":main()
