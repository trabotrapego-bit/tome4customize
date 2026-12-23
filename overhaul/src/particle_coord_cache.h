/* Native intermediate coordinate cache for audited single-quad particles.
 * Included in particles.c, where legacy geometry is available. GPLv3+.
 * Stores full-precision palette coordinates, not colors or final frames.
 * Cache entries may differ by tick, shape, phase, and exact pixel grid;
 * unknown geometry/AA/GL states retain the existing shader path. */
#define COORD_CACHE_SLOTS 8
#define COORD_CACHE_MAX_SIZE 512

typedef struct {
    GLuint program;
    int family, width, height;
    GLfloat params[9]; /* ring includes an ellipsoid vec2 */
    GLdouble endpoints[4]; /* actual raster quad, relative to integer origin */
    GLint viewport_width, viewport_height;
    GLfloat scales[4]; /* distinguish equal endpoints from different transforms */
} particle_coord_key;

typedef struct {
    particle_coord_key key;
    GLuint texture, fbo;
    unsigned serial;
    int width, height;
    bool occupied, ready, failed;
} particle_coord_entry;

static particle_coord_entry coord_entries[COORD_CACHE_SLOTS];
static unsigned coord_serial;
static uint64_t coord_eligible, coord_cold, coord_fills, coord_hits, coord_rejected;
static int coord_enabled=-1;
/* First failing eligibility condition per attempted draw. Diagnostic only. */
enum coord_reject_reason {
    CR_GL, CR_UNITS, CR_EMPTY, CR_BATCH, CR_SPECIAL, CR_UV_QUAD,
    CR_TEXMAT, CR_TRANSFORM, CR_DEPTH_VIEW, CR_NONFINITE,
    CR_OUTSIDE_VIEW, CR_SMALL, CR_OVERSIZE, CR_RASTER, CR_CLIP,
    CR_UNIFORMS, CR_FAILED, CR_STACK, CR_FBO, CR_COUNT
};
static const char * const coord_reason_names[CR_COUNT]={
    "gl", "units", "empty", "batch", "special", "uv_quad",
    "texmat", "transform", "depth_view", "nonfinite",
    "outside_view", "small", "oversize", "raster", "clip",
    "uniforms", "prior_failed", "attrib_stack", "fbo"
};
static uint64_t coord_reason_counts[CR_COUNT];
static bool coord_reject(enum coord_reject_reason reason)
{
    ++coord_rejected;
    ++coord_reason_counts[reason];
    return FALSE;
}

static void particle_coord_reset_gl(void)
{
    for (int i=0;i<COORD_CACHE_SLOTS;++i) {
        particle_coord_entry *e=&coord_entries[i];
        if (e->fbo) glDeleteFramebuffers(1,&e->fbo);
        if (e->texture) glDeleteTextures(1,&e->texture);
    }
    memset(coord_entries,0,sizeof(coord_entries));
    coord_serial=0;
}

static bool particle_coord_enabled(void)
{
    if (coord_enabled<0) {
        const char *setting=SDL_getenv("TE4_PARTICLE_COORD_CACHE");
        coord_enabled=setting && !strcmp(setting,"1");
    }
    return coord_enabled;
}

static int particles_fixture_coord_enabled(lua_State *L)
{
    if (lua_isboolean(L,1)) coord_enabled=lua_toboolean(L,1);
    lua_pushboolean(L,particle_coord_enabled());
    return 1;
}

static int particles_fixture_coord_stats(lua_State *L)
{
    if (lua_toboolean(L,1)) {
        coord_eligible=coord_cold=coord_fills=coord_hits=coord_rejected=0;
        memset(coord_reason_counts,0,sizeof(coord_reason_counts));
    }
    lua_pushboolean(L,particle_coord_enabled());
    lua_pushnumber(L,(lua_Number)coord_eligible);
    lua_pushnumber(L,(lua_Number)coord_cold);
    lua_pushnumber(L,(lua_Number)coord_fills);
    lua_pushnumber(L,(lua_Number)coord_hits);
    lua_pushnumber(L,(lua_Number)coord_rejected);
    if (!lua_checkstack(L,2*CR_COUNT)) return 6;
    for (int i=0;i<CR_COUNT;++i) {
        lua_pushstring(L,coord_reason_names[i]);
        lua_pushnumber(L,(lua_Number)coord_reason_counts[i]);
    }
    return 6+2*CR_COUNT;
}

/* This path is intentionally restricted to orthographic, non-rotated,
 * single point-quad particles. All UVs must be the normal [0,1] quad.
 * Keep actual subpixel endpoints in the key without quantization. */
static bool particle_coord_geometry(particles_type *ps, particle_coord_key *key,
                                    GLint *vx, GLint *vy, GLint viewport[4])
{
    if (ps->batch_nb==0) return coord_reject(CR_EMPTY);
    if (ps->batch_nb!=4) return coord_reject(CR_BATCH);
    if (ps->compact_batch || ps->engine!=ENGINE_POINTS || ps->fboalter) return coord_reject(CR_SPECIAL);
    const GLfloat *v=ps->vertices;
    const GLshort *uv=ps->texcoords;
    static const GLshort expected_uv[]={0,0,1,0,1,1,0,1};
    if (memcmp(uv,expected_uv,sizeof(expected_uv)) || v[1]!=v[3] ||
        v[2]!=v[4] || v[5]!=v[7] || v[0]!=v[6] ||
        v[0]==v[2] || v[1]==v[5]) return coord_reject(CR_UV_QUAD);
    GLfloat mv[16],proj[16],texmat[16];
    GLint active=0;
    glGetIntegerv(GL_ACTIVE_TEXTURE,&active);
    glActiveTexture(GL_TEXTURE0);
    glGetFloatv(GL_TEXTURE_MATRIX,texmat);
    glActiveTexture((GLenum)active);
    for (int i=0;i<16;++i)
        if (texmat[i] != (i%5==0 ? 1.0f : 0.0f)) return coord_reject(CR_TEXMAT);
    glGetFloatv(GL_MODELVIEW_MATRIX,mv);
    glGetFloatv(GL_PROJECTION_MATRIX,proj);
    glGetIntegerv(GL_VIEWPORT,viewport);
    /* No perspective, skew, xy-axis rotation, or variable clip W. */
    if (mv[1] || mv[2] || mv[3] || mv[4] || mv[6] || mv[7] ||
        mv[8] || mv[9] || mv[11] || mv[15]!=1 ||
        proj[1] || proj[2] || proj[3] || proj[4] || proj[6] || proj[7] ||
        proj[8] || proj[9] || proj[11] || proj[15]!=1) return coord_reject(CR_TRANSFORM);
    const double depth=proj[10]*(double)mv[14]+proj[14];
    if (!isfinite(depth) || depth< -1 || depth>1 || viewport[2]<=0 || viewport[3]<=0) return coord_reject(CR_DEPTH_VIEW);
    double x0=viewport[0]+viewport[2]*0.5*(proj[0]*(mv[0]*(double)v[0]+mv[12])+proj[12]+1);
    double x1=viewport[0]+viewport[2]*0.5*(proj[0]*(mv[0]*(double)v[2]+mv[12])+proj[12]+1);
    double y0=viewport[1]+viewport[3]*0.5*(proj[5]*(mv[5]*(double)v[1]+mv[13])+proj[13]+1);
    double y1=viewport[1]+viewport[3]*0.5*(proj[5]*(mv[5]*(double)v[5]+mv[13])+proj[13]+1);
    if (!isfinite(x0)||!isfinite(x1)||!isfinite(y0)||!isfinite(y1)) return coord_reject(CR_NONFINITE);
    double left=floor(fmin(x0,x1)), bottom=floor(fmin(y0,y1));
    double right=ceil(fmax(x0,x1)), top=ceil(fmax(y0,y1));
    if (left<viewport[0] || bottom<viewport[1] || right>viewport[0]+viewport[2] ||
        top>viewport[1]+viewport[3]) return coord_reject(CR_OUTSIDE_VIEW);
    if (right-left<1 || top-bottom<1) return coord_reject(CR_SMALL);
    if (right-left>COORD_CACHE_MAX_SIZE || top-bottom>COORD_CACHE_MAX_SIZE) return coord_reject(CR_OVERSIZE);
    GLint samples=0,poly[2]={0,0};
    glGetIntegerv(GL_SAMPLES,&samples);
    glGetIntegerv(GL_POLYGON_MODE,poly);
    if (samples>1 || poly[0]!=GL_FILL || poly[1]!=GL_FILL || glIsEnabled(GL_RASTERIZER_DISCARD)) return coord_reject(CR_RASTER);
    for (int i=0;i<6;++i) if (glIsEnabled(GL_CLIP_PLANE0+i)) return coord_reject(CR_CLIP); /* cached point samples cannot represent MSAA */
    *vx=(GLint)left; *vy=(GLint)bottom;
    key->width=(int)(right-left); key->height=(int)(top-bottom);
    key->endpoints[0]=x0-left; key->endpoints[1]=y0-bottom;
    key->endpoints[2]=x1-left; key->endpoints[3]=y1-bottom;
    key->viewport_width=viewport[2]; key->viewport_height=viewport[3];
    key->scales[0]=mv[0]; key->scales[1]=mv[5]; key->scales[2]=proj[0]; key->scales[3]=proj[5];
    return TRUE;
}

/* Read the effective GL uniform values after useShader; include the exact
 * floats, rather than the approximate emitter age or material identity. */
static bool particle_coord_uniforms(shader_type *s, particle_coord_key *key)
{
    key->program=s->shader;
    key->family=s->coord_family;
    for (int i=0;i<s->coord_count;++i) {
        GLfloat val[4]={0,0,0,0};
        glGetUniformfv(s->shader,s->coord_params[i],val);
        if (!isfinite(val[0])) return FALSE;
        key->params[i]=val[0];
        if (s->coord_family==1 && i==7) {
            if (!isfinite(val[1])) return FALSE;
            key->params[8]=val[1];
        }
    }
    return TRUE;
}

static particle_coord_entry *particle_coord_find(const particle_coord_key *key)
{
    particle_coord_entry *oldest=&coord_entries[0];
    for (int i=0;i<COORD_CACHE_SLOTS;++i) {
        particle_coord_entry *e=&coord_entries[i];
        if (e->occupied && !memcmp(&e->key,key,sizeof(*key))) return e;
        if (!e->occupied) oldest=e;
        else if (oldest->occupied && e->serial<oldest->serial) oldest=e;
    }
    /* On first encounter merely record the key. If another emitter uses the
     * same exact phase/grid, build its cache. One-off effects incur no FBO pass. */
    oldest->key=*key;
    oldest->occupied=TRUE;
    oldest->ready=FALSE;
    oldest->failed=FALSE;
    oldest->serial=++coord_serial;
    return NULL;
}

/* Allocate a bounded RGBA32F tile; nearest sampling avoids interpolating
 * coordinates a second time. Texture unit 2 is saved/restored by caller. */
static bool particle_coord_prepare(particle_coord_entry *e)
{
    if (!e->texture) glGenTextures(1,&e->texture);
    if (!e->fbo) glGenFramebuffers(1,&e->fbo);
    if (!e->texture || !e->fbo) return FALSE;
    glBindTexture(GL_TEXTURE_2D,e->texture);
    if (e->width!=e->key.width || e->height!=e->key.height) {
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MIN_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_MAG_FILTER,GL_NEAREST);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_S,GL_CLAMP_TO_EDGE);
        glTexParameteri(GL_TEXTURE_2D,GL_TEXTURE_WRAP_T,GL_CLAMP_TO_EDGE);
        glTexImage2D(GL_TEXTURE_2D,0,GL_RGBA32F,e->key.width,e->key.height,0,GL_RGBA,GL_FLOAT,NULL);
        e->width=e->key.width; e->height=e->key.height;
    }
    glBindFramebuffer(GL_FRAMEBUFFER,e->fbo);
    glFramebufferTexture2D(GL_FRAMEBUFFER,GL_COLOR_ATTACHMENT0,GL_TEXTURE_2D,e->texture,0);
    glDrawBuffer(GL_COLOR_ATTACHMENT0);
    return glCheckFramebufferStatus(GL_FRAMEBUFFER)==GL_FRAMEBUFFER_COMPLETE;
}

static bool particle_coord_draw(particles_type *ps)
{
    if (!particle_coord_enabled() || !ps->shader || !ps->shader->coord_family) return FALSE;
    if (!GLEW_VERSION_3_0 || !glGenFramebuffers || !glBindFramebuffer ||
        !glCheckFramebufferStatus || !glGetUniformfv || !glUniform1f ||
        !glUniform1i || !glUniform4f || !glClampColor || !GLEW_ARB_texture_float) return coord_reject(CR_GL);
    GLint units=0;
    glGetIntegerv(GL_MAX_TEXTURE_IMAGE_UNITS,&units);
    if (units<3) return coord_reject(CR_UNITS);
    shader_type *s=ps->shader;
    particle_coord_key key;
    memset(&key,0,sizeof(key));
    GLint x,y,viewport[4];
    if (!particle_coord_geometry(ps,&key,&x,&y,viewport)) return FALSE;
    if (!particle_coord_uniforms(s,&key)) return coord_reject(CR_UNIFORMS);
    ++coord_eligible;

    particle_coord_entry *e=particle_coord_find(&key);
    if (!e) { ++coord_cold; return FALSE; }
    e->serial=++coord_serial;
    if (e->failed) return coord_reject(CR_FAILED);

    GLint active=0,binding=0,previous_draw=0,previous_read=0;
    glGetIntegerv(GL_ACTIVE_TEXTURE,&active);
    glActiveTexture(GL_TEXTURE2);
    glGetIntegerv(GL_TEXTURE_BINDING_2D,&binding);
    if (!e->ready) {
        GLint oldclamp=0, stack_depth=0, stack_max=0;
        glGetIntegerv(GL_ATTRIB_STACK_DEPTH,&stack_depth);
        glGetIntegerv(GL_MAX_ATTRIB_STACK_DEPTH,&stack_max);
        if (stack_depth>=stack_max) {
            glActiveTexture((GLenum)active); return coord_reject(CR_STACK);
        }
        glGetIntegerv(GL_CLAMP_FRAGMENT_COLOR,&oldclamp);
        glGetIntegerv(GL_DRAW_FRAMEBUFFER_BINDING,&previous_draw);
        glGetIntegerv(GL_READ_FRAMEBUFFER_BINDING,&previous_read);
        /* Preserve all fixed-function draw state. In this pass write only
         * raw float intermediate fields, never blend or sample source color. */
        glPushAttrib(GL_ALL_ATTRIB_BITS);
        bool prepared=particle_coord_prepare(e);
        if (prepared) {
            glBindTexture(GL_TEXTURE_2D,0); /* no texture/FBO feedback */
            glUniform1i(s->coord_sampler,2);
            glUniform1f(s->coord_mode,1);
            glDisable(GL_BLEND); glDisable(GL_SCISSOR_TEST);
            glDisable(GL_ALPHA_TEST); glDisable(GL_DEPTH_TEST); glDisable(GL_STENCIL_TEST);
            glDisable(GL_CULL_FACE); glDisable(GL_COLOR_LOGIC_OP);
            glDisable(GL_DITHER); glDisable(GL_FRAMEBUFFER_SRGB);
            glDisable(GL_MULTISAMPLE);
            glColorMask(GL_TRUE,GL_TRUE,GL_TRUE,GL_TRUE);
            glClampColor(GL_CLAMP_FRAGMENT_COLOR,GL_FALSE); /* keep mode=2, UV and flags exact */
            glClearColor(0,0,0,0);
            glClear(GL_COLOR_BUFFER_BIT);
            glViewport(viewport[0]-x,viewport[1]-y,viewport[2],viewport[3]);
            glActiveTexture((GLenum)active);
            draw_legacy_geometry(ps);
            glUniform1f(s->coord_mode,0);
            glActiveTexture(GL_TEXTURE2);
        }
        glBindFramebuffer(GL_DRAW_FRAMEBUFFER,(GLuint)previous_draw);
        glBindFramebuffer(GL_READ_FRAMEBUFFER,(GLuint)previous_read);
        glPopAttrib();
        glClampColor(GL_CLAMP_FRAGMENT_COLOR,(GLenum)oldclamp);
        GLenum err=glGetError();
        if (!prepared || err!=GL_NO_ERROR) {
            glBindTexture(GL_TEXTURE_2D,(GLuint)binding);
            glActiveTexture((GLenum)active);
            e->failed=TRUE;
            return coord_reject(CR_FBO);
        }
        e->ready=TRUE;
        ++coord_fills;
    } else ++coord_hits;

    glActiveTexture(GL_TEXTURE2);
    glBindTexture(GL_TEXTURE_2D,e->texture);
    glUniform1i(s->coord_sampler,2);
    glUniform4f(s->coord_rect,(GLfloat)x,(GLfloat)y,(GLfloat)e->width,(GLfloat)e->height);
    glUniform1f(s->coord_mode,2);
    glActiveTexture((GLenum)active);
    draw_legacy_geometry(ps);
    glUniform1f(s->coord_mode,0);
    glActiveTexture(GL_TEXTURE2);
    glBindTexture(GL_TEXTURE_2D,(GLuint)binding);
    glActiveTexture((GLenum)active);
    return TRUE;
}
