"""Exercise the linked AI SFMT object and verify opt-in fixture scheduling."""
import os
import subprocess
import uuid
from build_ai import WORK,ROOT
from sync_guard import fixture_schedule,batch_seeds


def verify():
    folder=WORK/"tests"/("streams-"+uuid.uuid4().hex)
    folder.mkdir(parents=True)
    for name in ("trail-role","fixture-role","fixture-defense-sample"):
        p=folder/name
        p.mkdir()
        (p/"fixture-seeds.json").write_text('{"seed":173012,"pair":1}',encoding="utf8")
        assert fixture_schedule(p) is None
        (p/".disposable").touch()
        seq=fixture_schedule(p)
        if name.startswith("fixture-defense"):
            expected=batch_seeds(173012,1)
            assert all(next(seq)==next(expected) for _ in range(50))
        else:assert seq is None
    source=folder/"streams.c"
    source.write_text(r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
void init_gen_rand(uint32_t);
uint32_t gen_rand32(void);
uint64_t gen_rand64(void);
void ai_seed_game(uint32_t);
int ai_enter_display(void);
int ai_in_display(void);
void ai_leave_display(int);
unsigned long long ai_stream_draws(void);
static uint32_t expected[10000];
int main(void) {
    init_gen_rand(101);
    assert(!ai_enter_display() && !ai_in_display());
    for (int i=0;i<10000;i++) expected[i]=gen_rand32();
    assert(ai_stream_draws()==0);
    ai_seed_game(101);
    for (int i=0;i<10000;i++) {
        int t=ai_enter_display();
        assert(t && ai_in_display());
        for (int j=0;j<i%17;j++) gen_rand32();
        int inner=ai_enter_display();
        assert(!inner);
        gen_rand32();
        ai_leave_display(inner);
        assert(ai_in_display() && ai_stream_draws()==i);
        ai_leave_display(t);
        assert(!ai_in_display() && gen_rand32()==expected[i]);
        assert(ai_stream_draws()==i+1);
    }
    ai_seed_game(101);
    assert(ai_stream_draws()==0);
    uint64_t wide=gen_rand64();
    assert(ai_stream_draws()==2);
    assert((uint32_t)wide==expected[0] && (wide>>32)==expected[1]);
    puts("PASS 10000 seeded draws, nested rendering, reseed and 64-bit counter");
    return 0;
}
''',encoding="utf8")
    exe=folder/"streams.exe"
    tool=ROOT/".win/ucrt64/bin"
    env=dict(os.environ,PATH=str(tool)+os.pathsep+os.environ["PATH"])
    subprocess.run([tool/"gcc.exe","-std=gnu11",source,WORK/"build/obj/SFMT.c.o","-o",exe],env=env,check=True)
    subprocess.run([exe],env=env,check=True,timeout=5)
    print("PASS fixture gate")


if __name__=="__main__":verify()
