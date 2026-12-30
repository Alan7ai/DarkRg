import json, pathlib,runpy,shutil,struct as s,subprocess
root=pathlib.Path.cwd()
decode=runpy.run_path('tools/build-stables-sky-3635.py')['decode']
def layout(b):
 a,i,e=s.unpack_from('<3I',b,24)
 off=s.unpack_from('<I',b,48)[0]
 names,version,tail=decode(b,off)
 refs={}
 for r in s.unpack_from(f'<{(e-i)//8}Q',b,i):
  if r>>62==2: refs.setdefault((r>>32)&0x3fffffff,set()).add(r&0xffffffff)
 return a,off,names,version,tail,refs
for branch,native,chunk,container in [
 ('claude','SK_Skeletonswordman','72bceac01765853800000001','0a69999d4b98ae1300000006'),
 ('gpt','SK_Skeleton_Archer','13c74ed0cd74e27e00000001','fe6112610273200900000006')]:
 d=root/f'research/{branch}-model-branch'
 src=d/'IoStoreCandidate/readback'
 b=bytearray((src/'chunks'/chunk).read_bytes())
 donor=(root/f'research/evidence/{native}-zen-header-study-20261028.bin').read_bytes()
 a,off,names,v,tail,refs=layout(b)
 da,_,dn,dv,_,dr=layout(donor)
 assert v==dv
 store=bytearray((src/'chunks'/container).read_bytes())
 n=s.unpack_from('<I',store,16)[0]
 ids=s.unpack_from(f'<{n}Q',store,20)
 row=24+8*n+16*ids.index(int.from_bytes(bytes.fromhex(chunk[:16]),'little'))
 count,offset=s.unpack_from('<II',store,row)
 assert count==len(names)
 changes=[]
 for suffix in ('_Skeleton','_PhysicsAsset'):
  k,=[i for i,(name,_) in enumerate(names) if name.endswith(suffix)]
  dk,=[i for i,(name,_) in enumerate(dn) if name.endswith(suffix)]
  h,=refs[k]
  dh,=dr[dk]
  names[k]=dn[dk]
  b[a+8*h:a+8*h+8]=donor[da+8*dh:da+8*dh+8]
  changes.append((k,dn[dk][0]))
 request=d/'native-package-names.json'
 request.write_text(json.dumps([name for _,name in changes]))
 native_ids=json.loads(subprocess.check_output([str(root/'tools/dotnet10/dotnet.exe'),str(root/'tools/DndAssetProbe/bin/Release/net10.0/DndAssetProbe.dll'),f'--package-id-list={request}']).splitlines()[-1])
 for (k,_),new in zip(changes,native_ids,strict=True):s.pack_into('<Q',store,row+offset+8*k,new)
 encoded=[name.encode('ascii') for name,_ in names]
 batch=s.pack('<IIQ',len(names),sum(map(len,encoded)),v)+b''.join(h for _,h in names)+b''.join(s.pack('>H',len(x)) for x in encoded)+b''.join(encoded)
 header=s.unpack_from('<I',b,4)[0]
 assert b[tail:header]==bytes(4*len(names))
 s.pack_into('<I',b,4,header+len(batch)-(tail-off))
 out=d/'NativeBinding/raw'
 shutil.copytree(src,out)
 (out/'chunks'/chunk).write_bytes(b[:off]+batch+b[tail:])
 (out/'chunks'/container).write_bytes(store)
 print(branch,changes)

