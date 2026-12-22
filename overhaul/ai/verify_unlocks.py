"""Audit a fresh all-unlocks birth screen using the same UI trees as a player."""
import argparse
import json
from ai import call,DEFAULT_PORT,WORK
from checkpoints import atomic,now
from unlock import reviewed,flags,PACKAGE,MANIFEST

def audit(port):
    def select(**values):
        return call("birth-options",port,**values)["options"]
    state=call("wait",port,timeout=30)
    if state["phase"]!="birth":raise RuntimeError("Use a fresh birth screen")
    options=select()
    worlds=options["world"]
    choices={}
    jobs=set()
    for world in worlds:
        o=select(world=world,sex="Male",difficulty="Normal")
        row=choices[world]=dict(difficulty=o["difficulty"],permadeath=o["permadeath"],races={})
        for race in o["races"]:
            sub=race["id"]
            r=select(race=race["parent"],subrace=sub,sex="Male")
            assert r["selected"]["subrace"]==sub and r["selected"]["world"]==world
            rows=row["races"][sub]=[c["id"] for c in r["classes"]]
            jobs.update(rows)
    main=choices["Maj'Eyal"]
    assert {"Infinite","Arena"}<=set(worlds)
    assert {"Insane","Madness"}<=set(main["difficulty"])
    assert {"Skeleton","Ghoul","Ogre","Yeek","Runic Golem"}<=set(main["races"])
    assert "Stone Warden" in main["races"]["Dwarf"]
    assert "Stone Warden" not in main["races"]["Cornac"]
    assert {"Adventurer","Wanderer","Archmage","Necromancer"}<=set(main["races"]["Skeleton"])
    assert main["races"]["Runic Golem"]==["None"]
    select(world="Maj'Eyal",race="Human",subrace="Cornac",sex="Female",difficulty="Normal",
           permadeath="Adventure",subclass="Archer",**{"class":"Warrior"})
    keys,extra=flags()
    result=dict(tested=now().isoformat(),port=port,flags=len(keys),extra=extra,choices=choices,
                jobs=sorted(jobs-{"None"}),packageChecked=PACKAGE.exists())
    if PACKAGE.exists():assert reviewed()==json.loads(MANIFEST.read_text("utf8"))
    print("jobs",len(result["jobs"]),"flags",len(keys),"package",result["packageChecked"])
    for world,row in choices.items():
        print(world,len(row["races"]),sum(len(v) for v in row["races"].values()),row["difficulty"])
    return result

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port",type=int,default=DEFAULT_PORT)
    args=parser.parse_args()
    atomic(WORK/"unlock-report.json",audit(args.port))
