/*
    TE4 - T-Engine 4
    Copyright (C) 2009 - 2018 Nicolas Casalini

    This program is free software: you can redistribute it and/or modify
    it under the terms of the GNU General Public License as published by
    the Free Software Foundation, either version 3 of the License, or
    (at your option) any later version.

    This program is distributed in the hope that it will be useful,
    but WITHOUT ANY WARRANTY; without even the implied warranty of
    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
    GNU General Public License for more details.

    You should have received a copy of the GNU General Public License
    along with this program.  If not, see <http://www.gnu.org/licenses/>.

    Nicolas Casalini "DarkGod"
    darkgod@te4.org
*/
#include "display.h"
#include "lua.h"
#include "lauxlib.h"
#include "lualib.h"
#include "core_lua.h"
#include "auxiliar.h"
#include "types.h"
#include "core_lua.h"
#include <setjmp.h>
#include <string.h>
#include <stddef.h>
#include <stdint.h>
#include "particles.h"
#include "particle_generator.h"
#include "script.h"
#include <math.h>
#include "SFMT.h"
#include "tSDL.h"
#include "main.h"
#include "useshader.h"
#include "physfs.h"
#include "physfsrwops.h"

#define rng(x, y) (x + rand_div(1 + y - x))

#define PARTICLE_ETERNAL 999999
#define PARTICLES_PER_ARRAY 1000
#define ENGINE_POINTS 0
#define ENGINE_LINES 1
#define BLEND_NORMAL 0
#define BLEND_SHINY 1
#define BLEND_ADDITIVE 2
#define BLEND_MIXED 3

int MAX_THREADS = 1;
extern int nb_cpus;
static particle_thread *threads = NULL;
static int textures_ref = LUA_NOREF;
static int nb_threads = 0;
static int cur_thread = 0;
/* Legacy mode is a controlled A/B and diagnostic fallback, not a quality setting. */
static bool async_submit = TRUE;
/* In queue mode the worker owns its active list. A Lua GC waiting on
 * an emitter's lifetime mutex can safely be served between emitters. */
static bool gc_yield = TRUE;
/* Immutable for the lifetime of the worker pool.  The named callback
 * remains available for every packed script and for controlled A/B tests. */
static bool particle_packed_enabled = TRUE;
static bool generator_stats_enabled = FALSE;
static SDL_atomic_t generated_packed, generated_named, generated_native;
static SDL_atomic_t gc_waiters;
static lua_fbo *main_fbo = NULL;
static particle_draw_last *pdls_head = NULL;
/* Optional main-thread wait counters; worker code is deliberately unchanged. */
static bool fixture_profile_locks = FALSE;
static double fixture_wait_add, fixture_wait_free, fixture_wait_draw;
static unsigned fixture_add_calls,fixture_free_calls,fixture_draw_calls;
static void fixture_lock(SDL_mutex *lock, double *total,unsigned *calls)
{
	if (!fixture_profile_locks) { SDL_mutexP(lock); return; }
	Uint64 t=SDL_GetPerformanceCounter();
	SDL_mutexP(lock);
	*total+=1000.0*(SDL_GetPerformanceCounter()-t)/SDL_GetPerformanceFrequency();
	++*calls;
}
static int particles_fixture_locks(lua_State *L)
{
	if (lua_isboolean(L,1)) {
		fixture_profile_locks=lua_toboolean(L,1);
		fixture_wait_add=fixture_wait_free=fixture_wait_draw=0;
		fixture_add_calls=fixture_free_calls=fixture_draw_calls=0;
	}
	lua_pushnumber(L,fixture_wait_add);
	lua_pushnumber(L,fixture_wait_free);
	lua_pushnumber(L,fixture_wait_draw);
	lua_pushnumber(L,fixture_add_calls);
	lua_pushnumber(L,fixture_free_calls);
	lua_pushnumber(L,fixture_draw_calls);
	return 6;
}
/* Optional first-visible-frame telemetry, independent of gameplay.
 * Frame number is advanced by the benchmark's actual display callback. */
static bool fixture_visual=FALSE;
static unsigned fixture_frame, fixture_submitted, fixture_drawn, fixture_lag_max;
static unsigned fixture_lag_buckets[4],fixture_lag_sum,fixture_undrawn_free;
static int particles_fixture_visual(lua_State *L)
{
	if (lua_isboolean(L,1)) {
		fixture_visual=lua_toboolean(L,1);
		fixture_frame=fixture_submitted=fixture_drawn=fixture_lag_max=fixture_lag_sum=fixture_undrawn_free=0;
		memset(fixture_lag_buckets,0,sizeof(fixture_lag_buckets));
	}
	lua_pushnumber(L,fixture_frame);
	lua_pushnumber(L,fixture_submitted);
	lua_pushnumber(L,fixture_drawn);
	lua_pushnumber(L,fixture_lag_sum);
	lua_pushnumber(L,fixture_lag_max);
	for (int i=0;i<4;i++) lua_pushnumber(L,fixture_lag_buckets[i]);
	lua_pushnumber(L,fixture_undrawn_free);
	return 10;
}
static int particles_fixture_visual_frame(lua_State *L)
{
	if (fixture_visual) ++fixture_frame;
	return 0;
}
void thread_add(particles_type *ps);

/* Optional OpenGL compatibility-profile instancing renderer. It is intentionally
 * independent of particle simulation and preserves each emitter's original
 * GL_QUADS primitive order (including reverse chunk traversal).
 * Dedicated VAO avoids touching the engine's cached legacy client arrays. */
static bool inst_attempted = FALSE;
static GLuint inst_program, inst_vao, inst_corners, inst_buffer;
static bool inst_measure = FALSE;
static uint64_t inst_emitters, inst_particles, inst_upload, inst_draws, inst_legacy_emitters, inst_legacy_particles;

static void inst_destroy(void)
{
    if (inst_vao) glDeleteVertexArrays(1, &inst_vao);
    if (inst_corners) glDeleteBuffers(1, &inst_corners);
    if (inst_buffer) glDeleteBuffers(1, &inst_buffer);
    if (inst_program) glDeleteProgram(inst_program);
    inst_program = inst_vao = inst_corners = inst_buffer = 0;
}

static void particle_coord_reset_gl(void);

/* Called before the current SDL GL context is destroyed, not by workers. */
void particles_reset_instance_gl(void)
{
    inst_destroy();
    particle_coord_reset_gl();
    inst_attempted = FALSE;
}

static GLuint inst_compile(GLenum type, const GLchar *source)
{
    GLuint shader = glCreateShader(type);
    if (!shader) return 0;
    glShaderSource(shader, 1, &source, NULL);
    glCompileShader(shader);
    GLint ok = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &ok);
    if (!ok) {
        GLchar message[1024] = {0};
        glGetShaderInfoLog(shader, sizeof(message), NULL, message);
        printf("Particle instance shader fallback: %s\n", message);
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

static bool inst_ensure(void)
{
    if (inst_attempted) return inst_program && inst_vao && inst_buffer;
    if (!SDL_GL_GetCurrentContext()) return FALSE;
    inst_attempted = TRUE;
    const char *mode = SDL_getenv("TE4_PARTICLE_DRAW");
    if (mode && !strcmp(mode, "legacy")) {
        printf("Particle drawing: legacy (TE4_PARTICLE_DRAW=legacy)\n");
        return FALSE;
    }
    if (safe_mode) {
        printf("Particle drawing: legacy (safe mode)\n");
        return FALSE;
    }
    /* GLEW stores context-specific entry points with GLAPIENTRY (stdcall on
     * Win32). Require every core function used by the renderer, not merely
     * the three instancing calls. Never call a missing WGL function. */
    if (!GLEW_VERSION_3_3 || !glGenVertexArrays || !glBindVertexArray ||
        !glDeleteVertexArrays || !glGenBuffers || !glBindBuffer ||
        !glDeleteBuffers || !glBufferData || !glEnableVertexAttribArray ||
        !glVertexAttribPointer || !glDrawArraysInstanced || !glVertexAttribDivisor ||
        !glCreateShader || !glShaderSource || !glCompileShader ||
        !glGetShaderiv || !glGetShaderInfoLog || !glDeleteShader ||
        !glCreateProgram || !glAttachShader || !glLinkProgram ||
        !glGetProgramiv || !glGetProgramInfoLog || !glDeleteProgram || !glUseProgram) {
        printf("Particle drawing: legacy (OpenGL 3.3 core entry points unavailable)\n");
        return FALSE;
    }
    GLint profile = 0, maxattribs = 0;
    glGetIntegerv(GL_CONTEXT_PROFILE_MASK, &profile);
    glGetIntegerv(GL_MAX_VERTEX_ATTRIBS, &maxattribs);
    if (!(profile & GL_CONTEXT_COMPATIBILITY_PROFILE_BIT) || maxattribs < 3) {
        printf("Particle drawing: legacy (compatibility profile unavailable or too few attributes)\n");
        return FALSE;
    }

    /* Fixed-function texture modulate and the original matrix transforms.
     * GL_QUADS remains legal in this compatibility profile, preserving the
     * legacy quad diagonal, fill rules and primitive compositing order. */
    static const GLchar *vs =
        "#version 330 compatibility\n"
        "layout(location=0) in vec2 corner;\n"
        "layout(location=1) in vec3 origin_size;\n"
        "layout(location=2) in vec4 particle_color;\n"
        "out vec2 particle_uv;\n"
        "out vec4 particle_rgba;\n"
        "void main() {\n"
        "    vec2 pos = origin_size.xy + corner * origin_size.z;\n"
        "    gl_Position = gl_ModelViewProjectionMatrix * vec4(pos,0.0,1.0);\n"
        "    particle_uv = corner;\n"
        "    particle_rgba = clamp(particle_color,0.0,1.0);\n"
        "}\n";
    static const GLchar *fs =
        "#version 330 compatibility\n"
        "uniform sampler2D particle_texture;\n"
        "in vec2 particle_uv;\n"
        "in vec4 particle_rgba;\n"
        "void main() { gl_FragColor = texture2D(particle_texture, particle_uv) * particle_rgba; }\n";

    GLuint v = inst_compile(GL_VERTEX_SHADER, vs);
    GLuint f = inst_compile(GL_FRAGMENT_SHADER, fs);
    if (!v || !f) {
        if (v) glDeleteShader(v);
        if (f) glDeleteShader(f);
        printf("Particle drawing: legacy (shader compile failed)\n");
        return FALSE;
    }
    inst_program = glCreateProgram();
    if (!inst_program) {
        glDeleteShader(v);
        glDeleteShader(f);
        printf("Particle drawing: legacy (program allocation failed)\n");
        return FALSE;
    }
    glAttachShader(inst_program, v);
    glAttachShader(inst_program, f);
    glLinkProgram(inst_program);
    glDeleteShader(v);
    glDeleteShader(f);
    GLint linked = GL_FALSE;
    glGetProgramiv(inst_program, GL_LINK_STATUS, &linked);
    if (!linked) {
        GLchar message[1024] = {0};
        glGetProgramInfoLog(inst_program, sizeof(message), NULL, message);
        printf("Particle instance link fallback: %s\n", message);
        inst_destroy();
        return FALSE;
    }

    /* Reject a driver that exposes entry points but cannot draw compatibility
     * quads with this shader. The initialization-only probe uses rasterizer
     * discard, so it cannot modify color/depth/stencil or particle RNG. */
    GLenum pending_error;
    int drained = 0;
    while ((pending_error = glGetError()) != GL_NO_ERROR && ++drained < 16)
        printf("Particle instance pre-existing OpenGL error: 0x%x\n", (unsigned)pending_error);
    if (pending_error != GL_NO_ERROR) {
        inst_destroy();
        return FALSE;
    }
    GLint previous_vao = 0, previous_buffer = 0, previous_program = 0;
    GLboolean discard_enabled = glIsEnabled(GL_RASTERIZER_DISCARD);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previous_vao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previous_buffer);
    glGetIntegerv(GL_CURRENT_PROGRAM, &previous_program);
    glGenVertexArrays(1, &inst_vao);
    glGenBuffers(1, &inst_corners);
    glGenBuffers(1, &inst_buffer);
    if (!inst_vao || !inst_corners || !inst_buffer) {
        inst_destroy();
        return FALSE;
    }
    glBindVertexArray(inst_vao);
    glBindBuffer(GL_ARRAY_BUFFER, inst_corners);
    const GLfloat corners[] = {0,0, 1,0, 1,1, 0,1};
    glBufferData(GL_ARRAY_BUFFER, sizeof(corners), corners, GL_STATIC_DRAW);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, (const void *)0);
    glVertexAttribDivisor(0, 0);
    glBindBuffer(GL_ARRAY_BUFFER, inst_buffer);
    glEnableVertexAttribArray(1);
    glEnableVertexAttribArray(2);
    glVertexAttribDivisor(1, 1);
    glVertexAttribDivisor(2, 1);
    const particle_instance probe = {0};
    glBufferData(GL_ARRAY_BUFFER, sizeof(probe), &probe, GL_STREAM_DRAW);
    glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, sizeof(probe),
                          (const void*)(uintptr_t)offsetof(particle_instance, x));
    glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, sizeof(probe),
                          (const void*)(uintptr_t)offsetof(particle_instance, r));
    glUseProgram(inst_program);
    glEnable(GL_RASTERIZER_DISCARD);
    glDrawArraysInstanced(GL_QUADS, 0, 4, 1);
    GLenum probe_error = glGetError();
    if (!discard_enabled) glDisable(GL_RASTERIZER_DISCARD);
    glUseProgram((GLuint)previous_program);
    glBindVertexArray((GLuint)previous_vao);
    glBindBuffer(GL_ARRAY_BUFFER, (GLuint)previous_buffer);
    if (probe_error != GL_NO_ERROR) {
        printf("Particle drawing: legacy (instancing driver probe error 0x%x)\n", (unsigned)probe_error);
        inst_destroy();
        return FALSE;
    }
    /* Uniform samplers default to texture unit zero after successful link. */
    printf("Particle drawing: instanced compatibility-profile eligible batches enabled\n");
    return TRUE;
}

/* Convert compact records back only for trail/special state/context fallback.
 * Kept separate from the worker's common case to avoid per-particle repeated
 * legacy attribute writes. No simulation or RNG involved. */
static void inst_expand_legacy(particles_type *ps, int count)
{
    for (int n = 0; n < count; ++n) {
        const particle_instance *p = &ps->instances[n];
        GLfloat *v = ps->vertices + n * 8;
        GLshort *t = ps->texcoords + n * 8;
        GLfloat *c = ps->colors + n * 16;
        const GLfloat right = p->x + p->size, bottom = p->y + p->size;
        v[0] = p->x; v[1] = p->y;
        v[2] = right; v[3] = p->y;
        v[4] = right; v[5] = bottom;
        v[6] = p->x; v[7] = bottom;
        t[0] = 0; t[1] = 0; t[2] = 1; t[3] = 0;
        t[4] = 1; t[5] = 1; t[6] = 0; t[7] = 1;
        for (int k = 0; k < 4; ++k) {
            c[4*k] = p->r; c[4*k+1] = p->g;
            c[4*k+2] = p->b; c[4*k+3] = p->a;
        }
    }
}

static void draw_legacy_geometry(particles_type *ps)
{
    glTexCoordPointer(2, GL_SHORT, 0, ps->texcoords);
    glColorPointer(4, GL_FLOAT, 0, ps->colors);
    glVertexPointer(2, GL_FLOAT, 0, ps->vertices);
    int remaining = ps->batch_nb;
    while (remaining >= PARTICLES_PER_ARRAY) {
        glDrawArrays(GL_QUADS, remaining - PARTICLES_PER_ARRAY, PARTICLES_PER_ARRAY);
        remaining -= PARTICLES_PER_ARRAY;
    }
    if (remaining) glDrawArrays(GL_QUADS, 0, remaining);
}

#include "particle_coord_cache.h"

static bool inst_draw_geometry(particles_type *ps)
{
    /* Custom shaders and renderer states that invoke a shader are legacy only. */
    if (!ps->compact_batch || ps->shader || ps->fboalter || gl_c_shader ||
        !inst_ensure()) return FALSE;
    int count = ps->batch_nb / 4;
    if (!count) return TRUE;
    GLint previous_vao = 0, previous_buffer = 0;
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previous_vao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previous_buffer);
    glBindVertexArray(inst_vao);
    glBindBuffer(GL_ARRAY_BUFFER, inst_buffer);
    glBufferData(GL_ARRAY_BUFFER, (GLsizeiptr) count * sizeof(particle_instance),
                 ps->instances, GL_STREAM_DRAW);
    /* Use the verified core 2.0 pointer, not the engine's older ARB alias.
     * inst_draw_geometry only runs with gl_c_shader == 0. */
    glUseProgram(inst_program);
    gl_c_shader = inst_program;
    int remaining = count;
    const int particles_per_draw = PARTICLES_PER_ARRAY / 4;
    while (remaining > 0) {
        int n = remaining < particles_per_draw ? remaining : particles_per_draw;
        int first = remaining - n;
        size_t offset = (size_t)first * sizeof(particle_instance);
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, sizeof(particle_instance),
                              (const void*)(uintptr_t)(offset + offsetof(particle_instance,x)));
        glVertexAttribPointer(2, 4, GL_FLOAT, GL_FALSE, sizeof(particle_instance),
                              (const void*)(uintptr_t)(offset + offsetof(particle_instance,r)));
        glDrawArraysInstanced(GL_QUADS, 0, 4, n);
        ++nb_draws;
        if (inst_measure) ++inst_draws;
        remaining = first;
    }
    glUseProgram(0);
    gl_c_shader = 0;
    glBindVertexArray((GLuint)previous_vao);
    glBindBuffer(GL_ARRAY_BUFFER, (GLuint)previous_buffer);
    if (inst_measure) {
        ++inst_emitters;
        inst_particles += count;
        inst_upload += (uint64_t)count * sizeof(particle_instance);
    }
    return TRUE;
}

static int particles_fixture_instance_stats(lua_State *L)
{
    if (lua_isboolean(L,1)) {
        inst_measure = lua_toboolean(L,1);
        inst_emitters = inst_particles = inst_upload = inst_draws = 0;
        inst_legacy_emitters = inst_legacy_particles = 0;
    }
    lua_pushboolean(L, inst_ensure());
    lua_pushnumber(L, (lua_Number)inst_emitters);
    lua_pushnumber(L, (lua_Number)inst_particles);
    lua_pushnumber(L, (lua_Number)inst_upload);
    lua_pushnumber(L, (lua_Number)inst_draws);
    lua_pushnumber(L, (lua_Number)inst_legacy_emitters);
    lua_pushnumber(L, (lua_Number)inst_legacy_particles);
    return 7;
}



/********************************************
 ** Panic handling
 ********************************************/
static int particles_lua_panic_handler(lua_State *L)
{
	lua_getglobal(L, "__threaddata");
	particle_thread *pt = (particle_thread*)lua_touserdata(L, -1);
	lua_pop(L, 1);
	printf("Particle thread %d got a panic error, recovering: %s\n", pt->id, lua_tostring(L, -1));
	lua_pop(L, lua_gettop(L));
	longjmp(pt->panicjump, 1);
	return 0;
}
/********************************************/

static void getinitfield(lua_State *L, const char *key, int *min, int *max)
{
	lua_pushstring(L, key);
	lua_gettable(L, -2);

	lua_pushnumber(L, 1);
	lua_gettable(L, -2);
	*min = (int)lua_tonumber(L, -1);
	lua_pop(L, 1);

	lua_pushnumber(L, 2);
	lua_gettable(L, -2);
	*max = (int)lua_tonumber(L, -1);
	lua_pop(L, 1);

//	printf("%s :: %d %d\n", key, (int)*min, (int)*max);

	lua_pop(L, 1);
}

static int particles_flush_last(lua_State *L)
{
	while (pdls_head) {
		particle_draw_last *pdl = pdls_head;
		pdls_head = pdls_head->next;
		free(pdl);
	}
	return 0;
}

static int particles_main_fbo(lua_State *L)
{
	while (pdls_head) {
		particle_draw_last *pdl = pdls_head;
		pdls_head = pdls_head->next;
		free(pdl);
	}

	if (lua_isnil(L, 1)) {
		main_fbo = NULL;
		return 0;
	}

	lua_fbo *fbo = (lua_fbo*)auxiliar_checkclass(L, "gl{fbo}", 1);
	main_fbo = fbo;
	return 0;
}

// A queued emitter can be collected or cancelled before its first update.
static void free_emitter_definition(particles_type *ps)
{
	free((char*)ps->name_def);
	free((char*)ps->args);
	free(ps->bytecode);
	ps->name_def = ps->args = NULL;
	ps->bytecode = NULL;
	ps->bytecode_len = 0;
}

// Runs into main thread
static int particles_new(lua_State *L)
{
	const char *name_def = luaL_checkstring(L, 1);
	const char *args = luaL_checkstring(L, 2);
	// float zoom = luaL_checknumber(L, 3);
	int density = luaL_checknumber(L, 4);
	GLuint *texture = (GLuint*)auxiliar_checkclass(L, "gl{texture}", 5);
	shader_type *s = NULL;
	if (lua_isuserdata(L, 6)) s = (shader_type*)lua_touserdata(L, 6);
	bool fboalter = lua_toboolean(L, 7);
	size_t bytecode_len = 0;
	const char *bytecode = lua_type(L, 8) == LUA_TSTRING ? lua_tolstring(L, 8, &bytecode_len) : NULL;

	particles_type *ps = (particles_type*)lua_newuserdata(L, sizeof(particles_type));
	auxiliar_setclass(L, "core{particles}", -1);

	ps->lock = SDL_CreateMutex();
	ps->thread_lock = NULL;
	ps->name_def = strdup(name_def);
	ps->args = strdup(args);
	// The worker has its own Lua state. Copy the binary chunk for the queue
	// so the main thread can invalidate its cache even before the first update.
	ps->bytecode = bytecode_len ? malloc(bytecode_len) : NULL;
	ps->bytecode_len = ps->bytecode ? bytecode_len : 0;
	if (ps->bytecode) memcpy(ps->bytecode, bytecode, bytecode_len);
	ps->density = density;
	ps->alive = TRUE;
	ps->i_want_to_die = FALSE;
	ps->l = NULL;
	ps->texcoords = NULL;
	ps->vertices = NULL;
	ps->colors = NULL;
	ps->particles = NULL;
    ps->instances = NULL;
    ps->compact_batch = FALSE;
    ps->instance_requested = !s && !fboalter && inst_ensure();
	ps->init = FALSE;
	ps->texture = *texture;
	ps->shader = s;
	ps->fboalter = fboalter;
	ps->sub = NULL;
	ps->recompile = FALSE;
	ps->nb = 0;
	ps->fixture_tracked = fixture_visual;
	ps->fixture_drawn = FALSE;
	ps->fixture_submit_frame = fixture_frame;
	if (fixture_visual) ++fixture_submitted;

	thread_add(ps);
	return 1;
}

static int particles_set_sub(lua_State *L) 
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);
	particles_type *subps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 2);

	ps->sub = subps;

	return 0;
}

static void do_shift(particles_type *ps, float sx, float sy) {
	SDL_mutexP(ps->lock);

	if (ps->alive && ps->init && ps->particles) {
		int w;
		for (w = 0; w < ps->nb; w++)
		{
			particle_type *p = &ps->particles[w];
			if (!p) break;

			if (p->life > 0)
			{
				p->x += sx;
				p->ox += sx;
				p->y += sy;
				p->oy += sy;
			}
		}

		ps->recompile = TRUE;
	}

	SDL_mutexV(ps->lock);

	if (ps->sub) do_shift(ps->sub, sx, sy);
}

// Runs into main thread
static int particles_shift(lua_State *L)
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);
	float sx = lua_tonumber(L, 2) / ps->zoom;
	float sy = lua_tonumber(L, 3) / ps->zoom;
	if (!sx && !sy) return 0;
//	printf("shift, %fx%f, zoom %f\n", sx, sy, ps->zoom);

	do_shift(ps, sx, sy);

	return 0;
}

// Runs into main thread
static int particles_free(lua_State *L)
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);
	if (fixture_visual && ps->fixture_tracked && !ps->fixture_drawn) ++fixture_undrawn_free;
	// The worker can remove the list node while GC is waiting for its lock.
	// Only read ps->l once synchronized.
	if (ps->thread_lock) {
		if (async_submit && gc_yield) SDL_AtomicAdd(&gc_waiters,1);
		fixture_lock(ps->thread_lock,&fixture_wait_free,&fixture_free_calls);
		if (async_submit && gc_yield) SDL_AtomicAdd(&gc_waiters,-1);
	}

	ps->alive = FALSE;
	if (ps->l) ps->l->ps = NULL;
	ps->l = NULL;
	SDL_DestroyMutex(ps->lock);

	free_emitter_definition(ps);
	if (ps->texcoords) { free(ps->texcoords); ps->texcoords = NULL; }
	if (ps->vertices) { free(ps->vertices); ps->vertices = NULL; }
	if (ps->colors) { free(ps->colors); ps->colors = NULL; }
	if (ps->particles) { free(ps->particles); ps->particles = NULL; }
	if (ps->instances) { free(ps->instances); ps->instances = NULL; }

	if (ps->thread_lock) SDL_mutexV(ps->thread_lock);

	lua_pushnumber(L, 1);
	return 1;
}

// Runs into main thread
static int particles_is_alive(lua_State *L)
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);

	lua_pushboolean(L, ps->alive);
	return 1;
}

/* On-demand diagnostic for tests/profiling; no work in the render hot path. */
static int particles_stats(lua_State *L)
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);
	int initialized = FALSE, packed = FALSE, live = 0, slots = 0;
	if (ps->thread_lock) SDL_mutexP(ps->thread_lock);
	if (ps->init && ps->l && ps->particles) {
		initialized = TRUE;
		packed = ps->l->generator_packed;
		slots = ps->nb;
		for (int i = 0; i < slots; ++i) if (ps->particles[i].life > 0) ++live;
	}
	if (ps->thread_lock) SDL_mutexV(ps->thread_lock);
	lua_pushboolean(L, initialized);
	lua_pushboolean(L, packed);
	lua_pushinteger(L, live);
	lua_pushinteger(L, slots);
	return 4;
}

// Runs into main thread
static int particles_die(lua_State *L)
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);

	ps->i_want_to_die = TRUE;
	return 1;
}

// Runs into particles thread
static void particles_update(particles_type *ps, bool last, bool no_update)
{
	int w = 0;
	bool alive = FALSE;
	float zoom = 1;
	int vert_idx = 0, col_idx = 0;
	float i, j;
	float a;
	float lx, ly, lsize;

	if (last) SDL_mutexP(ps->lock);
	if (!ps->init || !ps->particles) {
		if (last) SDL_mutexV(ps->lock);
		return;
	}

	ps->recompile = FALSE;

	GLfloat *vertices = ps->vertices;
	GLfloat *colors = ps->colors;
	GLshort *texcoords = ps->texcoords;
    bool compact = last && ps->instances && ps->engine == ENGINE_POINTS;

	if (!no_update) ps->rotate += ps->rotate_v;

	for (w = 0; w < ps->nb; w++)
	{
		particle_type *p = &ps->particles[w];

		if (p->life > 0)
		{
			if (!no_update) {
				alive = TRUE;

				if (p->life != PARTICLE_ETERNAL) p->life--;

				p->ox = p->x;
				p->oy = p->y;

				p->x += p->xv;
				p->y += p->yv;

				if (p->vel)
				{
					p->x += cos(p->dir) * p->vel;
					p->y += sin(p->dir) * p->vel;
				}

				p->dir += p->dirv;
				p->vel += p->velv;
				p->r += p->rv;
				p->g += p->gv;
				p->b += p->bv;
				p->a += p->av;
				p->size += p->sizev;

				p->xv += p->xa;
				p->yv += p->ya;
				p->dirv += p->dira;
				p->velv += p->vela;
				p->rv += p->ra;
				p->gv += p->ga;
				p->bv += p->ba;
				p->av += p->aa;
				p->sizev += p->sizea;
			}

			if (last)
			{
                if (compact) {
                    if (!p->trail) {
                        /* Same rounded float origin as the old four corners. */
                        particle_instance *q = &ps->instances[vert_idx / 8];
                        q->x = p->x * zoom - p->size / 2;
                        q->y = p->y * zoom - p->size / 2;
                        q->size = p->size;
                        q->r = p->r; q->g = p->g;
                        q->b = p->b; q->a = p->a;
                        vert_idx += 8;
                        col_idx += 16;
                        continue;
                    }
                    /* A mixed trail frame needs the original vertices and
                     * order. Expand only the earlier compact prefix. */
                    inst_expand_legacy(ps, vert_idx / 8);
                    compact = FALSE;
                }
				if (ps->engine == ENGINE_LINES) {
					if (p->trail >= 0 && p->trail < ps->nb) {
						lx = ps->particles[p->trail].x;
						ly = ps->particles[p->trail].y;
						lsize = ps->particles[p->trail].size;
						a = atan2(p->y - ly, p->x - lx) + M_PI_2;
//						printf("%d: trailing from %d: %fx%f(%f) with angle %f to %fx%f(%f)\n",w, p->trail, lx,ly,lsize,a*180/M_PI,p->x,p->y,p->size);

						vertices[vert_idx] = lx + cos(a) * lsize / 2; vertices[vert_idx+1] = ly + sin(a) * lsize / 2;
						vertices[vert_idx+2] = lx - cos(a) * lsize / 2; vertices[vert_idx+3] = ly - sin(a) * lsize / 2;
						vertices[vert_idx+4] = p->x - cos(a) * p->size / 2; vertices[vert_idx+5] = p->y - sin(a) * p->size / 2;
						vertices[vert_idx+6] = p->x + cos(a) * p->size / 2; vertices[vert_idx+7] = p->y + sin(a) * p->size / 2;
					}
				} else {
					if (!p->trail)
					{
						i = p->x * zoom - p->size / 2;
						j = p->y * zoom - p->size / 2;

						vertices[vert_idx] = i; vertices[vert_idx+1] = j;
						vertices[vert_idx+2] = p->size + i; vertices[vert_idx+3] = j;
						vertices[vert_idx+4] = p->size + i; vertices[vert_idx+5] = p->size + j;
						vertices[vert_idx+6] = i; vertices[vert_idx+7] = p->size + j;
					}
					else
					{
						if ((p->ox <= p->x) && (p->oy <= p->y))
						{
							vertices[vert_idx+0] = 0 +  p->ox * zoom; vertices[vert_idx+1] = 0 +  p->oy * zoom;
							vertices[vert_idx+2] = p->size +  p->x * zoom; vertices[vert_idx+3] = 0 +  p->y * zoom;
							vertices[vert_idx+4] = p->size +  p->x * zoom; vertices[vert_idx+5] = p->size +  p->y * zoom;
							vertices[vert_idx+6] = 0 +  p->x * zoom; vertices[vert_idx+7] = p->size +  p->y * zoom;
						}
						else if ((p->ox <= p->x) && (p->oy > p->y))
						{
							vertices[vert_idx+0] = 0 +  p->x * zoom; vertices[vert_idx+1] = 0 +  p->y * zoom;
							vertices[vert_idx+2] = p->size +  p->x * zoom; vertices[vert_idx+3] = 0 +  p->y * zoom;
							vertices[vert_idx+4] = p->size +  p->x * zoom; vertices[vert_idx+5] = p->size +  p->y * zoom;
							vertices[vert_idx+6] = 0 +  p->ox * zoom; vertices[vert_idx+7] = p->size +  p->oy * zoom;
						}
						else if ((p->ox > p->x) && (p->oy <= p->y))
						{
							vertices[vert_idx+0] = 0 +  p->x * zoom; vertices[vert_idx+1] = 0 +  p->y * zoom;
							vertices[vert_idx+2] = p->size +  p->ox * zoom; vertices[vert_idx+3] = 0 +  p->oy * zoom;
							vertices[vert_idx+4] = p->size +  p->x * zoom; vertices[vert_idx+5] = p->size +  p->y * zoom;
							vertices[vert_idx+6] = 0 +  p->x * zoom; vertices[vert_idx+7] = p->size +  p->y * zoom;
						}
						else if ((p->ox > p->x) && (p->oy > p->y))
						{
							vertices[vert_idx+0] = 0 +  p->x * zoom; vertices[vert_idx+1] = 0 +  p->y * zoom;
							vertices[vert_idx+2] = p->size +  p->x * zoom; vertices[vert_idx+3] = 0 +  p->y * zoom;
							vertices[vert_idx+4] = p->size +  p->ox * zoom; vertices[vert_idx+5] = p->size +  p->oy * zoom;
							vertices[vert_idx+6] = 0 +  p->x * zoom; vertices[vert_idx+7] = p->size +  p->y * zoom;
						}
					}
				}

				/* Setup texture coords */
				texcoords[vert_idx] = 0; texcoords[vert_idx+1] = 0;
				texcoords[vert_idx+2] = 1; texcoords[vert_idx+3] = 0;
				texcoords[vert_idx+4] = 1; texcoords[vert_idx+5] = 1;
				texcoords[vert_idx+6] = 0; texcoords[vert_idx+7] = 1;

				/* Setup color */
				colors[col_idx] = p->r; colors[col_idx+1] = p->g; colors[col_idx+2] = p->b; colors[col_idx+3] = p->a;
				colors[col_idx+4] = p->r; colors[col_idx+5] = p->g; colors[col_idx+6] = p->b; colors[col_idx+7] = p->a;
				colors[col_idx+8] = p->r; colors[col_idx+9] = p->g; colors[col_idx+10] = p->b; colors[col_idx+11] = p->a;
				colors[col_idx+12] = p->r; colors[col_idx+13] = p->g; colors[col_idx+14] = p->b; colors[col_idx+15] = p->a;

				vert_idx += 8;
				col_idx += 16;
			}
		}
	}

	if (last)
	{
		ps->batch_nb = vert_idx / 2;
        ps->compact_batch = compact;
		if (!no_update) ps->alive = alive || ps->no_stop;

		SDL_mutexV(ps->lock);
	}
}

// Runs into main thread
static void particles_draw(particles_type *ps, float x, float y, float zoom) 
{
	/* A worker may retire an emitter between the visibility decision and draw.
	 * Read the array pointers and batch count only under their lifetime lock. */
	if (x < -10000) x = -10000;
	if (x > 10000) x = 10000;
	if (y < -10000) y = -10000;
	if (y > 10000) y = 10000;

	fixture_lock(ps->lock,&fixture_wait_draw,&fixture_draw_calls);
	if (!ps->alive || !ps->vertices || !ps->colors || !ps->texcoords) {
		SDL_mutexV(ps->lock);
		return;
	}
	if (fixture_visual && ps->fixture_tracked && !ps->fixture_drawn && ps->batch_nb>0) {
		unsigned lag=fixture_frame-ps->fixture_submit_frame;
		ps->fixture_drawn=TRUE;
		++fixture_drawn;
		fixture_lag_sum+=lag;
		if (lag>fixture_lag_max) fixture_lag_max=lag;
		++fixture_lag_buckets[lag<3 ? lag : 3];
	}

	if (ps->blend_mode == BLEND_SHINY) glBlendFunc(GL_SRC_ALPHA,GL_ONE);
	else if (ps->blend_mode == BLEND_ADDITIVE) glBlendFunc(GL_ONE, GL_ONE);
	else if (ps->blend_mode == BLEND_MIXED) glBlendFunc(GL_ONE, GL_ONE_MINUS_SRC_ALPHA);

	if (multitexture_active) tglActiveTexture(GL_TEXTURE0);
	tglBindTexture(GL_TEXTURE_2D, ps->texture);
	if (multitexture_active && main_fbo) {
		tglActiveTexture(GL_TEXTURE1);
		glBindTexture(GL_TEXTURE_2D, main_fbo->textures[0]);
	}
	glTranslatef(x, y, 0);
	glPushMatrix();
	glScalef(ps->zoom * zoom, ps->zoom * zoom, ps->zoom * zoom);
	glRotatef(ps->rotate, 0, 0, 1);

	if (ps->shader) useShader(ps->shader, 1, 1, main_fbo ? main_fbo->w : 1, main_fbo ? main_fbo->h : 1, 0, 0, 1, 1, 1, 1, 1, 1);

    if (!particle_coord_draw(ps) && !inst_draw_geometry(ps)) {
        if (ps->compact_batch) inst_expand_legacy(ps, ps->batch_nb / 4);
        draw_legacy_geometry(ps);
        if (inst_measure && ps->batch_nb) {
            ++inst_legacy_emitters;
            inst_legacy_particles += ps->batch_nb / 4;
        }
    }

	if (ps->shader) tglUseProgramObject(0);

	glPopMatrix();
	glTranslatef(-x, -y, 0);

	if (ps->blend_mode) glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);

	if (multitexture_active && main_fbo) {
		tglActiveTexture(GL_TEXTURE0);
	}

	SDL_mutexV(ps->lock);
}


/* Synthetic, paused snapshot A/B through the actual update and draw functions.
 * Creates a private color target; no visual RNG, worker wakeups, or combat
 * fixtures involved. The caller may inspect exact difference statistics. */
static int particles_fixture_instance_pixel_check(lua_State *L)
{
    if (!inst_ensure()) {
        lua_pushboolean(L,FALSE);
        lua_pushstring(L,"instancing unavailable or legacy mode");
        return 2;
    }
    enum { W = 128, H = 96, N = 531, BYTES = W * H * 4 };
    particles_type test;
    memset(&test, 0, sizeof(test));
    test.lock = SDL_CreateMutex();
    test.init = test.alive = TRUE;
    test.engine = ENGINE_POINTS;
    test.nb = N;
    test.zoom = 1.0f;
    test.instances = calloc(N,sizeof(particle_instance));
    test.particles = calloc(N,sizeof(particle_type));
    test.vertices = calloc(N*8,sizeof(GLfloat));
    test.colors = calloc(N*16,sizeof(GLfloat));
    test.texcoords = calloc(N*8,sizeof(GLshort));
    unsigned char *a = malloc(BYTES), *b = malloc(BYTES);
    GLfloat *legacy_v = malloc(N*8*sizeof(GLfloat));
    GLfloat *legacy_c = malloc(N*16*sizeof(GLfloat));
    GLshort *legacy_t = malloc(N*8*sizeof(GLshort));
    int tested = 0, differing_pixels = 0, differing_channels = 0, max_delta = 0;
    uint64_t sum_delta = 0;
    bool cpu_equal = FALSE, render_ok = FALSE;
    GLenum error = GL_NO_ERROR;
    if (!test.lock || !test.instances || !test.particles || !test.vertices ||
        !test.colors || !test.texcoords || !a || !b || !legacy_v ||
        !legacy_c || !legacy_t) goto done;

    for (int i=0; i<N; ++i) {
        particle_type *p = &test.particles[i];
        p->life = (i % 61 == 0) ? 0 : 11;
        p->x = (i * 11 % 83) * .83f + .22f;
        p->y = (i * 17 % 62) * .71f + .35f;
        p->size = (i % 13 + 2) * .68f;
        p->r = (i % 19) / 15.f - .1f;
        p->g = (i % 17) / 13.f - .1f;
        p->b = (i % 11) / 9.f - .1f;
        p->a = (i % 23) / 19.f - .1f;
    }
    particles_update(&test, TRUE, TRUE);
    int vertices = test.batch_nb;
    if (!test.compact_batch || vertices <= PARTICLES_PER_ARRAY * 2) goto done;
    particle_instance *snap = test.instances;
    test.instances = NULL;
    particles_update(&test, TRUE, TRUE);
    test.instances = snap;
    if (test.batch_nb != vertices || test.compact_batch) goto done;
    memcpy(legacy_v,test.vertices,vertices*2*sizeof(GLfloat));
    memcpy(legacy_c,test.colors,vertices*4*sizeof(GLfloat));
    memcpy(legacy_t,test.texcoords,vertices*2*sizeof(GLshort));
    inst_expand_legacy(&test, vertices/4);
    cpu_equal = !memcmp(legacy_v,test.vertices,vertices*2*sizeof(GLfloat)) &&
                !memcmp(legacy_c,test.colors,vertices*4*sizeof(GLfloat)) &&
                !memcmp(legacy_t,test.texcoords,vertices*2*sizeof(GLshort));
    if (!cpu_equal) goto done;

    GLint old_program, old_draw_fbo, old_read_fbo, old_vao, old_array,
        old_pack, old_unpack, old_mode, old_active, old_client_active;
    glGetIntegerv(GL_CURRENT_PROGRAM,&old_program);
    glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&old_draw_fbo);
    glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&old_read_fbo);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING,&old_vao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING,&old_array);
    glGetIntegerv(GL_PIXEL_PACK_BUFFER_BINDING,&old_pack);
    glGetIntegerv(GL_PIXEL_UNPACK_BUFFER_BINDING,&old_unpack);
    glGetIntegerv(GL_MATRIX_MODE,&old_mode);
    glGetIntegerv(GL_ACTIVE_TEXTURE,&old_active);
    glGetIntegerv(GL_CLIENT_ACTIVE_TEXTURE,&old_client_active);
    if (old_vao) goto done; /* engine's legacy VAO is zero */
    GLuint cached_shader=gl_c_shader, cached_texture=gl_c_texture;
    GLenum cached_unit=gl_c_texture_unit;
    GLfloat *cached_v=gl_c_vertices_ptr,*cached_c=gl_c_colors_ptr,*cached_t=gl_c_texcoords_ptr;
    int cached_vn=gl_c_vertices_nb,cached_cn=gl_c_colors_nb,cached_tn=gl_c_texcoords_nb;
    lua_fbo *cached_fbo = main_fbo;
    bool cached_measure = inst_measure;
    GLuint tex=0, target=0, fbo=0;
    glPushAttrib(GL_ALL_ATTRIB_BITS);
    glPushClientAttrib(GL_CLIENT_ALL_ATTRIB_BITS);
    glBindBuffer(GL_ARRAY_BUFFER,0);
    glBindBuffer(GL_PIXEL_PACK_BUFFER,0);
    glBindBuffer(GL_PIXEL_UNPACK_BUFFER,0);
    glPixelStorei(GL_PACK_ALIGNMENT,1);
    glPixelStorei(GL_UNPACK_ALIGNMENT,1);
    glUseProgram(0);
    gl_c_shader=0;
    glActiveTexture(GL_TEXTURE0);
    glClientActiveTexture(GL_TEXTURE0);
    gl_c_texture_unit=GL_TEXTURE0;
    gl_c_texture=0;
    main_fbo=NULL;
    inst_measure=FALSE;

    glGenTextures(1,&target);
    glBindTexture(GL_TEXTURE_2D,target);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,W,H,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
    glGenFramebuffers(1,&fbo);
    glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,target,0);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE) goto restore;
    glDrawBuffer(GL_COLOR_ATTACHMENT0);
    glReadBuffer(GL_COLOR_ATTACHMENT0);
    glGenTextures(1,&tex);
    glBindTexture(GL_TEXTURE_2D,tex);
    gl_c_texture=tex;
    unsigned char source[8*8*4];
    for (int i=0;i<64;++i) {
        source[i*4]=(i*29)%256; source[i*4+1]=(i*37)%256;
        source[i*4+2]=(i*17)%256; source[i*4+3]=(i*23)%256;
    }
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,8,8,0,GL_RGBA,GL_UNSIGNED_BYTE,source);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_LINEAR);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
    test.texture=tex;
    glEnable(GL_TEXTURE_2D);
    glTexEnvi(GL_TEXTURE_ENV,GL_TEXTURE_ENV_MODE,GL_MODULATE);
    glDisable(GL_DEPTH_TEST); glDisable(GL_SCISSOR_TEST);
    glDisable(GL_ALPHA_TEST); glDisable(GL_FOG); glDisable(GL_LIGHTING); glDisable(GL_CULL_FACE);
    glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
    glEnable(GL_BLEND);
    glEnableClientState(GL_VERTEX_ARRAY); glEnableClientState(GL_TEXTURE_COORD_ARRAY);
    glEnableClientState(GL_COLOR_ARRAY);
    glViewport(0,0,W,H);
    glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity(); glOrtho(0,W,H,0,-1001,1001);
    glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity();
    glMatrixMode(GL_TEXTURE); glPushMatrix(); glLoadIdentity();
    glMatrixMode(GL_MODELVIEW);
    gl_c_vertices_ptr=gl_c_colors_ptr=gl_c_texcoords_ptr=NULL;
    gl_c_vertices_nb=gl_c_colors_nb=gl_c_texcoords_nb=0;
    while (glGetError()!=GL_NO_ERROR) {} /* isolate draw errors for this test */

    for (int transform=0;transform<2;++transform) {
        test.rotate=transform ? 17.25f : 0.f;
        test.zoom=transform ? 1.13f : 1.f;
        for (int blend=BLEND_NORMAL;blend<=BLEND_MIXED;++blend) {
            test.blend_mode=blend;
            for (int inst=0;inst<2;++inst) {
                glMatrixMode(GL_MODELVIEW); glLoadIdentity();
                glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
                glClearColor(.12f,.23f,.34f,.7f); glClear(GL_COLOR_BUFFER_BIT);
                test.compact_batch=inst != 0;
                particles_draw(&test,9.25f,5.5f,transform ? 1.07f : 1.f);
                glReadPixels(0,0,W,H,GL_RGBA,GL_UNSIGNED_BYTE,inst ? b : a);
            }
            ++tested;
            for (int px=0;px<W*H;++px) {
                bool diff=FALSE;
                for (int n=0;n<4;++n) {
                    int delta=abs((int)a[4*px+n]-(int)b[4*px+n]);
                    if (delta) { ++differing_channels; diff=TRUE; }
                    if (delta>max_delta) max_delta=delta;
                    sum_delta += delta;
                }
                if (diff) ++differing_pixels;
            }
        }
    }
    error=glGetError();
    render_ok = error == GL_NO_ERROR && tested == 8;
    glMatrixMode(GL_TEXTURE); glPopMatrix();
    glMatrixMode(GL_MODELVIEW); glPopMatrix();
    glMatrixMode(GL_PROJECTION); glPopMatrix();
restore:
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER,(GLuint)old_draw_fbo);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,(GLuint)old_read_fbo);
    if (fbo) glDeleteFramebuffers(1,&fbo);
    if (target) glDeleteTextures(1,&target);
    if (tex) glDeleteTextures(1,&tex);
    glPopClientAttrib();
    glPopAttrib();
    glBindVertexArray((GLuint)old_vao);
    glBindBuffer(GL_ARRAY_BUFFER,(GLuint)old_array);
    glBindBuffer(GL_PIXEL_PACK_BUFFER,(GLuint)old_pack);
    glBindBuffer(GL_PIXEL_UNPACK_BUFFER,(GLuint)old_unpack);
    glUseProgram((GLuint)old_program);
    glActiveTexture((GLenum)old_active);
    glClientActiveTexture((GLenum)old_client_active);
    glMatrixMode((GLenum)old_mode);
    gl_c_shader=cached_shader; gl_c_texture=cached_texture;
    gl_c_texture_unit=cached_unit;
    gl_c_vertices_ptr=cached_v; gl_c_colors_ptr=cached_c; gl_c_texcoords_ptr=cached_t;
    gl_c_vertices_nb=cached_vn; gl_c_colors_nb=cached_cn; gl_c_texcoords_nb=cached_tn;
    main_fbo=cached_fbo; inst_measure=cached_measure;
done:
    free(test.instances);free(test.particles);free(test.vertices);free(test.colors);free(test.texcoords);
    free(a);free(b);free(legacy_v);free(legacy_c);free(legacy_t);
    if (test.lock) SDL_DestroyMutex(test.lock);
    lua_pushboolean(L,render_ok && cpu_equal);
    lua_pushboolean(L,cpu_equal);
    lua_pushinteger(L,tested);
    lua_pushinteger(L,test.batch_nb/4);
    lua_pushinteger(L,differing_pixels);
    lua_pushinteger(L,differing_channels);
    lua_pushinteger(L,max_delta);
    lua_pushnumber(L,(lua_Number)sum_delta);
    lua_pushinteger(L,error);
    return 9;
}

/* Real production particle path: shader phase and geometry held fixed;
 * draw independent palette textures and colors at distinct screen offsets. */
static int particles_fixture_coord_pixel_check(lua_State *L)
{
    /* Program clones carry their own metatable, as the production native
     * useShader interface already expects raw full userdata. */
    shader_type *shader=lua_type(L,1)==LUA_TUSERDATA && lua_objlen(L,1)>=sizeof(shader_type)
        ? (shader_type*)lua_touserdata(L,1) : NULL;
    if (!shader || !shader->coord_family || !GLEW_VERSION_3_0 || !GLEW_ARB_texture_float) {
        lua_pushboolean(L,FALSE); lua_pushstring(L,"coord shader/float FBO unavailable"); return 2;
    }
    luaL_checktype(L,2,LUA_TTABLE);
    enum {W=256,H=192,BYTES=W*H*4};
    GLuint textures[16]; int ntex=lua_objlen(L,2);
    if (ntex<2 || ntex>16) return luaL_error(L,"expected 2..16 palette textures");
    for (int i=0;i<ntex;++i) {
        lua_rawgeti(L,2,i+1);
        textures[i]=*(GLuint*)auxiliar_checkclass(L,"gl{texture}",-1);
        lua_pop(L,1);
    }
    GLfloat vertices[]={0,0,96,0,96,96,0,96};
    GLshort uvs[]={0,0,1,0,1,1,0,1};
    GLfloat colors[16];
    particles_type ps;
    memset(&ps,0,sizeof(ps)); ps.lock=SDL_CreateMutex();
    ps.init=ps.alive=TRUE; ps.engine=ENGINE_POINTS; ps.nb=1; ps.batch_nb=4;
    ps.zoom=1; ps.vertices=vertices; ps.texcoords=uvs; ps.colors=colors; ps.shader=shader;
    unsigned char *a=malloc(BYTES), *b=malloc(BYTES);
    GLint old_program, old_draw, old_read, old_vao, old_array, old_pack, old_unpack,
          old_mode, old_active, old_client_active, old_clamp;
    GLuint target=0, fbo=0;
    int tested=0, diffpix=0, max_delta=0, visible=0;
    uint64_t sum_delta=0, before_fills=coord_fills, before_hits=coord_hits;
    bool enabled=particle_coord_enabled(), render_ok=FALSE;
    GLenum err=GL_NO_ERROR;
    if (!a || !b || !ps.lock) goto done;
    glGetIntegerv(GL_CURRENT_PROGRAM,&old_program);
    glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&old_draw);
    glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&old_read);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING,&old_vao);
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING,&old_array);
    glGetIntegerv(GL_PIXEL_PACK_BUFFER_BINDING,&old_pack);
    glGetIntegerv(GL_PIXEL_UNPACK_BUFFER_BINDING,&old_unpack);
    glGetIntegerv(GL_MATRIX_MODE,&old_mode);
    glGetIntegerv(GL_ACTIVE_TEXTURE,&old_active);
    glGetIntegerv(GL_CLIENT_ACTIVE_TEXTURE,&old_client_active);
    glGetIntegerv(GL_CLAMP_FRAGMENT_COLOR,&old_clamp);
    if (old_vao) goto done;
    GLuint cached_shader=gl_c_shader, cached_texture=gl_c_texture;
    GLenum cached_unit=gl_c_texture_unit;
    GLfloat *cached_v=gl_c_vertices_ptr,*cached_c=gl_c_colors_ptr,*cached_t=gl_c_texcoords_ptr;
    int cached_vn=gl_c_vertices_nb,cached_cn=gl_c_colors_nb,cached_tn=gl_c_texcoords_nb;
    lua_fbo *cached_fbo=main_fbo;
    glPushAttrib(GL_ALL_ATTRIB_BITS); glPushClientAttrib(GL_CLIENT_ALL_ATTRIB_BITS);
    glBindBuffer(GL_ARRAY_BUFFER,0); glBindBuffer(GL_PIXEL_PACK_BUFFER,0);
    glBindBuffer(GL_PIXEL_UNPACK_BUFFER,0); glPixelStorei(GL_PACK_ALIGNMENT,1);
    glUseProgram(0); gl_c_shader=0;
    glActiveTexture(GL_TEXTURE0); glClientActiveTexture(GL_TEXTURE0);
    gl_c_texture_unit=GL_TEXTURE0; gl_c_texture=0; main_fbo=NULL;
    glGenTextures(1,&target); glBindTexture(GL_TEXTURE_2D,target);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
    glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA8,W,H,0,GL_RGBA,GL_UNSIGNED_BYTE,NULL);
    glGenFramebuffers(1,&fbo); glBindFramebuffer(GL_FRAMEBUFFER,fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,target,0);
    if (glCheckFramebufferStatus(GL_FRAMEBUFFER)!=GL_FRAMEBUFFER_COMPLETE) goto restore;
    glDrawBuffer(GL_COLOR_ATTACHMENT0); glReadBuffer(GL_COLOR_ATTACHMENT0);
    glEnable(GL_TEXTURE_2D); glTexEnvi(GL_TEXTURE_ENV,GL_TEXTURE_ENV_MODE,GL_MODULATE);
    glDisable(GL_DEPTH_TEST); glDisable(GL_SCISSOR_TEST); glDisable(GL_ALPHA_TEST);
    glDisable(GL_FOG); glDisable(GL_LIGHTING); glDisable(GL_CULL_FACE);
    glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE); glEnable(GL_BLEND);
    glEnableClientState(GL_VERTEX_ARRAY); glEnableClientState(GL_TEXTURE_COORD_ARRAY); glEnableClientState(GL_COLOR_ARRAY);
    glViewport(0,0,W,H);
    glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity(); glOrtho(0,W,H,0,-1001,1001);
    glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity();
    glMatrixMode(GL_TEXTURE); glPushMatrix(); glLoadIdentity(); glMatrixMode(GL_MODELVIEW);
    gl_c_vertices_ptr=gl_c_colors_ptr=gl_c_texcoords_ptr=NULL;
    gl_c_vertices_nb=gl_c_colors_nb=gl_c_texcoords_nb=0;
    while(glGetError()!=GL_NO_ERROR) {} /* scope prior errors out of this visual test */
    /* Force actual independent palette reuse: same phase/grid, varied source
     * texture, tint, blend mode, and integer translation. */
    particle_coord_reset_gl();
    for (int i=0;i<(ntex*2<10?10:ntex*2);++i) {
        ps.texture=textures[i%ntex]; ps.blend_mode=i%4;
        for (int k=0;k<4;++k) {
            colors[k*4]=.8f; colors[k*4+1]=.5f; colors[k*4+2]=.9f;
            colors[k*4+3]=.9f-(i%5)*.13f;
        }
        const float x=8.f+(i%4)*28.f, y=12.f+(i%3)*23.f;
        for (int mode=0;mode<2;++mode) {
            glMatrixMode(GL_MODELVIEW); glLoadIdentity();
            glBlendFunc(GL_SRC_ALPHA,GL_ONE_MINUS_SRC_ALPHA);
            glClearColor(.12f,.23f,.34f,.7f); glClear(GL_COLOR_BUFFER_BIT);
            coord_enabled=mode;
            particles_draw(&ps,x,y,1.f);
            glReadPixels(0,0,W,H,GL_RGBA,GL_UNSIGNED_BYTE,mode?b:a);
        }
        ++tested;
        bool changed=FALSE;
        for (int px=0;px<W*H;++px) {
            bool diff=FALSE;
            for (int k=0;k<4;++k) {
                int delta=abs((int)a[4*px+k]-(int)b[4*px+k]);
                if (a[4*px+k]!=a[k]) changed=TRUE;
                if (delta) diff=TRUE;
                if (delta>max_delta) max_delta=delta;
                sum_delta+=delta;
            }
            if (diff) ++diffpix;
        }
        if (changed) ++visible;
    }
    err=glGetError();
    render_ok=err==GL_NO_ERROR && coord_fills>before_fills && coord_hits>before_hits && visible>0 && max_delta<=1;
    glMatrixMode(GL_TEXTURE); glPopMatrix();
    glMatrixMode(GL_MODELVIEW); glPopMatrix(); glMatrixMode(GL_PROJECTION); glPopMatrix();
restore:
    glBindFramebuffer(GL_DRAW_FRAMEBUFFER,(GLuint)old_draw);
    glBindFramebuffer(GL_READ_FRAMEBUFFER,(GLuint)old_read);
    if (fbo) glDeleteFramebuffers(1,&fbo);
    if (target) glDeleteTextures(1,&target);
    glPopClientAttrib(); glPopAttrib();
    glBindVertexArray((GLuint)old_vao); glBindBuffer(GL_ARRAY_BUFFER,(GLuint)old_array);
    glBindBuffer(GL_PIXEL_PACK_BUFFER,(GLuint)old_pack); glBindBuffer(GL_PIXEL_UNPACK_BUFFER,(GLuint)old_unpack);
    glUseProgram((GLuint)old_program); glActiveTexture((GLenum)old_active);
    glClientActiveTexture((GLenum)old_client_active); glMatrixMode((GLenum)old_mode);
    glClampColor(GL_CLAMP_FRAGMENT_COLOR,(GLenum)old_clamp);
    gl_c_shader=cached_shader; gl_c_texture=cached_texture; gl_c_texture_unit=cached_unit;
    gl_c_vertices_ptr=cached_v; gl_c_colors_ptr=cached_c; gl_c_texcoords_ptr=cached_t;
    gl_c_vertices_nb=cached_vn; gl_c_colors_nb=cached_cn; gl_c_texcoords_nb=cached_tn;
    main_fbo=cached_fbo;
done:
    coord_enabled=enabled;
    free(a); free(b); if (ps.lock) SDL_DestroyMutex(ps.lock);
    lua_pushboolean(L,render_ok); lua_pushinteger(L,tested);
    lua_pushinteger(L,visible); lua_pushinteger(L,diffpix); lua_pushinteger(L,max_delta);
    lua_pushnumber(L,(lua_Number)sum_delta);
    lua_pushnumber(L,(lua_Number)(coord_fills-before_fills));
    lua_pushnumber(L,(lua_Number)(coord_hits-before_hits));
    lua_pushinteger(L,err);
    return 9;
}

// Runs into main thread
static int particles_to_screen(lua_State *L)
{
	particles_type *ps = (particles_type*)auxiliar_checkclass(L, "core{particles}", 1);
	float x = luaL_checknumber(L, 2);
	float y = luaL_checknumber(L, 3);
	bool show = lua_toboolean(L, 4);
	float zoom = lua_isnumber(L, 5) ? lua_tonumber(L, 5) : 1;
	if (!show || !ps->init) return 0;
	if (!ps->texture) return 0;

	if (ps->recompile) particles_update(ps, TRUE, TRUE);

	if (ps->fboalter) {
		particle_draw_last *pdl = malloc(sizeof(particle_draw_last));
		pdl->ps = ps;
		pdl->x = x;
		pdl->y = y;
		pdl->zoom = zoom;
		pdl->next = pdls_head;
		pdls_head = pdl;
		return 0;
	}
	particles_draw(ps, x, y, zoom);

	if (ps->sub) {
		ps = ps->sub;
		if (ps->fboalter) {
			particle_draw_last *pdl = malloc(sizeof(particle_draw_last));
			pdl->ps = ps;
			pdl->x = x;
			pdl->y = y;
			pdl->zoom = zoom;
			pdl->next = pdls_head;
			pdls_head = pdl;
		}
		else particles_draw(ps, x, y, zoom);
	}
	return 0;
}

// Runs into main thread
static int particles_draw_last(lua_State *L)
{
	if (!pdls_head) return 0;
	while (pdls_head) {
		particle_draw_last *pdl = pdls_head;
		particles_draw(pdl->ps, pdl->x, pdl->y, pdl->zoom);
		pdls_head = pdls_head->next;
		free(pdl);
	}
	return 0;
}

// Runs into particles thread
static int particles_emit(lua_State *L)
{
	plist *l = (plist*)lua_touserdata(L, lua_upvalueindex(1)); // The first upvalue, store in the closure, is the particle's plist
	particles_type *ps = l->ps;
	if (!ps || !ps->init) return 0;
	int nb = luaL_checknumber(L, 2);
	if (!nb) {
		lua_pushnumber(L, 0);
		return 1;
	}
//	printf("Emitting %d particles out of %d for system %x\n", nb, ps->nb, (int)ps);

	nb = (nb * ps->density) / 100;
	if (!nb) nb = 1;

	int emited = 0;
	int i;
	for (i = 0; i < ps->nb; i++)
	{
		particle_type *p = &ps->particles[i];

		if (!p->life)
		{
			if (l->generator_ref == LUA_NOREF)
			{
				p->life = rng(ps->life_min, ps->life_max);
				p->size = rng(ps->size_min, ps->size_max);
				p->sizev = rng(ps->sizev_min, ps->sizev_max);
				p->sizea = rng(ps->sizea_min, ps->sizea_max);

				p->x = p->y = 0;

				float angle = rng(ps->angle_min, ps->angle_max) * M_PI / 180;
				float v = rng(ps->anglev_min, ps->anglev_max) / ps->base;
				float a = rng(ps->anglea_min, ps->anglea_max) / ps->base;
				p->xa = cos(angle) * a;
				p->ya = sin(angle) * a;
				p->xv = cos(angle) * v;
				p->yv = sin(angle) * v;

				p->dir = 0;
				p->dirv = 0;
				p->dira = 0;
				p->vel = 0;
				p->velv = 0;
				p->vela = 0;

				p->r = rng(ps->r_min, ps->r_max) / 255.0f;
				p->g = rng(ps->g_min, ps->g_max) / 255.0f;
				p->b = rng(ps->b_min, ps->b_max) / 255.0f;
				p->a = rng(ps->a_min, ps->a_max) / 255.0f;

				p->rv = rng(ps->rv_min, ps->rv_max) / ps->base;
				p->gv = rng(ps->gv_min, ps->gv_max) / ps->base;
				p->bv = rng(ps->bv_min, ps->bv_max) / ps->base;
				p->av = rng(ps->av_min, ps->av_max) / ps->base;

				p->ra = rng(ps->ra_min, ps->ra_max) / ps->base;
				p->ga = rng(ps->ga_min, ps->ga_max) / ps->base;
				p->ba = rng(ps->ba_min, ps->ba_max) / ps->base;
				p->aa = rng(ps->aa_min, ps->aa_max) / ps->base;
				p->trail = FALSE;
			}
			else
			{
				te4_particle_generate(L, l->generator_ref, l->generator_packed, i, p);
			}
			p->ox = p->x;
			p->oy = p->y;

			nb--;
			emited++;
			if (!nb) break;
		}
	}
    /* One atomic addition per emit batch, never per particle.  Disabled in
     * ordinary play.  Counts attempted generation including nil returns. */
    if (generator_stats_enabled && emited) {
        SDL_atomic_t *counter = l->generator_ref == LUA_NOREF ? &generated_native :
            (l->generator_packed ? &generated_packed : &generated_named);
        SDL_AtomicAdd(counter,emited);
    }
	lua_pushnumber(L, emited);
	return 1;
}

static int particles_fixture_generator_stats(lua_State *L)
{
    if (lua_toboolean(L,1)) {
        SDL_AtomicSet(&generated_packed,0);
        SDL_AtomicSet(&generated_named,0);
        SDL_AtomicSet(&generated_native,0);
    }
    lua_pushboolean(L,particle_packed_enabled);
    lua_pushboolean(L,generator_stats_enabled);
    lua_pushnumber(L,(lua_Number)(Uint32)SDL_AtomicGet(&generated_packed));
    lua_pushnumber(L,(lua_Number)(Uint32)SDL_AtomicGet(&generated_named));
    lua_pushnumber(L,(lua_Number)(Uint32)SDL_AtomicGet(&generated_native));
    return 5;
}

/* The definition is also executed on the main thread to obtain texture
 * and shader metadata. Protect the scope so a Lua error cannot leave the
 * caller's gameplay stream switched to visual mode. */
static int particles_visual_call(lua_State *L)
{
	luaL_checktype(L, 1, LUA_TFUNCTION);
	int nargs = lua_gettop(L) - 1;
	sfmt_enter_visual(0);
	int status = lua_pcall(L, nargs, LUA_MULTRET, 0);
	sfmt_leave_visual();
	if (status) return lua_error(L);
	return lua_gettop(L);
}

/* Benchmark-only: hold existing worker mutexes for a short protected
 * snapshot restore, not for combat or rendering. The original engine's
 * shared RNG can otherwise be modified during the state copy. */
static int particles_fixture_call(lua_State *L)
{
	luaL_checktype(L, 1, LUA_TFUNCTION);
	int nargs=lua_gettop(L)-1;
	for (int i=0;i<nb_threads;i++) SDL_mutexP(threads[i].lock);
	int status=lua_pcall(L,nargs,LUA_MULTRET,0);
	for (int i=nb_threads-1;i>=0;i--) SDL_mutexV(threads[i].lock);
	if (status) return lua_error(L);
	return lua_gettop(L);
}

/* Test-only read of queued nodes; never walks the worker-owned list. */
static int particles_fixture_pending(lua_State *L)
{
	int count=0;
	for (int i=0;i<nb_threads;i++) {
		particle_thread *pt=&threads[i];
		if (!pt->pending_lock) continue;
		SDL_mutexP(pt->pending_lock);
		for (plist *l=pt->pending_head;l;l=l->next) ++count;
		SDL_mutexV(pt->pending_lock);
	}
	lua_pushboolean(L,async_submit);
	lua_pushinteger(L,count);
	return 2;
}

static const struct luaL_Reg particleslib[] =
{
	{"newEmitter", particles_new},
	{"fixtureCall", particles_fixture_call},
	{"fixtureLocks", particles_fixture_locks},
	{"fixturePending", particles_fixture_pending},
	{"fixtureVisual", particles_fixture_visual},
	{"fixtureVisualFrame", particles_fixture_visual_frame},
    {"fixtureInstanceStats", particles_fixture_instance_stats},
    {"fixtureGeneratorStats", particles_fixture_generator_stats},
    {"fixtureCoordCacheEnabled", particles_fixture_coord_enabled},
    {"fixtureCoordCacheStats", particles_fixture_coord_stats},
    {"fixtureCoordCachePixelCheck", particles_fixture_coord_pixel_check},
    {"fixtureInstancePixelCheck", particles_fixture_instance_pixel_check},
	{"visualCall", particles_visual_call},
	{"defineFramebuffer", particles_main_fbo},
	{"flushLast", particles_flush_last},
	{"drawAlterings", particles_draw_last},
	{NULL, NULL},
};

static const struct luaL_Reg particles_reg[] =
{
	{"__gc", particles_free},
	{"toScreen", particles_to_screen},
	{"isAlive", particles_is_alive},
	{"stats", particles_stats},
	{"setSub", particles_set_sub},
	{"shift", particles_shift},
	{"die", particles_die},
	{NULL, NULL},
};

int luaopen_particles(lua_State *L)
{
	auxiliar_newclass(L, "core{particles}", particles_reg);
	luaL_openlib(L, "core.particles", particleslib, 0);
	lua_pushstring(L, "ETERNAL");
	lua_pushnumber(L, PARTICLE_ETERNAL);
	lua_rawset(L, -3);

	lua_pushstring(L, "ENGINE_LINES");
	lua_pushnumber(L, ENGINE_LINES);
	lua_rawset(L, -3);

	lua_pushstring(L, "ENGINE_POINTS");
	lua_pushnumber(L, ENGINE_POINTS);
	lua_rawset(L, -3);

	lua_pushstring(L, "BLEND_NORMAL");
	lua_pushnumber(L, BLEND_NORMAL);
	lua_rawset(L, -3);

	lua_pushstring(L, "BLEND_SHINY");
	lua_pushnumber(L, BLEND_SHINY);
	lua_rawset(L, -3);

	lua_pushstring(L, "BLEND_ADDITIVE");
	lua_pushnumber(L, BLEND_ADDITIVE);
	lua_rawset(L, -3);

	lua_pushstring(L, "BLEND_MIXED");
	lua_pushnumber(L, BLEND_MIXED);
	lua_rawset(L, -3);

	lua_pop(L, 1);

	// Make a table to store all textures
	lua_newtable(L);
	textures_ref = luaL_ref(L, LUA_REGISTRYINDEX);

	return 1;
}

/*********************************************************
 ** Multithread particle code
 *********************************************************/

// Runs on particles thread
void thread_particle_run(particle_thread *pt, plist *l)
{
	lua_State *L = pt->L;
	particles_type *ps = l->ps;
	if (!ps || !ps->l || !ps->init || !ps->alive || ps->i_want_to_die) return;

	if (setjmp(pt->panicjump) == 0) {
		// Update
		lua_getglobal(L, "__fcts");
		lua_pushnumber(L, l->updator_ref);
		lua_rawget(L, -2);
		lua_pushnumber(L, l->emit_ref);
		lua_rawget(L, -3);

		if (!lua_isfunction(L, -2) || !lua_istable(L, -1)) {
	//		printf("L(%x) Particle updater error %x (%d, %d) is nil: %s / %s\n", (int)L, (int)l, l->updator_ref, l->emit_ref, lua_tostring(L, -1), lua_tostring(L, -2));
			lua_pop(L, 2);
		}
		else {
			bool run = FALSE;
			lua_pushstring(L, "ps");
			lua_rawget(L, -2);
			if (!lua_isnil(L, -1)) run = TRUE;
			lua_pop(L, 1);

			if (run) {
				if (lua_pcall(L, 1, 0, 0))
				{
	//				printf("L(%x) Particle updater error %x (%d, %d): %s\n", (int)L, (int)l, l->updator_ref, l->emit_ref, lua_tostring(L, -1));
	//				ps->i_want_to_die = TRUE;
					lua_pop(L, 1);
				}
			}
		}
		lua_pop(L, 1); // global table

		particles_update(ps, TRUE, FALSE);
	} else {
		// We panic'ed! This particule is borked and needs to die
		ps->i_want_to_die = TRUE;
	}
}

// Runs on particles thread
extern int docall (lua_State *L, int narg, int nret);
void thread_particle_init(particle_thread *pt, plist *l)
{
	lua_State *L = pt->L;
	particles_type *ps = l->ps;
	int tile_w, tile_h;
	int base_size = 0;

	// Load the particle definition
	// Returns: generator_fct:1, update_fct:2, max:3, gl:4, no_stop:5
	// Older callers only supply the virtual file path.
	int status = ps->bytecode
		? luaL_loadbuffer(L, ps->bytecode, ps->bytecode_len, ps->name_def)
		: luaL_loadfile(L, ps->name_def);
	if (!status)
	{
		// Make a new table to serve as environment for the function
		lua_newtable(L);
		if (!luaL_loadstring(L, ps->args))
		{
			lua_pushvalue(L, -2); // Copy the evn table
			lua_setfenv(L, -2); // Set it as the function env
			if (lua_pcall(L, 0, 0, 0))
			{
				printf("Particle args init error %x (%s): %s\n", (int)l, ps->args, lua_tostring(L, -1));
				lua_pop(L, 1);
			}
		}
		else
		{
			lua_pop(L, 1);
			printf("Loading particle arguments failed: %s\n", ps->args);
		}

		// Copy tile_w and tile_h for compatibility with old code
		lua_pushstring(L, "engine");
		lua_newtable(L);

		lua_pushstring(L, "Map");
		lua_newtable(L);

		lua_pushstring(L, "tile_w");
		lua_pushstring(L, "tile_w");
		lua_gettable(L, -7);
		tile_w = lua_tonumber(L, -1);
		lua_settable(L, -3);
		lua_pushstring(L, "tile_h");
		lua_pushstring(L, "tile_h");
		lua_gettable(L, -7);
		tile_h = lua_tonumber(L, -1);
		lua_settable(L, -3);

		lua_settable(L, -3);
		lua_settable(L, -3);

		// The metatable which references the global space
		lua_newtable(L);
		lua_pushstring(L, "__index");
		lua_pushvalue(L, LUA_GLOBALSINDEX);
		lua_settable(L, -3);

		// Set the environment metatable
		lua_setmetatable(L, -2);

		// Set the environment
		lua_pushvalue(L, -1);
		lua_setfenv(L, -3);
		lua_insert(L, -2);

		// Call the method
		if (lua_pcall(L, 0, 5, 0))
		{
			printf("Particle run error %x (%s): %s\n", (int)l, ps->args, lua_tostring(L, -1));
			lua_pop(L, 1);
		}

		// Check base size
		lua_pushstring(L, "base_size");
		lua_gettable(L, -7);
		base_size = lua_tonumber(L, -1);
		lua_pop(L, 1);
		lua_remove(L, -6);
	}
	else {
		printf("Particle load error (%s): %s\n", ps->name_def, lua_tostring(L, -1));
		lua_pop(L, 1);
		ps->i_want_to_die = TRUE;
		return;
	}

	int nb = lua_isnumber(L, 3) ? lua_tonumber(L, 3) : 1000;
	nb = (nb * ps->density) / 100;
	if (!nb) nb = 1;
	ps->nb = nb;
	ps->no_stop = lua_toboolean(L, 5);

	ps->zoom = 1;
	if (base_size)
	{
		ps->zoom = (((float)tile_w + (float)tile_h) / 2) / (float)base_size;
	}

	int batch = nb;
	ps->batch_nb = 0;
	ps->vertices = calloc(2*4*batch, sizeof(GLfloat)); // 2 coords, 4 vertices per particles
	ps->colors = calloc(4*4*batch, sizeof(GLfloat)); // 4 color data, 4 vertices per particles
	ps->texcoords = calloc(2*4*batch, sizeof(GLshort));
	ps->particles = calloc(nb, sizeof(particle_type));

	// Locate the updator
	lua_getglobal(L, "__fcts");
	l->updator_ref = lua_objlen(L, -1) + 1;
	lua_pushnumber(L, lua_objlen(L, -1) + 1);
	lua_pushvalue(L, 2);
	lua_rawset(L, -3);
	lua_pop(L, 1);

	// Grab all parameters
	lua_pushvalue(L, 1);

	lua_pushstring(L, "system_rotation");
	lua_gettable(L, -2);
	ps->rotate = lua_tonumber(L, -1); lua_pop(L, 1);

	lua_pushstring(L, "system_rotationv");
	lua_gettable(L, -2);
	ps->rotate_v = lua_tonumber(L, -1); lua_pop(L, 1);

	lua_pushstring(L, "engine");
	lua_gettable(L, -2);
	ps->engine = lua_tonumber(L, -1); lua_pop(L, 1);
    if (ps->instance_requested && ps->engine == ENGINE_POINTS)
        ps->instances = calloc(nb, sizeof(particle_instance));

	lua_pushstring(L, "blend_mode");
	lua_gettable(L, -2);
	ps->blend_mode = lua_tonumber(L, -1); lua_pop(L, 1);

	// Prefer a versioned, allocation-free positional callback when provided.
	// Old scripts and older engines still use the named-table callback.
	lua_getfield(L, -1, "generator_packed_v1");
	l->generator_packed = particle_packed_enabled && lua_isfunction(L, -1);
	if (!l->generator_packed) {
		lua_pop(L, 1);
		lua_getfield(L, -1, "generator");
	}
	if (lua_isnil(L, -1))
	{
		lua_pop(L, 1);
		l->generator_ref = LUA_NOREF;
	}
	else
	{
		lua_getglobal(L, "__fcts");
		l->generator_ref = lua_objlen(L, -1) + 1;
		lua_pushnumber(L, lua_objlen(L, -1) + 1);
		lua_pushvalue(L, -3);
		lua_rawset(L, -3);
		lua_pop(L, 2);
	}

	if (l->generator_ref == LUA_NOREF)
	{
		lua_pushstring(L, "base");
		lua_gettable(L, -2);
		ps->base = (float)lua_tonumber(L, -1);
		lua_pop(L, 1);

		getinitfield(L, "life", &(ps->life_min), &(ps->life_max));

		getinitfield(L, "angle", &(ps->angle_min), &(ps->angle_max));
		getinitfield(L, "anglev", &(ps->anglev_min), &(ps->anglev_max));
		getinitfield(L, "anglea", &(ps->anglea_min), &(ps->anglea_max));

		getinitfield(L, "size", &(ps->size_min), &(ps->size_max));
		getinitfield(L, "sizev", &(ps->sizev_min), &(ps->sizev_max));
		getinitfield(L, "sizea", &(ps->sizea_min), &(ps->sizea_max));

		getinitfield(L, "r", &(ps->r_min), &(ps->r_max));
		getinitfield(L, "rv", &(ps->rv_min), &(ps->rv_max));
		getinitfield(L, "ra", &(ps->ra_min), &(ps->ra_max));

		getinitfield(L, "g", &(ps->g_min), &(ps->g_max));
		getinitfield(L, "gv", &(ps->gv_min), &(ps->gv_max));
		getinitfield(L, "ga", &(ps->ga_min), &(ps->ga_max));

		getinitfield(L, "b", &(ps->b_min), &(ps->b_max));
		getinitfield(L, "bv", &(ps->bv_min), &(ps->bv_max));
		getinitfield(L, "ba", &(ps->ba_min), &(ps->ba_max));

		getinitfield(L, "a", &(ps->a_min), &(ps->a_max));
		getinitfield(L, "av", &(ps->av_min), &(ps->av_max));
		getinitfield(L, "aa", &(ps->aa_min), &(ps->aa_max));
//		printf("Particle emiter using default generator\n");
	}
	else
	{
//		printf("Particle emiter using custom generator\n");
	}
	lua_pop(L, 1);

	// Pop all returns
	lua_pop(L, 5);

	// Push a special emitter
	lua_newtable(L);
	lua_pushstring(L, "ps");
	lua_newtable(L);

	lua_pushstring(L, "emit");
	lua_pushlightuserdata(L, l);
	lua_pushcclosure(L, particles_emit, 1);
	lua_settable(L, -3);

	lua_settable(L, -3);

	lua_getglobal(L, "__fcts");
	l->emit_ref = lua_objlen(L, -1) + 1;
	lua_pushnumber(L, lua_objlen(L, -1) + 1);
	lua_pushvalue(L, -3);
	lua_rawset(L, -3);
	lua_pop(L, 1);
	lua_pop(L, 1);

	free_emitter_definition(ps);
	ps->init = TRUE;
}

plist * thread_particle_die(particle_thread *pt, plist *l)
{
	plist *lnext = l->next;
	lua_State *L = pt->L;
	particles_type *ps = l->ps;

//	printf("Deleting particle from list %x :: %x\n", (int)l, (int)ps);
	lua_getglobal(L, "__fcts");
	if (l->emit_ref != LUA_NOREF)
	{
		lua_pushnumber(L, l->emit_ref);
		lua_pushnil(L);
		lua_rawset(L, -3);
	}
	if (l->updator_ref != LUA_NOREF)
	{
		lua_pushnumber(L, l->updator_ref);
		lua_pushnil(L);
		lua_rawset(L, -3);
	}
	if (l->generator_ref != LUA_NOREF)
	{
		lua_pushnumber(L, l->generator_ref);
		lua_pushnil(L);
		lua_rawset(L, -3);
	}
	lua_pop(L, 1);
	l->emit_ref = LUA_NOREF;
	l->updator_ref = LUA_NOREF;
	l->generator_ref = LUA_NOREF;

	if (ps)
	{
		SDL_mutexP(ps->lock);
		if (ps->texcoords) { free(ps->texcoords); ps->texcoords = NULL; }
		if (ps->vertices) { free(ps->vertices); ps->vertices = NULL; }
		if (ps->colors) { free(ps->colors); ps->colors = NULL; }
		if (ps->particles) { free(ps->particles); ps->particles = NULL; }
		if (ps->instances) { free(ps->instances); ps->instances = NULL; }
		free_emitter_definition(ps);
		ps->init = FALSE;
		ps->alive = FALSE;
		ps->l = NULL;
		SDL_mutexV(ps->lock);
	}

	free(l);
	return lnext;
}

/* Caller holds pt->lock, so GC cannot invalidate a node while it moves
 * from the producer queue into the worker-owned list. Main-thread enqueue
 * never grabs pt->lock in queue mode. Preserve newest-first insertion
 * order, matching successive legacy head insertions. */
static void thread_drain_pending(particle_thread *pt)
{
	if (!async_submit || !pt->pending_lock) return;
	SDL_mutexP(pt->pending_lock);
	plist *head=pt->pending_head, *tail=pt->pending_tail;
	pt->pending_head=pt->pending_tail=NULL;
	SDL_mutexV(pt->pending_lock);
	if (head) {
		tail->next=pt->list;
		pt->list=head;
	}
}

// Runs on particles thread
int thread_particles(void *data)
{
	particle_thread *pt = (particle_thread*)data;

	/* This must precede Lua setup and all native/default emission. */
	sfmt_enter_visual((uint32_t)pt->id + 1);
	lua_State *L = lua_open();  /* create state */
	lua_pushlightuserdata(L, pt);
	lua_setglobal(L, "__threaddata");
	lua_atpanic(L, particles_lua_panic_handler);
	luaL_openlibs(L);  /* open libraries */
	luaopen_core(L);
	luaopen_particles(L);
	luaopen_shaders(L);
	pt->L = L;
	lua_newtable(L);
	lua_setglobal(L, "__fcts");
	luaL_dostring(L, "os.execute = nil os.getenv = nil os.remove = nil os.rename = nil");
	luaL_dostring(L, "function core.shader.allow() return true end");

	// Override "print" if requested
	if (no_debug)
	{
		lua_pushcfunction(L, noprint);
		lua_setglobal(L, "print");
	}

	// And run the lua engine pre init scripts
	if (!luaL_loadfile(L, "/loader/pre-init.lua")) docall(L, 0, 0);
	else lua_pop(L, 1);

	plist *prev;
	plist *l;
	while (pt->running)
	{
		// Wait for a keyframe
//		printf("Runing particle thread %d (waiting for sem)\n", pt->id);
		SDL_SemWait(pt->keyframes);
//		printf("Runing particle thread %d (waiting for mutex; running(%d))\n", pt->id, pt->running);
		if (!pt->running) break;

		SDL_mutexP(pt->lock);
		thread_drain_pending(pt);
		int nb = 0;
		l = pt->list;
		prev = NULL;
		while (l)
		{
			if (l->ps && l->ps->alive && !l->ps->i_want_to_die)
			{
				if (l->ps->init) thread_particle_run(pt, l);
				else thread_particle_init(pt, l);

				prev = l;
				l = l->next;
			}
			else
			{
				plist *lnext = thread_particle_die(pt, l);

				// Remove dead ones
				if (!prev) pt->list = lnext;
				else prev->next = lnext;

				l = lnext;
			}
			nb++;
			/* Only the worker changes active-list links in queue mode.
			 * During this handoff, GC may null a node's ps, but not free
			 * any node; no ps pointers survive from the previous emitter.
			 * Legacy producer insertion must still hold the entire list.
			 * Yield only when a main-thread lifetime waiter exists. */
			if (l && async_submit && pt->pending_lock && gc_yield &&
			    SDL_AtomicGet(&gc_waiters)>0) {
				SDL_mutexV(pt->lock);
				SDL_Delay(0);
				SDL_mutexP(pt->lock);
			}
		}
//		printf("Particles thread %d has %d systems\n", pt->id, nb);
		SDL_mutexV(pt->lock);
	}

	printf("Cleaning up particle thread %d\n", pt->id);

	// Cleanup
	SDL_mutexP(pt->lock);
	thread_drain_pending(pt);
	l = pt->list;
	while (l)
		l = thread_particle_die(pt, l);
	SDL_mutexV(pt->lock);

	lua_close(L);

	SDL_DestroySemaphore(pt->keyframes);
	if (pt->pending_lock) SDL_DestroyMutex(pt->pending_lock);
	SDL_DestroyMutex(pt->lock);
	printf("Cleaned up particle thread %d\n", pt->id);
	sfmt_leave_visual();

	return(0);
}

// Runs on main thread
// Signals all particles threads that some new keyframes have arrived
void thread_particle_new_keyframes(int nb_keyframes)
{
	int i, j;
	for (i = 0; i < MAX_THREADS; i++)
	{
		for (j = 0; j < nb_keyframes; j++) SDL_SemPost(threads[i].keyframes);
	}
}

// Runs on main thread
void thread_add(particles_type *ps)
{
	particle_thread *pt = &threads[cur_thread];

	/* Prepare the entire node before publishing it. ps->thread_lock remains
	 * the worker's lifetime/destruction mutex; pending_lock protects only
	 * the producer queue. A main-thread GC before worker initialization
	 * can still null l->ps exactly as with the legacy list. */
	plist *l = malloc(sizeof(plist));
	ps->thread_lock = pt->lock;
	l->ps = ps;
	l->generator_ref = LUA_NOREF;
	l->generator_packed = FALSE;
	l->updator_ref = LUA_NOREF;
	l->emit_ref = LUA_NOREF;
	if (async_submit && pt->pending_lock) {
		fixture_lock(pt->pending_lock,&fixture_wait_add,&fixture_add_calls);
		ps->l = l;
		l->next = pt->pending_head;
		if (!pt->pending_head) pt->pending_tail = l;
		pt->pending_head = l;
		SDL_mutexV(pt->pending_lock);
	} else {
		fixture_lock(pt->lock,&fixture_wait_add,&fixture_add_calls);
		ps->l = l;
		l->next = pt->list;
		pt->list = l;
		SDL_mutexV(pt->lock);
	}

//	printf("New particles registered on thread %d: %s\n", cur_thread, ps->name_def);

	cur_thread++;
	if (cur_thread >= MAX_THREADS) cur_thread = 0;
}

// Runs on main thread
void free_particles_thread()
{
	if (!threads) return;

	int i;
	for (i = 0; i < MAX_THREADS; i++)
	{
		int status;
		int sem_res;
		particle_thread *pt = &threads[i];

		printf("Destroying particle thread %d (waiting for mutex)\n", i);
		SDL_mutexP(pt->lock);
		pt->running = FALSE;
		SDL_mutexV(pt->lock);

		printf("Destroying particle thread %d\n", i);
		sem_res = SDL_SemPost(pt->keyframes);
		if (sem_res) printf("Error while waiting for particle thread to die: %s\n", SDL_GetError());
		printf("Destroying particle thread %d (waiting for thread %x)\n", i, (int)pt->thread);
		SDL_WaitThread(pt->thread, &status);
		printf("Destroyed particle thread %d (%d)\n", i, status);
	}
	nb_threads = 0;
	free(threads);
	threads = NULL;
}

// Runs on main thread
void create_particles_thread()
{
	int i;

	// Previous ones
	if (threads)
	{
		free_particles_thread();
	}

	const char *generator_mode = SDL_getenv("TE4_PARTICLE_GENERATOR");
    particle_packed_enabled = !(generator_mode && !strcmp(generator_mode,"legacy"));
    const char *generator_stats_mode = SDL_getenv("TE4_PARTICLE_GENERATOR_STATS");
    generator_stats_enabled = generator_stats_mode && !strcmp(generator_stats_mode,"1");
    SDL_AtomicSet(&generated_packed,0);
    SDL_AtomicSet(&generated_named,0);
    SDL_AtomicSet(&generated_native,0);
    printf("Particle generator: %s; generation counters: %s\n",
           particle_packed_enabled ? "auto packed" : "legacy named", generator_stats_enabled ? "enabled" : "disabled");
	const char *queue_mode = SDL_getenv("TE4_PARTICLE_QUEUE");
	async_submit = !(queue_mode && !strcmp(queue_mode,"legacy"));
	const char *gc_yield_mode = SDL_getenv("TE4_PARTICLE_GC_YIELD");
	gc_yield = !(gc_yield_mode && !strcmp(gc_yield_mode,"0"));
	SDL_AtomicSet(&gc_waiters,0);
	printf("Particle submission: %s; GC handoff: %s\n",
	       async_submit ? "queued" : "legacy", async_submit && gc_yield ? "enabled" : "disabled");
	MAX_THREADS = nb_cpus - 1;
	MAX_THREADS = (MAX_THREADS < 1) ? 1 : MAX_THREADS;
	//MAX_THREADS = 1;
	threads = calloc(MAX_THREADS, sizeof(particle_thread));

	cur_thread = 0;
	for (i = 0; i < MAX_THREADS; i++)
	{
		SDL_Thread *thread;
		particle_thread *pt = &threads[i];

		pt->id = nb_threads++;
		pt->list = NULL;
		pt->lock = SDL_CreateMutex();
		pt->pending_lock = async_submit ? SDL_CreateMutex() : NULL;
		pt->pending_head = pt->pending_tail = NULL;
		if (async_submit && !pt->pending_lock) printf("Particle queue mutex unavailable, legacy insertion on worker %d\n", i);
		pt->keyframes = SDL_CreateSemaphore(0);
		pt->running = TRUE;

		thread = SDL_CreateThread(thread_particles, "particles", pt);
		if (thread == NULL) {
			printf("Unable to create particle thread: %s\n", SDL_GetError());
			continue;
		}
		pt->thread = thread;

		printf("Creating particles thread %d\n", pt->id);
	}
}
