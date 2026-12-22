"""Test defensive rules in a fully generated level with the same public starting state."""
import argparse
from copy import deepcopy
import time
from checkpoints import locate,atomic
from paired import Expedition,digest,extract,trial_path,public_state,fingerprint,marker
from battle import verify_plans,PLANS
from verify_loadout import audit
import verify_ai as qa


def previous(battle):
    plan=deepcopy(battle)
    rules=plan["plan"]["rules"]
    summon=0
    for rule in list(rules):
        if rule.get("skill")=="T_CALL_OF_THE_CRYPT":summon+=1
        if rule.get("skill")=="@ghostwalk" or rule.get("skill")=="T_CALL_OF_THE_CRYPT" and summon>1:
            rules.remove(rule)
        if rule.get("skill")=="T_BONE_ARMOUR":
            conditions=rule["when"]["any"]
            conditions[:]=[test for test in conditions if "cooldown" not in test]
    assert summon==2 and len(battle["plan"]["rules"])==len(rules)+2
    return plan


def test(folder,record,arm):
    profile=f"trial-watch{len(record['samples'])}-{qa.STAMP}"
    extract(folder,record["save"],profile)
    with qa.engine(profile,record["name"],True):
        a=Expedition(trial_path(folder,profile),qa.PORT)
        assert a.hero=="Necromancer"
        initial=public_state(a)
        initial["visible"]=sorted(a.state["visible"],key=lambda o:(o["x"],o["y"],o["name"]))
        assert fingerprint()==record["version"]
        assert digest(initial)==record.setdefault("initial",digest(initial))
        if arm=="A" and record["contrast"]=="cold":
            rules=a.policy["battle"]["plan"]["rules"]
            rule=next(r for r in rules if r.get("skill")=="@wait" and "resist" in r.get("when",{}))
            assert rule["when"]["resist"]["COLD"]["min"]>60
            rules.remove(rule)
            next(r for r in rules if r["skill"]=="T_CHILL_OF_THE_TOMB")["when"].pop("resist")
        elif arm=="A" and record["contrast"]=="cone":
            assert sum(bool(rule.pop("aimCone",False)) for rule in a.policy["battle"]["plan"]["rules"])==2
        elif arm=="A":
            a.policy["battle"]=previous(a.policy["battle"])
        plan=a.policy["battle"]
        assert plan["pickup"] and plan["danger"]==record.setdefault("danger",plan["danger"])
        verify_plans({k:plan[k] for k in PLANS if k in plan},a.hero)
        assert digest(plan)==record.setdefault(arm,digest(plan))
        t=time.perf_counter()
        a.follow(limit=96,loot=True,checkpoint=True,until_exit=True)
        seconds=time.perf_counter()-t
        s=a.state
        loc=initial["area"]
        history=a.book["history"]
        clears=[v for v in history if v.get("cleared") and v["area"]==loc and not v.get("invalidated")]
        passed=marker(s)!=loc and s["zone"]!="eidolon-plane"
        row=dict(arm=arm,profile=profile,total=round(seconds,4),at=marker(s),phase=s["phase"],
                 cleared=bool(clears),descended=passed,complete=bool(clears and passed),
                 halt=a.book.get("halt"),reason=s["reason"],known=clears[0]["end"]["known"] if clears else s["map"]["known"],
                 hp=round(s["player"]["hp"],2),saved=any(h["op"]=="save" and h["end"]["reason"]=="saved" for h in history),
                 operations=[(h["op"],h["end"]["reason"],h["actions"]) for h in history])
        if row["complete"]:assert row["saved"]
        while a.state["phase"]=="dialog":
            if not a.decide_dialog():raise RuntimeError(a.state["dialog"])
    row.update(audit(profile,loc))
    print({k:v for k,v in row.items() if k not in ("operations","tactics")},flush=True)
    return row


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    for k in ("batch","save","name"):ap.add_argument(k)
    ap.add_argument("--pairs",type=int,default=2)
    ap.add_argument("--contrast",choices=("defense","cone","cold"),default="cold")
    ap.add_argument("--port",type=int,default=17649)
    args=ap.parse_args()
    qa.PORT=args.port
    if (qa.WORK/f"{qa.PORT}.key").exists():ap.error("Port already occupied")
    qa.OUT.mkdir(parents=True)
    root,_=locate(args.batch)
    dest=root/"frontline"/(qa.STAMP+".json")
    dest.parent.mkdir(exist_ok=True)
    record=dict(version=fingerprint(),save=args.save,name=args.name,contrast=args.contrast,samples=[])
    print(dest,flush=True)
    for i in range(args.pairs):
        for flag in ("AB" if not i%2 else "BA"):
            sample=test(root,record,flag)
            record["samples"].append(sample)
            atomic(dest,record)
            if sample["halt"] or sample["total"]>=10:raise RuntimeError("Floor time limit")
    print("DONE",len(record["samples"]),flush=True)
