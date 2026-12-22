/* This block replaces only the storage of SFMT in the AI staging tree.
 * All draw algorithms and rejection sampling come from upstream SFMT.c.
 * Until an explicit synchronization request everybody sees stock storage.
 * Afterwards only the requesting simulation thread sees the new stream. */
struct ai_random_state {
    w128_t vector[N];
    int cursor;
    int ready;
    unsigned long long draws;
};
static struct ai_random_state ai_default_rng;
static __thread struct ai_random_state ai_local_rng, ai_display_rng;
static __thread struct ai_random_state *ai_active_rng;
static __thread unsigned int ai_rng_epoch;

#define AI_RNG (ai_active_rng ? ai_active_rng : &ai_default_rng)
#define sfmt (AI_RNG->vector)
#define psfmt32 (&sfmt[0].u[0])
#define psfmt64 ((uint64_t *)&sfmt[0].u[0])
#define idx (AI_RNG->cursor)
#define initialized (AI_RNG->ready)

void ai_seed_game(uint32_t seed) {
    if (!++ai_rng_epoch) ++ai_rng_epoch;
    ai_active_rng = &ai_local_rng;
    ai_local_rng.draws = 0;
    init_gen_rand(seed);
}
/* Icon availability checks, ambient sounds and screen shake can all roll
 * during display(). Use a separate stream only in explicitly seeded play.
 * The caller owns a switch token, so nested screenshots restore correctly. */
int ai_in_display(void) { return ai_active_rng == &ai_display_rng; }
int ai_enter_display(void) {
    if (!ai_rng_epoch || ai_in_display()) return 0;
    ai_active_rng = &ai_display_rng;
    if (!ai_display_rng.ready) init_gen_rand(0x6b34af79u);
    return 1;
}
void ai_leave_display(int token) {
    if (token) ai_active_rng = &ai_local_rng;
}
unsigned int ai_stream_epoch(void) { return ai_rng_epoch; }
unsigned long long ai_stream_draws(void) { return ai_local_rng.draws; }
