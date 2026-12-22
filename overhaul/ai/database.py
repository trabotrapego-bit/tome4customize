"""One writer, WAL readers. Each process lifetime is a new session in a run."""
import csv
from contextlib import closing
import io
import json
import queue
import sqlite3
import threading
import time

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
 run TEXT PRIMARY KEY, name TEXT, started TEXT DEFAULT CURRENT_TIMESTAMP, build TEXT, hero TEXT, winner TEXT
);
CREATE TABLE IF NOT EXISTS sessions (
 session TEXT PRIMARY KEY, run TEXT, opened TEXT DEFAULT CURRENT_TIMESTAMP, closed TEXT,
 events INTEGER DEFAULT 0, fault TEXT
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY, run TEXT, session TEXT, seq INTEGER, tick INTEGER, action INTEGER,
 kind TEXT, zone TEXT, depth INTEGER, level INTEGER, data TEXT NOT NULL, UNIQUE(session,seq)
);
CREATE INDEX IF NOT EXISTS event_kind ON events(run,kind,id);
CREATE INDEX IF NOT EXISTS event_area ON events(zone,level,kind);
-- Early development builds observed Player.die and Actor.die in one call chain.
-- Retain both original records and their sequence numbers for audit.
UPDATE events SET kind='death_duplicate' WHERE kind='death' AND json_extract(data,'$.unit')='player'
AND EXISTS (SELECT 1 FROM events p WHERE p.id=events.id-1 AND p.kind='death'
 AND p.session=events.session AND p.tick=events.tick AND p.action=events.action AND p.data=events.data);
CREATE TABLE IF NOT EXISTS units (
 run TEXT, unit TEXT, name TEXT, level INTEGER, rank REAL, maxhp REAL,
 zone TEXT, depth INTEGER, profile TEXT, PRIMARY KEY(run,unit)
);
CREATE TABLE IF NOT EXISTS survey (
 run TEXT, zone TEXT, depth INTEGER, status TEXT, note TEXT, PRIMARY KEY(run,zone,depth)
);
CREATE TABLE IF NOT EXISTS known_places (
 run TEXT, zone TEXT, depth INTEGER, known INTEGER, cells INTEGER, places TEXT,
 PRIMARY KEY(run,zone,depth)
);
CREATE VIEW IF NOT EXISTS damage AS SELECT id,run,session,seq,tick,action,zone,depth,level,
 json_extract(data,'$.unit') AS target,json_extract(data,'$.src') AS source,
 json_extract(data,'$.owner') AS owner,json_extract(data,'$.skill') AS skill,
 json_extract(data,'$.school') AS school,json_extract(data,'$.raw') AS raw,
 json_extract(data,'$.mitigation') AS mitigation,json_extract(data,'$.shield') AS shield,
 json_extract(data,'$.applied') AS applied,json_extract(data,'$.loss') AS loss,
 json_extract(data,'$.overkill') AS overkill FROM events WHERE kind='damage';
CREATE VIEW IF NOT EXISTS displacements AS
 SELECT e.run,e.session,e.seq,e.action,e.zone,e.depth,e.level,e.data->>'unit' AS protected,
 e.data->>'redirectTo' AS recipient,e.data->>'displaced' AS redirected,
 e.data->>'skill' AS skill,e.data->>'redirectSeq' AS received_seq,r.data->>'loss' AS received_loss
 FROM events e LEFT JOIN events r ON r.session=e.session AND r.seq=e.data->>'redirectSeq'
 WHERE e.kind='damage' AND e.data->>'displaced' IS NOT NULL;
"""
def compact(value):
    return json.dumps(value, ensure_ascii=False, separators=(",",":"), allow_nan=False)


class Store:
    # Only combine packets already queued. Do not hold a lone packet for a timer.
    batch_rows=512
    @classmethod
    def archive(cls,path):
        if not path.is_file(): raise FileNotFoundError(path)
        obj=cls.__new__(cls)
        obj.path=path
        with closing(obj.connect()) as db:
            latest=db.execute("SELECT run FROM events ORDER BY id DESC LIMIT 1").fetchone()
            if not latest: raise ValueError("No archived battles in this profile")
            obj.run=latest["run"]
        return obj

    def __init__(self, path, run, name, session):
        self.path, self.run, self.session = path, run, session
        self.q = queue.Queue(128)
        self.summary_lock=threading.Lock()
        self.cursor=0
        self.last_action=None
        self.cached=None
        self.fault, self.committed = "", 0
        with closing(self.connect()) as db, db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(SCHEMA)
            db.execute("INSERT OR IGNORE INTO runs(run,name,build) VALUES(?,?,'1.7.6 AI')", (run,name))
            db.execute("INSERT INTO sessions(session,run) VALUES(?,?)", (session,run))
        self.worker=threading.Thread(target=self.write_loop,daemon=True)
        self.worker.start()

    def connect(self):
        db=sqlite3.connect(self.path,timeout=8)
        if not hasattr(self,"q"): db.execute("PRAGMA query_only=1")
        db.row_factory=sqlite3.Row
        return db

    def put(self, rows):
        while not self.fault:
            try:
                self.q.put(rows,timeout=.1)
                return
            except queue.Full:
                continue
        raise IOError(self.fault)

    def close(self, reason=""):
        if not self.fault:
            self.put(None)
        self.worker.join()
        with closing(self.connect()) as db, db:
            db.execute("UPDATE sessions SET closed=CURRENT_TIMESTAMP,fault=? WHERE session=?",
                       (self.fault or reason or None,self.session))

    def packets(self):
        item=self.q.get()
        while item is not None:
            if isinstance(item,tuple):
                yield item
            elif item:
                batch=list(item)
                while len(batch)<self.batch_rows:
                    try:following=self.q.get_nowait()
                    except queue.Empty:break
                    # A survey record or close sentinel is an ordering barrier.
                    if following is None or isinstance(following,tuple):
                        yield batch
                        if following is None:return
                        batch=following
                        break
                    batch.extend(following)
                yield batch
            item=self.q.get()

    def write_loop(self):
        db=None
        try:
            db=self.connect()
            db.execute("PRAGMA synchronous=NORMAL")
            for rows in self.packets():
                if isinstance(rows,tuple):
                    with db:
                        db.execute("INSERT OR REPLACE INTO known_places VALUES (?,?,?,?,?,?)",rows)
                        db.execute("INSERT OR IGNORE INTO survey VALUES (?,?,?,'visited','')",rows[:3])
                    continue
                events,units=[],[]
                for ev in rows:
                    n=ev["n"]
                    if n!=self.committed+len(events)+1:
                        raise RuntimeError(f"Missing event before {n}")
                    payload=ev["data"]
                    raw=compact(payload)
                    events.append((self.run,self.session,n,ev["t"],ev["a"],ev["e"],ev.get("z"),ev.get("d"),ev.get("lvl"),raw))
                    if ev["e"] in ("spawn","profile"):
                        units.append((self.run,payload["unit"],payload["name"],payload.get("level"),payload.get("rank"),
                                      payload.get("maxhp"),ev.get("z"),ev.get("d"),raw))
                        if payload["unit"]=="player":
                            db.execute("UPDATE runs SET hero=?, name=? WHERE run=?",
                                       (compact(payload.get("descriptor",{})),payload["name"],self.run))
                    if ev["e"]=="winner":
                        db.execute("UPDATE runs SET winner=? WHERE run=?",(payload.get("how"),self.run))
                    if ev["e"]=="stop" and ev.get("z"):
                        status=payload["reason"]
                        db.execute("INSERT OR IGNORE INTO survey VALUES (?,?,?,?,?)",
                                   (self.run,ev["z"],ev["d"],"visited",""))
                        if status in ("floor-clear","explored","route-loop","low-life","boss","exit","death"):
                            db.execute("UPDATE survey SET status=? WHERE run=? AND zone=? AND depth=? AND note=''",
                                       (status,self.run,ev["z"],ev["d"]))
                with db:
                    db.executemany("INSERT INTO events VALUES(NULL,?,?,?,?,?,?,?,?,?,?)",events)
                    db.executemany("INSERT OR REPLACE INTO units VALUES(?,?,?,?,?,?,?,?,?)",units)
                    db.execute("UPDATE sessions SET events=? WHERE session=?",(n,self.session))
                self.committed=n
        except Exception as e:
            self.fault=f"{type(e).__name__}: {e}"
        finally:
            if db is not None:db.close()

    def live_summary(self):
        """Aggregate only the newly committed id range. Existing records are immutable.

        Keep queries and aggregation on reader threads, outside the pipe and
        WAL writer. A reload naturally rebuilds the cache from the database.
        """
        with self.summary_lock:
            db=self.connect()
            try:
                high=db.execute("SELECT coalesce(max(id),0) FROM events").fetchone()[0]
                if self.cached is not None and self.cursor==high:return self.cached
                args=(self.run,self.cursor,high)
                def edge(order):
                    return db.execute("""SELECT session,zone,tick FROM events
                      WHERE run=? AND id>? AND id<=? AND kind='action' AND zone!='wilderness'
                      ORDER BY id """+order+" LIMIT 1",args).fetchone()
                first=edge("ASC")
                last=edge("DESC") if first else None
            finally:db.close()
            delta=self.query("summary",{"run":self.run},(self.cursor,high))
            old=self.cached
            if old is not None:
                if first and self.last_action and first[:2]==self.last_action[:2]:
                    dt=first[2]-self.last_action[2]
                    if 0<dt<1000:delta["rounds"]+=dt/10
                for k in ("first","last"):
                    ends=[x for x in (old[k],delta[k]) if x is not None]
                    delta[k]=(min if k=="first" else max)(ends) if ends else None
                for k in old.keys()-{"first","last","growth","skills"}:
                    if old[k] is not None:delta[k]=old[k]+(delta[k] or 0)
                growth={r["level"]:dict(r) for r in old["growth"]}
                for r in delta["growth"]:
                    row=growth.setdefault(r["level"],dict(r,actions=0))
                    row["actions"]+=r["actions"]
                    row["hp"]=max(row["hp"],r["hp"])
                delta["growth"]=sorted(growth.values(),key=lambda r:r["level"])
                skills={r["skill"]:dict(r) for r in old["skills"]}
                for r in delta["skills"]:
                    row=skills.setdefault(r["skill"],dict(r,hits=0,total=0,overkill=0))
                    for k in ("hits","total","overkill"):row[k]+=r[k]
                delta["skills"]=sorted(skills.values(),key=lambda r:-r["total"])
            self.cursor=high
            self.cached=delta
            if last:self.last_action=last
            return delta

    def query(self, what, params, window=None):
        if (what=="summary" and window is None and hasattr(self,"summary_lock")
                and params.get("run",self.run)==self.run and params.keys() <= {"run"}):
            return self.live_summary()
        db=self.connect()
        run=params.get("run",self.run)
        cond,values=[],[]
        if window is not None:
            cond.extend(("id>?","id<=?"))
            values.extend(window)
        if run!="all":
            cond.append("run=?")
            values.append(run)
        if params.get("class"):
            cond.append("run IN (SELECT run FROM runs WHERE json_extract(hero,'$.subclass')=?)")
            values.append(params["class"])
        for key in ("zone","depth","level","kind"):
            if what=="survey" and key=="level": continue
            if params.get(key) and (key!="kind" or what in ("events","summary")):
                cond.append(key+"=?")
                values.append(params[key])
        if what=="units" and params.get("name"):
            cond.append("name LIKE ?")
            values.append("%"+params["name"]+"%")
        where=" WHERE "+" AND ".join(cond) if cond else " WHERE 1"
        limit=max(1,min(500,int(params.get("limit",80))))
        offset=max(0,int(params.get("offset",0)))
        def rows(sql,args=values):
            return [dict(r) for r in db.execute(sql,args)]
        try:
            if what=="runs": return rows("SELECT * FROM runs ORDER BY started DESC",[])
            if what=="units":
                result=rows(f"SELECT * FROM units {where} AND unit!='player' ORDER BY level DESC,rank DESC LIMIT {limit} OFFSET {offset}")
                for r in result: r["profile"]=json.loads(r["profile"])
                return result
            if what=="survey":
                return rows("SELECT * FROM survey LEFT JOIN known_places USING(run,zone,depth) "+where)
            if what=="events":
                if params.get("group")=="gear":
                    where+=" AND kind IN ('drop','pickup','wear','takeoff','keep','store','transfer','recycle','extract','carve')"
                if params.get("group")=="replaced":
                    where+=" AND kind='recycle' AND json_type(data,'$.replacedBy')='text'"
                if params.get("group")=="death":
                    where+=" AND kind='death' AND json_extract(data,'$.unit')='player'"
                if params.get("before"):
                    where+=" AND id<=?"
                    values.append(int(params["before"]))
                result=rows(f"SELECT * FROM events {where} ORDER BY id DESC LIMIT {limit} OFFSET {offset}")
                for r in result: r["data"]=json.loads(r["data"])
                return result
            if what=="summary":
                # Keep map travel ticks out of combat rates.
                totals=rows("""SELECT count(*) AS actions, min(tick) AS first, max(tick) AS last
                    FROM events """+where+" AND kind='action'")[0]
                totals["rounds"]=rows("""WITH intervals AS (
                    SELECT tick-lag(tick) OVER(PARTITION BY session ORDER BY seq) dt,
                        zone=lag(zone) OVER(PARTITION BY session ORDER BY seq) same_zone
                    FROM events """+where+""" AND kind='action' AND zone!='wilderness')
                    SELECT coalesce(sum(dt),0)/10.0 AS rounds FROM intervals WHERE same_zone AND dt>0 AND dt<1000""")[0]["rounds"]
                totals.update(rows("""SELECT
                    count(*) filter(where kind='death' and json_extract(data,'$.unit')='player') deaths,
                    count(*) filter(where kind='death' and json_extract(data,'$.owner')='player'
                       and json_extract(data,'$.unit')!='player') kills,
                    sum(json_extract(data,'$.loss')) filter(where kind='damage' and json_extract(data,'$.owner')='player'
                        and json_extract(data,'$.unit')!='player') dealt,
                    sum(data->>'$.loss') filter(where kind='damage' and data->>'$.unit'='player'
                        and data->>'$.displacedBy' is not null) redirected,
                    sum(json_extract(data,'$.loss')) filter(where kind='damage' and json_extract(data,'$.unit')='player') taken,
                    sum(json_extract(data,'$.shield')) filter(where kind='damage' and json_extract(data,'$.unit')='player') shield,
                    sum(json_extract(data,'$.healed')) filter(where kind='heal' and json_extract(data,'$.unit')='player') healed,
                    count(*) filter(where kind in ('shot','melee') and json_extract(data,'$.owner')='player') tries,
                    sum(json_extract(data,'$.hit')) filter(where kind in ('shot','melee') and json_extract(data,'$.owner')='player') hits,
                    sum(json_extract(data,'$.crit')) filter(where kind in ('shot','melee') and json_extract(data,'$.owner')='player') crits
                    FROM events """+where+" AND kind IN ('death','damage','shot','melee','heal')")[0])
                totals["skills"]=rows("""SELECT coalesce(json_extract(data,'$.skill'),json_extract(data,'$.school'),'—') AS skill,
                    count(*) AS hits, sum(json_extract(data,'$.loss')) AS total,
                    sum(json_extract(data,'$.overkill')) AS overkill FROM events """+where+
                    " AND kind='damage' AND json_extract(data,'$.owner')='player' AND data->>'unit'!='player' GROUP BY skill ORDER BY total DESC")
                totals["growth"]=rows("""SELECT level, max(json_extract(data,'$.maxhp')) hp,count(*) actions
                    FROM events """+where+" AND kind='action' GROUP BY level ORDER BY level")
                return totals
            raise ValueError("Unknown report")
        finally: db.close()

    def export_chunks(self,params,limit=65536):
        # Keep the row iterator for analysis scripts. Group socket writes only.
        chunk=bytearray()
        for row in self.export(params):
            chunk.extend(row)
            if len(chunk)>=limit:
                yield bytes(chunk)
                chunk.clear()
        if chunk:yield bytes(chunk)

    def export(self, params):
        table=params.get("table","events")
        if table not in ("events","units","damage","runs","survey","known_places","sessions"): raise ValueError("table")
        run=params.get("run",self.run)
        db=self.connect()
        try:
            cur=db.execute(f"SELECT * FROM {table}"+(" WHERE run=?" if run!="all" else ""),[run] if run!="all" else [])
            if params.get("format")=="csv":
                buf=io.StringIO()
                writer=csv.writer(buf)
                writer.writerow([c[0] for c in cur.description])
                yield b'\xef\xbb\xbf'+buf.getvalue().encode()
                for row in cur:
                    buf.seek(0)
                    buf.truncate()
                    writer.writerow(row)
                    yield buf.getvalue().encode()
            else:
                for row in cur:
                    r=dict(row)
                    for key in ("data","profile","hero"):
                        if r.get(key): r[key]=json.loads(r[key])
                    yield (compact(r)+"\n").encode()
        finally: db.close()

