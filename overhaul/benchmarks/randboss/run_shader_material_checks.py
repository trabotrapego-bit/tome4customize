"""Run actual GL material checks in a fresh temporary test profile."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile

here = Path(__file__).resolve().parent
root = here.parents[2]
windows = os.name == "nt"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--exe", type=Path, default=root/"bin/Debug"/("t-engine.exe" if windows else "t-engine"))
    p.add_argument("--timeout", type=int, default=120)
    a = p.parse_args()
    binary = a.exe.resolve()
    if not binary.is_file(): p.error("build the native engine first")
    target = binary.with_name(binary.stem+"-material-check.exe" if windows else binary.name+"-material-check")
    shutil.copy2(binary,target)
    with zipfile.ZipFile(target,"a") as z:
        z.write(here/"shader_material_checks.lua","bootstrap/shader_material_checks.lua")
    tests=root.parent/(".win/tests" if windows else ".linux/tests")
    tests.mkdir(parents=True,exist_ok=True)
    folder=Path(tempfile.mkdtemp(prefix="shader-material-",dir=tests))
    home=folder/"home"
    cfg=home/("T-Engine" if windows else ".t-engine")/"4.0/settings"
    cfg.mkdir(parents=True)
    (cfg/"resolution.cfg").write_text("window.size = '1280x800 Windowed'\n")
    (cfg/"disable_all_connectivity.cfg").write_text("disable_all_connectivity = true\n")
    (cfg/"offline.cfg").write_text("audio.enable = false\nallow_online_events = false\n")
    env=os.environ.copy()
    if windows: env["PATH"]=str(root.parent/".win/ucrt64/bin")+os.pathsep+env["PATH"]
    else:
        env.setdefault("SDL_VIDEODRIVER","offscreen")
        env.setdefault("LIBGL_ALWAYS_SOFTWARE","1")
        env.setdefault("ALSOFT_DRIVERS","null")
    cmd=[str(target),"--home",str(home),"--no-steam","--no-web","--flush-stdout","-Mtome","-uShaderMaterialTest","-n",
         "-Eno_birth_popup=true;combat_tests=true;scripted_birth=true;birth_done_script="+
         json.dumps('game:onTickEnd(function() assert(loadfile([[/bootstrap/shader_material_checks.lua]]))()(); core.game.exit_engine() end)')]
    print("Shader material test:",folder,flush=True)
    log=folder/("launcher.log" if windows else "game.log")
    with log.open("wb") as stream:
        result=subprocess.run(cmd,cwd=folder,env=env,stdout=stream,stderr=subprocess.STDOUT,timeout=a.timeout)
    if windows: log=folder/"te4_log.txt"
    text=log.read_text(errors="replace")
    lines=[s for s in text.splitlines() if s.startswith("@@MATERIAL")]
    print("\n".join(lines))
    if result.returncode or any(s in text for s in ("Lua Error:", "PANIC:")) or not any(s.startswith("@@MATERIAL\tPASS\t") for s in lines):
        raise SystemExit("Material validation failed: "+str(log))

if __name__=="__main__": main()
