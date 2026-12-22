"""Offline-only audit of closed paired experiments. Never used by the controller."""
import argparse
from collections import defaultdict
from contextlib import closing
import json
import sqlite3
from ai import WORK,valid_name
from checkpoints import HERE,atomic,locate,read
from paired import digest

from sync_guard import KINDS,normalize


def settlement(profile,seed,required):
    path=WORK/valid_name(profile)/"battle.sqlite3"
    with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()==("ok",),profile
        # The user may resume a kept profile after this experiment closes.
        session,n,fault,closed=db.execute("SELECT session,events,fault,closed FROM sessions ORDER BY rowid LIMIT 1").fetchone()
        rows=db.execute("SELECT seq,kind,data FROM events WHERE session=? ORDER BY seq",(session,)).fetchall()
        assert closed and n==len(rows) and not fault,profile
    sample=dict(profile=profile,draws=None,orders=[],damage=[],skills=[])
    events=[]
    started=False
    selected=False
    for i,(seq,kind,raw) in enumerate(rows,1):
        assert seq==i,profile
        if kind=="sync-seed":
            selected=json.loads(raw)["seed"]==seed
            if selected:
                assert not started,profile
                started=True
        if not selected:continue
        if kind=="sync-result":
            sample["draws"]=json.loads(raw)["draws"]
            selected=False
        if kind not in KINDS or not selected:continue
        data=normalize(json.loads(raw))
        events.append([kind,data])
        if kind=="skill":
            sample["skills"].append([data.get("name"),data.get("skill")])
            if data.get("unit")=="player":sample.setdefault("playerSkills",[]).append(data.get("skill"))
        if kind=="damage":sample["damage"].append({k:data[k] for k in ("name","source","skill","crit","raw","shield","loss") if k in data})
        if kind=="order":sample["orders"].append(data)
    if required!=started:raise ValueError("Unexpected seeded command count in "+profile)
    sample["events"]=len(events)
    sample["settlement"]=digest(events)
    return sample


def decisions(folder):
    for path in sorted((folder/"lookahead").glob("*.json")):
        r=read(path)
        if r["status"] in ("testing","fault"):continue
        if "decisions" not in r:yield path.stem,r
        else:
            for d in r["decisions"]:
                if d["status"]=="testing":continue
                yield path.stem+"-"+str(d["index"]),dict(r,**d,totalSeconds=d["wallSeconds"])


def audit(folder):
    groups=defaultdict(list)
    reports=[]
    for label,r in decisions(folder):
        result=dict(id=label,status=r["status"],version=r["version"],seed=r["seed"],seconds=r["totalSeconds"],probes=[])
        for i,v in enumerate(r["attempts"]):
            if "end" not in v:continue
            s=settlement(v["profile"],r["seed"],True)
            s.update(hp=v["end"]["hp"],reject=v.get("rejected"),index=i)
            result["probes"].append(s)
            start=(r["version"],r["controller"],r["signature"],r["seed"],r["start"]["key"],digest(v["order"]))
            groups[start].append(s)
        result["lead"]=lead=settlement(r["lead"],r["seed"],"committing" in r)
        if "committing" in r:
            predicted=next(v for v in result["probes"] if v["index"]==r["committing"])
            order=r["attempts"][r["committing"]].get("order",{})
            if order.get("verb")=="skill":
                result["confirmedCast"]=all(order.get("skill") in s.get("playerSkills",[]) for s in (lead,predicted))
            result["sameSettlement"]=predicted["settlement"]==lead["settlement"]
            result["sameSkills"]=predicted["skills"]==lead["skills"]
            result["sameDamage"]=predicted["damage"]==lead["damage"]
            result["sameDraws"]=predicted["draws"]==lead["draws"] if lead["draws"] is not None else None
        elif r["status"]=="exhausted":
            assert r["unchanged"] and not lead["events"]
        reports.append(result)
    sets=[dict(version=v,controller=ctl,signature=s,seed=n,initial=state,order=order,n=len(vals),
               resultVariants=len({r["settlement"] for r in vals}),hp=[r["hp"] for r in vals],
               draws=[r["draws"] for r in vals],profiles=[r["profile"] for r in vals])
          for (v,ctl,s,n,state,order),vals in groups.items()]
    return dict(reports=reports,groups=sets)


def desktop(folder,a):
    audits={v["id"]:v for v in a["reports"]}
    runs=[]
    for path in sorted((folder/"lookahead").glob("*.json"),reverse=True):
        rec=read(path)
        if rec.get("status")=="testing":continue
        steps=rec.get("decisions",[rec])
        for i,step in enumerate(steps):
            label=path.stem+("-"+str(i) if "decisions" in rec else "")
            step["audit"]=audits.get(label)
        runs.append(dict(id=path.stem,source=rec["source"],version=rec["version"][:10],
                         status=rec["status"],seconds=rec.get("totalSeconds"),keep=rec["keep"],
                         steps=steps,error=rec.get("error")))
    if not runs:return
    page=(HERE/"web"/"branches.html").read_text("utf8")
    data=json.dumps(runs,ensure_ascii=False,separators=(",",":")).replace("<","\\u003c")
    atomic(folder/"BRANCHES.html",page.replace("__BRANCHES__",data))


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    folder,_=locate(ap.parse_args().batch)
    a=audit(folder)
    atomic(folder/"branch-audit.json",a)
    desktop(folder,a)
    for v in a["reports"]:
        print(v["id"],v["status"],v.get("sameSettlement"),v.get("sameDamage"),v.get("sameSkills"),v.get("sameDraws"))
    for v in a["groups"]:
        print(v["version"][:10],v["n"],v["resultVariants"],[round(x,2) for x in v["hp"]],v["draws"])
