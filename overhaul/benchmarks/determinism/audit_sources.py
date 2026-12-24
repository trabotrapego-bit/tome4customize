#!/usr/bin/env python3
"""Conservative inventory of determinism-sensitive source locations.

This is a triage tool: matches are not automatically defects. It includes
inactive DLC/addons and native sources; no sampling from benchmark traces.
"""
import argparse, collections, csv, json, re
from pathlib import Path

P=argparse.ArgumentParser(description=__doc__)
P.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[2])
P.add_argument("--output",type=Path,required=True)
a=P.parse_args();a.output.mkdir(parents=True,exist_ok=True)
# Strip Lua long comments/strings and ordinary comments while preserving lines.
# String contents are retained in ordinary quoted strings for semantic hooks;
# classification is lexical and deliberately may include false positives.
long=re.compile(r'(--)?\[(=*)\[.*?\]\2\]',re.S)
def clean_lua(s):
    s=long.sub(lambda m:"\n"*m.group().count("\n"),s)
    return [re.sub(r'--.*$','',line) for line in s.splitlines()]
lua_patterns={
 "raw_game_rng":r'\brng\.(?!visual\w*\b|getState\b|setState\b)[A-Za-z_]\w*\s*\(',
 "visual_rng":r'\brng\.visual\w*\s*\(',
 "separate_math_rng":r'\bmath\.random(?:seed)?\s*\(',
 "unordered_pairs":r'(?<![A-Za-z_\.])pairs\s*\(',
 "raw_next":r'(?<![A-Za-z_\.])next\s*\(',
 "sort_order":r'\btable\.sort\s*\(',
 "stable_order":r'\btable\.(?:stableScalar\w*|gridOrderedPairs|actorGrid\w*|actorLottery\w*|orderedPairs\w*)\s*\(',
 "wall_clock":r'\b(?:os\.(?:time|clock|date)|core\.game\.(?:getTime|getTick)|core\.display\.getFPS)\s*\(',
 "async_callback":r'\b(?:onTickEnd|registerCoroutine|requestNextTick|on_remove|displayCallback|on_frame|onFrame|coroutine\.(?:resume|yield|create))\b',
 "weak_gc":r'\b(?:__mode|collectgarbage)\b',
 "uid_identity":r'\b(?:__uids|\.uid|next_uid|[cC]hangeUid|tostring\(.*\b(?:actor|target|entity))',
 "save_boundary":r'\b(?:rng\.(?:getState|setState)|cloneForSave|cloneFull|cloneReloaded|__saved_combat_rng|saveGame|onSaving|onSavefilePush)\b',
 "hash_actor_order":r'\bpairs\s*\([^)]*(?:\.entities|\.members|\.fov\.actors|projectCollect|\.tmp\b|\.talents\b|\.sustain_talents|\.talents_cd)',
 "filesystem_order":r'\b(?:fs\.list|fs\.listFiles)\s*\(',
 "random_dictionary":r'\brng\.tableIndex\s*\(|\brng\.(?:table|tableRemove)\s*\(\s*table\.(?:keys|values|listify)\s*\(',
}
native_patterns={
 "native_rng":r'\b(?:sfmt_\w+|gen_rand\w*|genrand_\w+|rng_\w+|rand|srand|random|srandom|Random)\s*\(',
 "native_time":r'\b(?:SDL_GetTicks\w*|SDL_GetPerformanceCounter|clock_gettime|time|GetTickCount\w*|QueryPerformanceCounter)\s*\(',
 "native_threads":r'\b(?:SDL_CreateThread|SDL_LockMutex|SDL_UnlockMutex|pthread_\w+|SDL_Atomic\w+)\s*\(',
 "native_lua_iteration":r'\blua_next\s*\(',
}
effects=re.compile(r'\brng\.|\b(?:project|setEffect|removeEffect|useTalent|addEntity|removeEntity|move|die|attackTarget|callTalent|callEffect|learnTalent|summon|table\.insert|table\.remove|table\.shuffle)\s*\(')
rows=[];counts=collections.Counter();file_counts=collections.Counter()
for p in sorted([*a.root.glob('game/**/*.lua'),*(p for p in (a.root/'src').rglob('*') if p.is_file() and p.suffix.lower() in ('.c','.h','.cpp','.cc','.cxx','.hpp','.hh','.inl'))]):
    rel=p.relative_to(a.root).as_posix()
    scope="dependency" if '/thirdparty/' in rel or '/locales/' in rel else "addon" if '/addons/' in rel else "main"
    file_counts[(scope,p.suffix)]+=1
    raw=p.read_text(errors='replace').splitlines()
    normalized=clean_lua('\n'.join(raw)) if p.suffix=='.lua' else raw
    patterns=lua_patterns if p.suffix=='.lua' else native_patterns
    for i,line in enumerate(normalized):
        if not line.strip(): continue
        for category,pattern in patterns.items():
            if not re.search(pattern,line): continue
            context=' '.join(normalized[i:min(i+13,len(normalized))])
            high=category in {"separate_math_rng","wall_clock","async_callback","weak_gc","hash_actor_order","random_dictionary","save_boundary","native_rng","native_lua_iteration"} or (category in {"unordered_pairs","raw_next","sort_order"} and bool(effects.search(context)))
            counts[(scope,category)]+=1
            rows.append((scope,category,"review-first" if high else "inventory",rel,i+1,raw[i].strip()[:280]))
with (a.output/'source-inventory.tsv').open('w',newline='',encoding='utf-8') as f:
    w=csv.writer(f,delimiter='\t');w.writerow(('scope','category','triage','file','line','source'));w.writerows(rows)
summary={"files":{f"{k[0]}:{k[1]}":v for k,v in file_counts.items()},"locations":{f"{k[0]}:{k[1]}":v for k,v in sorted(counts.items())},"rows":len(rows),"review_first":sum(r[2]=='review-first' for r in rows)}
(a.output/'inventory-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(summary,indent=2))
