"""Tests run only on synthetic public snapshots, without loading any user save."""
from types import SimpleNamespace
from expedition import controlled_wait,Expedition,timings,descent,air_path,breathing_item,retreat_path
from battle import preset,verify_plans,PLANS
from datetime import datetime,timedelta

def exposed(hp=99,foes=2,distance=3,rank=2,fx=None):
    p=dict(x=2,y=3,hp=hp,maxhp=100,effects=fx or {},shield=0)
    return dict(phase="ready",actions=0,player=p,visible=[dict(x=2+distance,y=3+i,rank=rank,hostile=True)
                                                        for i in range(foes)])

def check_protected_tumble():
    from copy import deepcopy
    def scenario(case):
        a=Expedition.__new__(Expedition)
        a.book={"halt":case=="halt"}
        a.policy={"battle":{"plan":{"rules":[1]},"danger":.67 if case=="danger" else .47},
                  "travel":{"protectedTumble":case!="disabled"}}
        s=exposed(65,3,6)
        s.update(reason="withdraw",rev=4,turn=123,zone="test",depth=2,map={"points":[]})
        if case=="boss":s["visible"][0]["rank"]=4
        if case=="close":s["visible"][0]["x"]=4
        if case=="control":s["player"]["effects"]["EFF_PINNED"]={"status":"detrimental"}
        if case=="route":
            s["map"]={"points":[dict(symbol="<",name="previous",x=2,y=3)],"rows":["."*10]*10}
        a.m=SimpleNamespace(state=s)
        def observe(_):
            t=dict(mode="activated",instant=True)
            spot=dict(x=0,y=3)
            if case=="toward":spot["x"]=4
            if case=="shift" and a.state["rev"]!=4:spot["y"]=4
            return dict(rev=a.state["rev"]+int(case=="stale"),player={"skills":[
                dict(t,id="T_INFUSION:_WILD_1",instant=case!="slow"),
                dict(t,id="T_TUMBLE",landing=spot,cooldown=int(case=="cooldown"))]})
        actions=[]
        def act(verb,/,skill,**kw):
            v=a.m.state=deepcopy(a.state)
            v.update(reason="action",rev=v["rev"]+1)
            p=v["player"]
            actions.append(skill)
            if len(actions)==1:
                if case!="no-buff":p["effects"]["EFF_PAIN_SUPPRESSION"]={}
                if case=="alarm":v["reason"]="low-life"
                if case=="dialog":v["phase"]="dialog"
                if case=="time":v["turn"]+=1
                if case=="spent":v["actions"]+=1
            else:
                if case!="missed":p.update(kw)
                if case=="loss":p["hp"]-=1
                if case=="more":v["visible"].append(dict(hostile=True,x=7,y=4,rank=2))
                if case=="hidden":v["visible"]=[]
        a.m.observe=observe
        a.act=act
        ok=a.protected_tumble()
        assert a.state["actions"]==int(case=="spent")
        return ok,len(actions)
    for c in ("halt","disabled","danger","route","boss","close","control","toward","stale","slow","cooldown"):
        assert scenario(c)==(False,0),c
    for c in ("no-buff","alarm","dialog","time","spent","shift"):
        assert scenario(c)==(False,1),c
    for c in ("missed","loss","more"):
        assert scenario(c)==(False,2),c
    for c in ("success","hidden"):
        assert scenario(c)==(True,2),c
    print("PASS 22 protected tumble checks")


def check_party_reserves():
    from expedition import party_reserves
    config=preset("Alchemist")["supplies"]
    staff=dict(name="staff",type="weapon",subtype="staff",tier=1,slot="MAINHAND",
               known=True,quality="normal",weight=5,share=10,counted=True)
    main=dict(staff,share=None,worn=True)
    def options(item,load=85,room=6,worn=main,protect=None):
        return party_reserves(dict(load=load,maxLoad=84,gear=[worn,item]),config,room,protect)
    assert options(staff)==[staff] and options(dict(staff,share=None,reserveShare=4))
    assert not options(staff,load=84) and not options(staff,room=4.9) and not options(staff,protect="staff")
    assert not options(staff,worn=dict(main,subtype="sling"))
    for extra in [dict(tier=2),dict(quality="ego"),dict(quality="rare"),dict(quality="unique"),
                  dict(special=True),dict(chest=True),dict(counted=False),dict(share=None),dict(known=False),
                  dict(worn=True),dict(bonuses={"movement_speed":1}),dict(breath={"water":1})]:
        assert not options(dict(staff,**extra)),extra
    print("PASS 18 party reserve checks")

def check():
    check_protected_tumble()
    check_party_reserves()
    from mission import Mission
    from unittest.mock import patch
    m=Mission.__new__(Mission)
    m.port=17648
    m.state={"rev":1}
    with patch("mission.call",return_value={"rev":2}) as send:
        m.act("skill",skill="T_TEST",self=True)
        assert send.call_args.kwargs["order"]==dict(cmd="act",verb="skill",skill="T_TEST",self=True)
        m.batch_seed=iter((0,5)).__next__
        m.act("skill",skill="T_TEST",self=True)
        assert send.call_args.kwargs["order"]["self"] and send.call_args.kwargs["order"]["syncSeed"]==0
        m.do("run",task="floor")
        assert send.call_args.kwargs["order"]["syncSeed"]==5
    from expedition import hint_step,planned_choice,checked_answers
    from copy import deepcopy
    chat=exposed(99,0)
    chat.update(phase="dialog",zone="test",depth=1,
                visible=[dict(summoned=True,hostile=False)],
                dialog=dict(kind="mod.dialogs.Chat",speaker="Scout",text="Any plans?",
                            choices=[dict(index=8,text="a) Leave."),dict(index=13,text="b) Proceed!")]))
    plan=dict(speaker="Scout",choices=["Leave.","Proceed!"],prompt="plans?",answer="Proceed!",
              area="test:1",minLife=.98,minSummons=1)
    assert planned_choice(chat,[plan])==13
    for change in (dict(speaker="Guard"),dict(choices=["Proceed!","Leave."]),dict(choices=["Leave."]),
                   dict(prompt="Plans?"),dict(area="test:2"),dict(answer="Proceed"),dict(unknown=True)):
        assert planned_choice(chat,[dict(plan,**change)]) is None
    assert planned_choice(chat,[plan,plan]) is None
    for change in (dict(load=21,maxLoad=20),dict(hp=97),dict(resources={"air":{"suffocating":True}}),
                   dict(effects={"curse":dict(status="detrimental")})):
        assert planned_choice(dict(chat,player=dict(chat["player"],**change)),[plan]) is None
    assert planned_choice(dict(chat,visible=[]),[plan]) is None
    assert planned_choice(dict(chat,visible=chat["visible"]+[dict(hostile=True)]),[plan]) is None
    changed=deepcopy(chat)
    changed["dialog"]["choices"].append(dict(index=15,text="c) Accept."))
    assert planned_choice(changed,[plan]) is None
    assert checked_answers([plan])==[plan]
    for invalid in ({},[""],[dict(plan,area=True)],[dict(plan,minLife=.75)],
                    [dict(plan,minSummons=False)],[dict(plan,answer="Absent")],
                    [dict(plan,prompt="")],[dict(plan,choices=["Proceed!","Proceed!"])]):
        try:checked_answers(invalid)
        except ValueError:pass
        else:raise AssertionError(invalid)
    print("PASS 16 planned conversation checks and 9 order validation checks")
    step=deepcopy(chat)
    step["dialog"]["choices"].pop(0)
    step["player"].update(hp=100,effects={"aura":{"status":"detrimental"}},zoneEffects={"aura":True})
    single=checked_answers([dict(plan,onStairs=True,choices=["Proceed!"])])
    assert planned_choice(step,single,True)==13
    assert planned_choice(step,single) is None
    assert planned_choice(step,[dict(single[0],onStairs=False)],True) is None
    step["player"]["hp"]=99
    assert planned_choice(step,single,True) is None
    step["player"].update(hp=100,zoneEffects={})
    assert planned_choice(step,single,True) is None
    assert planned_choice(chat,[dict(plan,onStairs=True)],True) is None
    print("PASS 6 staircase dialog checks")
    corner=exposed(99,0)
    corner["player"].update(x=2,y=1)
    corner["map"]=dict(rows=["#####","#...#","#.#.#","###.#"],points=[])
    assert hint_step(corner,0,1)==3
    corner["map"]["points"]=[dict(x=3,y=3,symbol="!")]
    assert not hint_step(corner,0,1)
    corner["map"]["points"]=[]
    corner["visible"]=[dict(x=3,y=2)]
    assert not hint_step(corner,0,1)
    corner["visible"]=[]
    corner["map"]["rows"][2]="#.# #"
    assert not hint_step(corner,0,1)
    corner["map"]["rows"][2]="#...#"
    assert hint_step(corner,0,1)==2
    print("PASS 5 direction checks")
    path=exposed(99,0)
    path["map"]=dict(rows=["##<##","##.##","##.##","##..."],points=[dict(name="previous level",symbol="<",x=2,y=0)])
    assert [v[0] for v in retreat_path(path)]==[8,8,8]
    path["visible"]=[dict(x=3,y=1,hostile=True)]
    assert retreat_path(path) is None
    path["visible"]=[]
    path["map"]["points"][0]["crossZone"]=True
    assert retreat_path(path) is None
    path["map"]["points"][0]["crossZone"]=False
    path["map"]["points"].append(dict(symbol="!",x=2,y=1,name="trap"))
    assert retreat_path(path) is None
    def point(name,**extra):return dict(name=name,symbol=">",**extra)
    assert descent(point("way to the next level"))
    assert descent(point("next level",crossZone=False))
    assert not descent(point("way to the lake"))
    assert not descent(point("next level",crossZone=True))
    assert not descent(point("exit to the worldmap",crossZone=False))
    start=Expedition.__new__(Expedition)
    start.policy={}
    start.m=SimpleNamespace(state=dict(zone="test"))
    birth=dict(area="test:3",end=dict(area="test:3",turn=0,level=1,actions=0))
    start.book=dict(history=[birth])
    up=dict(name="previous level",symbol="<",crossZone=False)
    assert start.forward(up) and not start.forward(point("next level"))
    assert not start.forward(dict(up,crossZone=True))
    birth["end"]["level"]=10
    assert not start.forward(up) and start.forward(point("next level"))
    start.policy=dict(travel=dict(directions={"test":"up"}))
    assert start.forward(up)
    start.m.state["zone"]="new"
    assert not start.forward(up) and start.forward(point("next level"))
    assert breathing_item(dict(known=True,breath={"water":1}))
    assert not breathing_item(dict(known=False,breath={"water":1}))
    s=exposed(99,0)
    s["map"]=dict(rows=["~~.~~","~~~~~","~~~~~","~~~~~"],points=[])
    s["player"]["resources"]={"air":dict(terrain=-5,current=89,max=100,regen=3)}
    assert air_path(s)==[8,8,8]
    from expedition import known_step
    for equipped,water,loss,danger,allowed in [(False,True,0,False,False),(True,False,0,False,False),
            (True,True,-7,False,False),(True,True,0,True,False),(True,True,0,False,True)]:
        s["map"]["waterOnly"]=water
        s["player"]["resources"]["air"].update(water=equipped,terrain=loss,suffocating=danger)
        assert bool(known_step(s,(2,0)))==allowed
    s["map"]["points"]=[dict(x=x,y=1,symbol="!") for x in range(5)]
    assert not known_step(s,(2,0))
    s["map"]["points"].clear()
    s["player"]["resources"]["air"].update(water=False,terrain=-5)
    s["map"]["points"].append(dict(x=2,y=0,symbol="!"))
    assert not air_path(s)
    s["map"]["points"].clear()
    s["player"]["resources"]["air"]["current"]=74
    assert not air_path(s)
    s["player"]["resources"]["air"]["current"]=89
    s["visible"]=[dict(x=3,y=3,hostile=True)]
    assert not air_path(s)
    assert controlled_wait(exposed(),[5])
    assert not controlled_wait(exposed(),[8])
    assert not controlled_wait(exposed(distance=1),[4])
    assert not controlled_wait(exposed(foes=3),[3])
    assert not controlled_wait(exposed(rank=4),[2])
    assert not controlled_wait(exposed(hp=79,foes=0),[2])
    assert not controlled_wait(exposed(fx={"EFF_FROZEN":{}}),[1])
    assert not controlled_wait(exposed(fx={"EFF_BURNING":{}}),[1])
    assert controlled_wait(exposed(hp=85,distance=1,fx={"EFF_EVASION":{}}),[3])
    a=Expedition.__new__(Expedition)
    a.m=SimpleNamespace()
    a.policy=preset("Archer")
    a.m.observe=lambda detail:a.state
    for slot in (1,4,5):
        a.m.state=exposed(hp=35,fx={"EFF_DISARMED":dict(status="detrimental")})
        p=a.state["player"]
        rune="T_RUNE:_SHATTER_AFFLICTIONS_"+str(slot)
        healing="T_INFUSION:_HEALING_2"
        p.update(skills=[dict(id=rune,cooldown=0),dict(id=healing,cooldown=0),
                         dict(id="T_INFUSION:_REGENERATION_6",cooldown=0)],gear=[])
        a.refresh_tools()
        plans={k:a.policy["battle"][k] for k in PLANS if k in a.policy["battle"]}
        verify_plans(plans,"Archer")
        assert all(v["rules"][0]["skill"]==rune for v in plans.values())
        used=[]
        def apply(verb,skill,**extra):
            assert extra.get("self") and verb=="skill"
            used.append(skill)
            if skill==rune:p["effects"].clear()
            if skill==healing:p["hp"]+=21
        a.act=apply
        assert a.stabilize() and used==[rune,healing]
        p["skills"][1]["cooldown"]=2
        p["hp"]=40
        assert not a.stabilize() and used==[rune,healing]
        p["skills"][1]["cooldown"]=0
        def consumes(*args,**kwargs):
            a.state["actions"]+=1
            p["hp"]=90
        a.act=consumes
        assert not a.stabilize()
    medic=Expedition.__new__(Expedition)
    medic.m=SimpleNamespace()
    medic.m.observe=lambda detail:medic.state
    medic.policy=preset("Necromancer")
    for effect,status,expected in (("EFF_ENTROPY","detrimental",1),("EFF_GRAPPLED","detrimental",1),
                                   ("EFF_ENTROPY","beneficial",0),("EFF_ZERO_GRAVITY","detrimental",0)):
        medic.m.state=exposed(20,2,fx={effect:dict(status=status)})
        medic.m.state.update(reason="low-life")
        medic.state["player"]["skills"]=[dict(id=rune,cooldown=0)]
        used=[]
        def dispel(verb,skill,**extra):
            assert verb=="skill" and skill==rune and extra.get("self")
            medic.state["player"]["effects"].clear()
            medic.state["reason"]="action"
            used.append(verb)
        medic.act=dispel
        assert not medic.stabilize() and len(used)==expected
        assert medic.state["actions"]==0 and medic.state["reason"]=="low-life"
    print("PASS 4 emergency dispel checks")
    for with_rune,neighbors,expected,effect in ((True,0,True,"EFF_PINNED"),(False,1,False,"EFF_PINNED"),
            (False,0,True,"EFF_PINNED"),(True,2,True,"EFF_PSIONIC_BIND"),(True,0,True,"EFF_SPYDRIC_POISON")):
        a.m.state=exposed(hp=97,foes=neighbors,fx={effect:dict(status="detrimental",turns=1)})
        a.m.state["reason"]="impaired"
        a.m.state["player"]["skills"]=[dict(id=rune,cooldown=0 if with_rune else 3)]
        def free(verb,**kw):
            assert verb==("skill" if with_rune else "wait")
            a.state["player"]["effects"].clear()
            a.state["reason"]="action"
        a.act=free
        assert a.recover_control()==expected
    from growth import safety
    from expedition import dodge_contact
    from copy import deepcopy
    slowed=dict(EFF_SLOW=dict(status="detrimental",turns=3))
    before=dict(exposed(83,0,fx=slowed),zone="test",depth=1,reason="unseen-hit",actions=517)
    after=dict(exposed(84,1,fx=deepcopy(slowed)),zone="test",depth=1,reason="action",actions=518)
    after["player"]["x"]+=1
    battle=preset("Necromancer")["battle"]
    assert dodge_contact(before,after,battle)
    assert not dodge_contact(before,after,dict(battle,danger=.88))
    assert not dodge_contact(before,after,dict(battle,stopEnemy=True))
    for change in [dict(reason="paused"),dict(reason="manual"),dict(reason="low-life"),dict(phase="dialog"),
                   dict(visible=exposed(84,2)["visible"]),dict(visible=exposed(84,1,rank=4)["visible"]),
                   dict(depth=2),dict(actions=517),dict(actions=519)]:
        assert not dodge_contact(before,dict(after,**change),battle)
    for change in [dict(hp=82),dict(x=2),dict(ground="unstable sand tunnel"),
                   dict(effects={"EFF_SLOW":dict(status="detrimental",turns=4)}),
                   dict(effects={"EFF_PINNED":dict(status="detrimental",turns=2)}),
                   dict(resources=dict(air=dict(suffocating=True)))]:
        assert not dodge_contact(before,dict(after,player=dict(after["player"],**change)),battle)
    print("PASS 18 post-dodge contact checks")
    from expedition import exit_contact
    origin=dict(before,player=dict(before["player"],hp=100,effects={}))
    contact=dict(after,player=dict(after["player"],hp=100,effects={}),reason="arrived-or-interrupted")
    assert exit_contact(origin,contact,battle)
    for change in [dict(player=dict(contact["player"],hp=99)),dict(visible=exposed(100,2)["visible"]),
                   dict(visible=exposed(100,1,rank=3.2)["visible"]),dict(phase="dialog"),dict(depth=2),
                   dict(reason="low-life"),dict(actions=517),dict(player=dict(contact["player"],effects=slowed))]:
        assert not exit_contact(origin,dict(contact,**change),battle)
    print("PASS 9 staircase checks")
    for case in ("restored","insufficient","cooling","delayed","healthy","paused","new-revision",
                 "not-instant","no-rune","still-ill","injured","changed-load"):
        actor=Expedition.__new__(Expedition)
        actor.book={}
        ident="T_RUNE:_SHATTER_AFFLICTIONS_2"
        seed=exposed(hp=99,foes=4)
        seed.update(zone="woods",depth=2,rev=1,actions=709,reason="paused" if case=="paused" else "encumbered")
        fx={"EFF_WEAKNESS_DISEASE":dict(status="detrimental")}
        seed["player"].update(load=108,maxLoad=106,effects={} if case=="healthy" else fx)
        skill=dict(id=ident,mode="activated",instant=case!="not-instant",cooldown=int(case=="cooling"))
        actor.m=SimpleNamespace(state=seed,observe=lambda full:dict(seed,rev=2 if case=="new-revision" else 1,
                   player=dict(seed["player"],skills=[] if case=="no-rune" else [skill])))
        def cleanse(verb,**kw):
            assert verb=="skill" and kw==dict(skill=ident,self=True)
            actor.m.state=dict(seed,rev=2,actions=709+(case=="delayed"),reason="action",player=dict(
                seed["player"],maxLoad=107 if case=="insufficient" else 113,load=107 if case=="changed-load" else 108,
                hp=98 if case=="injured" else 99,effects=fx if case=="still-ill" else {}))
        actor.m.act=cleanse
        actor.stage=lambda op,fn:fn(None,{})
        assert actor.restore_capacity()==(case=="restored"),case
        if case in ("cooling","healthy","paused","new-revision","not-instant","no-rune"):assert actor.state is seed
    print("PASS 12 temporary load checks")
    from paired import answer,OrderInterrupted
    for phase,reason,want in [("dialog","action","choice"),("ready","paused","paused"),
                             ("ready","low-life","low-life"),("ready","air","air")]:
        fake=SimpleNamespace(state=dict(zone="test",depth=1,phase="ready",reason="action"))
        fake.act=lambda verb,**kw:fake.state.update(phase=phase,reason=reason)
        orders=[dict(op="act",verb="skill",skill="T_COMMAND_STAFF"),dict(op="fight")]
        try:answer(fake,orders)
        except OrderInterrupted as problem:
            assert problem.reason==want and problem.pending==orders[1:]
        else:raise AssertionError("continued through interruption")
    for case in ("frozen","low-life","impaired","zone-changed"):
        hero=dict(effects={},hp=158,maxhp=300)
        fake=SimpleNamespace(state=dict(zone="woods",depth=4,phase="ready",reason="action",player=hero),policy={"battle":{"danger":.45}})
        seen=[]
        def move(verb,**kwargs):
            seen.append(kwargs["dir"])
            if case=="zone-changed":fake.state["depth"]=3
            if case=="low-life":hero["hp"]=130
            if case=="frozen":hero["effects"]["EFF_FROZEN"]={"turns":3}
            if case=="impaired":hero["effects"]["EFF_CONFUSED"]={"turns":2}
        fake.act=move
        orders=[dict(op="act",verb="move",dir=d) for d in (8,7,4,4,4)]
        try:answer(fake,orders)
        except OrderInterrupted as problem:assert problem.reason==case and problem.pending==orders[1:] and seen==[8]
        else:raise AssertionError(case)
    for condition,reason in (("injured","low-life"),("contact","enemy"),("projectile","unsafe"),("clear",None)):
        for next_step in (dict(op="act",verb="wait"),dict(op="rest")):
            s=exposed(hp=22 if condition=="injured" else 89,foes=int(condition=="contact"))
            s.update(zone="complex",depth=4,reason="projectile" if condition=="projectile" else "action")
            seen=[]
            fake=SimpleNamespace(state=s,policy={"battle":{"danger":.45}},act=lambda verb:seen.append(verb),
                                 run=lambda task,**kw:seen.append(task))
            orders=[dict(op="act",verb="wait"),next_step]
            try:answer(fake,orders)
            except OrderInterrupted as problem:
                assert problem.reason==reason and problem.pending==orders[1:] and seen==["wait"]
            else:assert reason is None and len(seen)==2
    print("PASS 16 order interruptions")
    from voyage import cruise
    for kind,choices,buttons,expect in (("QuestPopup",[],[],"complete"),("LorePopup",[],[],"complete"),
                                       ("QuestPopup",["a"],[],"choice"),("QuestPopup",[],["yes"],"choice"),
                                       ("Chat",[],[],"choice")):
        s=dict(zone="wilderness",phase="dialog",reason="action",
               dialog=dict(kind="mod.dialogs."+kind,buttons=buttons,choices=choices))
        seen=[]
        def close(verb,category,key):
            assert (verb,category,key)==("key","transition","EXIT")
            s.update(phase="ready",dialog=None)
            seen.append(key)
        def save():
            s["reason"]="saved"
            return True
        hero=SimpleNamespace(state=s,book={},act=close,save=save)
        assert cruise(hero,dict(remaining=[]))==expect and len(seen)==int(expect=="complete")
        s.update(reason="predicted-overload",overload={"excess":3})
        assert cruise(hero,dict(remaining=[]))=="predicted-overload"
    print("PASS 5 world notices and overload stops")
    from expedition import named_gates
    gates={"map":{"points":[dict(symbol=">",crossZone=False,name="Next level",x=1,y=1),
        dict(symbol=">",crossZone=True,name="Rift",x=2,y=2),
        dict(symbol="<",crossZone=True,name="Rift north",x=3,y=3),
        dict(symbol="!",crossZone=True,name="Rift south",x=4,y=4)]}}
    assert named_gates(gates," RIFT ")==[("Rift",2,2)]
    assert len(named_gates(gates,"rif"))==2
    assert named_gates(gates,"north")==[("Rift north",3,3)]
    assert not any(named_gates(gates,key) for key in ("south","Next",None,"  "))
    gates["map"]["points"].append(dict(symbol=">",crossZone=True,name="Rift",x=5,y=5))
    assert len(named_gates(gates,"RIFT"))==2
    print("PASS 8 named gate checks")
    for hp,case,expected in [(79,"none",False),(99,"blocked",False),(99,"move",True),
                             (99,"hurt",False),(99,"vanished",True),(99,"loop",False)]:
        s=exposed(hp,0)
        s.update(unsafe=True,reason="action",zone="test",depth=1)
        assert safety(s)=="unsafe"
        s.update(obstruction="projectile")
        s["reason"]=safety(s)
        assert s["reason"]=="projectile"
        a.m.state=s
        a.book={"history":[dict(area="test:1",evadeShots=True)]*(3 if case=="loop" else 0)}
        def run(task,**opts):
            assert opts==dict(limit=1,stopEnemy=True,evadeShots=True) and task=="fight"
            assert case not in ("loop","none")
            a.m.state=dict(s,player=dict(s["player"],x=3,hp=hp-(6 if case=="hurt" else 0)),
                           reason={"blocked":"projectile","vanished":"clear"}.get(case,"budget"))
        a.run=run
        assert a.recover_control()==expected
        if case=="hurt":assert a.state["reason"]=="unseen-hit"
    first=datetime.fromisoformat("2026-12-20T00:00:00.500+08:00")
    def step(t,area,end,duration,driver,clear=False,invalid=False):
        return dict(area=area,end=dict(area=end),at=(first+timedelta(seconds=t)).isoformat(),seconds=duration,
                    category="floor" if area==end else "transition",actions=1,driver=driver,cleared=clear,invalidated=invalid)
    records=[step(0,"w:1","d:1",.3,"a"),step(1,"d:1","d:1",1,"a",True,True),
             step(7,"d:1","d:1",2,"b",True),step(10,"d:1","d:1",3,"b",True),
             step(12,"d:1","d:2",2,"b")]
    rows=timings({"history":records,"floors":{"d:1":{}}})
    assert len(rows)==1 and rows[0]["first"]==7 and rows[0]["last"]==10
    assert rows[0]["through"]==12 and rows[0]["external"]==4
    assert rows[0]["active"]==6 and rows[0]["passes"]==2
    from field_report import visits
    for i,row in enumerate(records):
        row.update(op="clear",session="one" if i<3 else "two")
    def stamp(t):return (first+timedelta(seconds=t)).isoformat()
    series=visits({"history":records},[dict(id="A",start=stamp(-1),end=stamp(3),
        waits=[dict(at=stamp(1),seconds=1)]),dict(id="B",start=stamp(6),end=stamp(13),
        waits=[dict(at=stamp(8),seconds=1.25)])])
    assert series[0].get("first") is None
    v=series[1]
    assert (v["first"],v["through"],v["gap"],v["estimatedCodex"])==(7,12,3,2.25)
    assert v["beforeClear"]==1 and v["interventions"]==2 and v["routes"]==["A","B"]
    assert v["gapToClear"]==3 and visits({"history":records},[])[1].get("beforeClear") is None
    from voyage import go_world
    a.m.state=exposed(100,0)
    a.m.state.update(zone="wilderness",depth=1,reason="ready",map={"known":42})
    a.book={"history":[]}
    a.m.points=lambda:[("camp",5,2)]
    def travel(x,y):
        p=a.state["player"]
        p["x"]+=1
        return p["x"]==5
    a.navigate=travel
    used=[]
    a.take_stairs=lambda:used.append(1)
    goals=dict(remaining=["camp"],direction=(0,0))
    assert not go_world(a,goals)
    assert used==[1] and goals["pendingGate"]["point"]==["camp",5,2]
    # Use the expensive search only after the greedy route revisited a state.
    blocked=exposed(100,1,5)
    blocked.update(zone="wilderness",depth=1,reason="ready",map={"known":50,"rows":["."*11]*9,"points":[]})
    agent=SimpleNamespace(state=blocked,book={"history":[]},m=SimpleNamespace(points=lambda:[]))
    moved=[]
    agent.act=lambda *args,**kw:moved.append(kw["dir"])
    for mode,expected in ((None,1),(False,0)):
        plan=dict(remaining=["unknown"],direction=[0,1])
        with patch("voyage.evade",return_value=True) as basic,patch("voyage.patrol_step",return_value=2) as special:
            assert not go_world(agent,plan,cap=2,scout_detour=mode)
            assert basic.call_count==1 and special.call_count==expected
            assert len(plan.get("scoutDetours",[]))==expected
    assert moved==[2]
    # The scout returns to the same empty square after losing sight of
    # a patrol. Unidentified threats and expired sightings have no detour.
    for age,patrol,enabled,expected in ((1,True,True,1),(11,True,True,1),(12,True,True,0),
                                         (1,False,True,0),(1,True,False,0)):
        state=exposed(100,0)
        state.update(zone="wilderness",depth=1,reason="ready",map=blocked["map"])
        def scout(*args):
            state.update(visible=[dict(x=7,y=3,hostile=True,patrol=patrol)],actions=1)
        def leave(*args):
            state.update(visible=[],actions=1+age)
            return True
        agent.state=state
        agent.scout=scout
        plan=dict(remaining=["unknown"],direction=[0,1])
        with patch("voyage.evade",side_effect=leave),patch("voyage.patrol_step",return_value=2) as detour:
            assert not go_world(agent,plan,cap=3,remember_patrol=enabled)
            assert len(plan.get("lostPatrol",[]))==expected and detour.call_count==expected
            if expected:assert detour.call_args.args[2]=={(7,3):1}
    print("PASS 5 lost patrol checks")
    from voyage import patrol_step
    road=exposed(100,0)
    road["player"].update(x=6,y=1)
    road["map"]=dict(rows=["."*13]*10,points=[])
    route=[]
    for _ in range(18):
        z=road["player"]
        if (z["x"],z["y"])==(6,9):break
        d=patrol_step(road,(6,9),[(6,5)],set(route))
        assert d
        z["x"]+=(d-1)%3-1
        z["y"]+=1-(d-1)//3
        assert max(abs(z["x"]-6),abs(z["y"]-5))>=4
        route.append((z["x"],z["y"]))
    assert route[-1]==(6,9)
    road["map"]["rows"]=["#"*13]*10
    assert patrol_step(road,(6,1),[(6,5)],set()) is None
    from voyage import road_pause
    road.update(zone="wilderness",reason="action")
    road["player"].update(x=6,y=1,resources={},load=89,maxLoad=91)
    road["map"]["rows"]=["######.######"]*12
    assert patrol_step(road,(6,10),[(6,7)],set(),True)==2
    assert not patrol_step(road,(6,10),[(6,5)],set(),True)
    assert road_pause(road,[(6,5)])
    assert not road_pause(road,[(6,4)]) and not road_pause(road,[])
    for k,v in (("zone","camp"),("phase","dialog"),("reason","low-life"),("unsafe",True)):
        assert not road_pause(dict(road,**{k:v}),[(6,5)])
    for k,v in (("hp",91),("effects",{"ice":{"status":"detrimental"}}),
                ("resources",{"air":{"suffocating":True}}),("load",92)):
        assert not road_pause(dict(road,player=dict(road["player"],**{k:v})),[(6,5)])
    print("PASS 13 patrol checks")
    from growth import retirement
    from copy import deepcopy
    ice=Expedition.__new__(Expedition)
    ice.m=SimpleNamespace()
    ice.m.observe=lambda detail:ice.state
    ice.policy=preset("Berserker")
    ice.write=lambda:None
    def freeze_case(turns,hp=90,damage=0):
        ice.m.state=exposed(hp=hp,fx={"EFF_FROZEN":dict(status="detrimental",turns=turns)})
        ice.state.update(zone="woods",depth=4,reason="frozen",turn=50)
        ice.state["player"]["skills"]=[]
        def strike(verb,**kw):
            before=ice.state
            assert verb=="break-ice" and "EFF_FROZEN" in before["player"]["effects"]
            ice.m.state=deepcopy(before)
            sub=ice.state["player"]
            assert (kw["x"],kw["y"])==(sub["x"],sub["y"])
            sub["hp"]-=damage
            ice.state.update(reason="action",actions=before["actions"]+1,turn=before["turn"]+10)
            if ice.state["actions"]>=turns:sub["effects"].clear()
        ice.act=strike
    ice.book={}
    freeze_case(4,52)
    assert not ice.recover_control() and ice.state["actions"]==0
    freeze_case(4,90,14)
    assert not ice.recover_control() and ice.state["actions"]==1
    freeze_case(7)
    assert not ice.recover_control() and ice.state["actions"]==5
    freeze_case(4)
    assert ice.recover_control() and ice.state["actions"]==4 and ice.state["reason"]=="action"
    freeze_case(3)
    ice.state["turn"]=110
    assert ice.recover_control() and ice.state["reason"]=="withdraw" and ice.state["actions"]==3
    freeze_case(1)
    ice.state["turn"]=900
    assert ice.recover_control() and ice.state["reason"]=="action"
    from expedition import stash_candidates
    old=dict(slot="BODY",name="plain",index=4,ref=8,retire=8,capacity=1,known=True,worn=False,
             location="INVEN",quality="normal",type="armor",subtype="heavy",tier=1,bonuses={"combat_armor":4,"fatigue":12})
    new=dict(old,ref=9,name="better",worn=True,location="BODY",resists={"COLD":15})
    chosen=dict(ref=9,replace=8,replaces="plain",name="better",slot="BODY")
    def check_swap(before,after):return retirement(dict(gear=[after,before]),chosen)
    assert check_swap(old,new)==old
    from growth import offers
    belt=dict(old,slot="BELT",name="ward",subtype="belt",wearable=True,chest=False,quality="rare",
              bonuses={"max_hate":2},resists={"COLD":9})
    def would_wear(item,hero="Berserker",occupied=False):
        gear=[item]+([dict(belt,location="BELT",worn=True,ref=30)] if occupied else [])
        return any(r["auto"] for r in offers(dict(gear=gear),preset(hero)))
    assert would_wear(belt) and not would_wear(belt,"Archer") and not would_wear(belt,occupied=True)
    for change in [dict(special=True),dict(known=False),dict(quality="unique"),dict(quality="randart"),
                   dict(wearable=False),dict(slot="BODY"),dict(capacity=2),dict(type="weapon"),
                   dict(bonuses={"unknown":1}),dict(resists={"COLD":9,"FIRE":-1}),dict(bonuses={"fatigue":6})]:
        assert not would_wear(dict(belt,**change)),change
    print("PASS 14 empty-slot checks")
    for change in [dict(special=True),dict(retire=None),dict(worn=True),dict(capacity=2),dict(chest=True),
                   dict(known=False),dict(ref=20),dict(quality="unique"),dict(quality="rare"),dict(quality="randart"),
                   dict(breath={"water":1}),dict(bonuses={"no_breath":1}),dict(resists={"MIND":1}),
                   dict(quality="ego",stats={"3":2}),dict(quality="normal",bonuses={"combat_armor":5})]:
        assert check_swap(dict(old,**change),new) is None,change
    for change in [dict(worn=False),dict(ref=10),dict(name="other"),dict(location="INVEN"),dict(subtype="light"),
                   dict(resists={}),dict(bonuses={"fatigue":13,"combat_armor":4})]:
        assert check_swap(old,dict(new,**change)) is None,change
    for subtype,weapon in (("arrow","bow"),("shot","sling")):
        stats=dict(dam=15,apr=5,capacity=17,shots_left=12,talented=weapon,accuracy_effect="axe")
        quiver=dict(old,slot="QUIVER",type="ammo",subtype=subtype,combat=stats)
        better=dict(quiver,ref=9,worn=True,location="QUIVER",quality="unique",name="better",
                    combat=dict(stats,dam=22,apr=10,capacity=39,shots_left=36))
        def swap(q=quiver,b=better):return retirement(dict(gear=[q,b]),dict(chosen,slot="QUIVER"))
        assert swap()==quiver
        for change in (dict(quality="ego"),dict(affixes=["flame"]),dict(special=True),dict(type="weapon"),
                       dict(location="QS_QUIVER"),dict(retire=None),dict(combat={})):
            assert swap(q=dict(quiver,**change)) is None,change
        for change in (dict(talented="other"),dict(capacity=16,shots_left=16),dict(shots_left=16),
                       dict(accuracy_effect="other"),dict(dam=14),dict(apr=4),dict(stats,shots_left=17)):
            assert swap(b=dict(better,combat=dict(better["combat"],**change))) is None,change
    print("PASS 30 quiver checks")
    cfg=preset("Berserker")["supplies"]
    spare=dict(old,retire=None,store=8,weight=14)
    def stash(item,protected=None):return stash_candidates(dict(gear=[new,item]),cfg,protected)
    assert stash(spare)==[spare] and not stash(spare,"plain")
    for change in [dict(special=True),dict(store=None),dict(worn=True),dict(quality="rare"),dict(tier=2),
                   dict(breath={"water":1}),dict(resists={"FIRE":4}),dict(subtype="greatsword")]:
        assert not stash(dict(spare,**change)),change
    print("OK: air retreat and gear, zone exits, 9 controlled waits, 3 inscription slots, instant aid, 6 evasions, 2 clocks, invalidation, 23 replacement checks, 10 stash checks.")

if __name__=="__main__":check()
