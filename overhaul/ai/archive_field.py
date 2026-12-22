"""Immutable snapshot of field games, including the public order and timing ledgers.
Private records must never be used by the controller.
"""
import argparse
from contextlib import closing
import hashlib
import os
import re
import sqlite3
import secrets
from checkpoints import atomic,exclusive,locate,read,now
from database import SCHEMA,compact
from build_ai import WORK
from field_report import route,aggregate,visits,with_origin,SHOT_SELECT

TABLES=("runs","sessions","units","survey","known_places")
EVENTS="run,session,seq,tick,action,kind,zone,depth,level,data"

EXTRA="""
CREATE TABLE field_profiles(run TEXT PRIMARY KEY REFERENCES runs, profile TEXT NOT NULL,
                         summary TEXT NOT NULL, source_events INTEGER NOT NULL);
CREATE TABLE field_orders(run TEXT REFERENCES runs, ordinal INTEGER, session TEXT,
    time TEXT, area TEXT, op TEXT, after_action INTEGER, seconds REAL, receipt TEXT NOT NULL,
    PRIMARY KEY (run,ordinal));
CREATE TABLE field_voyages(run TEXT REFERENCES runs, label TEXT, session TEXT REFERENCES sessions,
    sent TEXT, returned TEXT, status TEXT, seconds REAL, interventions INTEGER, estimated_codex REAL,
    clock TEXT, journey TEXT, PRIMARY KEY(run,label));
CREATE TABLE field_pending(run TEXT REFERENCES runs, ordinal INTEGER, area TEXT, reason TEXT,
    record TEXT, PRIMARY KEY(run,ordinal));
CREATE TABLE field_visits(run TEXT REFERENCES runs, ordinal INTEGER, area TEXT, entered TEXT, exited TEXT,
    first_seconds REAL, through_seconds REAL, saved_seconds REAL, gap_seconds REAL,
    interventions INTEGER, codex_seconds REAL, record TEXT, PRIMARY KEY(run,ordinal));
CREATE VIEW field_growth AS SELECT run,session,ordinal,time,area,after_action,op,
    receipt->'growth' AS growth,receipt->'worn' AS worn,receipt->>'choice' AS choice,receipt
    FROM field_orders WHERE json_array_length(receipt,'$.growth')>0 OR receipt->>'choice' IS NOT NULL
    OR json_array_length(receipt,'$.worn')>0 OR json_type(receipt,'$.overload')='object'
    OR op IN ('level','upgrade','refit','water-breathing','restore-dry','wear','recycle','extract','carve','transfer','inscribe','store');
CREATE VIEW field_stat_changes AS
    WITH changes(run,session,ordinal,area,after_action,op,step,part,item) AS (
      SELECT o.run,o.session,o.ordinal,o.area,o.after_action,o.op,-1,w.key,w.value
      FROM field_growth o,json_each(o.receipt,'$.worn') w WHERE w.type='object'
      UNION ALL
      SELECT o.run,o.session,o.ordinal,o.area,o.after_action,o.op,g.key,w.key,w.value
      FROM field_growth o,json_each(o.receipt,'$.growth') g,
           json_each(CASE WHEN g.type='object' THEN g.value END,'$.worn') w WHERE w.type='object'
    )
    SELECT c.run,c.session,c.ordinal,c.area,c.after_action,c.op,c.step,c.part,
           item->>'$.name' AS equipment,item->>'$.slot' AS slot,item->>'$.position' AS position,
           a.key AS attribute,a.value->>0 AS before_value,a.value->>1 AS predicted_value,
           CASE WHEN json_type(a.value,'$[0]') IN ('integer','real') AND json_type(a.value,'$[1]') IN ('integer','real')
             THEN round((a.value->>1)-(a.value->>0),4) END AS delta,
           d.value->>1 AS actual_if_different,
           item->>'$.forecast.load' AS expected_load,item->>'$.forecast.maxLoad' AS expected_limit,
           item->>'$.actual[0]' AS actual_load,item->>'$.actual[1]' AS actual_limit,
           item->'$.conditional' AS conditional,coalesce(item->>'$.partial',0) AS partial
    FROM changes c,json_each(c.item,'$.changes') a LEFT JOIN json_each(c.item,'$.deviations') d ON d.key=a.key
    WHERE a.type='array';
CREATE VIEW field_floors AS SELECT run,label,session,CAST(seg.key AS INTEGER)+1 AS visit,
    seg.value->>'area' AS area,seg.value->>'first' AS first_seconds,seg.value->>'through' AS through_seconds,
    seg.value->>'saved' AS saved_seconds,seg.value->>'known' AS known,
    seg.value->>'actions' AS actions,seg.value->>'estimatedCodex' AS codex_seconds,
    seg.value->>'interventions' AS interventions FROM field_voyages, json_each(journey,'$.segments') AS seg;
CREATE VIEW field_interventions AS SELECT run,label,session,CAST(w.key AS INTEGER)+1 AS ordinal,
    w.value->>'category' AS category,w.value->>'reason' AS reason,w.value->>'estimate' AS codex_seconds,
    w.value->>'tool' AS tool_seconds,w.value->>'human' AS human_seconds,w.value->'orders' AS commands
    FROM field_voyages,json_each(journey,'$.waits') AS w;
CREATE VIEW field_movements AS
    WITH movement AS (
       SELECT run,session,seq,action,zone||':'||depth AS area,kind,
              data->>'$.skill' AS skill,data->>'$.decision' AS decision,
              data->>'$.landing.fromX' AS start_x,data->>'$.landing.fromY' AS start_y,
              data->>'$.landing.requestedX' AS requested_x,data->>'$.landing.requestedY' AS requested_y,
              data->>'$.landing.x' AS actual_x,data->>'$.landing.y' AS actual_y
       FROM events WHERE (kind='tactic' OR (kind='order' AND data->>'$.ok'=1))
              AND json_type(data,'$.landing.requestedX')='integer'
    )
    SELECT *,CASE WHEN actual_x=start_x AND actual_y=start_y THEN 'blocked'
                  WHEN actual_x=requested_x AND actual_y=requested_y THEN 'arrived'
                  ELSE 'deviated' END AS result
    FROM movement WHERE start_x IS NOT NULL AND start_y IS NOT NULL
      AND requested_y IS NOT NULL AND actual_x IS NOT NULL AND actual_y IS NOT NULL;
CREATE INDEX trace_action ON events(session,action,seq);
"""
EXTRA+="\nCREATE VIEW field_shots AS "+SHOT_SELECT+";\n"

def profiles(root,main):
    yield main,root
    for path in sorted((root/"characters").glob("*")):
        if path.name.startswith(("trial-","fixture-")):continue
        if (path/"campaign/journey.json").is_file():yield path.name,path

def import_field(db,name,path,returns,preview):
    if not re.fullmatch("[a-zA-Z0-9_-]{2,40}",name):raise ValueError(name)
    source=WORK/name/"battle.sqlite3"
    with exclusive(path/"expedition.lock"):
        book=with_origin(read(path/"campaign/journey.json"),name)
        db.execute("ATTACH DATABASE ? AS src",(source.as_uri()+"?mode=ro",))
        try:
            with db:
                db.execute("BEGIN")
                ids=db.execute("SELECT run FROM src.runs").fetchall()
                if len(ids)!=1:raise ValueError("Expected one run per field profile")
                run=ids[0][0]
                sessions=db.execute("SELECT session,events,closed,fault FROM src.sessions ORDER BY rowid").fetchall()
                for sid,n,closed,fault in sessions:
                    count,low,high=db.execute("SELECT count(*),min(seq),max(seq) FROM src.events WHERE session=?",(sid,)).fetchone()
                    if fault or not closed and not preview or closed and n!=count or count and (low!=1 or high!=count):
                        raise ValueError((sid,n,count,low,high,closed,fault))
                for table in TABLES:
                    db.execute(f"INSERT INTO main.{table} SELECT * FROM src.{table}")
                    if db.execute(f"SELECT * FROM src.{table} EXCEPT SELECT * FROM main.{table} WHERE run=? LIMIT 1",(run,)).fetchone():
                        raise ValueError((name,table,"source mismatch"))
                db.execute(f"INSERT INTO main.events({EVENTS}) SELECT {EVENTS} FROM src.events ORDER BY id")
                n=db.execute("SELECT count(*) FROM src.events").fetchone()[0]
                if n!=db.execute("SELECT count(*) FROM main.events WHERE run=?",(run,)).fetchone()[0]:
                    raise ValueError("Wrong number of events")
                if db.execute(f"SELECT {EVENTS} FROM src.events EXCEPT SELECT {EVENTS} FROM main.events WHERE run=? LIMIT 1",(run,)).fetchone():
                    raise ValueError("Event or payload differs")
                for i,h in enumerate(book["history"],1):
                    db.execute("INSERT INTO field_orders VALUES(?,?,?,?,?,?,?,?,?)",(run,i,h.get("session"),h["at"],
                        h["area"],h["op"],h["end"]["actions"],h["seconds"],compact(h)))
                for i,d in enumerate(book["deferred"],1):
                    db.execute("INSERT INTO field_pending VALUES(?,?,?,?,?)",(run,i,d["area"],d["reason"],compact(d)))
                voyages=[]
                for f in (path/"campaign/voyages").glob("*.json"):
                    r=route(f,book,returns)
                    voyages.append(r)
                    c=r["clock"]
                    db.execute("INSERT INTO field_voyages VALUES(?,?,?,?,?,?,?,?,?,?,?)",(run,r["id"],r["session"],
                        r["start"],r["end"],r["status"],c["wall"],len(r["waits"]),c["estimatedCodex"],compact(c),compact(read(f))))
                voyages.sort(key=lambda r:r["start"])
                totals=aggregate(voyages)
                for i,v in enumerate(visits(book,voyages),1):
                    db.execute("INSERT INTO field_visits VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
                        (run,i,v["area"],v["entered"],v.get("exitAt"),v.get("first"),v.get("through"),
                         v.get("saved"),v.get("gap"),v.get("interventions"),v.get("estimatedCodex"),compact(v)))
                db.execute("INSERT INTO field_profiles VALUES(?,?,?,?)",(run,name,compact(totals),n))
                return dict(profile=name,run=run,character=book["name"],events=n,orders=len(book["history"]),
                    sessions=len(sessions),active=sum(not s[2] for s in sessions),totals=totals)
        finally:
            db.execute("DETACH DATABASE src")


def build(folder,main,preview=False):
    dest=folder/("field-preview.sqlite3" if preview else "Expedition.sqlite3")
    temp=dest.with_name(dest.name+"."+secrets.token_hex(4)+".part")
    returns=read(folder/"returns.json",{})
    with exclusive(folder/"field-archive.lock"),closing(sqlite3.connect(temp.as_uri(),uri=True)) as db:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA+EXTRA)
        rows=[import_field(db,name,path,returns,preview) for name,path in profiles(folder,main)]
        if db.execute("PRAGMA integrity_check").fetchone()[0]!="ok" or db.execute("PRAGMA foreign_key_check").fetchone():
            raise ValueError("Archive integrity failure")
        counts={tbl:db.execute("SELECT count(*) FROM "+tbl).fetchone()[0] for tbl in
                (*TABLES,"events","damage","field_growth","field_stat_changes","field_movements","field_shots","field_voyages","field_floors","field_visits","field_interventions")}
        if counts["events"]!=sum(r["events"] for r in rows):raise ValueError("Archive totals differ")
    with temp.open("rb") as f:signature=hashlib.file_digest(f,"sha256").hexdigest()
    os.replace(temp,dest)
    atomic(dest.with_suffix(".json"),dict(saved=now().isoformat(),preview=preview,counts=counts,profiles=rows,sha256=signature))
    print(dest,counts,signature[:16])
    return rows

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("profile")
    ap.add_argument("--preview",action="store_true",help="Separate snapshot allowing open sessions")
    args=ap.parse_args()
    folder,_=locate(args.batch)
    build(folder,args.profile,args.preview)
