"""Interactive Windows launcher. Run from Play-AI.cmd."""
import argparse
import socket
import json
import sys
import subprocess
from urllib.request import urlopen
import webbrowser
import ai
from build_ai import WORK, TARGET, HERE


def introduction(profile):
    print("ToME 4   1.7.6   ·   离线 AI 远征")
    print("本地全解锁" if profile==ai.unlock.PROFILE else "原版解锁进度",WORK/profile)
    print("  1  继续上次角色       2  手动建角")
    print("  3  弓箭手验收预设     4  随机建角")
    print("  5  等待指挥端建角     6  只读回顾战局")
    folder=WORK/profile/"home/T-Engine/4.0/tome/save"
    choice=input("输入 1 到 6，回车继续上次角色或首次手动建角  ").strip() or ("1" if any(folder.glob("*/game.teag")) else "2")
    if choice not in list("123456"):raise ValueError("无效的选项")
    mode={"1":"load","6":"history"}.get(choice,"start")
    name="Voyager"
    if mode=="load":
        chars=sorted(folder.glob("*/game.teag"),key=lambda f:f.stat().st_mtime,reverse=True)
        if not chars:raise ValueError("尚无存档，请先建角。")
        for i,p in enumerate(chars,1):print(i,p.parent.name)
        idx=int(input("选择存档编号，回车选择最近的存档  ") or "1")
        if not 1<=idx<=len(chars):raise ValueError("存档编号超出范围")
        name=chars[idx-1].parent.name
    if mode=="start":
        name=ai.valid_name(input("角色名，使用 2 至 40 个英文字母、数字、下划线或短横线  ").strip())
    return argparse.Namespace(command=mode,profile=profile,name=name,manual=choice=="2",browser=True,port=ai.DEFAULT_PORT),choice


def auto_create(choice,port):
    try:
        state=ai.call("wait",port,timeout=120)
        if not state["done"] or state["phase"]!="birth":raise RuntimeError(state)
        pick=ai.ARCHER if choice=="3" else {"random":True}
        ai.call("create",port,rev=state["rev"],**pick)
    except Exception as e:print("自动选择未完成，可切到游戏窗口继续建角。",e,flush=True)


def endpoint(profile):
    available=None
    for port in range(ai.DEFAULT_PORT,ai.DEFAULT_PORT+12):
        if (WORK/f"{port}.key").exists() or port==ai.DEFAULT_PORT:
            try:
                with urlopen(f"http://127.0.0.1:{port}/api/status",timeout=.55) as r:
                    info=json.load(r)
                    if "phase" in info and info.get("profile")==profile:return port,True
            except (OSError,ValueError):pass
        if not available:
            try:
                with socket.socket() as probe:
                    probe.bind(("127.0.0.1",port))
                    available=port
            except OSError:pass
    if not available:raise RuntimeError("没有可用的本机监控端口")
    return available,False

def main():
    profile="play" if "--progression" in sys.argv else ai.unlock.PROFILE
    port,online=endpoint(profile)
    if online:
        url=f"http://127.0.0.1:{port}/"
        webbrowser.open(url)
        print("监控页已打开",url)
        return 0
    args,choice=introduction(profile)
    args.port=port
    if args.command!="history" and not TARGET.is_file():
        subprocess.run([sys.executable,"-B",str(HERE/"build_ai.py")],check=True)
    print("保持此窗口开启。通过游戏菜单保存退出，或使用 AI.cmd quit。")
    return ai.serve(args,(lambda:auto_create(choice,port)) if choice in ("3","4") else None)


if __name__=="__main__":
    try:sys.exit(main())
    except (OSError,ValueError,RuntimeError) as e:
        print("启动失败",e)
        sys.exit(1)
