"""Tutorial -> native Ruins_Bath A/D/S; only streaming names/header layout change."""
import importlib.util,json,hashlib,struct,shutil
from pathlib import Path
root=Path(__file__).resolve().parents[1];sp=importlib.util.spec_from_file_location('zen',root/'tools/build-tutorial-room-resource-2782.py');z=importlib.util.module_from_spec(sp);sp.loader.exec_module(z)
def donor_names(data,start=60):
 count,size,v=struct.unpack_from('<IIQ',data,start);assert 0<count<4096
 pos=start+16+10*count;begin=pos;result={}
 for i in range(count):
  hi,lo=data[start+16+8*count+2*i:start+18+8*count+2*i];length=((hi&127)<<8)|lo;width=2 if hi&128 else 1
  raw=data[pos:pos+length*width];assert len(raw)==length*width;pos+=length*width
  name=raw.decode('utf-16le' if width==2 else 'ascii');result[name]=data[start+16+8*i:start+24+8*i]
 assert pos-begin==size
 return result,v
source=(z.INPUT/'Tutorial_Sewers_1_P.umap').read_bytes();assert z.digest(source)==z.EXPECTED
entries,version,end=z.decode_batch(source,60);pad=struct.unpack_from('<Q',source,end)[0];assert pad==(-end)%8;tail=end+8+pad
changes=[];donors=[]
for layer in 'ADS':
 name='Ruins_Bath_'+layer;f=root/f'research/evidence/{name}-zen-header-study-20261028.bin';b=f.read_bytes();native,v=donor_names(b);assert v==version
 old='Tutorial_Sewers_1_'+layer;oldpath='/Game/DungeonCrawler/Maps/Dungeon/Modules/Tutorial/Tutorial_Sewers_1/'+old;newpath='/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Bath/'+name
 for before,after in [(old,name),(oldpath,newpath)]:
  indexes=[i for i,(n,_) in enumerate(entries) if n==before];assert len(indexes)==1 and after in native;i=indexes[0];entries[i]=(after,native[after]);changes.append({'index':i,'before':before,'after':after,'nativeHash':native[after].hex()})
 donors.append({'layer':layer,'path':str(f),'sha256':z.digest(b)})
strings=b''.join(n.encode('ascii') for n,_ in entries);batch=struct.pack('<IIQ',len(entries),len(strings),version)+b''.join(h for _,h in entries)+b''.join(len(n).to_bytes(2,'big') for n,_ in entries)+strings
padding=(-(60+len(batch)))%8;candidate=bytearray(source[:60]+batch+struct.pack('<Q',padding)+bytes(padding)+source[tail:]);delta=len(candidate)-len(source)
for pos in (4,24,28,32,36,40,44,48,52,56):
 n=struct.unpack_from('<I',source,pos)[0];assert tail<=n<=len(source);struct.pack_into('<I',candidate,pos,n+delta)
assert candidate[tail+delta:]==source[tail:]
out=root/'runtime/tutorial-room-candidate-3454';shutil.copytree(z.TEMPLATE,out/'raw');(out/'raw/chunks/e7f85a26470a8dd400000001').write_bytes(candidate)
report={'version':3454,'map':'Ruins_Bath','sourceSHA256':z.digest(source),'candidateSHA256':z.digest(candidate),'headerDelta':delta,'nativeAlignmentPadding':padding,'changes':changes,'donors':donors,'allBytesAfterNameBatchPaddingPreserved':True,'monsterDataChanged':False,'gameModeChanged':False,'forcedPortalOverlay':False,'gameExecuted':False}
(out/'resource-change.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps({'output':str(out),'delta':delta,'changes':len(changes)}))
