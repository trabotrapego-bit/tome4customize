/* T-Engine 4 RNG isolation regression. GPL-3.0-or-later. */
#include "SFMT.h"
#include <math.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum { DRAWS = 250000, WORKERS = 4 };
static uint32_t expected[DRAWS];
static pthread_barrier_t start;
static uint64_t visual_hash[WORKERS];

static void check(int ok, const char *label) {
    if (!ok) { fprintf(stderr, "FAIL: %s\n", label); exit(1); }
}
static uint64_t hash(uint64_t h, uint32_t v) {
    return (h ^ v) * UINT64_C(1099511628211);
}
static void *worker(void *arg) {
    unsigned id = *(unsigned *)arg;
    sfmt_enter_visual(id + 1);
    uint64_t h = UINT64_C(14695981039346656037);
    pthread_barrier_wait(&start);
    for (int j = 0; j < DRAWS; ++j) {
        /* Worker RNG includes native 32-bit, bounded, float, and
         * cached-normal operations; (re)seeding stays in this stream. */
        if (j == DRAWS / 2) init_gen_rand(99000 + id);
        h = hash(h, gen_rand32());
        h = hash(h, rand_div(1000));
        double n = sfmt_normal_float(0, 1);
        check(isfinite(n), "finite normal");
    }
    visual_hash[id] = h;
    sfmt_leave_visual();
    return NULL;
}
static void verify_threads(unsigned count) {
    pthread_t threads[WORKERS];
    unsigned ids[WORKERS];
    check(!pthread_barrier_init(&start, NULL, count + 1), "barrier");
    init_gen_rand(50127);
    for (unsigned i = 0; i < count; ++i) {
        ids[i] = i;
        check(!pthread_create(&threads[i], NULL, worker, &ids[i]), "worker start");
    }
    pthread_barrier_wait(&start);
    for (int i = 0; i < DRAWS; ++i)
        check(gen_rand32() == expected[i], "game draws during parallel workers");
    for (unsigned i = 0; i < count; ++i)
        check(!pthread_join(threads[i], NULL), "worker join");
    pthread_barrier_destroy(&start);
    for (unsigned i = 0; i < count; ++i)
        printf("worker_%u_visual_hash=%016llx\n", i, (unsigned long long)visual_hash[i]);
    for (unsigned i = 1; i < count; ++i)
        check(visual_hash[i] != visual_hash[i-1], "distinct worker streams");
    printf("PASS: game %d draws with %u parallel workers\n", DRAWS, count);
}
int main(void) {
    init_gen_rand(50127);
    uint64_t h = UINT64_C(14695981039346656037);
    for (int i = 0; i < DRAWS; ++i) {
        expected[i] = gen_rand32();
        h = hash(h, expected[i]);
    }
    printf("game_reference_hash=%016llx\n", (unsigned long long)h);
    /* Captured independently from the repository's original SFMT.c. */
    check(h == UINT64_C(0x5d868ed300916c32), "original SFMT sequence");
    init_gen_rand(50127);
    for (int i = 0; i < 1000; ++i) {
        check(gen_rand32() == expected[i], "main stream before visual");
        sfmt_enter_visual(0);
        if (i == 500) init_gen_rand(1234);
        for (int j = 0; j < 100; ++j) (void)rand_div(101);
        sfmt_enter_visual(0);
        (void)gen_rand32();
        sfmt_leave_visual();
        sfmt_leave_visual();
    }
    for (int i = 1000; i < DRAWS; ++i)
        check(gen_rand32() == expected[i], "main stream after visual");
    puts("PASS: nested visual scope + visual reseed, gameplay stream unchanged");

    init_gen_rand(50127);
    double a = sfmt_normal_float(5, 2), b = sfmt_normal_float(3, 4);
    uint32_t tail = gen_rand32();
    init_gen_rand(50127);
    check(sfmt_normal_float(5, 2) == a, "normal first");
    sfmt_enter_visual(0);
    init_gen_rand(7);
    (void)sfmt_normal_float(8, 9);
    (void)sfmt_normal_float(8, 9);
    (void)sfmt_normal_float(8, 9);
    sfmt_leave_visual();
    check(sfmt_normal_float(3, 4) == b && gen_rand32() == tail, "normal spare isolated");
    puts("PASS: cached normal sample and explicit seed are scoped");
    unsigned char *snap=malloc(sfmt_snapshot_size());
    check(snap!=NULL,"snapshot allocation");
    init_gen_rand(9234);
    for (int i=0;i<1234;++i) (void)gen_rand32();
    (void)sfmt_normal_float(0,1);
    check(sfmt_export_snapshot(snap,sfmt_snapshot_size()),"export snapshot");
    double normal_tail=sfmt_normal_float(0,1);
    uint32_t saved_tail[1000];
    for (int i=0;i<1000;++i) saved_tail[i]=gen_rand32();
    init_gen_rand(1);
    check(sfmt_import_snapshot(snap,sfmt_snapshot_size()),"restore snapshot");
    check(sfmt_normal_float(0,1)==normal_tail,"restored normal spare");
    for (int i=0;i<1000;++i) check(gen_rand32()==saved_tail[i],"restored SFMT word");
    snap[0]='X';
    check(!sfmt_import_snapshot(snap,sfmt_snapshot_size()),"reject invalid header");
    free(snap);
    puts("PASS: opaque RNG snapshot roundtrip including normal spare");
    verify_threads(1);
    uint64_t worker0 = visual_hash[0];
    verify_threads(WORKERS);
    check(visual_hash[0] == worker0, "worker stream independent of worker count");
    return 0;
}
