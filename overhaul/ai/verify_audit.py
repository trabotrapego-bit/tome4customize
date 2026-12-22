"""Exercise the post-run integrity checker entirely in memory."""
from contextlib import closing
import sqlite3
from audit_night import journal
from database import SCHEMA


def trial(change="",actions=2):
    with closing(sqlite3.connect(":memory:")) as db:
        db.executescript(SCHEMA)
        db.execute("insert into sessions(session,closed,events) values('u','now',4)")
        for i,(kind,action,data) in enumerate((
                ("action",1,"{}"),("tactic",1,'{"name":"enemy","preferred":2}'),
                ("damage",1,'{"unit":"player","loss":7}'),("action",2,"{}")),1):
            db.execute("insert into events(session,seq,kind,action,data) values('u',?,?,?,?)",(i,kind,action,data))
        if change:db.execute(change)
        return journal(db,{"rows":[dict(complete=False,actions=actions)]})


if __name__=="__main__":
    counts,issues,tail,*_=trial()
    assert not issues and counts["events"]==4 and counts["taken"]==7 and counts["prefer"]==1
    assert len(tail)==2 and tail[-1][-1]==7
    for sql in ("delete from events where seq=2","update events set seq=0 where seq=1",
                "update events set action=1 where seq=4","update sessions set events=5",
                "update sessions set closed=null","update sessions set fault='test'",
                "update events set session='other' where seq=1"):
        assert trial(sql)[1],sql
    assert trial(actions=3)[1]
    print("Closed fixture accepted. Eight malformed journals rejected.")
