/* Build against the exact project's src/fov.c and libte4-runtime.a.
 * -ffunction-sections -fdata-sections -Wl,--gc-sections removes unused
 * engine API and graphics functions so no display or Lua VFS is needed.
 */
#include "fov.c"
static const luaL_Reg tests[] = {
 {"collect_circle", lua_fov_collect_circle},
 {"calc_circle", lua_fov_calc_circle},
 {"collect_beam_any_angle", lua_fov_collect_beam_any_angle},
 {"projection_geometry_cache", lua_fov_projection_geometry_cache},
#ifdef TE4_TERRAIN_PROTOTYPE
 {"projection_terrain_settings", lua_fov_projection_terrain_settings},
#endif
 {"set_permissiveness_base", lua_fov_set_permissiveness},
 {"set_actor_vision_size_base", lua_fov_set_actor_vision_size},
 {"set_vision_shape_base", lua_fov_set_vision_shape},
 {"set_algorithm_base", lua_fov_set_algorithm},
 {NULL, NULL}
};
int main(int argc, char **argv) {
 if (argc<2) return 2;
 lua_State *L = luaL_newstate();
 if (!L) return 2;
 luaL_openlibs(L);
 luaL_register(L, "fov", tests);
 lua_pop(L,1);
 FILE *f=fopen(argv[1],"rb");
 if(!f) return 2;
 fseek(f,0,SEEK_END); long len=ftell(f); fseek(f,0,SEEK_SET);
 char *buf=malloc(len); fread(buf,1,len,f); fclose(f);
 if (argc>2) { lua_pushboolean(L,1); lua_setglobal(L,"RANGE_CACHE_TIMINGS"); }
 int rc=luaL_loadbuffer(L,buf,len,argv[1]);
 free(buf);
 if (!rc) rc=lua_pcall(L,0,0,0);
 if (rc) fprintf(stderr, "%s\n", lua_tostring(L,-1));
 lua_close(L);
 return rc ? 1 : 0;
}
