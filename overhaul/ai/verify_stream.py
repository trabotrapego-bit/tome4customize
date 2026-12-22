"""Replay a finished QA session, never the player's active database."""
import argparse
from contextlib import closing,contextmanager
import json
from pathlib import Path
from statistics import median
import uuid
import threading
import time
from urllib.request import urlopen
from ai import Archive, Handler, ThreadingHTTPServer, WORK, valid_name
from database import Store
from verify_reports import match
import verify_ai as qa

SAMPLE="fixture-20261220-025339-675598-xBe0"


@contextmanager
def scratch_dir():
    # Inherit project ACLs. Python 3.13 mkdtemp uses a private Windows ACL.
    folder=qa.OUT.resolve()/("scratch-"+uuid.uuid4().hex)
    folder.mkdir()
    assert folder.resolve().parent==qa.OUT.resolve()
    yield folder
    for name in ("events.sqlite3","gap.sqlite3"):
        (folder/name).unlink(missing_ok=True)
    folder.rmdir()


def load(profile):
    folder=WORK/valid_name(profile)
    if not (folder/".disposable").is_file():raise ValueError("Disposable QA profile required")
    source=Store.archive(folder/"battle.sqlite3")
    with closing(source.connect()) as db:
        rows=db.execute("""SELECT tick, action, kind, zone, depth, level, data
          FROM events WHERE run=? ORDER BY id""",(source.run,)).fetchall()
    return source,[dict(n=i,t=t,a=a,e=k,z=z,d=d,lvl=lvl,data=json.loads(data))
                   for i,(t,a,k,z,d,lvl,data) in enumerate(rows,1)]


def replay(folder,events,limit,packet,expected):
    class Writer(Store):
        batch_rows=limit
        writes=0
        def packets(self):
            for v in super().packets():
                if not isinstance(v,tuple):self.writes+=1
                yield v
    path=folder/"events.sqlite3"
    w=Writer(path,"test","Test","qa")
    start=time.perf_counter()
    checkpoint=len(events)//(2*packet)*packet
    for i in range(0,len(events),packet):
        if i==checkpoint:w.put(("test","test-zone",1,5,100,"[]"))
        w.put(events[i:i+packet])
    w.close()
    elapsed=1000*(time.perf_counter()-start)
    assert not w.fault and w.committed==len(events),(w.fault,w.committed)
    with closing(w.connect()) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert db.execute("SELECT known FROM known_places WHERE zone='test-zone'").fetchone()[0]==5
        assert tuple(db.execute("SELECT count(*),max(seq) FROM events").fetchone())==(len(events),len(events))
    match(w.query("summary",{}),expected)
    return round(elapsed,3),w.writes


def bench(profile,repeat,limits,packet):
    src,events=load(profile)
    expected=src.query("summary",{})
    runs={str(n):[] for n in limits}
    for index in range(repeat):
        for limit in limits if index%2==0 else reversed(limits):
            with scratch_dir() as folder:
                runs[str(limit)].append(replay(folder,events,limit,packet,expected))
    return dict(profile=profile,events=len(events),packet=packet,
                ms={k:median(x[0] for x in v) for k,v in runs.items()},
                writes={k:median(x[1] for x in v) for k,v in runs.items()},samples=runs)


def http(profile):
    archived=Archive(profile)
    with ThreadingHTTPServer(("127.0.0.1",0),Handler) as server:
        server.host=archived
        thread=threading.Thread(target=server.serve_forever,args=(.05,),daemon=True)
        thread.start()
        def get(route):
            with urlopen(f"http://127.0.0.1:{server.server_port}/api/"+route,timeout=12) as res:return res.read()
        try:
            first=get("state")
            s=json.loads(first)
            small=get("state?since="+s["snapshot"])
            assert json.loads(small)["unchanged"] and get("state?since=stale")==first
            stats=dict(state=len(first),unchanged=len(small))
            for fmt in ("csv","jsonl"):
                rows=list(archived.db.export({"format":fmt}))
                expected=b"".join(rows)
                blocks=list(archived.db.export_chunks({"format":fmt}))
                assert get("export?format="+fmt)==expected==b"".join(blocks)
                stats[fmt]=dict(rows=len(rows),bytes=len(expected),writes=len(blocks))
            return stats
        finally:
            server.shutdown()
            thread.join()


def gaps():
    with scratch_dir() as folder:
        w=Store(folder/"gap.sqlite3","test","Q","qa")
        w.put([dict(n=2,t=1,a=1,e="action",data={})])
        w.close()
        assert "Missing event" in w.fault and w.committed==0
        with closing(w.connect()) as db:
            assert db.execute("SELECT count(*) FROM events").fetchone()[0]==0
            assert db.execute("SELECT fault FROM sessions").fetchone()[0]==w.fault
        return True


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profile",default=SAMPLE)
    ap.add_argument("--repeat",type=int,default=3)
    ap.add_argument("--limits",type=int,nargs="+",default=[1,128,512])
    ap.add_argument("--packet",type=int,default=8)
    a=ap.parse_args()
    assert a.packet>0 and a.repeat>0 and all(n>0 for n in a.limits)
    qa.OUT.mkdir(parents=True)
    print(qa.OUT,flush=True)
    qa.save_report("http",http(a.profile))
    qa.save_report("gapRejected",gaps())
    qa.save_report("writer",bench(a.profile,a.repeat,a.limits,a.packet))


if __name__=="__main__":main()
