"""Resume one of the verified end saves without writing to the archive."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
import webbrowser
import zipfile

import ai
from build_ai import HERE,TARGET,WORK
from checkpoints import BASE,locate,atomic,read
from launcher import endpoint
from save_points import verify


def editions(batch=None):
    folders=[locate(batch)[0]] if batch else sorted(BASE.glob("????????-??????"),reverse=True)
    for folder in folders:
        if not (folder/"Expedition.json").is_file() or not (folder/"field-check.json").is_file():continue
        reports={p["profile"]:p for p in read(folder/"field-check.json")["profiles"]}
        matches={}
        for path in sorted((folder/"saves").glob("*-end.zip")):
            with zipfile.ZipFile(path) as z:meta=json.loads(z.read("manifest.json"))
            role=reports.get(meta.get("profile"))
            if role and role["name"].casefold()==meta["character"].casefold():
                key=role["profile"]
                if key not in matches or meta["saved"]>matches[key][0]:
                    matches[key]=(meta["saved"],role,path)
        rows=[]
        declared=read(folder/"saves"/"choices.json",{})
        for filename,point in declared.items():
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.zip",filename):raise ValueError(filename)
            path=folder/"saves"/filename
            with zipfile.ZipFile(path) as z:meta=json.loads(z.read("manifest.json"))
            role=reports.get(meta["profile"])
            if point.get("forkOf"):
                original=reports.get(point["forkOf"])
                if not original or not meta["profile"].startswith("trial-main-"):
                    raise ValueError("找不到试跑母档")
                role=dict(name=original["name"],hero=original["hero"],profile=meta["profile"],
                          stats=dict(actions=int(point["actions"])))
            if (not role or role["name"].casefold()!=meta["character"].casefold()
                    or meta["signature"]!=point["signature"]):raise ValueError("续玩节点与归档不符")
            rows.append((dict(role,checkpoint=point),path))
        rows.extend((role,path) for _,role,path in matches.values() if path.name not in declared)
        if rows:
            yield folder,sorted(rows,key=lambda row:(row[0]["hero"]!="Archer",-row[0]["stats"]["actions"],row[0]["name"]))


def edition(batch=None):
    first=next(editions(batch),None)
    if not first:raise ValueError("找不到已归档的远征角色。")
    return first


def record_origin(path,meta,profile):
    """Only archive provenance for later reporting. Never execute serialized Lua."""
    import io,re
    levels=set()
    with zipfile.ZipFile(path) as source:
        for key in meta["files"]:
            match=re.search(r"/zone-([^/]+)\.teaz$",key)
            if not match and not key.endswith("/game.teag"):continue
            data=source.read("home/"+key)
            if hashlib.sha256(data).hexdigest()!=meta["files"][key]:raise ValueError("分区存档校验失败")
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if match:zone=match[1]
                else:
                    # The current zone lives inside game.teag. A separate
                    # .teaz is not required until the player travels away.
                    instance=re.search(rb"""(?m)^d\["zone"\]=loadObject\(['"]([^'"]+)['"]""",z.read("main"))
                    if not instance:continue
                    field=re.search(rb'(?m)^d\["short_name"\]="([^"\r\n]+)"',z.read(instance[1].decode("utf8")))
                    if not field:continue
                    zone=field[1].decode("utf8")
                for entry in z.infolist():
                    if not entry.filename.startswith("engine.Level-"):continue
                    depth=re.search(rb'(?m)^d\["level"\]=(\d+)\r?$',z.read(entry))
                    if depth:levels.add(zone+":"+depth[1].decode("ascii"))
    atomic(profile/"origin.json",dict(sha256=meta["signature"],name=meta["character"],source=str(path),
                                      archivedLevels=sorted(levels)))


def unpack(path,meta,home):
    root=home.resolve()
    for key in meta["files"]:
        dest=(root/key).resolve()
        if not dest.is_relative_to(root) or ":" in key or "\\" in key or ".." in Path(key).parts:
            raise ValueError("存档路径无效")
    with zipfile.ZipFile(path) as z:
        for name,expected in meta["files"].items():
            dest=root/name
            data=z.read("home/"+name)
            if hashlib.sha256(data).hexdigest()!=expected:raise ValueError("存档内容发生变化")
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as f:f.write(data)
    record_origin(path,meta,home.parent)


def restore(role,path):
    meta=verify(path)
    if meta["profile"]!=role["profile"] or meta["character"].casefold()!=role["name"].casefold():
        raise ValueError("角色与清单不符")
    name=ai.valid_name(role["name"])
    profile=ai.valid_name("resume-"+meta["signature"][:16])
    dest=WORK/profile
    if dest.resolve()!=WORK.resolve()/profile:raise ValueError("副本路径无效")
    if not dest.exists():
        # Inherit the workspace's access rules on Windows, like other
        # profile directories, including when launched from the desktop.
        tmp=WORK/("prepare-"+uuid4().hex)
        tmp.mkdir()
        unpack(path,meta,tmp/"home")
        tmp.rename(dest)
    provenance=read(dest/"origin.json",{})
    if provenance.get("sha256")!=meta["signature"] or provenance.get("name","").casefold()!=name.casefold():
        raise ValueError("已有同名档案，未覆盖")
    home=(dest/"home").resolve()
    if not home.is_relative_to(dest.resolve()) or not (home/"T-Engine/4.0/tome/save"/meta["character"]/"game.teag").is_file():
        raise ValueError("续玩存档缺失。为保护已有进度，未自动覆盖。")
    return profile,name


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--batch")
    ap.add_argument("--check",action="store_true")
    ap.add_argument("--index",type=int)
    ap.add_argument("--no-browser",action="store_true")
    args=ap.parse_args()
    archives=list(editions(args.batch))
    if not archives:raise ValueError("找不到已归档的远征角色。")
    entries=[]
    print("ToME 4 · 远征续玩")
    print("首次进入会复制存档。此后从自己的进度继续。原始战局和回放保留。")
    for j,(source,roles) in enumerate(archives):
        print(f"\n  {source.name}   输入 {-j} 打开该批次回放")
        for role,path in roles:
            entries.append((role,path))
            last=role["visits"][-1] if role.get("visits") else {}
            route=role["routes"][-1] if role.get("routes") else {}
            state=""
            if "checkpoint" in role:
                last=role["checkpoint"]
                state=f'  [Lv{last["level"]}  {last["hp"]:.1f}/{last["maxhp"]:.1f}  {last["description"]}]'
            elif route.get("endReason")=="low-life":
                state=f'  [低生命停手 {route["endHp"]}/{route["endMaxHp"]}，战斗未结束]'
            elif route.get("endReason")=="unseen-hit":
                state=f'  [视野外受击 {route.get("endHp","?")}/{route.get("endMaxHp","?")}，尚未脱险]'
            elif route.get("status")=="hold":state="  [等待决策]"
            label="独立分支" if last.get("forkOf") else "战局总计"
            print(f'  {len(entries)}  {role["name"]:<12} {role["hero"]:<14} {last.get("area","")}  {label} {role["stats"]["actions"]} 动{state}')
            if args.check:
                meta=verify(path)
                if meta["profile"]!=role["profile"]:raise ValueError(path)
    if args.check:return 0
    n=args.index if args.index is not None else int(input("选择角色编号，回车查看回放  ") or "0")
    if -len(archives)<n<=0:
        folder=archives[-n][0]
        webbrowser.open((folder/"FIELD.html").resolve().as_uri())
        return 0
    if not 1<=n<=len(entries):raise ValueError("角色编号无效")
    profile,name=restore(*entries[n-1])
    port,online=endpoint(profile)
    if online:
        if not args.no_browser:webbrowser.open(f"http://127.0.0.1:{port}/")
        return 0
    if not TARGET.is_file():
        subprocess.run([sys.executable,"-B",str(HERE/"build_ai.py")],check=True)
    print("当前副本",profile,"。请在游戏或网页中保存进度。",flush=True)
    return ai.serve(argparse.Namespace(command="load",profile=profile,name=name,manual=False,
                                       unlock_all=True,browser=not args.no_browser,port=port))


if __name__=="__main__":
    try:sys.exit(main())
    except (OSError,RuntimeError,ValueError,zipfile.BadZipFile) as exc:
        print("启动失败",exc)
        sys.exit(1)
