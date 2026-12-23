"""Verify real worker initialization/generation for converted ToME particle families."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[1]
windows = os.name == "nt"

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--exe", type=Path, default=root/"bin/Debug"/("t-engine.exe" if windows else "t-engine"))
    p.add_argument("--manifest", type=Path, default=here/"family_worker_manifest.json")
    p.add_argument("--timeout", type=int, default=240)
    a = p.parse_args()
    names=json.loads(a.manifest.read_text())
    assert names and len(names)==len(set(names)) and all(isinstance(n,str) for n in names)
    binary=a.exe.resolve()
    if not binary.is_file(): p.error("build native engine first")
    target=binary.with_name(binary.stem+"-family-check.exe" if windows else binary.name+"-family-check")
    shutil.copy2(binary,target)
    with zipfile.ZipFile(target,"a") as z:
        z.write(here/"family_worker_smoke.lua","bootstrap/family_worker_smoke.lua")
        z.writestr("bootstrap/family_worker_names.lua","return {"+",".join(json.dumps(n) for n in names)+"}\n")
    tests=root.parent/(".win/tests" if windows else ".linux/tests")
    tests.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix="particle-family-",dir=tests))
    home=folder/"home"; cfg=home/("T-Engine" if windows else ".t-engine")/"4.0/settings"
    cfg.mkdir(parents=True)
    for name,value in {"resolution":"window.size = '1280x800 Windowed'\n", "disable_all_connectivity":"disable_all_connectivity = true\n","offline":"audio.enable = false\nallow_online_events = false\n","particles_density":"particles_density = 25\n"}.items():
        (cfg/(name+".cfg")).write_text(value)
    env=os.environ.copy()
    if windows: env["PATH"]=str(root.parent/".win/ucrt64/bin")+os.pathsep+env["PATH"]
    else:
        env.setdefault("SDL_VIDEODRIVER","offscreen")
        env.setdefault("LIBGL_ALWAYS_SOFTWARE","1")
        env.setdefault("ALSOFT_DRIVERS","null")
    cmd=[str(target),"--home",str(home),"--no-steam","--no-web","--flush-stdout","-Mtome","-uParticleFamilyTest","-n",
        "-Eno_birth_popup=true;combat_tests=true;scripted_birth=true;birth_done_script="+json.dumps('game:onTickEnd(function() assert(loadfile([[/bootstrap/family_worker_smoke.lua]]))()(assert(loadfile([[/bootstrap/family_worker_names.lua]]))()) end)')]
    print("Particle family test:",folder,flush=True)
    log=folder/("launcher.log" if windows else "game.log")
    with log.open("wb") as stream:
        result=subprocess.run(cmd,cwd=folder,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=a.timeout)
    if windows: log=folder/"te4_log.txt"
    txt=log.read_text(errors="replace")
    rows=[s.split("\t") for s in txt.splitlines() if s.startswith("@@FAMILY\t")]
    for row in rows: print("\t".join(row))
    live=[row[2] for row in rows if row[1]=="LIVE"]
    errors=[s for s in txt.splitlines() if any(e in s for e in ("Lua Error:", "PANIC:", "Particle run error", "Loading particle arguments failed"))]
    if result.returncode or errors or sorted(live)!=sorted(names) or not any(row[1]=="PASS" for row in rows):
        raise SystemExit("Family validation failed: "+str(log)+" errors="+str(errors[:3]))
if __name__=="__main__": main()
