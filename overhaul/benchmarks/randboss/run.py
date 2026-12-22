"""Offline, disposable ToME random-elite battle. Run from the workspace root on Windows."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "tools/windows"))
from build import SOURCE, WORK, BUILD, BIN

# Only the temporary executable can see the timing API and the arena script.
CLOCK = """
#include <windows.h>
#include <SDL_opengl.h>
extern double bench_swap_ms;
extern int bench_particle_stats(lua_State *L);
static int bench_renderer(lua_State *L) {
    lua_pushstring(L, (const char *)glGetString(GL_RENDERER));
    return 1;
}
static int bench_clock(lua_State *L) {
    lua_pushnumber(L, 1000.0 * (double)SDL_GetPerformanceCounter() / SDL_GetPerformanceFrequency());
    return 1;
}
static int bench_stats(lua_State *L) {
    FILETIME start, end, kt, ut;
    ULARGE_INTEGER k, u;
    lua_pushnumber(L, bench_swap_ms);
    for (int i=0; i<2; ++i) {
        if (i==0) GetThreadTimes(GetCurrentThread(), &start, &end, &kt, &ut);
        else GetProcessTimes(GetCurrentProcess(), &start, &end, &kt, &ut);
        k.LowPart=kt.dwLowDateTime; k.HighPart=kt.dwHighDateTime;
        u.LowPart=ut.dwLowDateTime; u.HighPart=ut.dwHighDateTime;
        lua_pushnumber(L, (double)(k.QuadPart + u.QuadPart)/10000.0);
    }
    fflush(stdout);
    return 3 + bench_particle_stats(L);
}
"""

WORKERS = """
#include <windows.h>
static double add_lock_ms, draw_lock_ms, free_lock_ms;
static void bench_lock(SDL_mutex *lock, double *sum) {
    Uint64 t = SDL_GetPerformanceCounter();
    SDL_mutexP(lock);
    *sum += 1000.0 * (SDL_GetPerformanceCounter()-t) / SDL_GetPerformanceFrequency();
}
/* Query the particle threads owned by this process, on the main thread only. */
int bench_particle_stats(lua_State *L) {
    double ms = 0;
    int found = 0;
    for (int i = 0; i < nb_threads; i++) {
        if (!threads[i].thread) continue;
        HANDLE h = OpenThread(THREAD_QUERY_LIMITED_INFORMATION, FALSE, SDL_GetThreadID(threads[i].thread));
        if (!h) continue;
        FILETIME start, end, kt, ut;
        if (GetThreadTimes(h, &start, &end, &kt, &ut)) {
            ULARGE_INTEGER k, u;
            k.LowPart=kt.dwLowDateTime; k.HighPart=kt.dwHighDateTime;
            u.LowPart=ut.dwLowDateTime; u.HighPart=ut.dwHighDateTime;
            ms += (double)(k.QuadPart + u.QuadPart)/10000.0;
            found++;
        }
        CloseHandle(h);
    }
    lua_pushnumber(L, ms);
    lua_pushnumber(L, add_lock_ms);
    lua_pushnumber(L, draw_lock_ms);
    lua_pushnumber(L, free_lock_ms);
    lua_pushinteger(L, found);
    lua_pushinteger(L, nb_threads);
    return 6;
}
"""

def replace(src, token, value):
    assert src.count(token) == 1, token
    return src.replace(token, value)

def build_probe(root, env):
    ninja = (BUILD / 'build.ninja').read_text('utf8').splitlines()
    flags = next(line[8:].split() for line in ninja if line.startswith('flags = '))
    link = next(line.split(': link ')[1].split() for line in ninja if line.startswith('build t-engine.exe: link '))
    libs = next(line.split('@$out.rsp ')[1].split() for line in ninja if line.startswith('  command = g++ -mwindows '))
    for name in ['main.c','core_lua.c','particles.c']:
        code = (SOURCE / 'src' / name).read_text('utf8')
        if name=='main.c':
            code = replace(code, 'void on_redraw()', 'double bench_swap_ms = 0;\nvoid on_redraw()')
            code = replace(code, 'SDL_GL_SwapWindow(window);', '''{
                Uint64 start = SDL_GetPerformanceCounter();
                SDL_GL_SwapWindow(window);
                bench_swap_ms += 1000.0 * (SDL_GetPerformanceCounter()-start) / SDL_GetPerformanceFrequency();
            }''')
        elif name=='core_lua.c':
            code = replace(code,'static int lua_get_time(lua_State *L)',CLOCK+'\nstatic int lua_get_time(lua_State *L)')
            code = replace(code,'{"getTime", lua_get_time},','{"benchClock", bench_clock}, {"benchStats", bench_stats}, {"benchRenderer", bench_renderer}, {"getTime", lua_get_time},')
        else:
            code = replace(code, 'static int cur_thread = 0;', 'static int cur_thread = 0;\n' + WORKERS)
            code = replace(code, 'SDL_mutexP(pt->lock);\n\tplist *l = malloc', 'bench_lock(pt->lock, &add_lock_ms);\n\tplist *l = malloc')
            code = replace(code, 'SDL_mutexP(ps->thread_lock);', 'bench_lock(ps->thread_lock, &free_lock_ms);')
            code = replace(code, 'SDL_mutexP(ps->lock);\n\n\tif (ps->blend_mode', 'bench_lock(ps->lock, &draw_lock_ms);\n\n\tif (ps->blend_mode')
        index = next(i for i,line in enumerate(ninja) if line.startswith(f'build obj/{name}.o: cc '))
        opts = ninja[index+1]
        extra = opts.split(' = ',1)[1].split() if opts.startswith('  opts = ') else []
        output = root / (name+'.o')
        (root / name).write_text(code,encoding='utf8')
        subprocess.run([BIN/'gcc.exe','-std=gnu11','-fgnu89-inline',*flags,*extra,'-c',root/name,'-o',output],cwd=BUILD,env=env,check=True)
        link[link.index('obj/'+name+'.o')] = str(output)
    target = root/'arena.exe'
    subprocess.run([BIN/'g++.exe','-mwindows','-o',target,*link,*libs],cwd=BUILD,env=env,check=True)
    boot = (SOURCE/'bootstrap/boot.lua').read_text('utf8')
    boot = replace(boot, 'local dir = __SELFEXE', 'local dir = [=['+str(SOURCE/'t-engine.exe')+']=]')
    with zipfile.ZipFile(target,'a') as z:
        z.writestr('bootstrap/boot.lua',boot)
        for file in HERE.glob('*.lua'):
            z.write(file, 'bootstrap/'+file.name)
    return target

def run(target, env, folder, count, opts):
    home = folder/'home'
    settings=home/'T-Engine/4.0/settings'
    settings.mkdir(parents=True)
    for key,value in {'window.size':"'1920x1080 Windowed'",'display_fps':60,'disable_all_connectivity':'true',
            'particles_density':opts.density,
            'tome.gfx':'{tiles="shockbolt",size="48x48",tiles_custom_dir="",tiles_custom_moddable=false,tiles_custom_adv=false}',
            'locale':"'zh_hans'",'tome.uiset_mode':"'Minimalist'"}.items():
        (settings/(('resolution' if key=='window.size' else key)+'.cfg')).write_text(f'{key} = {value}\n')
    flags=f"""-Eno_birth_popup=true;combat_tests=true;scripted_birth=true;birth_done_script=[=[assert(loadfile('/bootstrap/arena.lua'))()({count},{opts.turns},{opts.seed},'{opts.mode}')]=]"""
    args=[target,'--home',home,'--no-steam','--no-web','--xpos','20','--ypos','30','-Mtome','-uArenaObserver','-n',flags]
    print('Running', folder, flush=True)
    log=folder/'te4_log.txt'
    with (folder/'stderr.log').open('wb') as err:
        p=subprocess.Popen(args,cwd=folder,env=env,stderr=err)
    try:
        deadline=time.monotonic()+opts.timeout
        while time.monotonic()<deadline and p.poll() is None and not log.exists(): time.sleep(.05)
        with log.open('r',encoding='utf8',errors='replace') as stream, (folder/'measurements.tsv').open('w',encoding='utf8') as out:
            partial=''
            while p.poll() is None and time.monotonic()<deadline:
                part=stream.readline()
                if not part:
                    time.sleep(.15)
                    continue
                partial+=part
                if not partial.endswith('\n'): continue
                line,partial=partial.rstrip('\n'),''
                if line.startswith(('Lua Error:','ERROR:','PANIC:','Particle load error','Particle run error','Map z-callback error:')):
                    raise RuntimeError(line[:310])
                if not line.startswith('@@ARENA\t'):continue
                line=line.split('\t',1)[1]
                out.write(line+'\n')
                out.flush()
                if line.startswith(('READY','ROUND','DONE','FAIL','SUMMARY','START')):print(line,flush=True)
                if line.startswith('FAIL'):raise RuntimeError(line)
                if line.startswith('DONE'):return
        raise RuntimeError(f'Test interrupted, exit={p.poll()}, see {log}')
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait(timeout=10)

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('counts',nargs='*',type=int,default=[32,128,256])
    ap.add_argument('--seed',type=int,default=50127)
    ap.add_argument('--density',type=int,default=100,help='Particle density in percent')
    ap.add_argument('--turns',type=int,default=15)
    ap.add_argument('--timeout',type=int,default=360)
    ap.add_argument('--mode',choices=['detail','plain','focus'],default='detail')
    args=ap.parse_args()
    assert 1<=args.turns and all(2<=n<=420 for n in args.counts)
    assert 1<=args.density<=100 and len(set(args.counts))==len(args.counts)
    root=WORK/'tests'/datetime.now().strftime('randboss-%Y%m%d-%H%M%S-%f')
    root.mkdir(parents=True)
    print('Benchmark',root,flush=True)
    (root/'options.json').write_text(json.dumps(vars(args),indent=2))
    env=dict(os.environ,PATH=str(BIN)+os.pathsep+os.environ['PATH'])
    target=build_probe(root,env)
    failed=[]
    for n in args.counts:
        try:
            run(target,env,root/str(n),n,args)
        except RuntimeError as err:
            failed.append(n)
            print(err,file=sys.stderr,flush=True)
    if failed:
        raise SystemExit(f'Incomplete battles: {failed}')

if __name__=='__main__':main()
