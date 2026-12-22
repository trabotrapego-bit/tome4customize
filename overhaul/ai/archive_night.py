"""Import only audited, closed QA fixtures. Not loaded by the game or policy."""
import argparse
from contextlib import closing
import csv
import json
import os
import sqlite3
from audit_night import audit,check_fixture
from checkpoints import atomic,exclusive,locate,now,read
from database import SCHEMA,compact
from build_ai import WORK

FILE="QA.sqlite3"
SCHEMA_VERSION=1
TABLES=("runs","sessions","events","units","survey","known_places")
EXPORTS=("floors","actors","actions","hits","tactics","growth","events")
EXTRA="""
CREATE TABLE qa_batches(
 batch INTEGER PRIMARY KEY, run TEXT UNIQUE NOT NULL, session TEXT UNIQUE NOT NULL,
 test TEXT NOT NULL, hero TEXT, variant TEXT, revision TEXT, started TEXT,
 profile TEXT NOT NULL, files TEXT, events INTEGER NOT NULL, stats TEXT NOT NULL,
 FOREIGN KEY(run) REFERENCES runs(run), FOREIGN KEY(session) REFERENCES sessions(session));
CREATE TABLE qa_results(
 batch INTEGER NOT NULL REFERENCES qa_batches, ordinal INTEGER NOT NULL, data TEXT NOT NULL,
 PRIMARY KEY(batch,ordinal));
CREATE TABLE qa_receipts(
 batch INTEGER NOT NULL REFERENCES qa_batches, ordinal INTEGER NOT NULL, data TEXT NOT NULL,
 PRIMARY KEY(batch,ordinal));
CREATE VIEW qa_floors AS SELECT b.batch,b.run,b.hero,b.variant,b.revision,b.test,r.ordinal,
 data->>'$.zone' zone,data->>'$.depth' depth,data->>'$.seconds' seconds,
 data->>'$.complete' complete,data->>'$.reason' reason,data->>'$.actions' actions,
 data->>'$.restActions' rest_actions,data->>'$.kills' kills,data->>'$.pickups' pickups,
 data->>'$.hp' hp,data->>'$.known[1]' known,data->>'$.transitionSeconds' transition_seconds,
 data->>'$.loadSeconds' load_seconds FROM qa_batches b JOIN qa_results r USING(batch)
 WHERE b.test NOT IN ('boss','commands','stream') AND data->>'$.depth' IS NOT NULL;
CREATE VIEW qa_growth AS SELECT b.batch,b.hero,b.variant,b.revision,r.ordinal,
 data->>'$.depth' depth,data->>'$.level' level,data->>'$.spentActions' actions,
 data->'$.allocated' allocated,data->'$.worn' worn,data FROM qa_batches b JOIN qa_receipts r USING(batch);
CREATE VIEW qa_events AS SELECT b.batch,b.test,b.hero,b.variant,b.revision,e.*
 FROM events e JOIN qa_batches b ON b.session=e.session;
CREATE VIEW qa_actors AS SELECT b.batch,b.test,b.hero,b.variant,b.revision,u.*
 FROM units u JOIN qa_batches b ON b.run=u.run;
CREATE VIEW qa_actions AS SELECT batch,test,hero,variant,revision,session,seq,zone,depth,level,tick,action,
 data->>'$.verb' verb,data->>'$.x' x,data->>'$.y' y,data->>'$.hp' hp,data->>'$.maxhp' maxhp,
 data->>'$.stamina' stamina FROM qa_events WHERE kind='action';
CREATE VIEW qa_tactics AS SELECT batch,test,hero,variant,revision,session,seq,zone,depth,level,tick,action,
 data->>'$.skill' skill,data->>'$.name' target,data->>'$.label' rule,data->>'$.phase' phase,
 data->>'$.preferred' preferred,data->>'$.frontier' frontier,data->>'$.instant' instant
 FROM qa_events WHERE kind='tactic';
CREATE VIEW qa_hits AS SELECT b.batch,b.test,b.hero,b.variant,b.revision,d.*
 FROM damage d JOIN qa_batches b ON b.session=d.session;
"""


def open_db(folder):
    path=folder.resolve()/FILE
    new=not path.exists()
    db=sqlite3.connect(path.as_uri()+"?mode=rwc",uri=True,timeout=15)
    try:
        db.execute("PRAGMA foreign_keys=ON")
        if new or not db.execute("select count(*) from sqlite_master").fetchone()[0]:
            db.execute("pragma journal_mode=WAL")
            db.executescript("BEGIN;\n"+SCHEMA+EXTRA+f"\nPRAGMA user_version={SCHEMA_VERSION};\nCOMMIT;")
        if db.execute("pragma user_version").fetchone()[0]!=SCHEMA_VERSION or not db.execute(
                "select 1 from sqlite_master where type='table' and name='qa_batches'").fetchone():
            raise RuntimeError("Unexpected archive format")
        return db
    except BaseException:
        db.close()
        raise


def attach_one(db,folder,num,entry,info,verify):
    profile,path,result,stamp=check_fixture(folder,entry)
    if info["issues"] or info["profile"]!=profile or info["stamp"]!=stamp():
        raise ValueError(f"#{num} has changed since audit")
    old=db.execute("select session,profile,files from qa_batches where batch=?",(num,)).fetchone()
    if old and (old[1]!=profile or json.loads(old[2])!=stamp()):
        raise ValueError(f"#{num} does not match archived source")
    if old and not verify:return
    db.execute("ATTACH DATABASE ? AS src",(path.as_uri()+"?mode=ro",))
    try:
        run,session,count=db.execute("select run,session,events from src.sessions where closed is not null and coalesce(fault,'')=''").fetchone()
        if count!=info["counts"]["events"]:raise ValueError(f"#{num} incorrect input count")
        with db:
            if not old:
                for t in TABLES:
                    if t=="events":
                        # The archive owns its row ids. (session,seq) is the
                        # stable reference for a row in either database.
                        db.execute("""INSERT INTO events(run,session,seq,tick,action,kind,zone,depth,level,data)
                                      SELECT run,session,seq,tick,action,kind,zone,depth,level,data
                                      FROM src.events ORDER BY id""")
                    else:db.execute(f"INSERT INTO main.{t} SELECT * FROM src.{t}")
                db.execute("insert into qa_batches values(?,?,?,?,?,?,?,?,?,?,?,?)",
                           (num,run,session,entry["case"],info["hero"],entry["variant"],entry["revision"],entry["at"],
                            profile,compact(info["stamp"]),count,compact(info["counts"])))
                db.executemany("insert into qa_results values(?,?,?)",((num,i,compact(v)) for i,v in enumerate(entry["rows"],1)))
                receipts=[{k:v for k,v in g.items() if k!="ticket"} for row in read(result).values()
                          if isinstance(row,dict) for g in row.get("growth",[])]
                db.executemany("insert into qa_receipts values(?,?,?)",((num,i,compact(v)) for i,v in enumerate(receipts,1)))
            match=db.execute("""select count(*) from events e join src.events s on s.session=e.session and s.seq=e.seq
                 where e.session=? and e.run=s.run and e.tick is s.tick and e.action is s.action and e.kind=s.kind
                   and e.zone is s.zone and e.depth is s.depth and e.level is s.level and e.data=s.data""",(session,)).fetchone()[0]
            if match!=count:raise RuntimeError(f"#{num} events differ")
            for t in ("runs","sessions","units","survey","known_places"):
                if db.execute(f"SELECT * FROM src.{t} EXCEPT SELECT * FROM main.{t} WHERE run=? LIMIT 1",(run,)).fetchone():
                    raise RuntimeError(f"#{num} {t} differs")
            if stamp()!=info["stamp"]:raise RuntimeError(f"#{num} source changed during copy")
    finally:
        db.execute("DETACH DATABASE src")


def merge(folder,verify=False):
    if not audit(folder,verify):raise ValueError("Review AUDIT.md before merging")
    records=read(folder/"audit.json")["rows"]
    history=(folder/"history.jsonl").read_bytes().splitlines()
    with exclusive(folder/"archive.lock"),closing(open_db(folder)) as db:
        for key,row in records.items():
            num=int(key)
            attach_one(db,folder,num,json.loads(history[num-1]),row,verify)
        expected=sum(r["counts"]["events"] for r in records.values())
        events=db.execute("select count(*) from events").fetchone()[0]
        if events!=expected or len(records)!=db.execute("select count(*) from qa_batches").fetchone()[0]:
            raise RuntimeError("Fixture count or event count mismatch")
        if db.execute("pragma foreign_key_check").fetchone() or (verify and db.execute("pragma quick_check").fetchall()!=[("ok",)]):
            raise RuntimeError("Archive validation failed")
        stats=dict(at=now().isoformat(timespec="seconds"),sessions=len(records),events=events,
                   units=db.execute("select count(*) from units").fetchone()[0],
                   floors=db.execute("select count(*) from qa_floors").fetchone()[0],
                   receipts=db.execute("select count(*) from qa_receipts").fetchone()[0],fullCheck=verify)
        if db.execute("pragma wal_checkpoint(TRUNCATE)").fetchone()[0]:
            raise RuntimeError("Archive reader is busy. Keep its WAL next to the database.")
        stats["size"]=(folder/FILE).stat().st_size
        atomic(folder/"archive.json",stats)
        print(compact(stats))


def export(folder,table,fmt,batch=None):
    if table not in EXPORTS or fmt not in ("jsonl","csv"):raise ValueError("Unsupported export")
    out=WORK/"exports"/folder.name
    out.mkdir(exist_ok=True,parents=True)
    name=out/(table+(f"-{batch}" if batch else "")+"."+fmt)
    tmp=name.with_suffix(name.suffix+f".{os.getpid()}.part")
    query=f"select * from qa_{table}"+(" where batch=?" if batch is not None else "")
    with closing(sqlite3.connect((folder.resolve()/FILE).as_uri()+"?mode=ro",uri=True)) as db:
        cur=db.execute(query,(batch,) if batch is not None else ())
        keys=[f[0] for f in cur.description]
        with tmp.open("w",encoding="utf-8-sig" if fmt=="csv" else "utf8",newline="") as f:
            writer=csv.writer(f)
            if fmt=="csv":writer.writerow(keys)
            for values in cur:
                if fmt=="csv":
                    writer.writerow(["'"+v if isinstance(v,str) and v.startswith(("=","+","-","@","\t","\r","\n")) else v for v in values])
                else:
                    row=dict(zip(keys,values))
                    for key in ("data","allocated","worn","profile"):
                        if row.get(key):row[key]=json.loads(row[key])
                    f.write(compact(row)+"\n")
    tmp.replace(name)
    print(name)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("batch")
    p.add_argument("--verify",action="store_true")
    p.add_argument("--export",choices=EXPORTS)
    p.add_argument("--format",choices=("csv","jsonl"),default="jsonl")
    p.add_argument("--trial",type=int)
    a=p.parse_args()
    folder,_=locate(a.batch)
    if a.export:
        if a.trial is not None and a.trial<1:p.error("trial must be positive")
        export(folder,a.export,a.format,a.trial)
    else:merge(folder,a.verify)
