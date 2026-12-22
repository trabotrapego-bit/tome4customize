"""Check batch growth on independent saves and measure local control replies."""
import argparse
import json
import shutil
from statistics import median
import time
import verify_ai as qa
from ai import WORK
from database import compact
from growth import progress, points
from mission import Mission
from verify_classes import SAVES, timed


def measure(cmd,**args):
    samples=[]
    for _ in range(11):
        t=time.perf_counter()
        result=qa.ask(cmd,**args)
        samples.append((time.perf_counter()-t)*1000)
    return dict(bytes=len(compact(result).encode("utf8")),medianMs=round(median(samples),3))


def reject(**args):
    try:qa.ask("growth",op="apply",**args)
    except RuntimeError as e:return str(e)
    raise AssertionError("Accepted invalid equipment order")


def check(probe=False):
    start=qa.ask("growth-state")
    preview=qa.ask("growth")
    assert preview["rev"]==start["rev"] and not preview.get("stop"),preview
    assert preview["points"]==points(start["player"]) and not preview["spentActions"]
    if probe:
        values=dict(inspectMap=measure("inspect",map=True),growth=measure("growth"),
                    unchanged=measure("growth",since=preview["ticket"]))
    assert qa.ask("growth",since=preview["ticket"])["unchanged"]
    assert "not in review" in reject(wear=[-1],ticket=preview["ticket"])
    r=qa.ask("growth",op="apply",ticket=preview["ticket"],allocate=True,equip=True)
    after=qa.ask("growth-state")
    assert r["rev"]==after["rev"] and r["points"]==points(after["player"])
    assert r["spentActions"]==after["actions"]-start["actions"]
    changes=progress(start["player"],after["player"])
    assert r.get("allocated")== (changes if any(changes.values()) else None),(r,changes)
    assert all(any(o["worn"] and o["location"]==w["slot"] and o["name"]==w["name"]
                   for o in after["player"]["gear"]) for w in r.get("worn",[]))
    if preview["rev"]!=r["rev"]:
        assert "stale" in reject(equip=True,ticket=preview["ticket"])
    assert qa.ask("growth",since=r["ticket"])["unchanged"]
    record=dict(before=preview,receipt=r)
    if probe:
        record.update(measure=values,inventory=qa.ask("growth",full=True)["candidates"])
        # Use the actual offers from this game. The second bag index changes
        # when the original engine sorts the first piece into its slot.
        selected=[o for o in r["candidates"] if o["wearable"] and not o["replace"]
                  and o["slot"] in ("CLOAK","FEET") and o.get("reason")=="unscored-effect"]
        if len(selected)==2:
            refs=[o["ref"] for o in selected]
            assert "conflicting" in reject(wear=[refs[0],refs[0]],ticket=r["ticket"])
            manual=qa.ask("growth",op="apply",wear=refs,ticket=r["ticket"],since=r["ticket"])
            assert set(refs)<=set(manual["removed"]) and len(manual["worn"])==2,manual
            worn=qa.ask("growth-state")["player"]["gear"]
            assert all(any(o["ref"]==v["ref"] and o["worn"] and o["location"]==v["slot"] for o in worn)
                       for v in selected)
            record["selected"]=manual
    return record


def test(hero):
    profile=f"fixture-{qa.STAMP}-g{hero[:2]}"
    src=WORK/SAVES[hero]
    shutil.copytree(src/"home" if (src/"home").is_dir() else src,WORK/profile/"home")
    (WORK/profile/".disposable").touch()
    name="Voyager" if hero=="Archer" else "Test"+hero
    with qa.engine(profile,name,True):
        first=check()
        row=timed(Mission(qa.PORT),10,False)
        if row["reason"]=="time-limit":
            (qa.OUT/"timeout.json").write_text(json.dumps(row,ensure_ascii=False,indent=2),"utf8")
            raise SystemExit("STOP time-limit")
        assert row["complete"],row
        final=check(True)
        qa.save_report(hero,dict(profile=profile,measure=final["measure"],seconds=row["seconds"],
                                entry=first,exit=final))
    qa.integrity(profile)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port",type=int,default=17648)
    ap.add_argument("--heroes",nargs="+",choices=list(SAVES),default=["Berserker","Alchemist"])
    args=ap.parse_args()
    qa.PORT=args.port
    if (WORK/f"{qa.PORT}.key").exists():ap.error("Port in use")
    qa.OUT.mkdir(parents=True)
    print(qa.OUT,flush=True)
    for hero in args.heroes:test(hero)
