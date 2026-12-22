"""Same-save policy comparison for an unresolved fight with real loot and floor completion."""
import argparse
from collections import Counter
from pathlib import Path
import json
import os
import sqlite3
import time
import verify_ai as qa
from battle import PLANS,verify_plans
from checkpoints import atomic,locate
from paired import Expedition,digest,fingerprint,public_state,safe,marker,enemies
from resume_field import unpack
from save_points import verify
from verify_loadout import audit
from voyage import cruise,segment_stats,clock_ms
from sync_guard import replay_batches
from ai import call


def without(policy,skills):
    # Only remove the selected stand-alone rules. Leave safety and pickup unchanged.
    changed=set()
    for k in PLANS:
        for rule in list(policy.get(k,{}).get("rules",[])):
            match=rule.get("skill") if rule.get("skill") in skills else rule.get("label")
            if match in skills:
                policy[k]["rules"].remove(rule)
                changed.add(match)
    assert set(skills)==changed,(skills,changed)


def receipts(profile,area):
    summary=audit(profile,area)
    zone,floor=area.rsplit(":",1) if area else (None,0)
    with sqlite3.connect((qa.WORK/profile/"battle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
        rows=db.execute("SELECT action,kind,data FROM events WHERE (? IS NULL OR (zone=? AND depth=?)) AND kind in ('tactic','order','damage','death','effect-') ORDER BY seq",(zone,zone,int(floor)))
        opening=[]
        impacts=[]
        rolls=[]
        killed=[]
        for action,kind,data in rows:
            e=json.loads(data)
            if action<=10 and (kind=="tactic" or kind=="effect-" and e.get("unit")=="player"):
                opening.append([action,kind,e.get("skill") or e.get("effect")])
            if kind=="damage" and e.get("unit")=="player" and e["loss"]>0:
                impacts.append([action,e.get("source"),round(e["loss"],2),round(e["after"],2)])
            if kind=="tactic" and e.get("landing"):
                rolls.append(dict(action=action,skill=e["skill"],range=e.get("range"),hp=e["hp"],
                                  instant=e["instant"],landing=e["landing"]))
            if kind=="order" and e.get("landing"):
                rolls.append(dict(action=action,skill=e["skill"],accepted=e["ok"],landing=e["landing"]))
            if kind=="death" and e.get("unit")!="player":killed.append(e["name"])
    summary.update(landings=rolls,damage=impacts,killed=killed,opening=opening)
    return summary


def test(folder,r,arm):
    # A level change can leave a question on the screen. Only an isolated
    # disposable profile may quit there, without answering or saving it.
    profile=safe(f"fixture-defense{len(r['samples'])}-{qa.STAMP}")
    src=folder/"saves"/(safe(r["save"])+".zip")
    meta=verify(src)
    assert meta["signature"]==r["signature"]
    dest=qa.WORK/profile
    trial=folder/"paired"/profile
    trial.mkdir(parents=True)
    dest.mkdir()
    unpack(src,meta,dest/"home")
    (dest/".disposable").touch(exist_ok=False)
    atomic(trial/"source.json",dict(snapshot=r["save"],signature=meta["signature"],profile=profile,character=meta["character"]))
    print(profile,r["save"],meta["signature"][:16],flush=True)
    if r.get("orders"):
        target=trial/"campaign"
        target.mkdir()
        atomic(target/"orders.json",r["orders"])
    pair=len(r["samples"])//2
    if r.get("ambientPairs") or r.get("displayPairs"):
        # Compare replicas within the same mode. Alternate the mode that
        # runs first for successive seeds. Never compare two unlike streams.
        stock=pair%2==pair//2%2
        if r.get("ambientPairs"):
            os.environ["TOME_AI_SHARED_DISPLAY"]="1"
            os.environ["TOME_AI_TEST_AMBIENT"]="1" if stock else "0"
        elif stock:os.environ["TOME_AI_SHARED_DISPLAY"]="1"
        else:os.environ.pop("TOME_AI_SHARED_DISPLAY",None)
        pair//=2
    if r.get("seed") is not None:
        assert (dest/".disposable").is_file()
        atomic(dest/"fixture-seeds.json",dict(seed=r["seed"],pair=pair))
    vision=r.get("visionActions")
    if vision or r.get("drawTrace"):
        os.environ["TOME_AI_VISION_TEST"]="stock" if arm=="A" or r.get("drawTrace") else "fast"
    with qa.engine(profile,r["name"],True):
        a=Expedition(trial,qa.PORT)
        s=a.state
        if s["phase"]!="ready":
            # A load can still be settling after the first host snapshot.
            # Observe only. Never answer a dialog or advance an action here.
            for _ in range(10):
                time.sleep(.05)
                s=a.m.state=a.m.observe()
                if s["phase"]=="ready":break
            if s["phase"]!="ready" or s["actions"]!=0:
                raise RuntimeError(("Unsettled fixture",s["phase"],s["reason"],s.get("dialog"),s["actions"]))
        initial=public_state(a)
        initial["visible"]=sorted(s["visible"],key=lambda o:(o["x"],o["y"],o["name"]))
        initial["loadLimit"]=s["player"]["maxLoad"]
        area=marker(s)
        assert digest(initial)==r.setdefault("initial",digest(initial)) and s["phase"]=="ready"
        assert area==r.setdefault("area",area) and fingerprint()==r["version"]
        battle=a.policy["battle"]
        if "recoverCapacity" in (r.get("skills") or []):
            carriers=call("growth-state",qa.PORT)["player"].get("carriers",[])
            r.setdefault("capacityChecks",[]).append([dict(ready=c.get("ready"),control=c.get("canControl"),
                choices=c.get("capacityGear",[])) for c in carriers])
        if arm=="A" and not r.get("rescue") and not vision and not r.get("replicas"):
            if "breakIce" in r["skills"]:
                r.setdefault("icePolicy",a.policy["travel"].pop("breakIce"))
            if "protectedTumble" in r["skills"]:
                original=a.policy["travel"].pop("protectedTumble")
                assert original is True
            if "partyReserve" in r["skills"]:
                r.setdefault("reservePolicy",a.policy["supplies"].pop("partyReserve"))
            if "recoverCapacity" in r["skills"]:
                original=a.policy["supplies"]["partyReserve"].pop("recoverCapacity")
                assert original is True
            if "adjacentSweep" in r["skills"]:
                rule=next(v for v in battle["plan"]["rules"] if v.get("skill")=="T_FEARLESS_CLEAVE")
                original=rule["when"].pop("minAdjacentFoes"),rule["when"].pop("maxAdjacentAllies")
                assert original==(2,0)
            for field in ("clearTerrain","searchCells"):
                if field in r["skills"]:
                    disabled=0
                    for key in PLANS:
                        for step in battle.get(key,{}).get("rules",[]):
                            if step.pop(field,None):
                                if field=="clearTerrain":step.pop("searchCells",None)
                                disabled+=1
                    assert disabled>0
            flags=[k for k in r["skills"] if k.startswith("EFF_")]
            if flags:
                for k in flags:a.policy["supplies"]["purge"].remove(k)
                a.refresh_tools()
            without(battle,[skill for skill in r["skills"] if skill not in ("breakIce","protectedTumble","partyReserve","recoverCapacity","adjacentSweep","clearTerrain","searchCells") and skill not in flags])
        assert battle["pickup"] and battle["danger"]==r.setdefault("danger",battle["danger"])
        verify_plans({k:battle[k] for k in PLANS if k in battle},a.hero)
        assert digest(a.policy)==r.setdefault(arm,digest(a.policy))
        if r.get("replicas"):assert r[arm]==r.setdefault("policy",r[arm])
        t=time.perf_counter()
        if vision:
            assert digest(a.policy)==r.setdefault("policy",digest(a.policy))
            def segment(deadline,extra):
                if not enemies(a.state) and a.state["player"]["hp"]>=a.state["player"]["maxhp"]*.92:
                    if not a.m.develop(deadline):return
                opts=dict(battle,profile=True,timeoutMs=max(1,int((deadline-time.perf_counter())*1000)))
                a.m.do("run",task="floor",limit=vision,**opts)
            a.stage("vision",segment,"floor")
        elif r.get("route"):
            assert s["zone"]=="wilderness"
            route=dict(startIndex=0,remaining=r["route"].copy(),direction=[0,0],endWorld=True,arrivalOnly=r.get("arrivalOnly",False),
                       destinations=[],finished=[],waits=[],sent=clock_ms())
            engine_start=s["activeMs"]
            result=cruise(a,route)
        elif r.get("rescue"):
            # A single explicit decision in a disposable clone. No auto
            # continuation, even if the resulting HP exceeds the danger gate.
            full=a.m.observe(True)
            options={t["id"]:t for t in full["player"]["skills"] if not t.get("cooldown")
                     and not t.get("short") and not t.get("blocked") and t["mode"]=="activated"}
            heal,escape=r["rescue"]
            assert heal in options and options[escape].get("landing")
            assert enemies(s) and s["rev"]==full["rev"]
            if arm=="A":a.act("skill",skill=heal,self=True)
            else:a.act("skill",skill=escape,**options[escape]["landing"])
        else:
            if r.get("openSelf"):
                full=a.m.observe(True)
                assert full["rev"]==s["rev"] and enemies(s)
                assert any(t["id"]==r["openSelf"] and not t.get("cooldown") and not t.get("short")
                           and not t.get("blocked") and t["mode"]=="activated" for t in full["player"]["skills"])
                a.act("skill",skill=r["openSelf"],self=True)
            if a.state["phase"]=="ready" and not a.book.get("halt"):
                a.follow(96,loot=True,checkpoint=True,until_exit=True)
        wall=round(time.perf_counter()-t,6)
        s=a.state
        f=a.book["floors"].get(area,{})
        waits=sum(bool(h.get("waitForCarrier")) for h in a.book["history"])
        sample=dict(profile=profile,arm=arm,wall=wall,halt=a.book.get("halt"),result=s["reason"],area=marker(s),
                    load=[s["player"]["load"],s["player"]["maxLoad"]],carrierWaits=waits,
                    known=f.get("known"),clear=bool(f.get("done")),hp=round(s["player"]["hp"],2),
                    position=[s["player"]["x"],s["player"]["y"]],
                    phase=s["phase"],frozen="EFF_FROZEN" in s["player"]["effects"],
                    threats=[(v["name"],round(v["hp"],1)) for v in enemies(s)],
                    lines=s.get("lines",[])[-4:],operations=Counter(x["op"] for x in a.book["history"]),
                    choices=[x["choice"] for x in a.book["history"] if x.get("choice")],
                    dialog=s.get("dialog"),quests=[(q.get("id"),q.get("status")) for q in a.m.observe(True).get("quests",[])])
        if r.get("arrivalOnly"):
            sample.update(public=digest(public_state(a)))
        if vision:
            cost=s.get("cost",{})
            sample.update(cost=cost,public=digest(public_state(a)),known=s.get("map",{}).get("known"))
            assert (cost.get("detail",{}).get("fastSight",0)>0)==(arm=="B" and not r.get("drawTrace")),cost
        if r.get("route"):
            visits=segment_stats(a,route)
            complete=(result=="complete" and s["zone"]=="wilderness" and s["reason"]=="saved"
                      and len(route["destinations"])==len(r["route"]) and len(route["finished"])>=len(r["route"]))
            sample.update(clear=complete,result=result,visits=visits,engine=(s["activeMs"]-engine_start)/1000,
                          destinations=route["destinations"],finished=route["finished"],codexCalls=0,
                          known=[v.get("known") for v in visits if v["area"]!=area])
            if any(v["area"]!=area and (v["end"]-v["entered"])>=10000 for v in visits):
                sample["halt"]=sample["halt"] or "visit over budget"
        if r.get("rescue"):
            p=s["player"]
            sample.update(landing=options[escape]["landing"],position=[p["x"],p["y"]],
                          margin=round(p["hp"]-p.get("dieAt",0),2),
                          nearest=min((max(abs(e["x"]-p["x"]),abs(e["y"]-p["y"])) for e in enemies(s)),default=None))
    sample.update(receipts(profile,None if r.get("route") else area))
    if r.get("ambientPairs"):sample.update(ambient=stock,seedPair=pair)
    if r.get("displayPairs"):sample.update(sharedDisplay=stock,seedPair=pair)
    if r.get("seed") is not None:
        with sqlite3.connect((dest/"battle.sqlite3").resolve().as_uri()+"?mode=ro",uri=True) as db:
            sample["batches"]=replay_batches(db,r["seed"],pair)
        if len(r["samples"])%2:
            left,right=r["samples"][-1]["batches"],sample["batches"]
            n=next((i for i,(x,y) in enumerate(zip(left,right)) if x!=y),min(len(left),len(right)))
            r.setdefault("comparisons",[]).append(dict(pair=len(r["samples"])//2+1,seed=left[0]["seed"],matched=n,
                equal=n==len(left)==len(right),first=[v[n] if n<len(v) else None for v in (left,right)]))
    if r.get("route") and sample["deaths"]:sample["clear"]=False
    if r.get("rescue") and sample["deaths"]:
        # A death transition may show a full health bar in the Eidolon Plane.
        sample.update(hp=None,margin=None,position=None,nearest=None)
    return sample


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("save")
    mode=ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--without",nargs="+")
    mode.add_argument("--replicas",action="store_true",help="Replay the same policy in both seeded copies")
    mode.add_argument("--rescue",nargs=2,metavar=("HEAL","ESCAPE"))
    mode.add_argument("--vision-actions",type=int,help="Profile matched action segments on the candidate engine")
    ap.add_argument("--draw-trace",action="store_true",help="Log RNG call sites on two stock-vision candidate runs")
    ap.add_argument("--ambient-pairs",action="store_true",help="Alternate duplicate stock and quiet runs per seed")
    ap.add_argument("--display-pairs",action="store_true",help="Compare duplicate runs with shared and separate display RNG")
    ap.add_argument("--pairs",type=int,default=2)
    ap.add_argument("--seed",type=int,help="Seed the ordered batches in each matched pair, only in test copies")
    ap.add_argument("--orders",type=Path)
    ap.add_argument("--route",nargs="+",help="Compare the entire route, including return to the world map and save")
    ap.add_argument("--open-self",help="Same explicit self-targeted skill before both policy arms in disposable clones")
    ap.add_argument("--port",type=int,default=17649)
    args=ap.parse_args()
    if args.replicas and args.seed is None:ap.error("--replicas requires --seed")
    if args.draw_trace and not (args.vision_actions or args.replicas and args.route):
        ap.error("--draw-trace requires --vision-actions or --replicas --route for the trip to the first entry")
    if args.ambient_pairs and args.display_pairs:ap.error("Choose just one rendering test")
    if (args.ambient_pairs or args.display_pairs) and (not args.draw_trace or args.pairs<2 or args.pairs%2):
        ap.error("Rendering tests require --draw-trace and an even positive pair count")
    if args.seed is not None and not 0<=args.seed<2**31:ap.error("seed out of range")
    if args.vision_actions is not None and (args.seed is None or not 1<=args.vision_actions<=10000 or args.route or args.open_self):
        ap.error("Vision requires a seed and an action limit, no route or opening action")
    if args.open_self and args.rescue:ap.error("--open-self requires --without")
    if args.route and (args.rescue or args.open_self):ap.error("--route requires --without and no opening action")
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    root,_=locate(args.batch)
    meta=verify(root/"saves"/(safe(args.save)+".zip"))
    dest=root/("draws" if args.draw_trace else "vision" if args.vision_actions else "defense")/(qa.STAMP+".json")
    dest.parent.mkdir(exist_ok=True)
    r=dict(version=fingerprint(),save=args.save,signature=meta["signature"],name=meta["character"],seed=args.seed,
           skills=args.without or [],replicas=args.replicas,rescue=args.rescue,openSelf=args.open_self,route=args.route,
           orders=json.loads(args.orders.read_text("utf8")) if args.orders else None,samples=[])
    if args.vision_actions or args.draw_trace:
        if args.route:r["arrivalOnly"]=True
        if args.draw_trace:
            r["drawTrace"]=True
            r["ambientPairs"]=args.ambient_pairs
            r["displayPairs"]=args.display_pairs
            os.environ["TOME_AI_DRAW_TRACE"]="1"
        from build_ai import CANDIDATE
        import hashlib
        r.update(visionActions=args.vision_actions,binary=hashlib.sha256(CANDIDATE.read_bytes()).hexdigest())
    print(dest,flush=True)
    for i in range(args.pairs):
        for arm in ("AB" if not i%2 else "BA"):
            if args.vision_actions or args.draw_trace:assert hashlib.sha256(CANDIDATE.read_bytes()).hexdigest()==r["binary"]
            sample=test(root,r,arm)
            r["samples"].append(sample)
            atomic(dest,r)
            print(arm,sample["result"],sample["wall"],sample["bosses"],sample["deaths"],sample["clear"],
                  sample["known"],sample["actions"],sample["alarms"],sample["hp"],
                  Counter(e["skill"] for e in sample["landings"]),flush=True)
            if sample["halt"] or not args.route and sample["wall"]>=10:raise RuntimeError("Floor time limit")
    print("PASS",len(r["samples"]))
