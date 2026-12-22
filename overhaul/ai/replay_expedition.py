"""Offline, one-way reconciliation of campaign receipts with committed WAL events."""
import argparse
from contextlib import closing
import json
import re
import sqlite3
import time
from checkpoints import ROOT,HERE,atomic,now,locate,read

FLAGS={"unsafe","route-loop","low-life","tactics","weapon-unavailable","combat-loop",
       "projectile","time-limit","policy-stop","unseen-hit","impaired","air","frozen","path-obstructed","withdraw","death"}

def collect(db,book):
    db.row_factory=sqlite3.Row
    db.execute("begin")
    q=db.execute
    check=q("pragma quick_check").fetchone()[0]
    issues=[] if check=="ok" else [check]
    sessions=[]
    for row in q("""SELECT s.session,s.run,s.events,s.fault,s.closed,count(e.id) total,
      min(e.seq) lo,max(e.seq) hi,count(distinct e.seq) distinctseq,
      sum(e.kind='action') actions,max(e.action) lastAction,
      sum(e.kind='death' and e.data->>'$.unit'='player') deaths
      FROM sessions s LEFT JOIN events e USING(session) GROUP BY s.session ORDER BY s.rowid"""):
        r=dict(row)
        sessions.append(r)
        if r["fault"] or (r["total"] and (r["lo"]!=1 or r["hi"]!=r["total"] or r["distinctseq"]!=r["total"]
                or r["actions"]!=r["lastAction"])) or r["closed"] and r["total"]!=r["events"]:
            issues.append(f'请核对场次 {r["session"]} 的事件或行动连续性')
    codes={v["session"]:i+1 for i,v in enumerate(sessions)}
    clips=[]
    seen=set()
    for receipt,h in enumerate(book["history"],1):
        s=h["end"]
        reason="invalidated" if h.get("invalidated") else s["reason"]
        if reason not in FLAGS and reason!="invalidated":continue
        ac,turn=s["actions"],s["turn"]
        area,depth=s["area"].rsplit(":",1)
        key=(h.get("session"),s["area"],turn,ac,reason)
        if key in seen:continue
        seen.add(key)
        # Legacy receipts did not store session ids. Require a unique match
        # by map, action, tick and reason. Never pick the most recent save.
        candidates=q("""SELECT session,seq,id FROM events WHERE kind='stop' AND zone=? AND depth=?
             AND action=? AND tick=? AND data->>'$.reason'=? ORDER BY id""",
             (area,int(depth),ac,turn,s["reason"])).fetchall()
        if h.get("session"):candidates=[r for r in candidates if r["session"]==h["session"]]
        clip=dict(at=h["at"],area=s["area"],action=ac,tick=turn,reason=reason,
                  hp=round(s["hp"],2),maxhp=round(s["maxhp"],2),receipt=receipt,
                  note=h.get("invalidated"),events=[],session=h.get("session"))
        clips.append(clip)
        confidence="exact"
        if not candidates:
            # A driver can halt between two input boundaries. The player then
            # finishes waiting for energy before the response is published.
            rows=q("""select session,seq,id,tick,kind,data->>'$.reason' reason from events
                where action=? and zone=? and depth=? and kind in ('action','stop') and tick<=?
                order by id""",(ac,area,int(depth),turn)).fetchall()
            if h.get("session"):rows=[r for r in rows if r["session"]==h["session"]]
            actions=[r for r in rows if r["kind"]=="action"]
            if len(actions)==1:
                base=actions[0]
                stops=[r for r in rows if r["session"]==base["session"] and r["seq"]>base["seq"]
                       and r["reason"]==s["reason"]]
                if len(stops)==1:
                    candidates=stops
                    confidence="same-action"
                    clip["tickDelay"]=turn-stops[0]["tick"]
                elif not stops:
                    candidates=actions
                    confidence="action-only"
        if len(candidates)!=1:
            clip["unmatched"]=len(candidates)
            continue
        session,seq,mid=candidates[0][:3]
        clip.update(session=session,number=codes[session],seq=seq,event=mid,confidence=confidence)
        for r in q("""SELECT id,seq,tick,action,kind,data FROM events WHERE session=? AND zone=? AND depth=?
                AND action BETWEEN ? AND ? AND kind IN ('action','damage','tactic','skill','heal','stop','death',
                'effect+','effect-','wear','takeoff','pickup') ORDER BY id""",(session,area,int(depth),ac-6,ac+6)):
            d=json.loads(r["data"])
            k=r["kind"]
            if k=="damage" and d.get("owner")!="player" and d.get("unit")!="player":continue
            if k in ("skill","heal","effect+","effect-","wear","takeoff","pickup") and d.get("unit")!="player":continue
            if k=="heal" and d.get("healed",0)<1:continue
            if k=="stop" and r["seq"]!=seq:continue
            clip["events"].append(dict(id=r["id"],seq=r["seq"],tick=r["tick"],action=r["action"],kind=k,data=d))
    sessions_ok=len({s["run"] for s in sessions})==1
    if not sessions_ok:issues.append("战役包含不同角色记录，请核对存档绑定")
    return dict(issues=issues,sessions=sessions,generated=now().isoformat(timespec="seconds"),clips=clips,
                matched=sum("seq" in c for c in clips),direct=sum(c.get("confidence") in ("exact","same-action") for c in clips),
                name=book["name"],hero=book["hero"])

def render(folder,dbfile):
    with closing(sqlite3.connect(dbfile.as_uri()+"?mode=ro",uri=True,timeout=1)) as db:
        report=collect(db,read(folder/"campaign"/"journey.json"))
    blob=json.dumps(report,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    template=(HERE/"web"/"replay.html").read_text("utf8")
    assert template.count("__CLIPS__")==1
    atomic(folder/"REPLAY.html",template.replace("__CLIPS__",blob.replace("<",r"\u003c")))
    count=len(report.pop("clips"))
    report.update(total=count)
    atomic(folder/"replay-check.json",report)
    print(json.dumps(dict(records=count,matched=report["matched"],events=sum(s["total"] for s in report["sessions"]),
          actions=sum(s["actions"] for s in report["sessions"]),issues=report["issues"]),ensure_ascii=False),flush=True)

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("profile")
    ap.add_argument("--watch",action="store_true")
    a=ap.parse_args()
    folder,_=locate(a.batch)
    if not re.fullmatch(r"[A-Za-z0-9_-]+",a.profile):raise ValueError("Invalid profile")
    dbfile=(ROOT/".win"/"ai"/a.profile/"battle.sqlite3").resolve()
    if dbfile.parent.parent!=(ROOT/".win"/"ai").resolve() or not dbfile.is_file():raise ValueError("No database")
    prev=None
    while True:
        final=not a.watch or read(folder/"clock.json")["phase"] in ("finished","stopped")
        stamp=((folder/"campaign"/"journey.json").stat().st_mtime_ns,(HERE/"web"/"replay.html").stat().st_mtime_ns)
        if final or stamp!=prev:
            try:
                render(folder,dbfile)
                prev=stamp
            except OSError:
                if final:raise
        if final:break
        time.sleep(25)
