/* Parity harness using production decoder and engine SFMT. */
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
typedef struct { int slot, ok; particle_type p; } event_t;
typedef struct {
 event_t *events; int used, cap, max, density, packed, emitted, frames, errors;
 particle_type *slots;
 int engine,blend,flag;
 double rotation,rv;
 char texture[256];
 uint32_t after;
 double time;
} run_t;
static void need(int ok,const char* what){if(!ok){fprintf(stderr,"FAIL %s\n",what);exit(1);}}
static int rf(lua_State *L){float a=luaL_checknumber(L,1),b=luaL_checknumber(L,2);lua_pushnumber(L,a<b?genrand_real(a,b):genrand_real(b,a));return 1;}
static int rr(lua_State *L){int a=luaL_checknumber(L,1),b=luaL_checknumber(L,2);int r=a<b?a+rand_div(1+b-a):b+rand_div(1+a-b);lua_pushnumber(L,r);return 1;}
static int rp(lua_State *L){int a=luaL_checknumber(L,1);lua_pushboolean(L,(int)rand_div(100)<a);return 1;}
static int rc(lua_State *L){int a=luaL_checknumber(L,1);lua_pushboolean(L,rand_div(a)==0);return 1;}
static int rt(lua_State *L){int id=1+rand_div(lua_objlen(L,1));lua_rawgeti(L,1,id);lua_pushinteger(L,id);return 2;}
static int shader(lua_State *L){lua_pushboolean(L,lua_toboolean(L,lua_upvalueindex(1)));return 1;}
static int virtual_loadfile(lua_State *L){
 const char *name=luaL_checkstring(L,1);
 if(strcmp(name,"/engine/ParticleBeamGeometry.lua"))return luaL_error(L,"unknown virtual file");
 const char *path="overhaul/game/engines/default/engine/ParticleBeamGeometry.lua";
 FILE *f=fopen(path,"rb"); if(!f)return luaL_error(L,"missing beam geometry");
 fseek(f,0,SEEK_END);long n=ftell(f);fseek(f,0,SEEK_SET);char *buf=malloc(n);
 if(!buf||fread(buf,1,n,f)!=n)return luaL_error(L,"read beam geometry");
 fclose(f);int status=luaL_loadbuffer(L,buf,n,name);free(buf);
 if(status)return lua_error(L);return 1;
}
static void fun(lua_State *L,const char*k,lua_CFunction f){lua_pushcfunction(L,f);lua_setfield(L,-2,k);}
static void num(lua_State *L,const char*k,double n){lua_pushnumber(L,n);lua_setfield(L,-2,k);}
static int emit(lua_State *L){
 run_t *r=lua_touserdata(L,lua_upvalueindex(1)); int nb=luaL_checknumber(L,2);
 if(!nb){lua_pushinteger(L,0);return 1;}nb=nb*r->density/100;if(!nb)nb=1;
 int emitted=0;
 for(int i=0;i<r->max;i++)if(!r->slots[i].life){
  particle_type *p=&r->slots[i]; int ok=te4_particle_generate(L,1,r->packed,i,p);
  p->ox=p->x;p->oy=p->y;
  if(r->used==r->cap){r->cap=r->cap?2*r->cap:4096;r->events=realloc(r->events,r->cap*sizeof(event_t));need(r->events!=NULL,"event allocation");}
  event_t *e=&r->events[r->used++];memset(e,0,sizeof(*e));e->slot=i;e->ok=ok;e->p=*p;
  if(!ok)r->errors++;
  emitted++;if(!--nb)break;
 }
 lua_pushinteger(L,emitted);return 1;
}
static double secs(){struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t);return t.tv_sec+1e-9*t.tv_nsec;}
static double getnum(lua_State *L,int idx,const char *k){lua_getfield(L,idx,k);double x=lua_tonumber(L,-1);lua_pop(L,1);return x;}
static run_t run(const char*path,int packed,int w,int h,int density,int case_id,uint32_t seed) {
 run_t r={0};r.density=density;r.packed=packed;
 lua_State *L=luaL_newstate();need(L!=NULL,"VM");luaL_openlibs(L);lua_pushcfunction(L,virtual_loadfile);lua_setglobal(L,"loadfile");
 lua_newtable(L);fun(L,"float",rf);fun(L,"range",rr);fun(L,"percent",rp);fun(L,"chance",rc);fun(L,"table",rt);lua_setglobal(L,"rng");
 lua_newtable(L);lua_newtable(L);num(L,"ENGINE_LINES",1);num(L,"ENGINE_POINTS",0);num(L,"BLEND_SHINY",1);lua_setfield(L,-2,"particles");
 lua_newtable(L);lua_pushboolean(L,case_id==2);lua_pushcclosure(L,shader,1);lua_setfield(L,-2,"allow");lua_setfield(L,-2,"shader");lua_setglobal(L,"core");
 lua_newtable(L);lua_setglobal(L,"__fcts");
 if(seed==50128) {
  char warm[1600];
  snprintf(warm,sizeof(warm),"__te4_beam_geometry_v1=assert(loadfile('/engine/ParticleBeamGeometry.lua'))(); __te4_beam_geometry_v1.ray(%d,%d,%d,%d,true); local g=__te4_beam_geometry_v1; if g.breath then local radius,w,h=%d,%d,%d; local f=g.breath(radius,w,h); assert(f==g.breath(radius,w,h)); local sradius=(radius+0.5)*(w+h)/2; for n=0,12 do local vel=sradius*((24-n*1.4)/24)/12; local lo,hi,sz=f(n); assert(lo==vel*0.6 and hi==vel*1.2 and sz==12-(12-n)*0.7) end; for i=0,362 do assert(g.phaseCos(i)==math.cos(math.rad(i))); assert(g.phaseCos(i)==math.cos(math.rad(i))) end end",case_id==1?-6:3,case_id==0?-2:4,w,h,case_id==1?3:6,w,h);
  need(luaL_dostring(L,warm)==0,"warm geometry");
 }
 FILE *f=fopen(path,"rb");need(f!=NULL,path);fseek(f,0,SEEK_END);long len=ftell(f);fseek(f,0,SEEK_SET);char *buf=malloc(len);need(fread(buf,1,len,f)==len,"file");fclose(f);
 int status=luaL_loadbuffer(L,buf,len,path);free(buf);if(status)fprintf(stderr,"%s\n",lua_tostring(L,-1));need(!status,"compile");
 lua_newtable(L); // independent worker environment
 num(L,"tx",case_id==1?-6:3);num(L,"ty",case_id==0?-2:4);num(L,"radius",case_id==1?3:6);num(L,"spread",case_id==1?35:27.5);num(L,"life",8);
 lua_pushboolean(L,case_id==1);lua_setfield(L,-2,"static");lua_pushboolean(L,case_id==1);lua_setfield(L,-2,"widebeam");lua_pushboolean(L,case_id==2);lua_setfield(L,-2,"allow");
 lua_newtable(L);lua_newtable(L);num(L,"tile_w",w);num(L,"tile_h",h);lua_setfield(L,-2,"Map");lua_setfield(L,-2,"engine");
 lua_newtable(L);lua_pushvalue(L,LUA_GLOBALSINDEX);lua_setfield(L,-2,"__index");lua_setmetatable(L,-2);lua_setfenv(L,-2);
 init_gen_rand(seed);double start=secs();
 status=lua_pcall(L,0,5,0);if(status)fprintf(stderr,"%s\n",lua_tostring(L,-1));need(!status,path);
 need(lua_istable(L,1)&&lua_isfunction(L,2),"definition/update");
 r.max=lua_tointeger(L,3); need(r.max>0&&r.max<1000000,"max particles");r.slots=calloc(r.max,sizeof(particle_type));need(r.slots!=NULL,"slots");
 r.engine=getnum(L,1,"engine");r.blend=getnum(L,1,"blend_mode");r.rotation=getnum(L,1,"system_rotation");r.rv=getnum(L,1,"system_rotationv");r.flag=lua_toboolean(L,5);
 const char*texture=lua_tostring(L,4);if(texture)snprintf(r.texture,sizeof(r.texture),"%s",texture);
 if(packed){lua_getfield(L,1,"generator_packed_v1");if(!lua_isfunction(L,-1)){lua_pop(L,1);r.packed=0;}}
 if(!r.packed)lua_getfield(L,1,"generator");
 need(lua_isfunction(L,-1),"generator");lua_getglobal(L,"__fcts");lua_pushvalue(L,-2);lua_rawseti(L,-2,1);lua_pop(L,2);
 // self.ps:emit calls production decoder, scanning life==0 in slot order.
 lua_newtable(L);lua_newtable(L);lua_pushlightuserdata(L,&r);lua_pushcclosure(L,emit,1);lua_setfield(L,-2,"emit");lua_setfield(L,-2,"ps");
 for(int t=0;t<90;t++){
  lua_pushvalue(L,2);lua_pushvalue(L,6);status=lua_pcall(L,1,0,0);if(status)fprintf(stderr,"%s\n",lua_tostring(L,-1));need(!status,"update");
  for(int i=0;i<r.max;i++)if(r.slots[i].life>0&&r.slots[i].life!=999999)r.slots[i].life--;
 }
 r.time=secs()-start;r.after=gen_rand32();free(r.slots);r.slots=NULL;lua_close(L);return r;
}
static void compare(run_t*a,run_t*b,const char*name) {
 if(a->used!=b->used||a->errors!=b->errors||a->max!=b->max||a->engine!=b->engine||a->blend!=b->blend||a->rotation!=b->rotation||a->rv!=b->rv||a->flag!=b->flag||strcmp(a->texture,b->texture)||a->after!=b->after){fprintf(stderr,"metadata/events/RNG: %s n=%d,%d, errs=%d,%d rng=%u,%u max=%d,%d\n",name,a->used,b->used,a->errors,b->errors,a->after,b->after,a->max,b->max);exit(1);}
 for(int i=0;i<a->used;i++)if(memcmp(&a->events[i],&b->events[i],sizeof(event_t))){fprintf(stderr,"event mismatch %s, event=%d slot=%d,%d ok=%d,%d\n",name,i,a->events[i].slot,b->events[i].slot,a->events[i].ok,b->events[i].ok);unsigned char*x=(void*)&a->events[i],*y=(void*)&b->events[i];for(int j=0;j<sizeof(event_t);j++)if(x[j]!=y[j])fprintf(stderr,"byte %d: %u,%u\n",j,x[j],y[j]);exit(1);}
}
int main(int argc,char**argv){
 need(argc==3,"old and new scripts");
 int dims[3][2]={{32,32},{48,48},{64,48}};
 for(int c=0;c<3;c++)for(int density=25;density<=100;density+=75)for(int seed=0;seed<2;seed++){
  run_t a=run(argv[1],0,dims[c][0],dims[c][1],density,c,50127+seed);
  run_t b=run(argv[2],1,dims[c][0],dims[c][1],density,c,50127+seed);
  run_t n=run(argv[2],0,dims[c][0],dims[c][1],density,c,50127+seed);
  compare(&a,&b,argv[2]);compare(&a,&n,argv[2]);
  printf("%s,%d,%d,%d,%d,%d,%d,%d,%u,%.6f,%.6f\n",argv[2],c,density,seed,b.packed,a.used,a.errors,a.max,a.after,a.time,b.time);
  free(a.events);free(b.events);free(n.events);
 }
 return 0;
}
