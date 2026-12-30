"""Read only the local 3745 shrine assets. Preserve native transforms, UVs and convex hulls for alignment."""
from pathlib import Path
import hashlib, json, struct
import numpy as np
home=Path(__file__).resolve().parent
bp=(home/'BP_StatueCursedLuck.uasset.bin').read_bytes()
sm=(home/'SM_Cursed_Shrine_Fortune_01.uasset.bin').read_bytes()
def u32(i):return struct.unpack_from('<I',sm,i)[0]
def sha(data):return hashlib.sha256(data).hexdigest()
print(sha(bp),sha(sm))
if not __debug__:
 raise RuntimeError("Run without -O so that data validation remains enabled")
assert sha(bp)=='be26aed3ec64b378a50a1f041c8e5eeb2b522433837ed5e8256c84dce99c4e70'
assert sha(sm)=='303668f77d007c802fae2645ab8309211d1b3d2b8cafd67b120953ca7787502c'
survey=(home/'exports.txt').read_text(encoding='utf8')
assert 'SCAN 92 230053 0' in survey
importers={}
for line in survey.splitlines():
 if line.startswith('REVERSE '):
  _,asset,container,parent=line.split(' ',3)
  importers.setdefault(asset,set()).add(Path(parent).stem)
assert importers['Meshes/SM_Cursed_Shrine_Fortune_01']=={'BP_StatueCursedLuck'}
assert importers['Materials/MI_Cursed_Shrine_Fortune_01']=={'SM_Cursed_Shrine_Fortune_01'}
assert importers['BP_StatueCursedLuck']=={'Id_Props_StatueCursedLuck'}
assert importers['Materials/Outline/MI_Outline2']=={'BP_StatueCursedLuck','BP_StatueCursedPower','BP_Statue_Dwarven','BP_Statue02'}
# Pinned package indices, anchor names and construction tree from the native 3745 metadata.
assert struct.unpack_from('<i',bp,16646+6)==(-214,)
assert struct.unpack_from('<3i',bp,16794+12)==(-213,1,-147)
assert struct.unpack_from('<i',bp,26277+8)==(-151,)
assert struct.unpack_from('<6i',bp,26669+6)==(-75,28,118,0,17,0)
assert struct.unpack_from('<8i',bp,26767+8)==(-48,12,118,0,17,0,1,40)
assert struct.unpack_from('<10i',bp,26835+8)==(-48,11,118,0,17,0,3,38,39,35)
for pos,nameid,visible in [(20249,107,False),(23614,98,True)]:
 assert struct.unpack_from('<ii',bp,pos)==(nameid,0)
 assert bp[pos+24:pos+32]==struct.pack('<BiBBB',0x1c,-135,0x27 if visible else 0x28,0x28,0x16)
assert u32(430377)==5833 and u32(547071)==11666 and u32(593757)==7450*6
v=np.frombuffer(sm,'<3f',count=5833,offset=430381)
uv=np.frombuffer(sm,'<4e',count=5833,offset=547075)
f=np.frombuffer(sm,'<3H',count=7450,offset=593761)

normals=np.frombuffer(sm,'4i1',5833*2,500403)[1::2,:3].astype(float)/127
assert f.max()==len(v)-1 and np.isfinite(v).all() and np.isfinite(uv).all()
assert np.allclose((v.min(0)+v.max(0))/2,struct.unpack_from('<3d',sm,430098+49),atol=1e-4)
assert np.allclose((v.max(0)-v.min(0))/2,struct.unpack_from('<3d',sm,430098+73),atol=1e-4)
def volume(x,y):
 a,b,c=x[y].transpose(1,0,2)
 return float((a*np.cross(b-a,c-a)).sum()/6)
assert volume(v,f)<0
hulls=[]
assert u32(1234)==9
for j in [1238,1887,3496,5105,6714,8323,9932,11541,12430]:
 assert sm[j:j+3]==bytes.fromhex('801130')
 k=u32(j+3)
 h=np.frombuffer(sm,'<3d',count=k,offset=j+7)
 m=j+7+k*24
 idx=np.frombuffer(sm,'<3i',u32(m)//3,m+4)
 bb=struct.unpack_from('<6d',sm,m+4+u32(m)*4)
 assert np.allclose(h.min(0),bb[:3]) and np.allclose(h.max(0),bb[3:])
 assert len(idx)==k*2-4 and idx.max()==k-1 and idx.min()==0 and volume(h,idx)>0
 hulls.append(dict(vertices=h.tolist(),faces=idx.tolist(),bounds=bb))
 print('Hull',len(hulls)-1,k,bb)
def xyz(i):return struct.unpack_from('<3d',bp,i)
d=dict(vertices=v.tolist(),faces=f[:,::-1].tolist(),uv=uv[:,:2].tolist(),uv1=uv[:,2:].tolist(),normals=normals.tolist(),ucx=hulls,
       bp_sha256=sha(bp),sm_sha256=sha(sm),basis='UE local cm, positive Y facing, UV V down, all faces oriented for right-handed cross product before coordinate conversion',
       niagara=xyz(26277+8+14),pointLight=xyz(26509+23+31),pointLight1=xyz(26409+21+23),orbOuter=xyz(16794+12+86),orbScale=xyz(16794+12+110))
print(d['niagara'],d['pointLight'],d['pointLight1'],d['orbOuter'])
result=home/'shrine.json'
data=json.dumps(d,separators=(',',':'),allow_nan=False)
if result.exists():
 assert result.read_text(encoding='utf8')==data, 'Reference changed, compare against a separate output directory'
else:
 result.write_text(data,encoding='utf8')
print('PASS',sha(result.read_bytes()))

