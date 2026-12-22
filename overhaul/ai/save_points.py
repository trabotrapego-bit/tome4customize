"""Store verified local game snapshots beside the hourly source/evidence packs."""
import argparse
from datetime import datetime,timedelta
import hashlib
import json
import re
import time
import zipfile
from checkpoints import now,read,locate,ROOT,exclusive,atomic

def home_path(profile):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",profile):raise ValueError("Invalid profile")
    work=(ROOT/".win"/"ai").resolve()
    home=(work/profile/"home").resolve()
    if home.parent.parent!=work or not home.is_dir():raise ValueError(home)
    return home

def snapshot(folder,profile,label):
    if not re.fullmatch(r"[A-Za-z0-9_-]+",label):raise ValueError("Invalid snapshot label")
    home=home_path(profile)
    dest=folder/"saves"
    dest.mkdir(exist_ok=True)
    final=dest/(label+".zip")
    if final.exists():return verify(final)
    tmp=dest/(label+".partial")
    def manifest():
        rows={}
        for f in sorted(home.rglob("*")):
            if f.is_symlink() or not f.resolve().is_relative_to(home):raise ValueError(f)
            if not f.is_file():continue
            st=f.stat()
            rows[f.relative_to(home).as_posix()]=(st.st_size,st.st_mtime_ns)
        return rows
    for _ in range(12):
        try:
            before=manifest()
            games=[k for k in before if k.endswith("/game.teag")]
            if len(games)!=1:raise OSError("Need a single saved character")
            hashes={}
            signature=hashlib.sha256()
            with zipfile.ZipFile(tmp,"w") as z:
                for key in before:
                    data=(home/key).read_bytes()
                    if key.endswith((".teag",".teaz")) and not data:raise OSError(key)
                    digest=hashlib.sha256(data).hexdigest()
                    hashes[key]=digest
                    signature.update((key+" "+digest+"\n").encode())
                    z.writestr("home/"+key,data)
                meta=dict(saved=now().isoformat(timespec="milliseconds"),profile=profile,files=hashes,
                          character=games[0].split("/")[-2],signature=signature.hexdigest(),
                          gameModifiedNs=before[games[0]][1])
                z.writestr("manifest.json",json.dumps(meta))
            time.sleep(.08)
            if before!=manifest():continue
            verify(tmp)
            tmp.rename(final)
            return meta
        except OSError:
            time.sleep(.3)
    raise OSError("Save is still changing")

def verify(path):
    with zipfile.ZipFile(path) as z:
        meta=json.loads(z.read("manifest.json"))
        signature=hashlib.sha256()
        for name,digest in meta["files"].items():
            if hashlib.sha256(z.read("home/"+name)).hexdigest()!=digest:raise ValueError(name)
            signature.update((name+" "+digest+"\n").encode())
        if signature.hexdigest()!=meta["signature"]:raise ValueError("Save manifest mismatch")
        return meta

def watch(folder,profile):
    with exclusive(folder/"saves.lock"):
        clock=read(folder/"clock.json")
        start=datetime.fromisoformat(clock["start"])
        end=datetime.fromisoformat(clock["end"])
        index=folder/"saved-games.json"
        items=read(index,{})
        hour=max(1,1+int((now()-start).total_seconds()//3600))
        while start+timedelta(hours=hour)<=end:
            due=start+timedelta(hours=hour)
            if (folder/"STOP").exists():break
            if now()<due:
                time.sleep(min(15,max(.05,(due-now()).total_seconds())))
                continue
            tag=f"{hour:02d}-hour"
            meta=snapshot(folder,profile,tag)
            items[tag]={k:v for k,v in meta.items() if k!="files"}
            atomic(index,items)
            print(tag,meta["saved"],meta["signature"],flush=True)
            hour+=1

if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("batch")
    ap.add_argument("profile")
    ap.add_argument("label")
    args=ap.parse_args()
    folder,_=locate(args.batch)
    if args.label=="watch":watch(folder,args.profile)
    else:
        m=snapshot(folder,args.profile,args.label)
        print(m["saved"],m["signature"],len(m["files"]))
