#!/usr/bin/env python3
"""Build beam-check against an already-configured Linux T-Engine checkout."""
import argparse
from pathlib import Path
import shlex, subprocess
p=argparse.ArgumentParser()
p.add_argument('root',type=Path,help='checkout containing .linux/build/build.ninja')
p.add_argument('--build-dir',type=Path,help='optional nonstandard build directory')
p.add_argument('--output',type=Path,default=Path(__file__).parent/'beam-check')
a=p.parse_args()
root=a.root.resolve()
b=(a.build_dir or root/'.linux/build').resolve()
s=(b/'build.ninja').read_text()
i=s.index('build CMakeFiles/t-engine.dir/src/particles.c.o:')
flags=[]
for line in s[i:].splitlines()[:6]:
    if line.strip().startswith(('DEFINES =','FLAGS =','INCLUDES =')):
        flags+=shlex.split(line.split('=',1)[1])
subprocess.run(['gcc']+flags+['-ffunction-sections','-fdata-sections',
    str(Path(__file__).parent/'beam-check.c'),
    str(b/'CMakeFiles/t-engine.dir/src/SFMT.c.o'),
    str(b/'libte4-runtime.a'),'-Wl,--gc-sections','-lm','-ldl','-o',str(a.output.resolve())],check=True)
