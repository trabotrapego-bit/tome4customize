"""Hourly local source + evidence snapshots. No game process or profile access."""
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import time
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
BASE=ROOT/".win"/"ai"/"overnight"
BJ=timezone(timedelta(hours=8))
SOURCE_TYPES={".py",".cmd",".md",".mjs",".js",".html",".css",".lua",".c",".inc",".json",".h"}


def now():
    return datetime.now(BJ)


def locate(batch):
    start=datetime.strptime(batch,"%Y%m%d-%H%M%S").replace(tzinfo=BJ)
    if start.strftime("%Y%m%d-%H%M%S")!=batch:raise ValueError("Bad batch timestamp")
    return BASE/batch,start


def atomic(path,data):
    path=Path(path)
    tmp=path.with_suffix(path.suffix+f".{os.getpid()}.tmp")
    if not isinstance(data,str):data=json.dumps(data,ensure_ascii=False,indent=2)
    with tmp.open("w",encoding="utf8") as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(path)


def read(path,default=None):
    try:return json.loads(path.read_text("utf8"))
    except FileNotFoundError:return default


@contextmanager
def exclusive(path):
    import msvcrt
    with path.open("a+b") as lock:
        lock.seek(0)
        msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        yield


def capture(folder,tag,scheduled=None):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,48}",tag):raise ValueError("Bad checkpoint label")
    target=folder/(tag+".zip")
    if target.exists():raise FileExistsError(target)
    tmp=target.with_suffix(".part")
    hashes={}
    def add(z,f,name):
        data=f.read_bytes()
        z.writestr(name,data)
        hashes[name]=hashlib.sha256(data).hexdigest()
    with zipfile.ZipFile(tmp,"w",zipfile.ZIP_DEFLATED) as z:
        for f in sorted(HERE.rglob("*")):
            if f.is_file() and f.suffix in SOURCE_TYPES and f.resolve().is_relative_to(HERE):
                add(z,f,f.relative_to(ROOT).as_posix())
        for f in sorted(folder.rglob("*")):
            if f.suffix in (".json",".md",".jsonl") and f.is_file() and f.resolve().is_relative_to(folder):
                add(z,f,"evidence/"+f.relative_to(folder).as_posix())
        stamp=now()
        meta=dict(saved=stamp.isoformat(timespec="seconds"),scheduled=scheduled.isoformat() if scheduled else None,
                  files=hashes)
        z.writestr("manifest.json",json.dumps(meta,ensure_ascii=False,indent=2))
    with zipfile.ZipFile(tmp) as check:
        for name,digest in hashes.items():
            if hashlib.sha256(check.read(name)).hexdigest()!=digest:raise IOError(name)
    tmp.rename(target)
    return meta


def log(folder,tag,meta):
    stamp=now()
    path=ROOT/"logs"/(stamp.strftime("%Y-%m-%d")+".md")
    if path.exists():path.read_text("utf8")
    progress=read(folder/"progress.json",{})
    note=progress.get("summary","尚无已完成的自动测试批次，详见目录内记录。")
    count=sum(f.startswith("overhaul/ai/") for f in meta["files"])
    line=(f"\n## {stamp:%H:%M} 高速 AI 夜间优化存档 {tag}\n\n"
          f"- 已保存并校验 {count} 个源码和说明文件及当时的测试记录，路径 .win/ai/overnight/{folder.name}/{tag}.zip。\n"
          f"- {note} 详细结果与待处理项见本批次目录。快照只说明文件完整性，代码验收以实际测试为准。\n")
    with path.open("a",encoding="utf8") as f:f.write(line)
    if line.strip() not in path.read_text("utf8"):raise IOError("Daily log verification failed")


def watch(folder,start,hours):
    with exclusive(folder/"clock.lock"):
        status=folder/"clock.json"
        end=start+timedelta(hours=hours)
        def state(phase,due=None,**kwargs):
            atomic(status,dict(pid=os.getpid(),phase=phase,at=now().isoformat(timespec="seconds"),
                start=start.isoformat(),end=end.isoformat(),next=due.isoformat() if due else None,
                saved=sorted(p.name for p in folder.glob("*.zip")),**kwargs))
        for i in range(1,hours+1):
            due=start+timedelta(hours=i)
            tag=f"{i:02d}-hour"
            if (folder/(tag+".zip")).exists():continue
            while now()<due:
                if (folder/"STOP").exists():
                    tag="stop-"+now().strftime("%H%M%S")
                    log(folder,tag,capture(folder,tag))
                    state("stopped")
                    return
                state("waiting",due)
                time.sleep(min(15,max(0,(due-now()).total_seconds())))
            if now()>=due+timedelta(hours=1) and i<hours:
                atomic(folder/(tag+"-missed.json"),dict(due=due.isoformat(),resumed=now().isoformat()))
                continue
            for attempt in range(5):
                try:
                    meta=capture(folder,tag,due) if not (folder/(tag+".zip")).exists() else None
                    if meta is None:
                        with zipfile.ZipFile(folder/(tag+".zip")) as z:meta=json.loads(z.read("manifest.json"))
                    log(folder,tag,meta)
                    print(tag,meta["saved"],flush=True)
                    break
                except OSError as e:
                    state("retry",due,error=str(e))
                    if attempt==4:raise
                    time.sleep(5)
        state("finished")


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--hours",type=int,default=10,choices=range(1,25))
    parser.add_argument("--save")
    args=parser.parse_args()
    folder,start=locate(args.batch)
    folder.mkdir(parents=True,exist_ok=True)
    if args.save:print(capture(folder,args.save)["saved"])
    else:watch(folder,start,args.hours)


if __name__=="__main__":main()
