#ifndef TE4_PARTICLE_GENERATOR_H
#define TE4_PARTICLE_GENERATOR_H

/* T-Engine4: opt-in positional particle generator ABI v1.
 * A packed callback returns the following 29 numbers in order. It may
 * return nil as its first result to skip a particle. Legacy named-table
 * callbacks remain supported, including metamethod-based field lookup.
 */
#define TE4_PARTICLE_FIELDS(F) \
    F(trail) F(life) F(size) F(sizev) F(sizea) \
    F(x) F(xv) F(xa) F(y) F(yv) F(ya) \
    F(dir) F(dirv) F(dira) F(vel) F(velv) F(vela) \
    F(r) F(rv) F(ra) F(g) F(gv) F(ga) F(b) F(bv) F(ba) F(a) F(av) F(aa)

#define TE4_PARTICLE_FIELD_COUNT 29

static inline void te4_particle_read_named(lua_State *L, particle_type *p)
{
#define TE4_FIELD(name) \
    lua_pushliteral(L, #name); \
    lua_gettable(L, -2); \
    p->name = (float)lua_tonumber(L, -1); \
    lua_pop(L, 1);
    TE4_PARTICLE_FIELDS(TE4_FIELD)
#undef TE4_FIELD
}

static inline void te4_particle_read_packed(lua_State *L, particle_type *p, int first)
{
#define TE4_FIELD(name) p->name = (float)lua_tonumber(L, first++);
    TE4_PARTICLE_FIELDS(TE4_FIELD)
#undef TE4_FIELD
}

/* Invoke the same callback lookup and protected call used by the emitter.
 * Preserve the incoming Lua stack on success, nil, or callback error. */
static inline int te4_particle_generate(lua_State *L, int ref, int packed, int slot, particle_type *p)
{
    int top = lua_gettop(L);
    int ok = 0;
    int results = packed ? TE4_PARTICLE_FIELD_COUNT : 1;
    if (packed && !lua_checkstack(L, results + 3)) return 0;
    lua_getglobal(L, "__fcts");
    lua_pushinteger(L, ref);
    lua_rawget(L, -2);
    if (lua_isnil(L, -1)) goto done;
    lua_pushinteger(L, slot);
    if (lua_pcall(L, 1, results, 0)) goto done;
    if (packed) {
        int first = lua_gettop(L) - results + 1;
        if (lua_isnil(L, first)) goto done;
        te4_particle_read_packed(L, p, first);
    } else {
        if (lua_isnil(L, -1)) goto done;
        te4_particle_read_named(L, p);
    }
    ok = 1;
done:
    lua_settop(L, top);
    return ok;
}

#endif
