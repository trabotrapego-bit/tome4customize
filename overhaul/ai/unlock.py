"""Apply reviewed Lazy Unlocker flags to an isolated, offline ToME profile."""
from pathlib import Path
import hashlib
import json
import os
import re
import tempfile
import zipfile
from build_ai import HERE,ROOT,WORK

PROFILE="play-all"
SOURCE="https://te4.org/games/addons/tome/lazy_unlocker"
SHA256="a72240b1ec31d789c1cde1d2680bf2ffb140ca56bab7d805a74f754515df7bfe"
PACKAGE=WORK/"addons-review/tome-lazy_unlocker.teaa"
MANIFEST=HERE/"lazy_unlocker.json"
RELATIVE=Path("home/T-Engine/4.0/profiles/offline/modules/tome/allow_build.profile")

def reviewed():
    """Read names only. No code in the downloaded archive is executed."""
    if hashlib.sha256(PACKAGE.read_bytes()).hexdigest()!=SHA256:raise ValueError("Unexpected Lazy Unlocker package")
    with zipfile.ZipFile(PACKAGE) as z:
        lua=z.read("hooks/load.lua").decode("utf-8")
        keys=sorted(set(re.findall(r'game:setAllowedBuild\("([a-z0-9_]+)"',lua)))
    if len(keys)!=66:raise ValueError("Unexpected Lazy Unlocker list")
    return dict(source=SOURCE,author="Bobby",version="1.7.6",sha256=SHA256,keys=keys)

def flags():
    meta=json.loads(MANIFEST.read_text("utf-8"))
    if meta["sha256"]!=SHA256 or len(set(meta["keys"]))!=66:raise ValueError("Unlock manifest mismatch")
    module=ROOT/"original/lua-1.7.6/game/modules/tome"
    game=(module/"class/Game.lua").read_text("utf-8")
    catalogue=game.split("\nunlocks_list = {",1)[1].split("\n}",1)[0]
    names=set(re.findall(r"(?m)^\s*([a-z0-9_]+)\s*=",catalogue))
    for f in (module/"data/birth").rglob("*.lua"):
        names.update(re.findall(r"profile\.mod\.allow_build\.([a-z0-9_]+)",f.read_text("utf-8")))
    all_keys=set(meta["keys"])|names
    if not all(re.fullmatch("[a-z][a-z0-9_]*",s) for s in all_keys):raise ValueError("Invalid profile flag")
    return sorted(all_keys),sorted(names-set(meta["keys"]))

def apply(profile):
    """The caller holds the host lock. Preserve existing overrides and back up once."""
    profile=profile.resolve()
    if profile.parent!=WORK.resolve() or profile.name.lower()=="play":raise ValueError("Use an independent AI profile")
    path=(profile/RELATIVE).resolve()
    if not path.is_relative_to(profile):raise ValueError("Profile link outside intended home")
    keys,extra=flags()
    prior=path.read_bytes() if path.exists() else b""
    values=dict(re.findall(rb"(?m)^\s*(\w+)\s*=\s*(true|false)\s*$",prior))
    missing=[k for k in keys if values.get(k.encode())!=b"true"]
    if missing:
        path.parent.mkdir(parents=True,exist_ok=True)
        backup=profile/"before-unlock.profile"
        if not backup.exists():
            with backup.open("xb") as f:f.write(prior)
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            f.write(prior)
            if prior and not prior.endswith(b"\n"):f.write(b"\n")
            for key in missing:f.write((key+" = true\n").encode("ascii"))
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name,path)
    return dict(source=SOURCE,total=len(keys),added=len(missing),extra=extra,profile=profile.name)

if __name__=="__main__":
    print(json.dumps(reviewed(),ensure_ascii=False,indent=2))
