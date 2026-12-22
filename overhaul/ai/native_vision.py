"""Generate an optional stack-balanced default FOV callback from stock fov.c."""


def variant(source):
    def section(start, end):
        i = source.index(start)
        return source[i:source.index(end, i)]

    def change(code, before, after):
        if code.count(before) != 1:
            raise RuntimeError(f"Unrecognized default vision code near {before!r}")
        return code.replace(before, after)

    # Keep all the original shapes and rounding, including hex parity.
    d = section("static int lua_fov_get_distance(", "static void map_seen(")
    d = change(d, "lua_fov_get_distance(lua_State *L, ", "ai_tile_distance(")
    d = change(d, "\t\tlua_checkstack(L, 1);\n\t\tlua_pushnumber(L, dist);\n\t\treturn 1;", "\t\treturn dist;")
    d = change(d, d[d.index("\t\tlua_checkstack(L, 1);"):], "\t\treturn (int)dist;\n\t}\n}\n\n")
    cb = section("static void map_default_seen(", "static bool map_default_opaque(")
    cb = change(cb, "map_default_seen", "ai_default_seen")
    # Stock temporarily leaves one number on the stack, even on an empty
    # cell. The final pop of three owns the map cell, actor and position
    # record, independent of the distance. Keep it on the live actor path.
    cb = change(cb, "lua_fov_get_distance(fov->L, ", "int dist = ai_tile_distance(")
    cb = change(cb, "\n\tint dist = luaL_checknumber(fov->L, -1);", "")
    for count in (3, 6, 26):
        cb = change(cb, f"lua_checkstack(fov->L, {count});", "")
    cb = change(cb, "lua_pushnumber(fov->L, x + y * def->w);\n\t\tlua_pushnumber(fov->L, def->turn + radius - dist);\n\t\tlua_rawset(fov->L, STACK_DMAP);",
                "lua_pushnumber(fov->L, def->turn + radius - dist);\n\t\tlua_rawseti(fov->L, STACK_DMAP, x + y * def->w);")
    cb = change(cb, "lua_pushnumber(fov->L, x + y * def->w);\n\tlua_rawget(fov->L, STACK_MAP);",
                "lua_rawgeti(fov->L, STACK_MAP, x + y * def->w);")
    cb = change(cb, "lua_pushnumber(fov->L, def->entity);\n\tlua_rawget(fov->L, -2);",
                "lua_rawgeti(fov->L, -1, def->entity);")
    # Leave callbacks, ordering, weak tables, dead actors and sorting intact.
    fn = section("static int lua_fov_calc_default_fov(", "/*******")
    fn = change(fn, "lua_fov_calc_default_fov", "ai_calc_default_fov")
    fn = change(fn, "default_fov def;", 'luaL_checkstack(L, 26, "default FOV");\n\tint top = lua_gettop(L);\n\tdefault_fov def;')
    assert fn.count("map_default_seen") == 2
    fn = fn.replace("map_default_seen", "ai_default_seen")
    fn = change(fn, "return 0;", 'if (top != lua_gettop(L)) return luaL_error(L, "Unbalanced FOV stack");\n\treturn 0;')
    return d + cb + fn
