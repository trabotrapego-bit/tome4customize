import pathlib,hashlib,collections,itertools
import numpy as np
from PIL import Image
root=pathlib.Path(__file__).resolve().parents[2]/'game'
files=sorted(root.glob('**/gfx/particles_images/**/*.png'))
h=lambda a:hashlib.sha256(a).hexdigest()
rgba=collections.defaultdict(list); alpha=collections.defaultdict(list); rgbmax=collections.defaultdict(list)
data={}
for p in files:
 a=np.array(Image.open(p).convert('RGBA'))
 data[p]=a
 rel=p.relative_to(root)
 rgba[a.shape,h(a.tobytes())].append(p)
 alpha[a.shape,h(a[:,:,3].tobytes())].append(p)
 rgbmax[a.shape,h(a[:,:,:3].max(2).tobytes()),h(a[:,:,3].tobytes())].append(p)
print('files',len(files),'bytes RGBA',sum(x.nbytes for x in data.values()),'disk',sum(x.stat().st_size for x in files))
for name,groups in [('RGBA',rgba),('alpha',alpha),('maxRGB+alpha',rgbmax)]:
 du=[g for g in groups.values() if len(g)>1]
 print(name,'groups',len(du),'potential saves',sum(len(g)-1 for g in du),'bytes',sum((len(g)-1)*data[g[0]].nbytes for g in du))
 for g in sorted(du,key=lambda g:-(len(g)-1)*data[g[0]].nbytes):
  print('  ',data[g[0]].shape,' '.join(str(x.relative_to(root)) for x in g))
print('Same-alpha group best affine color')
for g in alpha.values():
 if len(g)<2: continue
 for a,b in itertools.combinations(g,2):
  A,B=data[a],data[b]
  if np.array_equal(A,B): continue
  # Fit pure per-channel multiply on RGBA including RGB of transparent texels
  x=A[:,:,:3].reshape(-1,3).astype(np.float64); y=B[:,:,:3].reshape(-1,3).astype(np.float64)
  def err(x,y):
   c=(x*y).sum(0)/np.maximum((x*x).sum(0),1)
   out=np.clip(np.round(x*c),0,255)
   return np.max(np.abs(out-y)),np.mean(np.abs(out-y)),c
  ab=err(x,y); ba=err(y,x)
  if ab[0] > ba[0]: a,b=b,a; ab=ba
  if ab[0] <=10 or ab[1] < .15: print(a.name,b.name,'max',ab[0], 'mae',round(ab[1],3),'mul',ab[2])
