"""Stage the stock ToME tree, then build an isolated native executable."""
from pathlib import Path
import sys
import shutil
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ORIGINAL = ROOT / "original/t-engine4-src-1.7.6"
WORK = ROOT / ".win/ai"
STAGE = WORK / "source"
TARGET = STAGE / "bin/Debug/t-engine.exe"
CANDIDATE = TARGET.with_name("t-engine-profile.exe")
GAME = STAGE / "game"
TOME = GAME / "modules/tome"
ENGINE = GAME / "engines/default/engine"


def write(path, data):
    if not path.is_file() or path.read_bytes() != data:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


def unpack():
    # Stage only original assets. Never mount original or the POE2 data at runtime.
    marker = STAGE / ".vanilla-1.7.6"
    if marker.exists():
        return
    print("Expanding stock 1.7.6 ...", flush=True)
    for p in ORIGINAL.rglob("*"):
        if not p.is_file():
            continue
        dest = STAGE / p.relative_to(ORIGINAL)
        if p.suffix in (".teae", ".team", ".teaa"):
            if p.suffix == ".teae":
                folder = "default"
            elif p.suffix == ".team":
                folder = "boot" if p.name.startswith("boot-") else "tome"
            else:
                folder = p.stem
            with zipfile.ZipFile(p) as z:
                for info in z.infolist():
                    if info.is_dir():
                        continue
                    name = info.filename
                    if p.suffix == ".team":
                        name = name.removeprefix("mod/")
                    path = dest.parent / folder / name
                    if not path.resolve().is_relative_to(STAGE):
                        raise ValueError(name)
                    write(path, z.read(info))
        else:
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, dest)
    marker.touch()


def edit(path, *changes):
    """Each edit starts from the same clean upstream source, including on rebuild."""
    rel = path.relative_to(STAGE)
    base = ROOT / "original/lua-1.7.6" if path.suffix == ".lua" else ORIGINAL
    code = (base / rel).read_text(encoding="utf-8")
    for before, after in changes:
        if code.count(before) != 1:
            raise RuntimeError(f"{rel}: expected 1 match, got {code.count(before)} for {before!r}")
        code = code.replace(before, after)
    if path.suffix == ".lua" and path.stem in {"Combat","Archery","Actor","Level","damage_types","NPC"}:
        code = """local original_print = print
local function print(label, ...)
    if core.ai and core.ai.fastRun and type(label)=="string" and (
        label:find("^%[ATTACK") or label:find("^%[PROJECTOR") or label:find("^%[ARCHERY") or
        label:find("^%[SHOOT") or label=="[Actor:move]" or label=="checkHit" or
        label=="Adding entity" or label=="Removing entity") then return end
    original_print(label, ...)
end
""" + code
    write(path, code.encode("utf-8"))


def native(destination=TARGET):
    sys.path.insert(0, str(ROOT / "tools/windows"))
    import build
    build.SOURCE = STAGE
    build.BUILD = WORK / "build"
    build.TARGET = destination
    build.FONTIN = []
    # Keep the shared generator and toolchain read-only. Its input paths are
    # relative to .win/build-x64 in the normal development build.
    def emit(path, data):
        if path.name == "build.ninja":
            data = data.replace("../../overhaul/", "../source/").replace("../ucrt64/", "../../ucrt64/")
            data = data.replace("-g -O2 ", "-g1 -O2 -march=native -ffp-contract=off ")
        write(path, data.encode("utf-8"))
    build.write_changed = emit
    write(STAGE / "src/ai_bridge.c", (HERE / "ai_bridge.c").read_bytes())
    write(STAGE / "src/paired_rng.inc", (HERE / "paired_rng.inc").read_bytes())
    sfmt = (ORIGINAL / "src/SFMT.c").read_text("utf8")
    storage = sfmt[sfmt.index("static w128_t sfmt[N];"):sfmt.index("/** a parity check vector")]
    edit(STAGE / "src/SFMT.c",
         (storage, '#include "paired_rng.inc"\n'),
         ("r = psfmt32[idx++];","if (ai_rng_epoch) AI_RNG->draws++;\n    r = psfmt32[idx++];"),
         ("assert(idx % 2 == 0);","assert(idx % 2 == 0);\n    if (ai_rng_epoch) AI_RNG->draws+=2;"))
    write(STAGE / "src/occupied.inc", (HERE / "occupied.inc").read_bytes())
    from native_vision import variant
    probe = destination == CANDIDATE
    vision = variant((ORIGINAL / "src/fov.c").read_text("utf8")) if probe else ""
    vision_export = '\n\t{"ai_default_fov", ai_calc_default_fov},' if probe else ""
    edit(STAGE / "src/fov.c",
         ("static int lua_fov_line_init(lua_State *L)", vision + "static int lua_fov_line_init(lua_State *L)"),
         ('{"calc_default_fov", lua_fov_calc_default_fov},',
          '{"calc_default_fov", lua_fov_calc_default_fov},'+vision_export),
         ("static int lua_fov_calc_circle(lua_State *L)", '#include "occupied.inc"\nstatic int lua_fov_calc_circle(lua_State *L)'),
         ('{"calc_circle", lua_fov_calc_circle},','{"calc_circle", lua_fov_calc_circle},\n\t{"occupied", lua_fov_occupied},'))
    draw_hooks=[]
    if probe:
        write(STAGE / "src/rng_trace.inc", (HERE / "rng_trace.inc").read_bytes())
        for name in ("float","dice","range","avg","call","chance","percent","normal","normal_float"):
            entry="static int rng_"+name+"(lua_State *L)\n{"
            include='#include "rng_trace.inc"\n' if name=="float" else ""
            draw_hooks.append((entry,include+entry+'\n\tai_trace_rng(L,"'+name+'");'))
    edit(STAGE / "src/core_lua.c", *draw_hooks,
         ("static bool stored = FALSE;\n\tstatic double z0;\n\tstatic double z1;",
          """extern unsigned int ai_stream_epoch(void);
    extern int ai_in_display(void);
    static __thread unsigned int last_epoch[2];
    static __thread bool stored[2];
    double z0;
    static __thread double z1[2];
    int stream = ai_in_display();
    unsigned int epoch = ai_stream_epoch();
    if (epoch != last_epoch[stream]) { stored[stream] = FALSE; last_epoch[stream] = epoch; }"""),
         ("if (stored == FALSE)", "if (stored[stream] == FALSE)"),
         ("z1 = u1 * sin(TWOPI * u2);", "z1[stream] = u1 * sin(TWOPI * u2);"),
         ("stored = TRUE;", "stored[stream] = TRUE;"),
         ("(z1*std)+mean", "(z1[stream]*std)+mean"),
         ("stored = FALSE;", "stored[stream] = FALSE;"),
         ('luaL_openlib(L, "core.game", gamelib, 0);',
         'luaL_openlib(L, "core.game", gamelib, 0);\n\textern void ai_open(lua_State *);\n\tai_open(L);'))
    edit(STAGE / "src/serial.c",
         ("int thread_save(void *data)\n{","""int thread_save(void *data)
{
    const char *level = SDL_getenv("TOME_AI_SAVE_LEVEL");
    const int ai_compression = level && level[0] && !level[1] && (level[0]=='1' || level[0]=='0')
        ? level[0]-'0' : 4;"""),
         ("int opt_compress_level = 4;", "int opt_compress_level = ai_compression;"))
    # The isolated host starts with particle density zero. Keep the original
    # queue and a real consumer for effects the user requests while viewing.
    edit(STAGE / "src/particles.c",
         ("MAX_THREADS = nb_cpus - 1;", "extern int ai_connected;\n\tMAX_THREADS = ai_connected ? 1 : nb_cpus - 1;"))
    edit(STAGE / "src/main.c",
         ("call_draw(nb - last_keyframe);", """extern int ai_enter_display(void);
    extern void ai_leave_display(int);
    int rng_token = """ + ('SDL_getenv("TOME_AI_SHARED_DISPLAY") ? 0 : ' if probe else '') + """ai_enter_display();
    call_draw(nb - last_keyframe);
    ai_leave_display(rng_token);"""),
         ("bool tickPaused = FALSE;", "bool tickPaused = FALSE;\nextern int ai_fast, ai_connected;\nextern int ai_input_delay(void), ai_wants_draw(void);"),
         ("if (!isActive || tickPaused) SDL_WaitEvent(NULL);",
          """if (!isActive || tickPaused) {
            if (ai_connected && isActive) { SDL_WaitEventTimeout(NULL, ai_input_delay()); tickPaused = FALSE; }
            else SDL_WaitEvent(NULL);
        }"""),
         ("current_redraw_type = redraw_type_normal;\n\t\t\t\t\t\ton_redraw();",
          "current_redraw_type = redraw_type_normal;\n\t\t\t\t\t\tif (ai_wants_draw() || is_waiting()) on_redraw();"),
         ("if (on_event(&event)) {", """if (ai_fast && (event.type == SDL_KEYDOWN || event.type == SDL_KEYUP ||
                        event.type == SDL_MOUSEBUTTONDOWN || event.type == SDL_MOUSEBUTTONUP ||
                        event.type == SDL_MOUSEMOTION || event.type == SDL_MOUSEWHEEL)) break;
                if (on_event(&event)) {"""))
    build.main()


def overlay():
    from hooks import install
    install(edit, TOME, ENGINE)
    for p in (HERE / "lua").glob("*.lua"):
        write(TOME / "class/ai" / p.name, p.read_bytes())


if __name__ == "__main__":
    unpack()
    if "--lua" not in sys.argv:
        native(CANDIDATE if "--candidate" in sys.argv else TARGET)
    if "--native" not in sys.argv:
        overlay()

