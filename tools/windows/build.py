"""Build ToME from the unpacked tree with the bundled PhysFS-aware LuaJIT."""
from pathlib import Path
import os
import re
import shutil
import subprocess
import zipfile

from setup import ROOT, WORK, LOCK, sha256, main as setup_toolchain

SOURCE = ROOT / "overhaul"
BUILD = WORK / "build-x64"
BIN = WORK / "ucrt64" / "bin"
TARGET = SOURCE / "bin" / "Debug" / "t-engine.exe"
FONTIN = [WORK / "cache" / "tooltip" / name for name in ("Fontin-Regular.ttf", "Fontin-SmallCaps.ttf")]
# Windows targets from overhaul/build/te4core.lua. LuaJIT provides its own bit library.
LIB_DIRS = ("physfs", "physfs/archivers", "zlib", "luasocket", "fov", "lpeg",
            "luaprofiler", "libtcod_import", "expat", "lxp", "luamd5", "lzlib", "bzip2")
INCLUDES = ("", "fov", "expat", "lxp", "libtcod_import", "physfs",
            "zlib", "bzip2", "luajit2/src", "luajit2/dynasm")


def write_changed(path, data):
    if not path.exists() or path.read_text(encoding="utf-8") != data:
        path.write_text(data, encoding="utf-8", newline="\n")


def jit_rules(ninja, src):
    # LuaJIT 2.0.x needs Windows x64 conventions and SEH data in the VM object.
    jit = "../../overhaul/src/luajit2"
    host = f"{jit}/src/host"
    vm_src = " ".join(f"{host}/{f.name}" for f in sorted((src / "luajit2/src/host").glob("buildvm*.c")))
    inputs = " ".join(f"{jit}/src/lib_{n}.c" for n in
                      "base math bit string table io os package debug jit ffi".split())
    ninja.append(f"""rule host
  command = gcc -std=gnu11 -O2 -fno-strict-aliasing -I. -I{jit}/src -I{jit}/dynasm -o $out $in
rule dasm
  command = minilua.exe {jit}/dynasm/dynasm.lua -D WIN -D P64 -D JIT -D FFI -D FPU -D HFABI -D VER= -o $out {jit}/src/vm_x86.dasc
rule vm
  command = buildvm.exe -m $mode -o $out $in
  description = LuaJIT $mode
build minilua.exe: host {host}/minilua.c
build buildvm_arch.h: dasm {jit}/src/vm_x86.dasc {jit}/dynasm/dynasm.lua {jit}/dynasm/dasm_x86.lua | minilua.exe
build buildvm.exe: host {vm_src} | buildvm_arch.h {host}/buildvm.h {jit}/src/lj_arch.h
build lj_vm.o: vm | buildvm.exe
  mode = peobj
build lj_folddef.h: vm {jit}/src/lj_opt_fold.c | buildvm.exe
  mode = folddef""")
    headers = ["lj_folddef.h"]
    for mode in ("bcdef", "ffdef", "libdef", "recdef"):
        headers.append(f"lj_{mode}.h")
        ninja.append(f"build lj_{mode}.h: vm {inputs} | buildvm.exe\n  mode = {mode}")
    ninja.append("build jit-headers: phony " + " ".join(headers))


def generate():
    core = re.search(r"TE4CORE_VERSION\s*=\s*(\d+)", (SOURCE / "build/options.lua").read_text()).group(1)
    write_changed(BUILD / "te4-defs.h", f"""#define TE4CORE_VERSION {core}
#define TENGINE_HOME_PATH "T-Engine"
#define SELFEXE_WINDOWS 1
#define GLEW_STATIC 1
""")
    src = SOURCE / "src"
    sources = sorted(src.glob("*.c"))
    for directory in LIB_DIRS:
        sources += sorted((src / directory).glob("*.c"))
    sources += [src / "physfs/platform/windows.c", src / "utf8proc/utf8proc.c"]
    sources += sorted((src / "wfc").glob("*.cpp"))
    sources += sorted((src / "luajit2/src").glob("lj_*.c"))
    sources += sorted((src / "luajit2/src").glob("lib_*.c"))
    # LuaSocket's io.h must never hide the Windows CRT's <io.h>.
    includes = " ".join("-I../../overhaul/src/" + d for d in INCLUDES)
    includes += " -iquote ../../overhaul/src/luasocket -I."
    write_changed(BUILD / "particle-decl.h", "struct lua_State;\nint luaopen_shaders(struct lua_State *L);\n")
    # Embed each locally supplied face as a Win32 program resource. Only
    # filenames go into the generated RC file. Both fonts are optional.
    fonts = [f"../cache/tooltip/{p.name}" for p in FONTIN if p.is_file()]
    resources = ['#include "icon.rc"'] + [
        f'OH_{Path(path).stem.replace("-", "_").upper()} RCDATA "{path}"' for path in fonts
    ]
    write_changed(BUILD / "resources.rc", "\n".join(resources) + "\n")
    ninja = [f"""flags = -g -O2 -fno-strict-aliasing -fcommon -include te4-defs.h {includes} -I../ucrt64/include/SDL2
rule cc
  command = gcc -std=gnu11 -fgnu89-inline $flags $opts -MMD -MF $out.d -c $in -o $out
  description = CC $in
  depfile = $out.d
  deps = gcc
rule cxx
  command = g++ -std=gnu++11 $flags $opts -MMD -MF $out.d -c $in -o $out
  description = CXX $in
  depfile = $out.d
  deps = gcc
rule ar
  command = ar rcs $out @$out.rsp
  rspfile = $out.rsp
  rspfile_content = $in
rule icon
  command = windres -I ../../overhaul/src/windows -I ../../overhaul/build -i resources.rc -O coff -o $out
rule link
  command = g++ -mwindows -o $out @$out.rsp -lmingw32 -lSDL2main -lSDL2 -lSDL2_ttf -lSDL2_image -lopenal -lvorbisfile -lopengl32 -lglu32 -lwsock32 -lws2_32 -lpng -lm
  rspfile = $out.rsp
  rspfile_content = $in
build icon.o: icon resources.rc ../../overhaul/src/windows/icon.rc ../../overhaul/src/windows/manifest.xml ../../overhaul/game/engines/default/data/gfx/te4-icon.ico {" ".join(fonts)}"""]
    jit_rules(ninja, src)
    engine, libs = [], ["lj_vm.o"]
    for p in sources:
        rel = p.relative_to(src).as_posix()
        if rel in {"luasocket/unix.c", "luasocket/usocket.c"}:
            continue
        obj = "obj/" + rel.replace("/", "_") + ".o"
        rule = "cxx" if p.suffix == ".cpp" else "cc"
        dep = " || jit-headers" if rel.startswith("luajit2/") else ""
        ninja.append(f"build {obj}: {rule} ../../overhaul/src/{rel}{dep}")
        opts = []
        if rel.startswith(("physfs/", "zlib/")):
            opts.append("-DPHYSFS_SUPPORTS_ZIP")
        if rel.startswith("expat/"):
            opts.append("-DHAVE_MEMMOVE")
        if rel in {"main.c", "bspatch.c"}:
            opts.append("-include ../ucrt64/include/io.h")
        if rel == "wfc/lua_wfc.cpp":
            opts.append("-fpermissive")  # Upstream auxiliar_newclass does not declare the array const.
        if rel == "particles.c":
            opts.append("-include particle-decl.h")
        if rel in {"physfs/physfs.c", "physfs/archivers/bind_physfs.c", "particles.c"}:
            opts.append("-Wno-error=incompatible-pointer-types")
        if rel == "physfs/platform/windows.c":
            opts.append("-Wno-error=int-conversion")
        if opts:
            ninja.append("  opts = " + " ".join(opts))
        (engine if p.parent == src else libs).append(obj)
    ninja.append("build te4-libs.a: ar " + " ".join(libs))
    ninja.append("build t-engine.exe: link " + " ".join(engine) + " icon.o te4-libs.a")
    ninja.append("default t-engine.exe\n")
    write_changed(BUILD / "build.ninja", "\n".join(ninja))


def main():
    marker = WORK / "toolchain.sha256"
    if (not marker.is_file() or marker.read_text() != sha256(LOCK)
            or not all((BIN / n).is_file() for n in ("gcc.exe", "ninja.exe", "SDL2.dll"))):
        setup_toolchain()
    BUILD.mkdir(exist_ok=True, parents=True)
    generate()
    env = os.environ.copy()
    env["PATH"] = str(BIN) + os.pathsep + env["PATH"]
    subprocess.run([str(BIN / "ninja.exe"), "-j", str(min(os.cpu_count() or 4, 10)), "-k", "12"],
                   cwd=BUILD, env=env, check=True)
    # boot.lua explicitly maps bin\Debug\ back to the source root.
    exe = BUILD / "t-engine.exe"
    boot = SOURCE / "bootstrap/boot.lua"
    TARGET.parent.mkdir(exist_ok=True, parents=True)
    if not TARGET.exists() or TARGET.stat().st_mtime_ns < max(p.stat().st_mtime_ns for p in (exe, boot, Path(__file__))):
        tmp = TARGET.with_suffix(".tmp")
        shutil.copyfile(exe, tmp)
        with zipfile.ZipFile(tmp, "a") as archive:
            archive.write(boot, "bootstrap/boot.lua")
        tmp.replace(TARGET)
    print("Built:", TARGET)


if __name__ == "__main__":
    main()
