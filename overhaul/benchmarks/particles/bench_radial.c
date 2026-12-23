/* ToME4 Overhaul. GPL-3.0-or-later.
 * Multi-family packed sampling regression using production particle decoder
 * and SFMT, with dynamic updater and independent per-emitter environments.
 * Invoke the accompanying runner (bench_radial.py) after native build.
 */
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
#include <math.h>
#define CAP 65536
typedef struct {
    particle_type *data;
    int n, cap, ref, packed, emit_count, emissions[256], ne;
} result;
typedef struct {
    int gen_ref, update_ref, packed, max, blend, base_size, can_shift;
    char texture[256];
} definition;
static void need(int ok,const char *why) { if(!ok){fprintf(stderr,"FAIL %s\n",why);exit(1);} }
static int rng_float(lua_State *L) {
    float a=luaL_checknumber(L,1),b=luaL_checknumber(L,2);
    lua_pushnumber(L,a<b?genrand_real(a,b):genrand_real(b,a));return 1;
}
static int rng_range(lua_State *L) {
    int a=luaL_checknumber(L,1),b=luaL_checknumber(L,2);
    lua_pushnumber(L,a<b?a+rand_div(1+b-a):b+rand_div(1+a-b));return 1;
}
static int rng_percent(lua_State *L) {
    int n=luaL_checknumber(L,1);lua_pushboolean(L,(int)rand_div(100)<n);return 1;
}
static int rng_avg(lua_State *L) {
    int a=luaL_checknumber(L,1),b=luaL_checknumber(L,2),n=luaL_optint(L,3,2);
    if(a>b){int t=a;a=b;b=t;}double res=0;
    for(int i=0;i<n;i++)res+=a+rand_div(1+b-a);
    lua_pushnumber(L,res/n);return 1;
}
static int shader_active(lua_State *L) { lua_pushboolean(L,lua_tointeger(L,lua_upvalueindex(1)));return 1; }
static void setf(lua_State *L,const char*k,double v){lua_pushnumber(L,v);lua_setfield(L,-2,k);}
static void load_chunk(lua_State *L,const char*path) {
    FILE *f=fopen(path,"rb"); need(f!=NULL,path);need(!fseek(f,0,SEEK_END),"seek");long n=ftell(f);
    need(n>0&&!fseek(f,0,SEEK_SET),"file len");char *buf=malloc(n);
    need(buf&&fread(buf,1,n,f)==(size_t)n,"read");fclose(f);
    int rc=luaL_loadbuffer(L,buf,n,path);free(buf);
    if(rc)fprintf(stderr,"%s\n",lua_tostring(L,-1));need(!rc,"compile chunk");
}
static void save_ref(lua_State *L,int value_ref,int ref){
    lua_getglobal(L,"__fcts");lua_pushvalue(L,value_ref);lua_rawseti(L,-2,ref);lua_pop(L,1);
}
static void load_helper(lua_State *L,const char*helper) {
    load_chunk(L,helper);need(!lua_pcall(L,0,1,0),"load radial helper");
    lua_getglobal(L,"package");lua_getfield(L,-1,"loaded");
    lua_pushvalue(L,-3);lua_setfield(L,-2,"data.gfx.particles.oh_radial_packed");lua_pop(L,3);
}
static definition load_definition(lua_State *L,const char*path,int ref,int packed,int w,int h,int radius,int variant,int shader) {
    int top=lua_gettop(L);
    load_chunk(L,path);
    lua_newtable(L); int env=lua_gettop(L);
    setf(L,"radius",radius);
    if(variant){setf(L,"x",-2);setf(L,"y",3);setf(L,"life",17);setf(L,"density",59);setf(L,"basenb",89);setf(L,"max_alpha",200);
        lua_newtable(L);lua_pushnumber(L,2);lua_rawseti(L,-2,1);lua_pushnumber(L,7);lua_rawseti(L,-2,2);lua_setfield(L,-2,"size");
        lua_pushliteral(L,"custom_texture");lua_setfield(L,-2,"img");}
    else {setf(L,"basenb",120);}
    setf(L,"rm",100);setf(L,"rM",150);setf(L,"gm",20);setf(L,"gM",220);setf(L,"bm",0);setf(L,"bM",200);setf(L,"am",20);setf(L,"aM",180);
    lua_newtable(L);lua_newtable(L);setf(L,"tile_w",w);setf(L,"tile_h",h);lua_setfield(L,-2,"Map");lua_setfield(L,-2,"engine");
    lua_newtable(L);lua_newtable(L);lua_pushinteger(L,shader);lua_pushcclosure(L,shader_active,1);lua_setfield(L,-2,"active");lua_setfield(L,-2,"shader");
    lua_newtable(L);setf(L,"BLEND_SHINY",2);lua_setfield(L,-2,"particles");lua_setfield(L,-2,"core");
    lua_newtable(L);lua_pushvalue(L,LUA_GLOBALSINDEX);lua_setfield(L,-2,"__index");lua_setmetatable(L,env);
    lua_pushvalue(L,env);lua_setfenv(L,top+1);lua_insert(L,top+1);env=top+1;
    int rc=lua_pcall(L,0,5,0);if(rc)fprintf(stderr,"init %s: %s\n",path,lua_tostring(L,-1));need(!rc,"initialize");
    definition d={0};d.gen_ref=ref;d.update_ref=ref+1;d.packed=packed;
    need(lua_istable(L,env+1),"definition");lua_getfield(L,env+1,packed?"generator_packed_v1":"generator");
    need(lua_isfunction(L,-1),path);save_ref(L,lua_gettop(L),ref);lua_pop(L,1);
    need(lua_isfunction(L,env+2),"update");save_ref(L,env+2,ref+1);
    d.max=lua_tointeger(L,env+3);
    const char *tex=lua_tostring(L,env+4);if(tex)snprintf(d.texture,sizeof(d.texture),"%s",tex);
    lua_getfield(L,env+1,"blend_mode");d.blend=lua_tointeger(L,-1);lua_pop(L,1);
    lua_getfield(L,env,"base_size");d.base_size=lua_tointeger(L,-1);lua_pop(L,1);
    lua_getfield(L,env,"can_shift");d.can_shift=lua_toboolean(L,-1);lua_pop(L,1);
    lua_settop(L,top);return d;
}
static int emit(lua_State *L) {
    result *r=lua_touserdata(L,lua_upvalueindex(1));
    int count=luaL_checknumber(L,2);need(r->ne<256,"emit count cap");r->emissions[r->ne++]=count;
    int sample=count>19?19:count; /* keep dynamic update / nb timing, bound test memory */
    for(int j=0;j<sample;j++){
        need(r->n<r->cap,"sample capacity");
        need(te4_particle_generate(L,r->ref,r->packed,j,&r->data[r->n]),"generate in emit");r->n++;
    }
    lua_pushinteger(L,count);return 1;
}
static void frames(lua_State *L,definition d,result*r,int ticks) {
    r->n=r->ne=0;r->ref=d.gen_ref;r->packed=d.packed;
    int top=lua_gettop(L);lua_newtable(L);int self=lua_gettop(L);
    lua_newtable(L);lua_pushlightuserdata(L,r);lua_pushcclosure(L,emit,1);lua_setfield(L,-2,"emit");lua_setfield(L,self,"ps");
    for(int i=0;i<ticks;i++){
        lua_getglobal(L,"__fcts");lua_rawgeti(L,-1,d.update_ref);lua_remove(L,-2);lua_pushvalue(L,self);
        int rc=lua_pcall(L,1,0,0);if(rc)fprintf(stderr,"updater: %s\n",lua_tostring(L,-1));need(!rc,"updater call");
    }
    lua_settop(L,top);
}
static int same_fields(const particle_type*a,const particle_type*b,int n,const char*label) {
    for(int i=0;i<n;i++){
#define TE4_CMP(name) if(memcmp(&a[i].name,&b[i].name,sizeof(float))){fprintf(stderr,"%s sample=%d field=%s old=%.9g new=%.9g\n",label,i,#name,a[i].name,b[i].name);return 0;}
        TE4_PARTICLE_FIELDS(TE4_CMP)
#undef TE4_CMP
    }
    return 1;
}
static int same_meta(definition a,definition b) {
    return a.max==b.max&&a.blend==b.blend&&a.base_size==b.base_size&&a.can_shift==b.can_shift&&!strcmp(a.texture,b.texture);
}
static double seconds(void){struct timespec ts;clock_gettime(CLOCK_MONOTONIC,&ts);return ts.tv_sec+ts.tv_nsec*1e-9;}
static double throughput(lua_State*L,definition d,result*r,int n,uint32_t seed,unsigned char *state) {
    init_gen_rand(seed);double start=seconds();int top=lua_gettop(L);
    for(int i=0;i<n;i++)need(te4_particle_generate(L,d.gen_ref,d.packed,i,&r->data[i]),"throughput");
    double time=seconds()-start;need(lua_gettop(L)==top,"stack intact");
    need(sfmt_export_snapshot(state,sfmt_snapshot_size()),"export throughput");return time;
}
static void trial(lua_State *L,const char*old,const char*new,int w,int h,int radius,int variant,int shader,uint32_t seed) {
    result a={.data=calloc(CAP,sizeof(particle_type)),.cap=CAP},b={.data=calloc(CAP,sizeof(particle_type)),.cap=CAP};
    need(a.data&&b.data,"alloc");
    size_t len=sfmt_snapshot_size();unsigned char *sa=malloc(len),*sb=malloc(len);
    init_gen_rand(seed);definition da=load_definition(L,old,1,0,w,h,radius,variant,shader);frames(L,da,&a,18);need(sfmt_export_snapshot(sa,len),"legacy state");
    for(int mode=0;mode<=(shader?0:1);mode++){
        init_gen_rand(seed);definition db=load_definition(L,new,3,mode,w,h,radius,variant,shader);frames(L,db,&b,18);need(sfmt_export_snapshot(sb,len),"candidate state");
        need(a.n==b.n&&a.ne==b.ne&&a.n>0&&same_meta(da,db),"metadata / emit counts");
        need(!memcmp(a.emissions,b.emissions,sizeof(int)*a.ne),"emit requests");
        need(same_fields(a.data,b.data,a.n,new),"all fields");
        need(!memcmp(sa,sb,len),"all SFMT bytes");
    }
    free(a.data);free(b.data);free(sa);free(sb);
}
static void measure(lua_State *L,const char*old,const char*new,const char*name) {
    const int n=30000;result a={.data=calloc(CAP,sizeof(particle_type)),.cap=CAP},b={.data=calloc(CAP,sizeof(particle_type)),.cap=CAP};
    size_t len=sfmt_snapshot_size();unsigned char *sa=malloc(len),*sb=malloc(len);
    init_gen_rand(50127);definition da=load_definition(L,old,1,0,48,48,4,1,0),db=load_definition(L,new,3,1,48,48,4,1,0);
    throughput(L,da,&a,n,50127,sa);throughput(L,db,&b,n,50127,sb);
    need(same_fields(a.data,b.data,n,name)&&!memcmp(sa,sb,len),"warmup");
    for(int t=0;t<3;t++){
        double oa,ob;
        if(t%2){ob=throughput(L,db,&b,n,50127,sb);oa=throughput(L,da,&a,n,50127,sa);}
        else {oa=throughput(L,da,&a,n,50127,sa);ob=throughput(L,db,&b,n,50127,sb);}
        need(same_fields(a.data,b.data,n,name)&&!memcmp(sa,sb,len),"timed parity");
        printf("TIMING,%s,%d,%d,%.9f,%.9f\n",name,t,n,oa,ob);
    }
    free(a.data);free(b.data);free(sa);free(sb);
}
int main(int argc,char**argv) {
    if(argc<5){fprintf(stderr,"usage: %s HELPER OLD_DIR NEW_DIR particle[:advanced] [...]\n",argv[0]);return 2;}
    lua_State *L=luaL_newstate();need(L!=NULL,"VM");luaL_openlibs(L);lua_newtable(L);
#define REG(n) lua_pushcfunction(L,rng_##n);lua_setfield(L,-2,#n)
    REG(float);REG(range);REG(percent);REG(avg);
#undef REG
    lua_setglobal(L,"rng");lua_newtable(L);lua_setglobal(L,"__fcts");load_helper(L,argv[1]);
    const char *cache_probe=
        "local h=require 'data.gfx.particles.oh_radial_packed'; "
        "local a=h.originVelocityCurve(42.5,12); "
        "assert(a==h.originVelocityCurve(42.5,12)); "
        "assert(a~=h.originVelocityCurve(42.5+1e-12,12)); "
        "assert(a~=h.originVelocityCurve(42.5,13)); "
        "for i=1,130 do h.originVelocityCurve(100+i,12) end; "
        "assert(a~=h.originVelocityCurve(42.5,12)); "
        "for i=0,12 do assert(a[i]==42.5*((24-i*1.4)/24)/12) end";
    int probe=luaL_dostring(L,cache_probe);
    if(probe)fprintf(stderr,"%s\n",lua_tostring(L,-1));
    need(!probe,"exact bounded cache and retained curve");
    puts("CACHE,origin velocity exact keys,128 entries,eviction and retained curve PASS");
    int sizes[][2]={{32,32},{48,48},{64,48}};uint32_t seeds[]={1,50127,123456789};char p[4096],q[4096];
    for(int k=4;k<argc;k++){
        char name[256];snprintf(name,sizeof(name),"%s",argv[k]);char*adv=strchr(name,':');if(adv)*adv=0;
        snprintf(p,sizeof(p),"%s/%s.lua",argv[2],name);snprintf(q,sizeof(q),"%s/%s.lua",argv[3],name);
        for(int i=0;i<3;i++)for(int j=0;j<3;j++){
            trial(L,p,q,sizes[i][0],sizes[i][1],(j+1)*2,j%2,0,seeds[j]);
            if(adv)trial(L,p,q,sizes[i][0],sizes[i][1],(j+1)*2,j%2,1,seeds[j]);
        }
        printf("PASS,%s,%d dynamic cases\n",name,adv?18:9);
        measure(L,p,q,name);
        fflush(stdout);
    }
    lua_close(L);return 0;
}
