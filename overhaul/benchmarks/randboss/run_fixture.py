"""Create one isolated, paused 400-Boss save and clone it for paired tests.
Linux native cloud build and Windows UCRT64 native build use the same fixture.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
WINDOWS=os.name=="nt"
SAVE_ROOT="T-Engine" if WINDOWS else ".t-engine"

def hashes(root):
    # Canonical POSIX keys preserve the Linux manifest on Windows and permit
    # comparison after the cloned home directory is renamed for the OS.
    result={}
    for p in sorted(root.rglob("*")):
        if not p.is_file() or (p.suffix not in (".teag",".teaw",".teal",".teaz",".teac") and p.name!="desc.lua"):
            continue
        rel=p.relative_to(root)
        parts=rel.parts
        if parts[0] in ("T-Engine",".t-engine"):
            parts=(".t-engine",*parts[1:])
        key="/".join(parts)
        if key in result: raise RuntimeError("ambiguous fixture path: "+key)
        result[key]=hashlib.sha256(p.read_bytes()).hexdigest()
    return result

def platform_clone(home):
    other=home/(".t-engine" if WINDOWS else "T-Engine")
    if other.exists():
        target=home/SAVE_ROOT
        if target.exists(): raise RuntimeError("fixture has both platform save roots")
        other.rename(target)

def fixture_file(home,key):
    # Manifest keys normalize both platforms' home names.
    path=home/key
    if path.exists(): return path
    parts=key.split("/")
    if parts[0]==".t-engine": return home.joinpath("T-Engine",*parts[1:])
    return path

def settings(home,density):
    path=home/SAVE_ROOT/"4.0/settings"
    path.mkdir(parents=True,exist_ok=True)
    for name, value in {
        "resolution":"window.size = '1920x1080 Windowed'\n",
        "particles_density":f"particles_density = {density}\n",
        "display_fps":"display_fps = 60\n",
        "disable_all_connectivity":"disable_all_connectivity = true\n",
        "offline":"audio.enable = false\ntome = tome or {}\ntome.upload_charsheet = false\nallow_online_events = false\n",
        "tome.gfx":'tome.gfx = {tiles="shockbolt",size="48x48",tiles_custom_dir="",tiles_custom_moddable=false,tiles_custom_adv=false}\n',
    }.items():
        (path/(name+".cfg")).write_text(value)

def game(exe, folder, flags, timeout, render_mode=None, range_mode=None):
    env=os.environ.copy()
    if WINDOWS:
        # Use the real Windows display/driver; the cloud's offscreen SDL
        # backend and llvmpipe are not equivalent to NVIDIA/WGL.
        env["PATH"]=str(ROOT/".win/ucrt64/bin")+os.pathsep+env["PATH"]
    else:
        env.setdefault("SDL_VIDEODRIVER","offscreen")
        env.setdefault("LIBGL_ALWAYS_SOFTWARE","1")
        env.setdefault("ALSOFT_DRIVERS","null")
    if render_mode:
        env["TE4_GROUND_EFFECT_CLIP"]="auto" if render_mode in ("ground","both") else "legacy"
        env["TE4_PARTICLE_DRAW"]="auto" if render_mode in ("particle","both") else "legacy"
        print("RENDER_MODE",render_mode,flush=True)
    if range_mode: env["TE4_RANGE_CACHE"]=range_mode
    env["XDG_CACHE_HOME"]=str(folder/"cache")
    log=folder/"game.log"
    args=[str(exe),"--home",str(folder/"home"),"--no-steam","--no-web","--flush-stdout",
          "-Mtome","-uArenaObserver",*flags]
    print("RUN", folder, flush=True)
    stdout=folder/"launcher.log" if WINDOWS else log
    with stdout.open("wb") as stream:
        p=subprocess.Popen(args,cwd=folder,env=env,stdout=stream,stderr=subprocess.STDOUT)
        try: p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.terminate()
            try: p.wait(timeout=10)
            except subprocess.TimeoutExpired: p.kill(); p.wait()
            raise RuntimeError(f"timeout: {folder/'te4_log.txt' if WINDOWS else log}")
    if WINDOWS:
        # SELFEXE_WINDOWS redirects stdout internally to this file.
        native_log=folder/"te4_log.txt"
        if not native_log.is_file():
            raise RuntimeError(f"Missing Windows engine log, exit={p.returncode}: {stdout}")
        shutil.copyfile(native_log,log)
    text=log.read_text(errors="replace")
    errors=[line for line in text.splitlines() if line.startswith(("Lua Error:","ERROR:","PANIC:","@@ARENA\tFAIL"))]
    if p.returncode or errors:
        raise RuntimeError(f"{log}, exit={p.returncode}, errors={errors[:3]}")
    rows=[line.split("\t")[1:] for line in text.splitlines() if line.startswith("@@FIXTURE\t")]
    (folder/"trace.tsv").write_text("\n".join("\t".join(row) for row in rows)+"\n")
    audit=[row for row in rows if row[0] in ("RNG","LOTTERY")]
    if audit: (folder/"rng.tsv").write_text("\n".join("\t".join(row) for row in audit)+"\n")
    rows=[row for row in rows if row[0] not in ("RNG","LOTTERY")]
    for row in rows: print("\t".join(row),flush=True)
    return rows

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--count",type=int,default=400,choices=range(2,421))
    p.add_argument("--seed",type=int,default=50127)
    p.add_argument("--ticks",type=int,default=30)
    p.add_argument("--checker-check",action="store_true",help="checker-only validation before fixture timing")
    p.add_argument("--talent-query-audit",action="store_true",help="count tactical preavailability getter queries")
    p.add_argument("--map-identity-probe", choices=("save","reload"), help="isolated actual disk save and reload of equal-looking distinct map effects")
    p.add_argument("--meteor-check", action="store_true", help="isolated Anomaly Meteor action/removal regression on a disposable fixture clone")
    p.add_argument("--determinism-checks",action="store_true",help="resource boundary and metadata checks")
    p.add_argument("--save-at",type=int,default=0,help="write real checkpoint at this simulation tick")
    p.add_argument("--save-boundary",action="store_true",help="defer checkpoint until the existing tick-end queue has finished")
    p.add_argument("--presentation-checks",action="store_true",help="verify sound/visual RNG isolation and grid target order before restoring fixture")
    p.add_argument("--state-audit-from",type=int,default=0,help="canonical combat state and targeted sanctity/ailment diagnostics")
    p.add_argument("--rng-audit-from",type=int,default=0,help="trace Lua-visible RNG from given logic tick (diagnostic only)")
    p.add_argument("--rng-audit-through",type=int,default=0,help="stop RNG journal after this logic tick (0=no limit)")
    p.add_argument("--trace-every-step",action="store_true",help="fingerprint every tick outside the timed loop")
    p.add_argument("--logic-checks",action="store_true",help="run isolated geometry and reaction checks before fixture timing")
    p.add_argument("--legacy-logic",action="store_true",help="disable candidate Lua logic fast paths")
    p.add_argument("--legacy-projection",action="store_true",help="disable v9 targeting and projection changes")
    p.add_argument("--projection-checks",action="store_true",help="verify geometry and targeting equivalence before timed battle")
    p.add_argument("--projection-audit",action="store_true",help="split AI forecast/real projection and blocking callbacks")
    p.add_argument("--deep",action="store_true",help="profile high-frequency nested hot functions (diagnostic overhead)")
    p.add_argument("--render-cpu",action="store_true",help="sample main-thread and process CPU consumed by tick/display loops")
    p.add_argument("--render-checks",action="store_true",help="separate real GL pixel-equivalence checks before benchmark")
    p.add_argument("--render-modes",nargs="+",choices=("legacy","ground","particle","both"),help="independently switch regional rendering and instancing across runs")
    p.add_argument("--render-profile",action="store_true",help="diagnostic profile of display calls")
    p.add_argument("--profile",action="store_true",help="diagnostic exclusive call profile and CPU/wait counters")
    p.add_argument("--saved-view",action="store_true",help="reproduce earlier low-FOV fixture results; default restores full arena visibility")
    p.add_argument("--visual-check",action="store_true",help="capture first-visible particle frame diagnostics")
    p.add_argument("--quiet-debug",action="store_true",help="suppress main Lua internal print only during diagnostic battle")
    p.add_argument("--timeout",type=int,default=240)
    p.add_argument("--exe",type=Path,default=ROOT/"overhaul/bin/Debug"/("t-engine.exe" if WINDOWS else "t-engine"))
    p.add_argument("--range-modes",nargs="+",choices=("legacy","cache","terrain"),help="compare projection geometry/experimental terrain caches per run")
    p.add_argument("--require-instancing",action="store_true",help="fail if an enabled instancing mode did not actually draw a batch")
    p.add_argument("--fixture",type=Path,help="reuse an existing fixture home (never modified)")
    p.add_argument("--balanced-classes",action="store_true",help="generate an equal-count roster of all native random-boss eligible classes")
    p.add_argument("--hp-bonus",type=int,default=0,help="add this HP to both the original current and maximum HP of each generated boss")
    p.add_argument("--generate-only",action="store_true",help="create and validate the immutable fixture archive without running a battle")
    p.add_argument("--densities",nargs="+",type=int,default=[100,25],choices=range(1,101))
    a=p.parse_args()
    assert a.ticks>=1
    if a.hp_bonus<0: p.error("--hp-bonus must be nonnegative")
    if a.fixture and (a.balanced_classes or a.hp_bonus or a.generate_only):
        p.error("generation options require a new fixture, not --fixture")
    if a.render_modes:
        if len(a.densities)==1: a.densities=a.densities*len(a.render_modes)
        if len(a.render_modes)!=len(a.densities): p.error("render modes and densities must have the same length, or one density")
    if a.range_modes and len(a.range_modes)!=len(a.densities): p.error("range modes must match densities")
    exe=a.exe.resolve()
    if not exe.is_file(): p.error("build the native engine first")
    # Keep the bootstrap's path resolution relative to the unpacked game.
    target=exe.with_name(exe.stem+"-fixture.exe" if WINDOWS else exe.name+"-fixture")
    shutil.copy2(exe,target)
    with zipfile.ZipFile(target,"a") as z:
        z.write(HERE/"arena.lua","bootstrap/arena.lua")
        z.write(HERE/"fixture.lua","bootstrap/fixture.lua")
        z.write(HERE/"talent_query_audit.lua","bootstrap/talent_query_audit.lua")
        z.write(HERE/"rng_audit.lua","bootstrap/rng_audit.lua")
        z.write(HERE/"state_audit.lua","bootstrap/state_audit.lua")
        z.write(HERE/"profile.lua","bootstrap/profile.lua")
        z.write(HERE/"logic_checks.lua","bootstrap/logic_checks.lua")
        z.write(HERE/"projection_checks.lua","bootstrap/projection_checks.lua")
        if (HERE/"ground_effect_checks.lua").exists(): z.write(HERE/"ground_effect_checks.lua","bootstrap/ground_effect_checks.lua")
    work=ROOT/(".win/tests" if WINDOWS else ".linux/tests")
    work.mkdir(parents=True,exist_ok=True)
    root=Path(tempfile.mkdtemp(prefix="randboss-fixture-",dir=work))
    print("PAIR_DIR",root,flush=True)
    if a.fixture:
        home=a.fixture.resolve()
    else:
        initial=root/"fixture"
        initial.mkdir()
        home=initial/"home"
        settings(home,100)
        options=""
        if a.balanced_classes or a.hp_bonus:
            options=f",{{balanced_classes={str(a.balanced_classes).lower()},hp_bonus={a.hp_bonus}}}"
        code=f'assert(loadfile("/bootstrap/fixture.lua"))().save({a.count},{a.seed}{options})'
        extra="-Eno_birth_popup=true;combat_tests=true;scripted_birth=true;birth_done_script="+json.dumps(code)
        rows=game(target,initial,["-n",extra],a.timeout)
        assert any(r[0]=="SAVE_DONE" for r in rows),"save completion missing"
        if a.balanced_classes or a.hp_bonus:
            boss_rows=[r for r in rows if r[0]=="STRESS_BOSS"]
            classes={r[1]:int(r[2]) for r in rows if r[0]=="STRESS_COUNT"}
            excluded=[r[1] for r in rows if r[0]=="STRESS_EXCLUDED"]
            assert len(boss_rows)==a.count and sum(classes.values())==a.count
            assert all(int(b[1])==i for i,b in enumerate(boss_rows,1))
            assert len({(b[4],b[5]) for b in boss_rows})==a.count,"overlapping slots"
            if a.balanced_classes:
                assert max(classes.values())-min(classes.values())<=1
            roster=[]
            actual={}
            for _,slot,cls,race,x,y,life0,max0,life,maxlife in boss_rows:
                old_life,old_max=float(life0),float(max0)
                new_life,new_max=float(life),float(maxlife)
                assert new_life==old_life+a.hp_bonus and new_max==old_max+a.hp_bonus
                assert new_life>=a.hp_bonus and new_life<=new_max
                roster.append(dict(slot=int(slot),class_name=cls,race=race,x=int(x),y=int(y),
                    original_life=old_life,original_max_life=old_max,life=new_life,max_life=new_max))
                actual[cls]=actual.get(cls,0)+1
            assert actual==classes,"class histogram mismatch"
            saved=next(r for r in rows if r[0]=="SAVED_STATE")
            stress=dict(count=a.count,seed=a.seed,balanced_classes=a.balanced_classes,hp_bonus=a.hp_bonus,
                classes=classes,excluded=excluded,roster=roster,turn=int(saved[2]),
                pre_digest=saved[3],rng_digest=saved[4])
            (initial/"stress-roster.json").write_text(json.dumps(stress,indent=2,ensure_ascii=False)+"\n")
    expected=hashes(home)
    if a.fixture:
        manifest=home.parent/"source-hashes.json"
        if manifest.is_file():
            assert json.loads(manifest.read_text())==expected,"provided fixture differs from its manifest"
    assert any(k.endswith("game.teag") for k in expected),"game archive missing"
    for name in expected:
        if name.endswith((".teag",".teaw",".teal",".teaz",".teac")):
            with zipfile.ZipFile(fixture_file(home,name)) as z:
                assert z.testzip() is None,name
    (root/"source-hashes.json").write_text(json.dumps(expected,indent=2)+"\n")
    if not a.fixture and (a.generate_only or a.balanced_classes or a.hp_bonus):
        # Persist the source manifest beside home, so later --fixture runs
        # independently verify exactly the same archive bytes.
        (home.parent/"source-hashes.json").write_text(json.dumps(expected,indent=2)+"\n")
    if a.generate_only:
        print("GENERATED_FIXTURE",home,flush=True)
        return
    results=[]
    for i,density in enumerate(a.densities):
        folder=root/f"run-{i+1}-{density}"
        folder.mkdir()
        clone=folder/"home"
        shutil.copytree(home,clone)
        platform_clone(clone)
        settings(clone,density)
        assert hashes(clone)==expected,"fixture clone changed"
        flags=[f"-Erandboss_fixture_resume=true;randboss_fixture_map_identity_save={str(a.map_identity_probe=='save').lower()};randboss_fixture_map_identity_reload={str(a.map_identity_probe=='reload').lower()};randboss_fixture_ticks={a.ticks};randboss_fixture_meteor_check={str(a.meteor_check).lower()};randboss_fixture_rng_audit={a.rng_audit_from};randboss_fixture_rng_audit_through={a.rng_audit_through};randboss_fixture_state_audit={a.state_audit_from};randboss_fixture_determinism_checks={str(a.determinism_checks).lower()};randboss_fixture_save_at={a.save_at};randboss_fixture_save_boundary={str(a.save_boundary).lower()};randboss_fixture_presentation_checks={str(a.presentation_checks).lower()};randboss_fixture_talent_query_audit={str(a.talent_query_audit).lower()};randboss_fixture_profile={str(a.profile or a.deep or a.projection_audit).lower()};randboss_fixture_render_profile={str(a.render_profile).lower()};randboss_fixture_render_checks={str(a.render_checks).lower()};randboss_fixture_render_cpu={str(a.render_cpu).lower()};randboss_fixture_deep={str(a.deep).lower()};randboss_fixture_projection_audit={str(a.projection_audit).lower()};randboss_fixture_legacy_projection={str(a.legacy_projection).lower()};randboss_fixture_projection_checks={str(a.projection_checks).lower()};randboss_fixture_logic_checks={str(a.logic_checks).lower()};randboss_fixture_checker_check={str(a.checker_check).lower()};randboss_fixture_trace_every_step={str(a.trace_every_step).lower()};randboss_fixture_legacy_logic={str(a.legacy_logic).lower()};randboss_fixture_quiet={str(a.quiet_debug).lower()};randboss_fixture_visual={str(a.visual_check).lower()};randboss_fixture_fullview={str(not a.saved_view).lower()}"]
        render_mode=a.render_modes[i] if a.render_modes else None
        range_mode=a.range_modes[i] if a.range_modes else None
        rows=game(target,folder,flags,a.timeout,render_mode,range_mode)
        if a.map_identity_probe:
            kind="MAP_IDENTITY_PROBE_"+a.map_identity_probe.upper()
            assert any(row[0]==kind for row in rows),kind+" missing"
            assert hashes(home)==expected,"source fixture modified"
            return
        if a.meteor_check:
            assert any(row[0]=="METEOR_LOGIC_CHECK" for row in rows), "meteor action/removal check missing"
            assert hashes(home)==expected, "source fixture modified"
            return
        ready=next((row for row in rows if row[0]=="READY"),None)
        traces=[row[1:] for row in rows if row[0]=="TRACE"]
        done=next((row for row in rows if row[0]=="DONE"),None)
        assert ready and int(ready[1])==a.count and done and int(done[1])>=a.ticks
        timing=next((row[1:] for row in rows if row[0]=="TIMING_SUMMARY"),None)
        assert timing and int(timing[0])>=a.ticks,"timing summary missing"
        metrics=dict(ticks=int(timing[0]),wall_ms=float(timing[1]),
                     logic_ms=float(timing[2]),display_ms=float(timing[3]),
                     frames=int(timing[4]),trace_overhead_ms=float(timing[5]))
        metrics["fps"]=metrics["frames"]*1000/metrics["wall_ms"]
        stats={row[0]:row[1:] for row in rows if row[0] in ("GROUND_RENDER_STATS","PARTICLE_INSTANCE_STATS","RENDER_CPU_SUMMARY","RANGE_CACHE_STATS","TERRAIN_RANGE_STATS","DISPLAY_RNG_CHECKED","SHADER_MATERIAL_STATS","SHADER_MATERIAL_SWITCHES","PARTICLE_GENERATOR_STATS","PARTICLE_COORD_CACHE_STATS")}
        if a.require_instancing and render_mode in (None,"particle","both"):
            inst=stats.get("PARTICLE_INSTANCE_STATS",[])
            if len(inst)<7 or inst[0].lower() not in ("true","1") or int(float(inst[1]))<=0 or int(float(inst[4]))<=0:
                raise RuntimeError(f"Instancing did not draw an actual batch: {folder/'game.log'}")
        results.append(dict(density=density,render_mode=render_mode,range_mode=range_mode,initial=ready[1:-1],trace=traces,timing=metrics,render_stats=stats))
    assert hashes(home)==expected,"source fixture modified"
    start_equal=all(x["initial"]==results[0]["initial"] for x in results)
    trace_equal=all(x["trace"]==results[0]["trace"] for x in results)
    report=dict(save_bytes_identical=True,initial_state_equal=start_equal,
                trace_equal=trace_equal,runs=results)
    (root/"comparison.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,ensure_ascii=False),flush=True)
    if not start_equal or not trace_equal:
        sys.exit("DIVERGENCE: inspect comparison.json (do not compare performance)")

if __name__=="__main__":main()
