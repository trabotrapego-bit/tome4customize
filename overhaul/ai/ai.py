"""Offline game host and structured command-line controller (Python 3.13)."""
import argparse
from contextlib import closing
import ctypes
from ctypes import wintypes
import json
import msvcrt
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from multiprocessing.connection import Listener
from urllib.parse import urlsplit, parse_qsl
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from build_ai import HERE, ROOT, WORK, TARGET, overlay
from database import Store, compact
from battle import prepare, plans_for, verify_plans, slug
from growth import Growth
import unlock

if __name__=="__main__":sys.modules.setdefault("ai",sys.modules[__name__])
local=threading.local()

ARCHER=dict(world="Maj'Eyal", difficulty="Normal",permadeath="Local Unlimited",
            race="Human",subrace="Cornac",sex="Female",**{"class":"Warrior"},subclass="Archer")
DEFAULT_PORT=17641


def wire(v):
    if isinstance(v,dict):
        return f"{{{len(v)}:".encode()+b"".join(wire(k)+wire(x) for k,x in v.items())
    if isinstance(v,list): return f"[{len(v)}:".encode()+b"".join(map(wire,v))
    if isinstance(v,bool): return b"b1:1" if v else b"b1:0"
    if not isinstance(v,(int,float,str)): raise ValueError("Unsupported argument")
    s=str(v).encode()
    return (b"s" if isinstance(v,str) else b"n")+str(len(s)).encode()+b":"+s


def valid_name(s):
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,40}",s):
        raise ValueError("Use 2-40 letters, numbers, _ or - for profile names")
    return s


def launch(name,profile,load,pipe,manual=False):
    home=profile/"home"
    cfg=home/"T-Engine/4.0/settings"
    cfg.mkdir(exist_ok=True,parents=True)
    defaults={"resolution":"window.size = '1280x800 Windowed'", "disable_all_connectivity":"disable_all_connectivity = true",
              "ai_offline":"audio.enable = false\nupload_charsheet = false\nallow_online_events = false\n"
                 "tome = tome or {}\ntome.upload_charsheet = false\n"
                 "fbo_active = false\nshaders_active = false\nparticles_density = 0\ndisplay_fps = 30"}
    for k,v in defaults.items():
        path=cfg/(k+".cfg")
        if k!="resolution" or not path.exists(): path.write_text(v+"\n",encoding="utf-8")
    exe=TARGET
    vision_test=profile.name.startswith("fixture-defense") and (profile/".disposable").is_file() and os.environ.get("TOME_AI_VISION_TEST") in ("stock","fast")
    if vision_test or profile.name.startswith("trial-") and os.environ.get("TOME_AI_PROFILE_BUILD")=="1":
        from build_ai import CANDIDATE
        exe=CANDIDATE
    args=[str(exe),"--home",str(home),"--no-steam","--no-web","-Mtome","-u"+name]
    if not load: args+=["-n"]
    if not manual:
        extra=";ai_disposable=true" if profile.name.startswith("fixture-") and (profile/".disposable").exists() else ""
        if vision_test:extra+=";ai_test_vision='"+os.environ["TOME_AI_VISION_TEST"]+"'"
        if vision_test and os.environ.get("TOME_AI_TEST_AMBIENT")=="1":extra+=";ai_test_ambient=true"
        args+=["-Eno_birth_popup=true"+extra]
    env=dict(os.environ, TOME_AI_PIPE=pipe, PATH=str(ROOT/".win/ucrt64/bin")+os.pathsep+os.environ["PATH"])
    with (profile/"stderr.log").open("wb") as err:
        return subprocess.Popen(args,cwd=profile,stderr=err,env=env)


def usage(proc):
    class Mem(ctypes.Structure):
        _fields_=[("cb",wintypes.DWORD),("faults",wintypes.DWORD)]+[(x,ctypes.c_size_t) for x in
                  ("peak","working","a","b","c","d","page","peakpage")]
    m=Mem()
    m.cb=ctypes.sizeof(m)
    h=wintypes.HANDLE(int(proc._handle))
    ctypes.windll.psapi.GetProcessMemoryInfo(h,ctypes.byref(m),m.cb)
    t=[ctypes.c_ulonglong() for _ in range(4)]
    ctypes.windll.kernel32.GetProcessTimes(h,*map(ctypes.byref,t))
    return (t[2].value+t[3].value)/1e7,m.working/1048576


class Host:
    def __init__(self,port,profile,name,load,manual,unlock_all=False):
        self.port=port
        self.name=name
        self.profile=WORK/valid_name(profile)
        self.profile.mkdir(exist_ok=True,parents=True)
        self.guard=(self.profile/".lock").open("a+b")
        try: msvcrt.locking(self.guard.fileno(),msvcrt.LK_NBLCK,1)
        except OSError: raise RuntimeError("This profile is open in another host") from None
        self.token=secrets.token_hex(24)
        self.session=uuid.uuid4().hex
        from sync_guard import Comparison,fixture_schedule
        self.fixture_seeds=fixture_schedule(self.profile)
        paired=os.environ.get("TOME_AI_PAIR")
        self.comparison=Comparison(bytes.fromhex(paired)) if paired else None
        self.path=self.profile/"runs.json"
        self.runs=json.loads(self.path.read_text("utf-8")) if self.path.exists() else {}
        save=self.profile/"home/T-Engine/4.0/tome/save"/name.lower()/"game.teag"
        if load and not save.exists(): raise ValueError("No AI save: "+str(save))
        if not load and save.exists(): raise ValueError("Character exists. Use load or a new name.")
        if unlock_all or profile.casefold()==unlock.PROFILE:
            print("Lazy Unlocker",compact(unlock.apply(self.profile)),flush=True)
        self.run=self.runs.get(name.lower(),self.session) if load else self.session
        self.db=Store(self.profile/"battle.sqlite3",self.run,name,self.session)
        self.state={"phase":"starting","rev":0}
        self.cv=threading.Condition()
        self.lock=threading.Lock()
        self.replies={}
        self.tactic_version=0
        self.growth=Growth()
        self.latest=0
        self.error=""
        self.conn=None
        self.closed=False
        self.last_usage=(time.monotonic(),0,0,0)
        self.metrics={}
        from campaign import Controller
        self.campaign=Controller(self)
        self.survey=None
        self.pipe=r"\\.\pipe\tome4-ai-"+secrets.token_hex(16)
        self.listener=Listener(self.pipe,family="AF_PIPE")
        self.proc=launch(name,self.profile,load,self.pipe,manual)
        threading.Thread(target=self.read,daemon=True).start()

    def update(self,s):
        phase=s["phase"]
        old=self.state
        if phase!="birth" and s.get("player"):
            area=s.get("map") or {}
            if s.get("recording") and area.get("cells") and phase in ("ready","dialog"):
                points=[v for v in area["points"] if v["symbol"]!="$" and v["name"] not in ("door","open door")]
                survey=(self.run,s["zone"],s["depth"],area["known"],area["cells"],compact(points))
                if survey!=self.survey:
                    self.db.put(survey)
                    self.survey=survey
            name=s["player"]["name"].lower()
            if self.runs.get(name)!=self.run:
                self.runs[name]=self.run
                tmp=self.path.with_suffix(".tmp")
                tmp.write_text(compact(self.runs),encoding="utf-8")
                tmp.replace(self.path)
            if s.get("zone")==old.get("zone") and s.get("depth")==old.get("depth") and not s.get("map"):
                s["map"]=old.get("map")
            if "skills" not in s["player"]:
                s["player"]={**old.get("player",{}),**s["player"]}
            if "quests" not in s: s["quests"]=old.get("quests",[])
        self.panel_seq=getattr(self,"panel_seq",0)+1
        s["snapshot"]=f"{self.session}-{self.panel_seq}"
        self.state=s
        now=time.monotonic()
        t,c,a,k=self.last_usage
        if now-t>.15:
            cpu,ram=usage(self.proc)
            self.metrics=dict(cpu=100*(cpu-c)/(now-t),ram=ram,aps=(s["actions"]-a)/(now-t),tps=(s["ticks"]-k)/(now-t))
            self.last_usage=now,cpu,s["actions"],s["ticks"]

    def read(self):
        try:
            self.conn=self.listener.accept()
            self.listener.close()
            pending=b""
            while True:
                try: block=self.conn.recv_bytes()
                except EOFError: break
                *lines,pending=(pending+block).split(b"\n")
                rows=[]
                for line in lines:
                    rec=json.loads(line.decode("utf-8","replace"))
                    if "e" in rec:
                        if self.comparison:self.comparison.event(rec)
                        self.latest=rec["n"]
                        rows.append(rec)
                        continue
                    if rows: self.db.put(rows); rows=[]
                    with self.cv:
                        if "reply" in rec:
                            self.replies[rec["reply"]]=rec
                        elif "state" in rec: self.update(rec["state"])
                        elif "fault" in rec: self.error=rec["fault"]
                        self.cv.notify_all()
                if rows: self.db.put(rows)
            if pending: self.error="Incomplete final record"
        except Exception as e:
            self.error=f"{type(e).__name__}: {e}"
        finally:
            if self.conn: self.conn.close()
            self.closed=True
            with self.cv: self.cv.notify_all()

    def control(self,c):
        if c["cmd"]=="campaign":return self.campaign.start(c)
        if c["cmd"]=="patrol":
            if set(c)!={"cmd","session","rev","choice"} or c.get("session")!=self.session or type(c["rev"])!=int:
                raise ValueError("巡逻队选择需要当前战局和版本")
            if c["choice"] not in ("skip","fight") or not (self.state.get("dialog") or {}).get("patrol"):
                raise ValueError("没有待处理的巡逻队选择")
        if c.get("session") is not None and c["session"]!=self.session:raise ValueError("已切换战局")
        if c["cmd"] in ("pause","manual","quit") and self.campaign.status["running"]:
            self.campaign.interruption=c["cmd"]
            self.campaign.cancel.set()
        if c["cmd"]=="perform":
            # Return the very snapshot emitted at the input boundary. Do not
            # hold the command lock while waiting: pause must still get through.
            op=c.get("order")
            if not isinstance(op,dict) or op.get("cmd") not in ("act","run","explore","step","resume"):
                raise ValueError("Unsupported order")
            if type(c.get("rev"))!=int:raise ValueError("Need a state revision")
            limit=min(180,max(.001,float(c.get("timeout",30))))
            deadline=time.monotonic()+limit
            ack=self.control(dict(op,rev=c["rev"],timeout=limit))
            with self.cv:
                done=self.cv.wait_for(lambda:self.error or self.closed or self.db.fault or
                    (self.state.get("rev",0)>=ack["rev"] and self.state["phase"] in ("ready","dialog","birth")),
                    max(0,deadline-time.monotonic()))
                if self.error or self.db.fault or self.closed:raise IOError(self.error or self.db.fault or "Disconnected")
                if not done:raise TimeoutError("Order pending. Check status before retrying.")
                s=self.state
                result={k:v for k,v in s.items() if k not in ("quests","snapshot")}
                if self.comparison and "syncSeed" in op:
                    result["pairedReceipt"]=self.comparison.result(op["syncSeed"],s.get("actions"))
                if "player" in s:
                    result["player"]={k:v for k,v in s["player"].items() if k not in ("gear","trees","skills")}
                return result
        if c["cmd"]=="simulate":
            if set(c)-{"cmd","session","rev","ref","recycleReplaced","compact","overweightOnly"}:raise ValueError("Unknown simulation option")
            return self.growth.simulate(self,c)
        if c["cmd"]=="growth":
            return self.growth.run(self,c)
        if c["cmd"]=="tactics":
            with self.lock:
                hero=self.state.get("player",{}).get("descriptor",{}).get("subclass","")
                if not hero:raise ValueError("请先进入角色")
                op=c.get("op","get")
                path=self.profile/"tactics"/("class-"+slug(hero)+".json")
                if op not in ("get","check","save","reset"):raise ValueError("未知战术操作")
                if op!="get":
                    if c.get("subclass")!=hero or c.get("version")!=self.tactic_version or c.get("session")!=self.session:
                        raise ValueError("角色或战术版本已变化，请重新读取")
                    plans=c.get("plans") if op!="reset" else plans_for(hero)
                    if plans or op!="reset":verify_plans(plans,hero)
                    if len(wire(plans))>30000:raise ValueError("战术超过单批 30000 字节的配置上限")
                    if op=="check":return {"valid":True,"bytes":len(wire(plans))}
                    path.parent.mkdir(exist_ok=True)
                    tmp=path.with_suffix(".tmp")
                    tmp.write_text(compact(plans if op=="save" else {}),encoding="utf8")
                    tmp.replace(path)
                    self.tactic_version+=1
                return dict(subclass=hero,version=self.tactic_version,session=self.session,
                            plans=plans_for(hero,self.profile),defaults=plans_for(hero))
        timeout=min(float(c.pop("timeout",30)),180)
        if c["cmd"]=="wait":
            with self.cv:
                done=self.cv.wait_for(lambda:self.error or self.closed or self.db.fault or
                    (self.state["phase"] in ("ready","dialog","birth") and self.state["rev"]>=c.get("rev",0)),timeout)
                return dict(done=done,**self.brief())
        with self.lock,self.cv:
            if not self.conn or self.closed: raise ValueError("No engine connection")
            if c["cmd"] not in ("observe","inspect","growth-state","pause","quit","manual","show"):
                if getattr(local,"controller",None) is self.campaign:
                    if self.campaign.cancel.is_set():raise RuntimeError("远征已暂停")
                elif self.campaign.status["running"]:raise ValueError("请先暂停正在执行的远征")
            c.setdefault("rev",self.state["rev"])
            prepare(c,self.state,self.profile)
            # Growth also emits acts inside the host. Cover those in fixture
            # comparisons along with ordinary remote movement and combat.
            if self.fixture_seeds is not None and c["cmd"] in ("act","run","explore"):
                if "syncSeed" in c:raise ValueError("Fixture already has a seed schedule")
                c["syncSeed"]=next(self.fixture_seeds)
            key=secrets.token_hex(8)
            msg=wire(dict(c,id=key))
            if len(msg)>32000: raise ValueError("Command too long")
            self.conn.send_bytes(msg)
            if not self.cv.wait_for(lambda: key in self.replies or self.closed,timeout):
                raise TimeoutError("Engine response timeout. Observe before retrying.")
            r=self.replies.pop(key,None)
            if not r: raise IOError("Engine disconnected")
            if not r["ok"]: raise ValueError(r["error"])
            if c["cmd"] not in ("observe","inspect","growth-state","quit"):
                self.cv.wait_for(lambda:self.state["rev"]>=r["rev"] or self.error or self.closed,2)
            return r["result"]

    def brief(self):
        s=self.state
        return {**{k:s.get(k) for k in ("phase","reason","rev","zone","depth","actions","ticks","turn","ms","activeMs","batchActions","decisionMs","waitingMs","winner","dialog")},
                "boss":s.get("cost",{}).get("boss"),"combat":s.get("cost",{}).get("combat"),
                "fault":self.error or self.db.fault}

    def panel(self,since=None):
        state=self.state
        committed=self.db.committed
        if since and since==state.get("snapshot"):
            state={"unchanged":True,"snapshot":since}
        return {**state,"run":self.run,"session":self.session,"fault":self.error or self.db.fault,
                **({} if state.get("unchanged") else {"campaign":self.campaign.status}),
                "metrics":dict(self.metrics,backlog=self.latest-committed,events=committed,pid=self.proc.pid)}


class Archive:
    def __init__(self,profile):
        path=WORK/valid_name(profile)
        self.profile=path
        self.db=Store.archive(path/"battle.sqlite3")
        self.run=self.db.run
        snapshot=path/(self.run+".json")
        if snapshot.exists():
            self.state=json.loads(snapshot.read_text("utf-8"))
        else:
            self.state={}
            with closing(self.db.connect()) as db:
                r=db.execute("SELECT profile FROM units WHERE run=? AND unit='player'",(self.run,)).fetchone()
                if r:self.state["player"]=json.loads(r[0])
        self.state.update(phase="archive",run=self.run,offline=True,reason="archive",metrics={},
                          snapshot=secrets.token_hex(12))
        from campaign import folder
        self.state["campaign"]={"replay":(folder(self)/"campaign/journey.json").is_file()}

    def panel(self,since=None):
        if since and since==self.state["snapshot"]:return dict(unchanged=True,snapshot=since)
        return self.state

    def brief(self):return dict(phase="archive",offline=True,run=self.run)


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass

    def headers_for(self,mime,code=200,nonce=None):
        self.send_response(code)
        self.send_header("Content-Type",mime)
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        scripts=f"script-src 'nonce-{nonce}'; " if nonce else ""
        self.send_header("Content-Security-Policy",scripts+"default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        self.end_headers()

    def respond(self,data,code=200):
        raw=compact(data).encode()
        self.headers_for("application/json; charset=utf-8",code)
        self.wfile.write(raw)

    def allowed(self):
        port=self.server.server_port
        host=f"127.0.0.1:{port}"
        return self.headers.get("Host")==host and self.headers.get("Origin","http://"+host)=="http://"+host

    def do_GET(self):
        if not self.allowed(): return self.send_error(403)
        host=self.server.host
        url=urlsplit(self.path)
        p=dict(parse_qsl(url.query))
        route=url.path
        try:
            static={"/":("index.html","text/html"),"/app.js":("app.js","text/javascript"),"/style.css":("style.css","text/css"),
                    "/tactics.js":("tactics.js","text/javascript"),"/campaign.js":("campaign.js","text/javascript"),
                    "/fitting.js":("fitting.js","text/javascript")}
            if route in static:
                name,mime=static[route]
                raw=(HERE/"web"/name).read_bytes()
                self.headers_for(mime+"; charset=utf-8")
                self.wfile.write(raw)
            elif route=="/api/state": self.respond(host.panel(p.get("since")))
            elif route=="/api/status": self.respond(dict(host.brief(),profile=host.profile.name))
            elif route=="/api/replay":
                from campaign import replay
                payload=replay(host)
                nonce=secrets.token_hex(18)
                payload=payload.replace(b"<script>",f'<script nonce="{nonce}">'.encode(),1)
                self.headers_for("text/html; charset=utf-8",nonce=nonce)
                self.wfile.write(payload)
            elif route=="/api/tactics":
                if isinstance(host,Archive):
                    hero=host.state.get("player",{}).get("descriptor",{}).get("subclass","")
                    self.respond(dict(subclass=hero,plans=plans_for(hero,host.profile),readonly=True))
                else:self.respond(host.control({"cmd":"tactics"}))
            elif route=="/api/export":
                output=host.db.export_chunks(p)
                head=next(output,None)
                self.headers_for("text/csv; charset=utf-8" if p.get("format")=="csv" else "application/x-ndjson")
                if head:self.wfile.write(head)
                for block in output:self.wfile.write(block)
            elif route.startswith("/api/"): self.respond(host.db.query(route[5:],p))
            else: self.send_error(404)
        except (BrokenPipeError,ConnectionResetError): pass
        except Exception as e: self.respond({"error":str(e)},400)

    def do_POST(self):
        if not self.allowed() or self.headers.get_content_type()!="application/json":
            return self.send_error(403)
        host=self.server.host
        if isinstance(host,Archive): return self.send_error(403)
        try:
            length=int(self.headers.get("Content-Length","0"))
            if not 0<length<=32768: raise ValueError("Invalid length")
            c=json.loads(self.rfile.read(length))
            if self.path=="/api/panel":
                if self.headers.get("X-AI-Panel")!="1" or c["cmd"] not in ("pause","resume","step","manual","show","save","tactics","campaign","simulate","patrol"):
                    return self.send_error(403)
            elif self.path!="/api/control" or self.headers.get("X-AI-Key")!=host.token:
                return self.send_error(403)
            if c["cmd"]=="note":
                state=host.state
                if state["rev"]!=c.get("rev",state["rev"]): raise ValueError("stale state")
                with closing(host.db.connect()) as db, db:
                    db.execute("INSERT OR REPLACE INTO survey VALUES(?,?,?,?,?)",
                               (host.run,state["zone"],state["depth"],c.get("status","revisit"),c["note"]))
                return self.respond({"ok":True})
            self.respond(host.control(c))
        except Exception as e: self.respond({"error":str(e)},409)


def serve(args,on_started=None):
    name=valid_name(args.name)
    if not TARGET.exists(): raise RuntimeError("Build the AI version first")
    with ThreadingHTTPServer(("127.0.0.1",args.port),Handler) as server:
        url=f"http://127.0.0.1:{args.port}/"
        if args.command=="history":
            server.host=Archive(args.profile)
            print("Archive",url,flush=True)
            if args.browser: webbrowser.open(url)
            try: server.serve_forever()
            except KeyboardInterrupt: pass
            return 0
        overlay()
        h=server.host=Host(args.port,args.profile,name,args.command=="load",args.manual,getattr(args,"unlock_all",False))
        keyfile=WORK/f"{args.port}.key"
        keyfile.write_text(h.token,encoding="ascii")
        print(f"AI engine PID {h.proc.pid} http://127.0.0.1:{args.port}/",flush=True)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        if on_started: threading.Thread(target=on_started,daemon=True).start()
        if args.browser: webbrowser.open(f"http://127.0.0.1:{args.port}/")
        while h.proc.poll() is None:
            if h.db.fault or h.error:
                print(h.db.fault or h.error,flush=True)
                if not h.closed:
                    try: h.control({"cmd":"pause","timeout":2})
                    except Exception: pass
                h.proc.wait()
                break
            time.sleep(.1)
        with h.cv: h.cv.wait_for(lambda:h.closed or not h.conn,3)
        h.db.close(h.error or ("exit "+str(h.proc.returncode) if h.proc.returncode else ""))
        if h.state.get("player"):
            (h.profile/(h.run+".json")).write_text(compact(h.state),encoding="utf-8")
        server.shutdown()
        if keyfile.exists() and keyfile.read_text()==h.token: keyfile.unlink()
        return h.proc.returncode


def call(cmd,port=DEFAULT_PORT,**params):
    controller=getattr(local,"controller",None)
    if controller and port==controller.host.port:
        try:return controller.host.control(dict(params,cmd=cmd))
        except ValueError as e:raise RuntimeError(str(e)) from None
    token=(WORK/f"{port}.key").read_text("ascii")
    req=Request(f"http://127.0.0.1:{port}/api/control",data=compact(dict(params,cmd=cmd)).encode(),
                headers={"Content-Type":"application/json","X-AI-Key":token})
    try:
        with urlopen(req,timeout=max(params.get("timeout",30)+3,10)) as res: return json.load(res)
    except HTTPError as e: raise RuntimeError(e.read().decode()) from None


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command")
    ap.add_argument("args",nargs="*")
    ap.add_argument("--name",default="Voyager")
    ap.add_argument("--profile",default=unlock.PROFILE)
    ap.add_argument("--unlock-all",action="store_true",help="Enable all offline unlocks in this independent AI profile")
    ap.add_argument("--port",type=int,default=DEFAULT_PORT)
    ap.add_argument("--manual",action="store_true")
    ap.add_argument("--browser",action="store_true")
    ap.add_argument("--preset")
    ap.add_argument("--save-preset")
    ap.add_argument("--json",type=json.loads,default={})
    ap.add_argument("--wait",action="store_true")
    a=ap.parse_args()
    if a.command in ("start","load","history"): return serve(a)
    params={}
    folder=WORK/"presets"
    if a.preset:
        if a.preset=="archer": params.update(ARCHER)
        else: params.update(json.loads((folder/(valid_name(a.preset)+".json")).read_text("utf-8")))
    params.update(a.json)
    for word in a.args:
        if "=" not in word: params["verb"]=word; continue
        k,v=word.split("=",1)
        try: params[k]=json.loads(v)
        except ValueError: params[k]=v
    result=call(a.command,a.port,**params)
    if a.save_preset:
        folder.mkdir(exist_ok=True)
        desc=result["options"]["selected"]
        (folder/(valid_name(a.save_preset)+".json")).write_text(compact({k:v for k,v in desc.items() if k in ARCHER}),encoding="utf-8")
    if a.wait:
        result=call("wait",a.port,rev=result["rev"])
    print(compact(result))
    return 0


if __name__=="__main__":
    try: sys.exit(main())
    except (RuntimeError,OSError,ValueError) as e: sys.exit(str(e))

