"""Render a standalone local report from completed QA evidence. No game access."""
import argparse
from datetime import datetime
import hashlib
import json
from statistics import median
import time
import zipfile
from checkpoints import HERE,atomic,exclusive,locate,now,read


def verify(path):
    with zipfile.ZipFile(path) as z:
        manifest=json.loads(z.read("manifest.json"))
        if any(hashlib.sha256(z.read(name)).hexdigest()!=digest for name,digest in manifest["files"].items()):
            raise IOError("Invalid snapshot "+path.name)
        return dict(file=path.name,saved=manifest["saved"],scheduled=manifest["scheduled"],
                    count=len(manifest["files"]),size=path.stat().st_size,
                    summary=json.loads(z.read("evidence/progress.json")).get("summary",""))


def collect(folder,cache):
    clock=read(folder/"clock.json")
    progress=read(folder/"progress.json")
    rank=read(folder/"ranking.json")
    snapshots=[]
    for path in sorted(folder.glob("??-hour.zip")):
        key=(path,path.stat().st_mtime_ns)
        if key not in cache:cache[key]=verify(path)
        snapshots.append(cache[key])
    sessions=[]
    # Do not incorporate an unfinished line after an interrupted append.
    for raw in (folder/"history.jsonl").read_bytes().splitlines(keepends=True):
        if not raw.endswith(b"\n"):continue
        item=json.loads(raw)
        if not (folder/item["path"]).resolve().is_relative_to((folder/"runs").resolve()):
            raise ValueError("Invalid test path")
        sessions.append(item)
    return dict(clock=clock,progress=progress,ranking=rank,snapshots=snapshots,history=sessions,
                generated=now().isoformat(timespec="seconds"))


def render(folder,cache):
    data=collect(folder,cache)
    text=json.dumps(data,ensure_ascii=False,separators=(",",":"),allow_nan=False)
    template=(HERE/"web"/"overnight.html").read_text("utf8")
    assert template.count("__REPORT_DATA__")==1
    atomic(folder/"REPORT.html",template.replace("__REPORT_DATA__",text.replace("<",r"\u003c")))
    active=data["ranking"]["revision"]
    cleared=[v for d in data["history"] if d["case"]!="boss" for v in d["rows"] if "depth" in v and v["complete"]]
    times=sorted(r["seconds"] for r in cleared)
    stats=dict(generated=data["generated"],revision=active,totalCompleted=len(times),
               medianSeconds=median(times) if times else None,slowestSeconds=max(times,default=None),
               validatedPackages=[s["file"] for s in data["snapshots"]])
    atomic(folder/"report-check.json",stats)
    return data


def watch(folder):
    cache={}
    previous=None
    sources=[folder/name for name in ("progress.json","ranking.json","history.jsonl","HALT.md")]
    sources.append(HERE/"web"/"overnight.html")
    end=datetime.fromisoformat(read(folder/"clock.json")["end"]).timestamp()
    with exclusive(folder/"report.lock"):
        while now().timestamp()<=end+120:
            try:
                clock=read(folder/"clock.json")
                final=clock["phase"] in ("finished","stopped") or (folder/"STOP").exists()
                signature=[f.stat().st_mtime_ns if f.exists() else 0 for f in sources]+[clock["saved"],clock["phase"]]
                if signature!=previous or final:
                    data=render(folder,cache)
                    print(data["generated"],len(data["history"]),len(cache),flush=True)
                    previous=signature
                if final:return
            except (OSError,ValueError,zipfile.BadZipFile,KeyError) as e:
                print("Report retry:",e,flush=True)
            time.sleep(10)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("--watch",action="store_true")
    args=parser.parse_args()
    folder,_=locate(args.batch)
    if args.watch:watch(folder)
    else:
        render(folder,{})
        print(folder/"REPORT.html")
