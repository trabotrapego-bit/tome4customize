"""One-way parity check for isolated paired instances, never a targeting input."""
import hashlib
import json
import re

KINDS={"damage","skill","action","heal","order","death","effect+","effect-","shot","melee"}


def normalize(data):
    result=dict(data)
    # Trace.lua assigns "<process start>-<saved game serial>". Keep the serial,
    # including for delayed attacks, reflections and redirected damage.
    for key in ("unit","src","owner","killer","projectile","displacedBy","redirectTo"):
        if isinstance(result.get(key),str):
            result[key]=re.sub(r"^\d+-(\d+)$",r"entity-\1",result[key])
    result.pop("decision",None)
    return result


class Comparison:
    def __init__(self,key):
        self.key=key
        self.stream=None
        self.receipt=None

    def event(self,rec):
        kind=rec["e"]
        if kind=="sync-seed":
            self.stream=hashlib.blake2b(key=self.key,digest_size=16)
            self.seed=rec["data"]["seed"]
            self.receipt=None
        if self.stream is None:return
        if kind not in KINDS and kind not in ("sync-seed","sync-result"):return
        row=[kind,rec["t"],normalize(rec["data"])]
        self.stream.update(json.dumps(row,sort_keys=True,separators=(",",":")).encode()+b"\n")
        if kind=="sync-result":
            self.receipt=(self.seed,rec["a"],self.stream.hexdigest())
            self.stream=None

    def result(self,seed,actions):
        if self.receipt and self.receipt[:2]==(seed,actions):return self.receipt[2]


def batch_seeds(base,pair):
    """One reproducible schedule per pair, shared by the two test arms."""
    step=0
    while True:
        yield (base+pair*0x4F1BBCDD+step*0x1E3779B1)%(2**31)
        step+=1


def fixture_schedule(profile):
    if not profile.name.startswith("fixture-defense") or not (profile/".disposable").is_file():return None
    path=profile/"fixture-seeds.json"
    if not path.is_file():return None
    req=json.loads(path.read_text("utf8"))
    if any(type(req.get(k))!=int or not 0<=req[k]<2**31 for k in ("seed","pair")):
        raise ValueError("Invalid fixture schedule")
    return batch_seeds(req["seed"],req["pair"])


def replay_batches(db,base,pair):
    """Read only closed test runs. Any incomplete marker invalidates the check."""
    assert not db.execute("SELECT 1 FROM sessions WHERE closed IS NULL OR fault IS NOT NULL").fetchone()
    verifier=Comparison(b"ToME AI fixture")
    stream=batch_seeds(base,pair)
    result=[]
    active=None
    for seq,kind,tick,action,area,raw in db.execute(
        "SELECT seq,kind,tick,action,zone||':'||depth,data FROM events ORDER BY seq"):
        if kind not in KINDS and kind not in ("sync-seed","sync-result"):continue
        data=json.loads(raw)
        if kind=="sync-seed":
            assert active is None and data["seed"]==next(stream),(seq,data)
            active=dict(seed=data["seed"],verb=data.get("verb"),area=area,start=action)
        if active is None:
            assert kind!="sync-result" and kind!="action",(seq,kind)
            continue
        verifier.event(dict(e=kind,t=tick,a=action,data=data))
        if kind=="sync-result":
            receipt=verifier.result(active["seed"],action)
            assert receipt and data.get("draws") is not None
            result.append(dict(**active,draws=data["draws"],end=action,receipt=receipt))
            active=None
    assert result and active is None
    return result
