#!/usr/bin/env python3
"""Compare 40 packed radial generators against an unmodified v12 checkout.

Build the candidate Linux runtime first.  SDK points to usr inside the
dependency SDK and baseline is either a v12 checkout or the legacy script
directory alone.  Optional --only allows repro of a particular script.
"""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

NAMES = """ball_acid ball_arcane ball_blight ball_blood ball_darkness ball_death
ball_fire ball_frostfire ball_light ball_lightning ball_physical
ball_earth ball_matter ball_temporal generic_ball ball_teleport sunburst
acidflash fireflash iceflash temporal_flash shadow_flash bone_explosion
corpse_explosion pustulent_fulmination vapour ice_vapour healing_vapour
blightzone quake temporal_cloud inferno blood_inferno dark_inferno acidstorm
arcanestorm firestorm light_zone shadow_zone generic_sploom""".split()
REL=Path("overhaul/game/modules/tome/data/gfx/particles")
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline",type=Path)
    parser.add_argument("--sdk",type=Path,required=True)
    parser.add_argument("--build",type=Path,default=ROOT/".linux/build")
    parser.add_argument("--only",nargs="+",choices=NAMES)
    args=parser.parse_args()
    old=args.baseline.resolve()
    if (old/REL).is_dir(): old=old/REL
    new=ROOT/REL
    sdk=args.sdk.resolve()
    inc=sdk/"include"
    lib=sdk/"lib/x86_64-linux-gnu"
    src=ROOT/"overhaul/src"
    runtime=args.build.resolve()/"libte4-runtime.a"
    selected=args.only or NAMES
    variants=[name+(":adv" if "if core.shader.active" in
        (old/(name+".lua")).read_text() else "") for name in selected]
    common=["-O3","-DNDEBUG","-std=gnu11","-fgnu89-inline","-I"+str(src)]
    with tempfile.TemporaryDirectory(prefix="te4-radial-") as scratch:
        path=Path(scratch)
        obj=path/"bench_radial.o"
        sfmt=path/"sfmt.o"
        binary=path/"bench_radial"
        subprocess.run([os.environ.get("CC","cc"),*common,
            *["-I"+str(p) for p in [src/"luajit2/src",inc/"SDL2",inc,
                inc/"x86_64-linux-gnu"]],"-c",str(HERE/"bench_radial.c"),
            "-o",str(obj)],check=True)
        subprocess.run([os.environ.get("CC","cc"),*common,"-c",
            str(src/"SFMT.c"),"-o",str(sfmt)],check=True)
        subprocess.run([os.environ.get("CXX","c++"),"-O3",str(obj),
            str(sfmt),str(runtime),str(runtime),"-Wl,-rpath,"+str(lib),
            str(lib/"libSDL2.so"),"-ldl","-lm","-o",str(binary)],check=True)
        subprocess.run([str(binary),str(new/"oh_radial_packed.lua"),
            str(old),str(new),*variants],check=True)


if __name__=="__main__":
    main()
