"""In-process expedition controller for a single offline game host."""
from types import SimpleNamespace
import secrets
import threading
import time
from checkpoints import now,exclusive
import ai


def folder(host):
    root=(host.profile/"expeditions"/host.run).resolve()
    if root.parent.parent!=host.profile.resolve():raise ValueError("Invalid run folder")
    return root


def replay(host):
    """Create a consistent offline snapshot only on explicit request."""
    from field_report import render
    root=folder(host)
    if not (root/"campaign/journey.json").is_file():raise ValueError("请先执行一次远征")
    with exclusive(root/"report.lock"):
        render(root,host.profile.name,run=host.run)
        return (root/"FIELD.html").read_bytes()


class Controller:
    def __init__(self,host):
        self.host=host
        self.lock=threading.Lock()
        self.cancel=threading.Event()
        self.status=dict(running=False,result="idle")
        self.target=folder(host)
        if (self.target/"campaign/journey.json").is_file():self.status["replay"]=True

    def update(self,**info):
        with self.host.cv:
            self.status={**self.status,**info}
            self.host.panel_seq=getattr(self.host,"panel_seq",0)+1
            self.host.state["snapshot"]=f"{self.host.session}-{self.host.panel_seq}"

    def start(self,c):
        if c.get("op")=="status":return self.status
        if c.get("op")!="start":raise ValueError("请选择开始远征")
        routes=c.get("destinations",[])
        if (not isinstance(routes,list) or len(routes)>12 or any(not isinstance(k,str) or not k.strip()
                or len(k)>120 or any(ord(x)<32 for x in k) for k in routes)):
            raise ValueError("请输入最多 12 个入口名称")
        routes=[k.strip() for k in routes]
        mode=c.get("mode","clear")
        if mode not in ("clear","return","arrive") or (mode=="arrive" and not routes):
            raise ValueError("抵达模式需要指定入口")
        host=self.host
        with self.lock,host.cv:
            s=host.state
            if self.status["running"]:raise ValueError("已有一条远征路线运行中")
            if c.get("session")!=host.session or c.get("rev")!=s["rev"]:raise ValueError("战局已变化，请重新查看")
            if host.closed or host.error or host.db.fault or s["phase"]!="ready" or not s.get("player"):
                raise ValueError("等待游戏暂停在可操作状态")
            if s.get("zone")=="wilderness" and not routes:raise ValueError("世界地图需要指定下一处入口")
            if s.get("winner") or s.get("zone")=="eidolon-plane":raise ValueError("请先处理本次战局结算")
            if not s.get("recording"):raise ValueError("请先恢复记录再开始计时远征")
            hero=s["player"]["descriptor"]["subclass"]
            if not ai.plans_for(hero,host.profile):
                raise ValueError("该职业尚无自动战术，请先在战术页配置")
            stamp=now()
            sent=time.time_ns()/1e6
            label=stamp.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3)
            self.cancel.clear()
            self.interruption=""
            self.update(running=True,result="running",id=label,started=sent,routes=routes,mode=mode,
                        seconds=None,error="",areas=[],remaining=routes,overload=None)
            args=SimpleNamespace(id=label,port=host.port,sent=sent,to=routes,direction=[0,0],
                end_world=mode=="return",arrival_only=mode=="arrive",arrive={},orders=[],
                withdraw=None,hold=False,leave=None,expected_rev=s["rev"],interrupt=self.cancel)
            threading.Thread(target=self.run,args=(args,),name="Expedition",daemon=True).start()
            return self.status

    def run(self,args):
        ai.local.controller=self
        try:
            from voyage import start_or_resume
            result=start_or_resume(self.target,args,time.time_ns()/1e6)
            seq=result["segments"]
            status=result["result"]
            if status=="paused" and self.interruption=="manual":status="manual"
            self.update(running=False,result=status,error=result["calls"][-1].get("error",""),
                replay=True,seconds=result["wall"],remaining=result["remaining"],overload=result["last"].get("overload"),
                areas=[dict(area=v["area"],first=v.get("first"),through=v.get("through"),
                            saved=v.get("saved"),actions=v["actions"]) for v in seq])
        except Exception as exc:
            self.update(running=False,result="paused" if self.cancel.is_set() else "fault",error=str(exc)[:240])
        finally:
            del ai.local.controller
