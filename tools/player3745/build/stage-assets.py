"""Stage project-provided retail files and the release overlays from explicit inventories only."""
from pathlib import Path
import hashlib, json, os, re, shutil, sys
ROOT=Path(__file__).resolve().parents[3]
SCRATCH=ROOT/'out/rglike-player'
OUT=SCRATCH/'game'
BASE=ROOT/'distribution/DND-Local-20261111/Client'
APP=ROOT/'shipping/3745-rglike-1'
LAYERS=APP/'runtime/lower-floor-3744'
CAT=Path(__file__).resolve().parent/'inputs'
assert not OUT.is_symlink() and OUT.resolve()==OUT
def read(name):return json.loads((CAT/(name+'.json')).read_text('utf-8-sig'))
def digest(p):
    with p.open('rb') as stream: return hashlib.file_digest(stream,'sha256').hexdigest()
def put(src,name,expected,clean=None):
    if Path(name).is_absolute() or '..' in Path(name).parts:raise ValueError(name)
    dest=OUT/'Client'/name
    assert dest.resolve()==dest and src.is_file() and ROOT in src.resolve().parents
    assert str(dest).lower() not in targets
    if src.stat().st_size!=expected['bytes']:raise ValueError(src)
    dest.parent.mkdir(parents=True,exist_ok=True)
    if clean:
        assert digest(src)==expected['sha256'].lower()
        content=clean(src.read_bytes())
        dest.write_bytes(content)
        wanted=hashlib.sha256(content).hexdigest()
    else:
        wanted=expected['sha256'].lower()
        if not dest.exists() or dest.stat().st_size!=expected['bytes'] or digest(dest)!=wanted:
            temp=dest.with_name(dest.name+'.copying')
            shutil.copyfile(src,temp)
            if digest(temp)!=wanted: raise ValueError('Unexpected release bytes '+str(src))
            temp.replace(dest)
    targets[str(dest).lower()]={'path':dest.relative_to(OUT).as_posix(),'sha256':wanted,'bytes':dest.stat().st_size}
targets={}
for row in read('base'):
    src=BASE/row['path']
    assert src.is_file()
    put(src,row['path'],row)
print('Base files verified',len(targets),flush=True)
for row in read('add'):
    src=ROOT/row['path']
    if 'Saved' in src.parts:
        assert src.name.startswith('pakchunk3744-')
        continue
    name=src.name
    clean=None
    if src.suffix=='.exe':
        dest='DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
        src=LAYERS/'native/DungeonCrawler.exe'
        info=json.loads((LAYERS/'native/native-build.json').read_bytes())
        row={'bytes':src.stat().st_size,'sha256':info['client']['sha256']}
    elif src.suffix=='.ini':
        assert name=='DndCraftStones3712.ini'
        dest='DungeonCrawler/Config/Tags/'+name
        clean=lambda b:re.sub(br',DevComment="[^"]*"',b'',b)
    else:
        assert src.suffix in ('.pak','.utoc','.ucas')
        dest='DungeonCrawler/Content/Paks/'+name
        if name.startswith('pakchunk3744-'):
            src=LAYERS/'gameplay'/name
            row={'bytes':src.stat().st_size,'sha256':digest(src)}
            if src.suffix!='.pak': assert row['sha256']==digest(APP/'research/lower-floor-3744/Saved/Package3744/runtime'/name)
    put(src,dest,row,clean)
assert len(targets)==528
assert len(list((OUT/'Client').rglob('*.exe')))==4
assert {p for p in (OUT/'Client').rglob('*') if p.is_file()}=={OUT/r['path'] for r in targets.values()}
(SCRATCH/'client-inventory.json').write_text(json.dumps(list(targets.values()),indent=1),'utf8')
print('Verified',len(targets),'client files,',sum(r['bytes'] for r in targets.values()),'bytes',flush=True)
