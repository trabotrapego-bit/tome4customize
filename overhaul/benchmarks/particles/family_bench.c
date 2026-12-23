/* T-Engine4 packed generator microbenchmark. GPL-3.0-or-later.
 * Exercises the production callback/decoder with the original Lua script.
 * Renderer and asynchronous scheduling are deliberately excluded. */
#include "display.h"
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
#include "types.h"
#include <setjmp.h>
#include "particles.h"
#include "particle_generator.h"
#include "SFMT.h"
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

static void require_ok(int ok, const char *what)
{
    if (!ok) { fprintf(stderr, "FAIL: %s\n", what); exit(1); }
}

/* These use the engine's SFMT and the same argument conversions as
 * core_lua.c. The two paths are re-seeded independently. */
static int rng_float(lua_State *L)
{
    float a = luaL_checknumber(L, 1), b = luaL_checknumber(L, 2);
    lua_pushnumber(L, a < b ? genrand_real(a,b) : genrand_real(b,a));
    return 1;
}
static int rng_range(lua_State *L)
{
    int a = luaL_checknumber(L, 1), b = luaL_checknumber(L, 2);
    lua_pushnumber(L, a < b ? a + rand_div(1+b-a) : b + rand_div(1+a-b));
    return 1;
}
static int rng_percent(lua_State *L)
{
    int threshold = luaL_checknumber(L, 1);
    lua_pushboolean(L, (int)rand_div(100) < threshold);
    return 1;
}
static uint32_t load_definition(lua_State *L, const char *path, const char *field, int ref, int w, int h)
{
    init_gen_rand(27563);
    FILE *f = fopen(path,"rb");
    require_ok(f != NULL, path);
    require_ok(fseek(f,0,SEEK_END)==0, "seek");
    long n=ftell(f);
    require_ok(n>0 && fseek(f,0,SEEK_SET)==0, "length");
    char *buf=malloc(n);
    require_ok(buf && fread(buf,1,n,f)==(size_t)n, "read");
    fclose(f);
    int top=lua_gettop(L);
    int status=luaL_loadbuffer(L,buf,n,path); free(buf);
    if (status) fprintf(stderr,"%s\n",lua_tostring(L,-1));
    require_ok(!status,"compile generator");
    /* Set independent per-emitter environment like thread_particle_init. */
    lua_newtable(L);
    lua_pushnumber(L,5);lua_setfield(L,-2,"radius");
    const char *keys[]={"rm","rM","gm","gM","bm","bM","am","aM"};
    int vals[]={255,255,180,255,180,255,35,90};
    for (int i=0;i<8;i++){lua_pushinteger(L,vals[i]);lua_setfield(L,-2,keys[i]);}
    lua_pushnumber(L,3);lua_setfield(L,-2,"tx");
    lua_pushnumber(L,-4);lua_setfield(L,-2,"ty");
    lua_newtable(L); lua_newtable(L);
    lua_pushinteger(L,w); lua_setfield(L,-2,"tile_w");
    lua_pushinteger(L,h); lua_setfield(L,-2,"tile_h");
    lua_setfield(L,-2,"Map"); lua_setfield(L,-2,"engine");
    lua_newtable(L); lua_pushvalue(L,LUA_GLOBALSINDEX);
    lua_setfield(L,-2,"__index"); lua_setmetatable(L,-2);
    lua_setfenv(L,-2);
    status=lua_pcall(L,0,3,0);
    if (status) fprintf(stderr,"%s\n",lua_tostring(L,-1));
    require_ok(!status,"initialize generator");
    require_ok(lua_istable(L,top+1),"generator definition");
    require_ok(lua_isnumber(L,top+3),"max particles");
    lua_getfield(L,top+1,field);
    require_ok(lua_isfunction(L,-1),"callback");
    lua_getglobal(L,"__fcts");
    lua_pushvalue(L,-2); lua_rawseti(L,-2,ref);
    lua_settop(L,top);
    return gen_rand32();
}
static double seconds(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC,&ts);
    return ts.tv_sec+ts.tv_nsec*1e-9;
}
static double run(lua_State *L, int ref, int packed, int n, particle_type *out, uint32_t *after)
{
    init_gen_rand(50127);
    particle_type p = {0};
    int top=lua_gettop(L);
    double start=seconds();
    for(int i=0;i<n;i++){
        require_ok(te4_particle_generate(L,ref,packed,i%180,&p),"generate");
        out[i]=p;
    }
    double elapsed=seconds()-start;
    require_ok(lua_gettop(L)==top,"stack intact");
    *after=gen_rand32();
    return elapsed;
}
static void edge_cases(lua_State *L)
{
    const char *src="__fcts[7]=function() error('fixture') end; __fcts[8]=function() return nil end; __fcts[9]=function() return {life=6} end";
    require_ok(luaL_dostring(L,src)==0,"edge fixture");
    particle_type p={0}; int top=lua_gettop(L);
    require_ok(!te4_particle_generate(L,7,1,0,&p),"packed error");
    require_ok(!te4_particle_generate(L,7,0,0,&p),"legacy error");
    require_ok(!te4_particle_generate(L,8,1,0,&p),"packed nil");
    require_ok(!te4_particle_generate(L,8,0,0,&p),"legacy nil");
    require_ok(!te4_particle_generate(L,99,1,0,&p),"missing callback");
    require_ok(te4_particle_generate(L,9,0,0,&p) && p.life==6,"legacy missing fields");
    require_ok(lua_gettop(L)==top,"edge stack intact");
}
int main(int argc,char **argv)
{
    if(argc!=3 && argc!=4){fprintf(stderr,"usage: %s LEGACY.lua PACKED.lua\n",argv[0]);return 2;}
    const int n=10000;
    particle_type *a=calloc(n,sizeof(*a)),*b=calloc(n,sizeof(*b));
    require_ok(a&&b,"allocate");
    lua_State *L=luaL_newstate();require_ok(L!=NULL,"Lua VM");
    luaL_openlibs(L);
    lua_newtable(L);lua_pushcfunction(L,rng_float);lua_setfield(L,-2,"float");
    lua_pushcfunction(L,rng_range);lua_setfield(L,-2,"range");
    lua_pushcfunction(L,rng_percent);lua_setfield(L,-2,"percent");
    lua_setglobal(L,"rng");lua_newtable(L);lua_setglobal(L,"__fcts");
    if(argc==4) {
        FILE *f=fopen(argv[3],"rb"); require_ok(f!=NULL,"helper file");
        require_ok(fseek(f,0,SEEK_END)==0,"helper seek"); long n=ftell(f);
        require_ok(n>0 && fseek(f,0,SEEK_SET)==0,"helper length");
        char *buf=malloc(n); require_ok(buf && fread(buf,1,n,f)==(size_t)n,"helper read"); fclose(f);
        require_ok(!luaL_loadbuffer(L,buf,n,argv[3]) && !lua_pcall(L,0,1,0),"helper module"); free(buf);
        lua_getglobal(L,"package"); lua_getfield(L,-1,"loaded");
        lua_pushvalue(L,-3); lua_setfield(L,-2,"tome.particles.v13_bolt_trail_geometry");
        lua_pop(L,3);
    }
    edge_cases(L);
    require_ok(!luaL_dostring(L,"rng.table=function(t) local id=rng.range(1,#t) return t[id],id end; rng.chance=function(n) return rng.range(0,n-1)==0 end; core={particles={BLEND_SHINY=1}}"),"environment");
    int sizes[][2]={{32,32},{48,48},{64,48}};
    for(int k=0;k<3;k++){
        int w=sizes[k][0],h=sizes[k][1];
        uint32_t old_init=load_definition(L,argv[1],"generator",1,w,h);
        uint32_t packed_init=load_definition(L,argv[2],"generator_packed_v1",2,w,h);
        uint32_t fallback_init=load_definition(L,argv[2],"generator",3,w,h);
        require_ok(old_init==packed_init && old_init==fallback_init,"init RNG parity");
        uint32_t ra,rb;
        /* Warmup and independent equivalence of the fallback callback. */
        run(L,1,0,n,a,&ra);run(L,3,0,n,b,&rb);
        require_ok(ra==rb && memcmp(a,b,n*sizeof(*a))==0,"legacy fallback parity");
        run(L,2,1,n,b,&rb);
        require_ok(ra==rb && memcmp(a,b,n*sizeof(*a))==0,"packed warmup parity");
        /* Interleave order to reduce warmup and thermal bias. */
        for(int trial=0;trial<2;trial++){
            double old_s,new_s;
            if(trial%2){new_s=run(L,2,1,n,b,&rb);old_s=run(L,1,0,n,a,&ra);}
            else {old_s=run(L,1,0,n,a,&ra);new_s=run(L,2,1,n,b,&rb);}
            require_ok(ra==rb && memcmp(a,b,n*sizeof(*a))==0,"bitwise particles and next SFMT word");
            printf("%d,%d,%d,%d,%.9f,%.9f,%u\n",w,h,trial,n,old_s,new_s,ra);
        }
    }
    free(a);free(b);lua_close(L);return 0;
}
