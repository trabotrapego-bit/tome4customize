/* Local AI bridge for the isolated Windows build. GPL-3.0-or-later.
 * Only the game thread accesses the VM. Python drains whole messages and
 * commits asynchronously. A slow consumer exerts backpressure, never drops. */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "lua.h"
#include "lauxlib.h"

static HANDLE pipe_handle = INVALID_HANDLE_VALUE;
int ai_fast, ai_connected;
static char buffer[65536];
static size_t used;
static unsigned long long bytes_out;
static LARGE_INTEGER freq, origin;
static ULONGLONG last_command;
static int between_orders;

/* Keep the idle wake-up rate low. During closely spaced commands there is
 * usually another request waiting immediately after the player is ready. */
int ai_input_delay(void) {
    return GetTickCount64()-last_command < 300 ? 1 : 5;
}

int ai_wants_draw(void) {
    if (!ai_connected) return 1;
    return !ai_fast && (!between_orders || GetTickCount64()-last_command>=200);
}

static void disconnected(void) {
    ai_connected = ai_fast = 0;
    if (pipe_handle != INVALID_HANDLE_VALUE) CloseHandle(pipe_handle);
    pipe_handle = INVALID_HANDLE_VALUE;
}

static void drain(void) {
    if (used && ai_connected) {
        DWORD n;
        if (!WriteFile(pipe_handle, buffer, (DWORD)used, &n, NULL) || n != used)
            disconnected();
        else bytes_out += n;
    }
    used = 0;
}

static void append(const char *p, size_t len) {
    while (len) {
        size_t n = sizeof(buffer)-used;
        if (n > len) n = len;
        memcpy(buffer+used, p, n);
        p += n;
        used += n;
        len -= n;
        if (used == sizeof(buffer)) drain();
    }
}
static void put(char c) {
    buffer[used++] = c;
    if (used == sizeof(buffer)) drain();
}
static void str(const char *s, size_t n) {
    const char *from = s, *end = s + n;
    const char *digits = "0123456789abcdef";
    put('"');
    for (; s < end; s++) {
        unsigned char c = *s;
        if (c < 32 || c == '"' || c == '\\') {
            append(from, s-from);
            put('\\');
            if (c < 32) {
                append("u00",3);
                put(digits[c>>4]); put(digits[c&15]);
            } else put(c);
            from = s+1;
        }
    }
    append(from, end-from);
    put('"');
}

/* Plain scalar and bounded, acyclic DTOs only. Do not visit metatables. */
static void encode(lua_State *L, int idx, int depth) {
    size_t n;
    const char *s;
    char num[64];
    switch (lua_type(L,idx)) {
    case LUA_TNIL: append("null",4); break;
    case LUA_TBOOLEAN: if (lua_toboolean(L,idx)) append("true",4); else append("false",5); break;
    case LUA_TNUMBER: {
        double v = lua_tonumber(L,idx);
        if (!isfinite(v)) { append("null",4); break; }
        if (v >= -2147483647 && v <= 2147483647 && (int)v == v) {
            char *p = num + sizeof(num);
            unsigned i = (unsigned)fabs(v);
            do { *--p = '0' + i%10; i /= 10; } while(i);
            if (v<0) *--p = '-';
            append(p,num+sizeof(num)-p);
        } else {
            /* LuaJIT has a fast locale-independent number formatter. Work on
             * a stack copy to preserve the value and lua_next traversal. */
            lua_pushvalue(L,idx);
            s = lua_tolstring(L,-1,&n);
            append(s,n);
            lua_pop(L,1);
        }
        break;
    }
    case LUA_TSTRING: s = lua_tolstring(L,idx,&n); str(s,n); break;
    case LUA_TTABLE: {
        if (depth >= 12) {append("null",4); break;}
        int count = (int)lua_objlen(L,idx);
        if (count > 0) {
            put('[');
            for (int i=1;i<=count;i++) {
                if (i>1) put(',');
                lua_rawgeti(L,idx,i);
                encode(L,lua_gettop(L),depth+1);
                lua_pop(L,1);
            }
            put(']');
        } else {
            put('{');
            lua_pushnil(L);
            int first=1;
            while (lua_next(L,idx)) {
                if (!first) put(',');
                first=0;
                lua_pushvalue(L,-2);
                s = lua_tolstring(L,-1,&n);
                if (s) str(s,n); else str("?",1);
                lua_pop(L,1);
                put(':');
                encode(L,lua_gettop(L),depth+1);
                lua_pop(L,1);
            }
            put('}');
        }
        break;
    }
    default: append("null",4); break;
    }
}
static int emit(lua_State *L) {
    if (ai_connected) {
        luaL_checkstack(L,64,"AI event");
        encode(L,1,0); put('\n');
    }
    return 0;
}
static int flush(lua_State *L) {
    drain();
    lua_pushboolean(L,ai_connected);
    lua_pushnumber(L,(double)bytes_out);
    return 2;
}
static int poll(lua_State *L) {
    static char in[32768];
    DWORD n = 0, got = 0;
    if (ai_connected) {
        if (!PeekNamedPipe(pipe_handle,NULL,0,NULL,&n,NULL)) disconnected();
        else if (!n) return 0;
        else if (ReadFile(pipe_handle,in,sizeof in,&got,NULL)) {
            last_command=GetTickCount64();
            lua_pushlstring(L,in,got);
            return 1;
        } else disconnected();
    }
    lua_pushboolean(L,0);
    return 1;
}
static int fast(lua_State *L) {
    ai_fast = ai_connected && lua_toboolean(L,1);
    between_orders = ai_connected && lua_toboolean(L,2);
    return 0;
}
static int now(lua_State *L) {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    lua_pushnumber(L,(t.QuadPart-origin.QuadPart)*1000.0/freq.QuadPart);
    return 1;
}
extern void ai_seed_game(unsigned int seed);
extern unsigned long long ai_stream_draws(void);
static int seed_game(lua_State *L) {
    lua_Number seed = luaL_checknumber(L,1);
    if (!(seed>=0 && seed<=2147483647 && floor(seed)==seed))
        return luaL_error(L,"Bad game seed");
    ai_seed_game((unsigned int)seed);
    return 0;
}
static int stream_draws(lua_State *L) {
    lua_pushnumber(L,(lua_Number)ai_stream_draws());
    return 1;
}
static const luaL_Reg funcs[] = {
    {"seedGame",seed_game},{"draws",stream_draws},
    {"emit",emit},{"flush",flush},{"poll",poll},{"fast",fast},{"now",now},{NULL,NULL}
};
void ai_open(lua_State *L) {
    const char *p = getenv("TOME_AI_PIPE");
    if (!p || strncmp(p,"\\\\.\\pipe\\tome4-ai-",18)) return;
    if (!ai_connected) {
        pipe_handle = CreateFileA(p, GENERIC_READ|GENERIC_WRITE,0,NULL,OPEN_EXISTING,0,NULL);
        DWORD mode = PIPE_READMODE_MESSAGE;
        if (pipe_handle == INVALID_HANDLE_VALUE || !SetNamedPipeHandleState(pipe_handle,&mode,NULL,NULL)) {
            disconnected(); return;
        }
        ai_connected = 1;
        QueryPerformanceFrequency(&freq);
        QueryPerformanceCounter(&origin);
    }
    luaL_openlib(L,"core.ai",funcs,0);
    lua_pop(L,1);
}

