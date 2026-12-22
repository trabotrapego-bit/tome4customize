/* Only used by Player.spotHostiles. Same fov_circle ordering, terrain
 * opacity and center visit as calc_circle. Run the original Lua checks on
 * every occupied tile. No caching across turns or access outside the FOV. */
struct occupied_scan {
    lua_State *L;
    int w, h, terrain, layer;
};
static bool ai_opaque(void *ptr, int x, int y)
{
    const struct occupied_scan *s = ptr;
    if (x < 0 || y < 0 || x >= s->w || y >= s->h) return TRUE;
    lua_State *L = s->L;
    lua_rawgeti(L, 8, x+y*s->w);
    lua_rawgeti(L, -1, s->terrain);
    if (!lua_istable(L,-1)) { lua_pop(L,2); return FALSE; }
    lua_getfield(L,-1,"block_sight");
    if (lua_isfunction(L,-1)) {
        /* Custom terrain behaviour uses the unmodified Map.opaque. */
        lua_pop(L,3);
        lua_pushvalue(L,6);
        lua_pushnil(L);
        lua_pushinteger(L,x);
        lua_pushinteger(L,y);
        lua_call(L,3,1);
        bool opaque=lua_toboolean(L,-1);
        lua_pop(L,1);
        return opaque;
    }
    bool opaque=lua_toboolean(L,-1);
    lua_pop(L,3);
    return opaque;
}
static void ai_seen(void *ptr,int x,int y,int dx,int dy,int radius,void *src)
{
    const struct occupied_scan *s = ptr;
    if (x < 0 || y < 0 || x >= s->w || y >= s->h) return;
    lua_State *L = s->L;
    lua_rawgeti(L,8,x+y*s->w);
    lua_rawgeti(L,-1,s->layer);
    int present=lua_toboolean(L,-1);
    lua_pop(L,2);
    if (!present) return;
    lua_pushvalue(L,7);
    lua_pushnil(L);
    lua_pushinteger(L,x);
    lua_pushinteger(L,y);
    lua_call(L,3,0);
}
static int lua_fov_occupied(lua_State *L)
{
    int x=luaL_checkint(L,1), y=luaL_checkint(L,2);
    int radius=luaL_checkint(L,5);
    struct occupied_scan s={L,luaL_checkint(L,3),luaL_checkint(L,4),
                           luaL_checkint(L,9),luaL_checkint(L,10)};
    luaL_checktype(L,6,LUA_TFUNCTION);
    luaL_checktype(L,7,LUA_TFUNCTION);
    luaL_checktype(L,8,LUA_TTABLE);
    luaL_checkstack(L,12,"occupied FOV");
    fov_settings_type settings;
    fov_settings_init(&settings);
    fov_settings_set_opacity_test_function(&settings,ai_opaque);
    fov_settings_set_apply_lighting_function(&settings,ai_seen);
    fov_circle(&settings,&s,NULL,x,y,radius);
    ai_seen(&s,x,y,0,0,radius,NULL);
    return 0;
}
