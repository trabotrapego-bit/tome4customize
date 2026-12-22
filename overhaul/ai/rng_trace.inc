/* Candidate builds only. No seeds, roll values or actor data. */
extern unsigned int ai_stream_epoch(void);
extern unsigned long long ai_stream_draws(void);
extern int ai_in_display(void);
static void ai_trace_rng(lua_State *L, const char *name)
{
    unsigned int epoch = ai_stream_epoch();
    if (!epoch || epoch > 8 || ai_stream_draws() >= 512) return;
    if (!SDL_getenv("TOME_AI_DRAW_TRACE")) return;
    lua_Debug frame;
    fprintf(stderr, "%s-RNG %u %llu %s", ai_in_display() ? "UI" : "AI", epoch, ai_stream_draws(), name);
    for (int i = 1; i <= 5 && lua_getstack(L, i, &frame); ++i) {
        if (lua_getinfo(L, "Sl", &frame)) fprintf(stderr, " %s:%d", frame.short_src, frame.currentline);
    }
    fputc('\n', stderr);
}
