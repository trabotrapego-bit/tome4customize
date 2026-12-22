"""Time complete, monitored Archer sweeps on fresh copies of real saves."""
import argparse
from contextlib import closing
import json
import shutil
import sqlite3
import threading
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError

import verify_ai as qa
from ai import WORK
from mission import Mission

CASES={"entry":"firstmap","hidden":"transition","boss":"bill","ruins":"kor"}


def enter_hidden(m):
    assert (m.state["zone"],m.state["depth"])==("trollmire",3)
    s=m.act("stairs")
    if s.get("dialog",{}).get("title")=="Danger...":
        button=next(b for b in s["dialog"]["buttons"] if b["text"]=="Yes")
        s=m.act("button",index=button["index"])
    assert s["phase"]=="ready" and (s["zone"],s["depth"])==("trollmire",4),m.info()


def enter_ruins(m):
    # Explicit choices confined to the disposable scenario. A generated level
    # may start with an escort offer. No changes to the live user's policy.
    assert m.state["zone"]=="wilderness"
    s=m.act("stairs")
    assert (s["zone"],s["depth"])==("ruins-kor-pul",1)
    if s.get("dialog",{}).get("kind")=="mod.dialogs.QuestPopup":
        s=m.act("key",key="EXIT")
    d=s.get("dialog",{})
    if d.get("kind")=="mod.dialogs.Chat":
        for choice in d.get("choices",[]):
            if choice["text"].endswith(") Go away; I do not care for the weak."):
                m.act("choose",index=choice["index"])
                break


def check_controls(m):
    initial=m.state["actions"]
    assert qa.do("run",task="fight",boss=False)["reason"]=="boss"
    assert qa.do("run",task="fight",stopEnemy=True)["reason"]=="enemy"
    try:
        qa.ask("run",task="fight",bossPlan={"name":"test","subclass":"Archer",
           "rules":[{"label":"test","skill":"T_SHOOT","when":{"unknown":1}}]})
    except RuntimeError as exc:
        assert "condition" in str(exc),exc
    else:
        raise AssertionError("Accepted invalid rule")
    assert qa.ask("observe")["actions"]==initial
    # Exercise the same endpoints as the panel in this disposable profile.
    def submit(info,op,plans):
        payload=dict(cmd="tactics",op=op,plans=plans,
                     **{k:info[k] for k in ("session","subclass","version")})
        req=Request(f"http://127.0.0.1:{qa.PORT}/api/panel",data=json.dumps(payload).encode(),
                    headers={"X-AI-Panel":"1","Content-Type":"application/json"})
        with urlopen(req,timeout=5) as res:return json.load(res)
    original=qa.read("tactics")
    custom={"plan":{"subclass":"Archer","name":"Check","rules":[
        {"label":"nested","skill":"@stop","when":{"all":[{"boss":True,"minRank":4},
         {"any":[{"known":"T_SHOOT"},{"foes":99}]},{"not":{"maxRange":0}},
         {"resource":{"stamina":{"min":0,"maxPct":1}},"resist":{"PHYSICAL":{"min":-100,"max":100}}}]}},
        {"label":"missed","skill":"@stop"}]}}
    assert submit(original,"check",custom)["valid"] and qa.read("tactics")==original
    saved=submit(original,"save",custom)
    assert saved["plans"]==custom
    try:submit(original,"save",custom)
    except HTTPError as exc:assert exc.code==409
    else:raise AssertionError("Stale tactic overwritten")
    paused=qa.do("run",task="fight",timeoutMs=10000)
    assert paused["reason"]=="policy-stop" and paused["boss"]["label"]=="nested" and paused["actions"]==initial,paused
    assert submit(saved,"reset",{})["plans"]==original["plans"]


def sample(case,i):
    profile=f"fixture-{qa.STAMP}-c{case[0]}{i}"
    shutil.copytree(WORK/CASES[case],WORK/profile/"home")
    (WORK/profile/".disposable").touch()
    launch=time.perf_counter()
    with qa.engine(profile,"Voyager",True) as initial:
        loaded=time.perf_counter()
        panel=qa.read("state")
        assert initial["phase"]=="ready" and panel["recording"] and not panel["show"]
        if case=="hidden":enter_hidden(Mission(qa.PORT))
        if case=="ruins":enter_ruins(Mission(qa.PORT))
        if case=="boss":check_controls(Mission(qa.PORT))
        expired=threading.Event()
        def pause():
            expired.set()
            qa.ask("pause",timeout=3)
        timer=threading.Timer(10,pause)
        start=time.perf_counter()
        timer.start()
        try:
            m=Mission(qa.PORT)
            if case=="ruins":
                m.policy["battle"]["deferVaults"]=True
                m.policy["floors"]["ruins-kor-pul:1"]={"Glowing Chest":"Leave"}
            before=m.state
            left=10-(time.perf_counter()-start)
            if left>0 and not expired.is_set():
                if case=="boss":m.do("run",task="fight",timeoutMs=max(1,int(1000*left)))
                else:m.clear(1,True,left)
            elapsed=time.perf_counter()-start
        finally:
            timer.cancel()
            timer.join()
        s=m.state
        timeout=expired.is_set() or elapsed>=10 or s["reason"]=="time-limit"
        if timeout:
            s["reason"]="time-limit"
            (qa.OUT/"timeout.json").write_text(json.dumps(m.info(),ensure_ascii=False,indent=2),"utf8")
        finished=(not timeout and s["phase"]=="ready" and s["reason"]==("clear" if case=="boss" else "floor-clear")
                  and not s.get("dialog") and s["player"]["hp"]>0 and not any(v["hostile"] for v in s["visible"]))
        if case!="boss":
            if not timeout:assert bool(m.floors)==finished
            assert (s["zone"],s["depth"])==(before["zone"],before["depth"])
        row=dict(profile=profile,case=case,loadSeconds=round(loaded-launch,3),setupSeconds=round(start-loaded,3),
                 seconds=round(elapsed,4),actions=s["actions"]-before["actions"],reason=s["reason"],
                 zone=s["zone"],depth=s["depth"],known=[before["map"]["known"],s["map"]["known"]],
                 complete=finished,under10s=finished and elapsed<10)
        if not finished:row["interruption"]=m.info()
        if case=="ruins":row["points"]=m.points()
    # Only inspect private telemetry after the game is closed.
    qa.integrity(profile)
    with closing(sqlite3.connect(WORK/profile/"battle.sqlite3")) as db:
        def values(kind,key):
            return [v for v, in db.execute("SELECT json_extract(data,?) FROM events WHERE kind=? ORDER BY seq",
                                            ("$."+key,kind))]
        row.update(stops=values("stop","reason"),tactics=values("tactic","skill"),
                   kills=values("death","owner").count("player"),pickups=len(values("pickup","name")),
                   bill="Bill the Stone Troll" in values("death","name"))
        assert "player" not in values("death","unit")
        if finished and case in ("hidden","boss"):
            assert row["bill"] and row["tactics"] and "review" not in row["stops"],row
            if case=="boss":assert row["stops"]==["boss","enemy","policy-stop","clear"]
        if finished and case!="boss":
            assert row["known"][1]>row["known"][0] and row["kills"] and row["pickups"],row
    qa.save_report(f"{case}-{i}",row)
    return row


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repeat",type=int,default=1)
    ap.add_argument("--cases",choices=list(CASES),nargs="+",default=["entry","hidden","boss"])
    ap.add_argument("--port",type=int,default=17647)
    args=ap.parse_args()
    qa.PORT=args.port
    if args.repeat<1:ap.error("repeat must be positive")
    if (WORK/f"{qa.PORT}.key").exists():ap.error("Port already in use")
    qa.OUT.mkdir(parents=True)
    print(qa.OUT,flush=True)
    for i in range(args.repeat):
        for case in args.cases:
            row=sample(case,i)
            if row["seconds"]>=10 or row["reason"]=="time-limit":
                raise SystemExit("10 s time limit reached. Review result.json before continuing.")
    assert all(r["under10s"] for r in qa.REPORT.values()),"Some trials interrupted, see result.json"


if __name__=="__main__":main()

