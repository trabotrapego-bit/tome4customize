"""Rebuild an empty test DB in increments, checking reports against a full scan."""
import csv
from datetime import datetime
import io
import json
import math
import sqlite3
from statistics import median
import sys
import time
from ai import WORK, valid_name
from database import Store


def match(a,b):
    if isinstance(a,dict):
        assert a.keys()==b.keys()
        for k in a:match(a[k],b[k])
    elif isinstance(a,list):
        assert len(a)==len(b)
        def order(x):return str(x.get("skill",x.get("level")))
        for p,q in zip(sorted(a,key=order),sorted(b,key=order)):match(p,q)
    elif isinstance(a,(int,float)):
        assert math.isclose(a,b,abs_tol=1e-7),(a,b)
    else:assert a==b,(a,b)


def test_shots():
    from collections import Counter
    from field_report import SHOT_SELECT,describe_shot
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    db.execute("CREATE TABLE events(run,session,seq,action,zone,depth,kind,data)")
    def add(session,seq,kind,**data):
        db.execute("INSERT INTO events VALUES(1,?,?,?,'test',1,?,?)",
                   (session,seq,seq,kind,json.dumps(data)))
    aim=dict(decision=15,name="slaver",skill="T_SHOOT")
    shot=dict(launch=15,skill="T_SHOOT",projectile="arrow",src="player",unit="u2",name="slaver")
    add("a",20,"tactic",**aim,targetUnit="u1")
    add("a",21,"tactic",decision=18,name="slaver",skill="T_SHOOT",targetUnit="u2")
    add("a",23,"shot",**shot,hit=False,decision=18)
    add("a",24,"damage",**shot)
    add("a",25,"damage",**shot)
    add("a",26,"shot",**dict(shot,skill="T_VOLLEY"))
    add("a",27,"shot",**dict(shot,src="u1"))
    add("b",9,"shot",**shot,hit=True)
    add("b",16,"tactic",**aim,targetUnit="u2")
    add("c",16,"tactic",**aim)
    add("c",17,"shot",**shot,hit=True)
    rows=list(db.execute(SHOT_SELECT+" ORDER BY s.session"))
    assert [r["outcome"] for r in rows]==["other","same","unverified"]
    stats=Counter()
    texts=[describe_shot(q,stats) for q in rows]
    assert stats==dict(shotOther=1,shotHits=2,shotChecks=3,shotUnverified=1)
    assert texts[0][0]=="redirect" and "未命中" in texts[0][-1] and "#u1" in texts[0][-1]
    db.close()
    print("PASS delayed and same-name shot receipts, missing IDs, skill and session scope")


def test(profile):
    test_shots()
    folder=WORK/"tests"/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    archive=Store.archive(WORK/valid_name(profile)/"battle.sqlite3")
    db=archive.connect()
    assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
    assert db.execute("PRAGMA journal_mode").fetchone()[0]=="wal"
    assert not db.execute("""SELECT session FROM sessions s WHERE
     fault IS NOT NULL OR closed IS NULL OR events!=(SELECT count(*) FROM events WHERE session=s.session)
     OR events!=coalesce((SELECT max(seq) FROM events WHERE session=s.session),0)""").fetchall()
    store=Store(folder/"copy.sqlite3",archive.run,"Replay","reader")
    try:
        with store.connect() as temp:
            temp.execute("ATTACH DATABASE ? AS source",(str(archive.path),))
            end=db.execute("SELECT max(id) FROM events").fetchone()[0]
            times=[]
            for i in range(0,end,2000):
                temp.execute("INSERT INTO main.events SELECT * FROM source.events WHERE id>? AND id<=?",(i,i+2000))
                temp.commit()
                t=time.perf_counter()
                live=store.query("summary",{})
                times.append((time.perf_counter()-t)*1000)
                if i==0 or i+2000>=end or i%10000==0:
                    match(live,store.query("summary",{},(0,i+2000)))
            t=time.perf_counter()
            match(live,archive.query("summary",{}))
            full=(time.perf_counter()-t)*1000
        exports={}
        for table in ("damage","units","events"):
            params={"table":table}
            n=db.execute("SELECT count(*) FROM "+table+" WHERE run=?",(archive.run,)).fetchone()[0]
            rows=sum(1 for r in archive.export(params) if json.loads(r)["run"]==archive.run)
            assert rows==n
            csv_text=b"".join(archive.export(dict(params,format="csv"))).decode("utf-8-sig")
            assert sum(1 for _ in csv.reader(io.StringIO(csv_text)))==n+1
            exports[table]=n
        assert db.execute("""SELECT count(*) FROM damage
            WHERE abs(raw-mitigation-shield-loss-overkill)>0.00001""").fetchone()[0]==0
        result=dict(profile=profile,actions=live["actions"],runs=len(archive.query("runs",{})),
            exports=exports,incremental_ms=median(times),max_incremental_ms=max(times),full_ms=full,
            reports_match=True,integrity="ok")
        (folder/"result.json").write_text(json.dumps(result,indent=2),encoding="utf8")
        print(folder,json.dumps(result),flush=True)
    finally:
        store.close()
        db.close()


if __name__=="__main__":
    for p in (sys.argv[1:] or ["play"]):test(p)

