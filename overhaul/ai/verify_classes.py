"""Run each floor from an isolated save. Stop the entire suite on the first timeout."""
import argparse
from contextlib import closing
import json
import shutil
import sqlite3
import threading
import time
import verify_ai as qa
from ai import WORK
from mission import Mission

SAVES={"Berserker":"check-Berserker-20261220-013723-037117",
       "Alchemist":"check-Alchemist-20261220-013723-037117","Archer":"firstmap"}
OLD={"Berserker":["T_STUNNING_BLOW_ASSAULT"],"Alchemist":["T_THROW_BOMB","T_CHANNEL_STAFF"]}


def timed(m,seconds,baseline,develop=False):
    # A wall clock independent of the engine also covers control I/O and popups.
    expired=threading.Event()
    def pause():
        expired.set()
        try:qa.ask("pause",timeout=3)
        except (RuntimeError,OSError) as e:print("Pause request",e,flush=True)
    before=m.state
    hero=before["player"]["descriptor"]["subclass"]
    if baseline:
        m.policy={"battle":dict(priority=OLD.get(hero,[]),melee=True,usePlans=False)}
    opts=m.policy.setdefault("battle",{})
    opts.update(profile=True,deferVaults=True,timeoutMs=max(1,int(seconds*1000)))
    # Same public choices as the ruins benchmark, only on disposable saves.
    m.policy.setdefault("floors",{}).setdefault(f'{before["zone"]}:{before["depth"]}',{})["Glowing Chest"]="Leave"
    t=time.perf_counter()
    timer=threading.Timer(seconds,pause)
    timer.start()
    try:
        if before.get("dialog",{}).get("kind")=="mod.dialogs.QuestPopup":
            m.act("key",key="EXIT")
        d=m.state.get("dialog",{})
        if d.get("kind")=="mod.dialogs.Chat" and time.perf_counter()-t<seconds:
            for choice in d.get("choices",[]):
                if choice["text"].endswith(") Go away; I do not care for the weak."):
                    m.act("choose",index=choice["index"])
                    break
        left=seconds-(time.perf_counter()-t)
        if left>0 and not expired.is_set():m.clear(1,not baseline,left,develop=develop)
        dt=time.perf_counter()-t
    finally:
        timer.cancel()
        timer.join()
    s=m.state
    timed_out=expired.is_set() or dt>=seconds or s["reason"]=="time-limit"
    done=not timed_out and bool(m.floors) and s["phase"]=="ready" and s["reason"]=="floor-clear" and not any(v["hostile"] for v in s["visible"])
    return dict(hero=hero,zone=s.get("zone"),depth=s.get("depth"),seconds=round(dt,5),deadline=seconds,
                actions=s["actions"]-before["actions"],known=[before["map"]["known"],s["map"]["known"]],
                reason="time-limit" if timed_out else s["reason"],complete=done,hp=s["player"]["hp"],
                cost=s.get("cost"),points=m.points(),details=None if done else m.info(),
                **({"growth":m.growth} if develop else {}))


def sample(hero,source,i,args,configure=None):
    profile=f"fixture-{qa.STAMP}-x{hero[:2]}{i}"
    src=WORK/source
    shutil.copytree(src/"home" if (src/"home").is_dir() else src,WORK/profile/"home")
    (WORK/profile/".disposable").touch()
    start=time.perf_counter()
    name="Voyager" if hero=="Archer" else "Test"+hero
    with qa.engine(profile,name,True) as initial:
        load=time.perf_counter()-start
        assert initial["phase"]=="ready" and qa.read("state")["recording"]
        m=Mission(qa.PORT)
        assert m.state["player"]["descriptor"]["subclass"]==hero
        rows=[]
        transition=0
        for level in range(args.levels):
            if level:
                depth=m.state["depth"]
                crossing=time.perf_counter()
                if not m.descend() or m.state.get("depth")!=depth+1:
                    rows[-1]["exitBlocked"]=m.info()
                    break
                transition=time.perf_counter()-crossing
                m=Mission(qa.PORT)
            if configure:configure(m)
            row=timed(m,args.seconds,args.baseline,args.develop)
            rows.append(row)
            row.update(profile=profile,loadSeconds=round(load,3) if not level else 0,
                       transitionSeconds=round(transition,3),baseline=args.baseline)
            if row["reason"]=="time-limit":
                (qa.OUT/"timeout.json").write_text(json.dumps(row,ensure_ascii=False,indent=2),"utf8")
                print("STOP time-limit",profile,flush=True)
                break
            if not row["complete"]:break
    qa.integrity(profile)
    with closing(sqlite3.connect(WORK/profile/"battle.sqlite3")) as db:
        for row in rows:
            def count(sql):
                return db.execute("SELECT count(*) FROM events WHERE depth=? AND zone=? AND "+sql,(row["depth"],row["zone"])).fetchone()[0]
            row.update(restActions=count("kind='action' AND data->>'$.verb'='rest'"),
                       kills=count("kind='death' AND data->>'$.owner'='player' AND data->>'$.unit'!='player'"),
                       deaths=count("kind='death' AND data->>'$.unit'='player'"),
                       pickups=count("kind='pickup'"),tactics=count("kind='tactic'"),
                       selfHits=count("kind='damage' AND data->>'$.owner'='player' AND data->>'$.unit'='player' AND data->>'$.loss'>0"))
            row["choices"]=dict(db.execute("SELECT data->>'$.skill',count(*) FROM events WHERE kind='tactic' AND depth=? AND zone=? GROUP BY 1",(row["depth"],row["zone"])))
            # The last batch may just be a zero-step post-equipment check.
            # Include every floor batch but not the walk to the next stairs.
            totals={"batches":0}
            active=False
            for kind,data in db.execute("SELECT kind,data FROM events WHERE depth=? AND zone=? AND kind IN ('start','stop') ORDER BY id",
                                        (row["depth"],row["zone"])):
                info=json.loads(data)
                if kind=="start":active=info.get("task")=="floor"
                elif active:
                    active=False
                    totals["batches"]+=1
                    cost=info.get("cost",{})
                    for k in ("ms","logic","vision","policy","snapshot","actions"):
                        totals[k]=totals.get(k,0)+cost.get(k,0)
                    for k in ("npcAI","npcVision","player","base"):
                        totals[k]=totals.get(k,0)+cost.get("detail",{}).get(k,0)
            row["floorCost"]={k:round(v,3) for k,v in totals.items()}
            qa.save_report(f"{hero}-{i}-L{row['depth']}",row)
            if row["complete"]:
                assert not row["deaths"]
                assert row["known"][1]>row["known"][0] and row["kills"]>0
    return rows[-1]


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--heroes",nargs="+",choices=list(SAVES),default=["Berserker","Alchemist"])
    ap.add_argument("--levels",type=int,choices=[1,2,3],default=1)
    ap.add_argument("--repeat",type=int,default=1)
    ap.add_argument("--seconds",type=float,default=10)
    ap.add_argument("--port",type=int,default=17648)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument("--baseline",action="store_true")
    mode.add_argument("--develop",action="store_true")
    args=ap.parse_args()
    if not .01<=args.seconds<=10 or not 1<=args.repeat<=100:ap.error("Invalid budget or repeat count")
    qa.PORT=args.port
    if (WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    print(qa.OUT,flush=True)
    for i in range(args.repeat):
        for hero in args.heroes:
            r=sample(hero,SAVES[hero],i,args)
            if r["reason"]=="time-limit":raise SystemExit("Time limit reached. Review timeout.json before any further floor.")
    if not all(row["complete"] and "exitBlocked" not in row for row in qa.REPORT.values()):raise SystemExit("Incomplete floors, see result.json")


if __name__=="__main__":main()
