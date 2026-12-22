"""Fast regressions for the paired controller. Actual game checks use foresight.py."""
import contextlib
from types import SimpleNamespace
from unittest.mock import patch
import foresight as f
from expedition import Expedition
from battle import patrol_policy,prepare
from sync_guard import Comparison,fixture_schedule


def invalid(fn,*args):
    try:fn(*args)
    except ValueError:return
    raise AssertionError(args)


def make_receipt(draws=11,hit=3,seed=100,profile=123,arrow=12,defender=4):
    guard=Comparison(b"test")
    for kind,data in (("sync-seed",dict(seed=seed)),("damage",dict(unit=f"{profile}-4",loss=hit,
                      projectile=f"{profile}-{arrow}",redirectTo=f"{profile}-8",displacedBy=f"{profile}-6")),
                      ("shot",dict(unit=f"{profile}-{defender}",hit=True,src="player")),
                      ("sync-result",dict(draws=draws,phase="ready"))):
        guard.event(dict(t=14,a=3,e=kind,data=data))
    assert guard.result(seed,2) is None and guard.result(seed+1,3) is None
    return guard.result(seed,3)


def fake_run(mode):
    main=[]
    seq=[]
    class Game:
        def __init__(self,name,primary):
            self.primary=primary
            self.profile=name
            self.state=dict(phase="ready",rev=2,actions=0,zone="dungeon",health=10)
        def ready(self,_):return self.observe()
        def observe(self):return dict(self.state)
        def act(self,s,order,seed):
            assert s==self.state
            if self.primary:
                main.append((s["rev"],seed))
                if mode=="timeout":raise TimeoutError()
            else:seq.append((self.profile,seed))
            self.receipt="first" if not self.primary or mode!="receipt" else "second"
            if mode=="changed" and not self.primary:lead.state["rev"]+=1
            self.state=dict(s,actions=s["actions"]+1,rev=s["rev"]+1)
            if mode=="visible" and self.primary:self.state["health"]=9
            if mode=="exhausted" or mode=="retry" and s["actions"]==1 and order["verb"]=="wait":
                self.state["health"]=1
            return self.observe(),.01

    lead=Game("main",True)
    @contextlib.contextmanager
    def new(src,meta,name,port,key):
        yield (lead if port==17646 else Game(name,False)),None

    args=SimpleNamespace(port=17646,keep=False)
    r=dict(seed=23,version="version",decisions=[])
    plan=dict(choices=[dict(label="wait",verb="wait"),dict(label="duplicate",verb="wait"),
                       dict(label="move",verb="move")])
    with (patch.object(f,"clone",new),patch.object(f,"state_info",lambda s:dict(hp=s["health"],key=f.digest(s))),
          patch.object(f,"view",lambda s:s),patch.object(f,"fingerprint",lambda:"version"),
          patch.object(f,"candidate",lambda s,c:dict(verb=c["verb"])),patch.object(f,"atomic"),
          patch.object(f,"unsafe",lambda s,end,*args:"low-life" if end["health"]<5 else None)):
        try:status=f.trial(args,None,None,[plan,plan],r,None,"test")
        except TimeoutError:
            assert mode=="timeout" and len(main)==1
            return
    if mode in ("receipt","visible"):assert status=="diverged" and len(main)==1
    elif mode=="changed":assert status=="main-changed" and not main
    elif mode=="exhausted":
        assert status=="exhausted" and not main and len(seq)==2 and seq[0][1]==seq[1][1]
    elif mode=="retry":
        assert status=="matched" and len(main)==2 and len(seq)==4
        assert [seed for _,seed in seq]==[seed for _,seed in main]*2
        assert seq[0][0]!=seq[2][0] and main[0][1]!=main[1][1]
    else:assert False,mode


if __name__=="__main__":
    from uuid import uuid4
    tmp=f.WORK/"tests"/("seed-check-"+uuid4().hex)
    for name in ("fixture-defense-test","trail-campaign","fixture-main-test"):
        root=tmp/name
        root.mkdir(parents=True)
        plan=root/"fixture-seeds.json"
        plan.write_text('{"seed":0,"pair":0}',encoding="utf8")
        assert fixture_schedule(root) is None
        (root/".disposable").touch()
        if name=="fixture-defense-test":
            assert next(fixture_schedule(root))==0
            plan.write_text('{"seed":false,"pair":0}',encoding="utf8")
            invalid(fixture_schedule,root)
        else:assert fixture_schedule(root) is None
    assert make_receipt() and make_receipt()==make_receipt(profile=987)
    target=dict(verb="skill",skill="T_HEADSHOT",aim="nearest")
    state=dict(player=dict(x=0,y=0,skills=[dict(id="T_HEADSHOT",mode="activated",cooldown=0)]),
               visible=[dict(x=1,y=1,hostile=True,headshot=False,rank=4)])
    assert f.candidate(state,target) is None
    state["visible"].append(dict(x=3,y=2,hostile=True,headshot=True,rank=2))
    assert f.candidate(state,target)["x"]==3
    assert f.candidate(state,dict(target,aim="boss")) is None
    start=dict(zone="test",depth=3,actions=4)
    for receipt in (None,dict(skill="T_HEADSHOT",confirmed=False),dict(skill="T_SHOOT",confirmed=True)):
        end=dict(start,actions=5,phase="ready",castReceipt=receipt)
        assert f.unsafe(start,end,{},target,target)=="skill-unconfirmed"
    assert len({make_receipt(),make_receipt(arrow=13),make_receipt(defender=9)})==3
    assert len({make_receipt(),make_receipt(draws=12),make_receipt(hit=4),make_receipt(seed=101)})==4
    for x in [-1,False,2147483648,1.2,"0"]:
        invalid(prepare,dict(cmd="act",rev=2,syncSeed=x),{})
    for x in [0,2147483647]:prepare(dict(cmd="act",rev=2,syncSeed=x),{})
    for x in ("always",{},dict(default="ask",names={"a":"skip","A":"fight"}),dict(default="ask",names={"":"skip"})):
        invalid(patrol_policy,x)
    assert patrol_policy(dict(default="skip",names={" A ":"fight"}))["names"]=={"a":"fight"}
    order={"cmd":"run","task":"walk"}
    prepare(order,dict(zone="wilderness"))
    assert order["patrol"]=="skip"
    a=SimpleNamespace(path=f.HERE,hero="Archer",policy=f.preset("Archer"),refresh_tools=lambda:None)
    ice=dict(a.policy["travel"]["breakIce"])
    with patch("expedition.read",return_value=dict(subclass="Archer",travel=dict(patrol="fight"))):
        Expedition.configure(a)
    assert a.policy["travel"]["patrol"]=="fight" and a.policy["travel"]["breakIce"]==ice
    assert a.policy["battle"]["pickup"] and a.policy["battle"]["danger"]==.47
    for mode in ("receipt","visible","changed","timeout","exhausted","retry"):fake_run(mode)
    print("PASS seed bounds, patrol decisions, independent receipts and six paired execution scenarios")
