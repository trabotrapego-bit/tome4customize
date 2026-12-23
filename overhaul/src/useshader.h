#ifndef __USESHADER_H__
#define __USESHADER_H__

struct s_shader_reset_uniform {
	enum{UNIFORM_NUMBER, UNIFORM_VEC2, UNIFORM_VEC3, UNIFORM_VEC4, UNIFORM_TEXTURE} kind;
	GLint p;
	union {
		GLfloat number;
		GLfloat vec2[2];
		GLfloat vec3[3];
		GLfloat vec4[4];
        GLint texture;
	} data;
	struct s_shader_reset_uniform *next;
};
typedef struct s_shader_reset_uniform shader_reset_uniform;

typedef struct s_shader_type {
	bool clone;
	GLuint shader;
	GLint p_tick, p_color, p_mapcoord, p_texsize, p_texcoord;
	struct s_shader_reset_uniform *reset_uniforms;
    /* Material prototypes own immutable variant uniforms. Clone instances
     * retain their prototype through the existing Lua parent reference. */
    struct s_shader_type *material_root, *material, *last_material;
    bool material_override;
    /* Audited intermediate-coordinate shader. Locations, never values. */
    int coord_family, coord_count;
    GLint coord_mode, coord_sampler, coord_rect;
    GLint coord_params[8];
} shader_type;

extern bool shaders_active;
extern void useShader(shader_type *p, int x, int y, int w, int h, float tx, float ty, float tw, float th, float r, float g, float b, float a);

#endif
