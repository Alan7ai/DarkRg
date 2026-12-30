"""Create and verify a clean ZIP64 release from the player-only staging tree."""
from pathlib import Path
import io, os, hashlib, json, stat, sys, time, zipfile, zlib
ROOT=Path(__file__).resolve().parents[3]
SCRATCH=ROOT/'out/rglike-player'
GAME=SCRATCH/'game'
OUT=ROOT/'distribution'
NAME='Dark-Solo-20261229'
VC='运行组件/vc_redist.x64.exe'
VC_HASH='6ffdeeff6aae9f5dcd52217571b2c2a47de367af8aa3db953542bf25c4c29a0d'
PARTIAL=OUT/(NAME+'.building')
ARCHIVE=OUT/(NAME+'.zip')
assert OUT.resolve()==OUT and GAME.resolve()==GAME
assert not (GAME/'Data').exists()
def load(p):return json.loads(p.read_bytes())
def digest(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
def secure(p):
    assert p.resolve()==p and not p.is_symlink() and not p.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT,p
def verify_profiles(path):
    # Catch a stale precompiled launcher as well as stale generated sources.
    reader=path.read_bytes()
    profiles=load(Path(__file__).parent/'inputs/portable-profile-hashes.json')
    if len(profiles)!=5 or not all(row['portable'].encode('utf-16-le') in reader
            and row['development'].encode('utf-16-le') not in reader for row in profiles):
        raise ValueError('The launcher is missing the portable role checks. Rebuild before packing.')
def inventory():
    game=load(SCRATCH/'client-inventory.json')
    core=load(SCRATCH/'world-inventory.json')
    verify_profiles(GAME/'Core/Adventure.dll')
    rows={r['path']:r for r in game}
    assert len(rows)==len(game)==528
    allowed={'Adventure.exe','Adventure.dll','Adventure.deps.json','Adventure.runtimeconfig.json',
             'Node-LICENSE.txt','DotNet-LICENSE.txt','DotNet-ThirdPartyNotices.txt',
             'node.exe','World.bin','hostfxr.dll'}
    deps=load(GAME/'Core/Adventure.deps.json')
    for name,assets in deps['targets'][deps['runtimeTarget']['name']].items():
        if name.startswith('Adventure/'):continue
        for section in ('runtime','native'):
            for f in assets[section]:
                assert f.lower().endswith('.dll') and Path(f).name==f
                allowed.add(f)
    trusted={'Core/World.bin':core['world'],'Core/node.exe':core['runtime'],VC:VC_HASH}
    for n in allowed:
        if n.lower().endswith('.dll') and n!='Adventure.dll':
            trusted['Core/'+n]=digest(ROOT/'distribution/DND-Local-20261111/Launcher'/n)
    for name in ['开始游戏.exe','游玩说明.txt', VC,*('Core/'+n for n in allowed)]:
        file=GAME/name
        secure(file)
        h=digest(file)
        if name in trusted:assert trusted[name]==h,name
        rows[name]={'path':name,'sha256':h,'bytes':file.stat().st_size}
    assert len(rows)==777,len(rows)
    real=set()
    for p in GAME.rglob('*'):
        secure(p)
        name=p.relative_to(GAME).as_posix()
        if p.is_dir():
            assert any(k.startswith(name+'/') for k in rows),name
            continue
        assert p.is_file() and name in rows and p.stat().st_size==rows[name]['bytes'],name
        assert p.suffix.lower() in {'.dll','.exe','.bin','.json','.dat','.mp4','.ttf','.tps','.cur','.ini','.pak','.utoc','.ucas','.txt'},name
        if '/source/' in name.casefold():
            assert name in {'Client/DungeonCrawler/Plugins/SteamAudio/Source/SteamAudioSDK/lib/windows-x64/'+lib
                         for lib in ('GPUUtilities.dll','phonon.dll','TrueAudioNext.dll')},name
        assert not any(word in name.casefold() for word in ('/saved/','/tests/','/account/','/logs/','/runs/','transcript','private-notes','_test','agent.md','conversation')),name
        real.add(name)
    assert real==set(rows)
    print('Verified strict file list',len(real),'files',sum(v['bytes']for v in rows.values()),'bytes',flush=True)
    return rows

def zipit(rows):
    assert not PARTIAL.exists() and not ARCHIVE.exists()
    inventory=SCRATCH/'sealed-files.json'
    inventory.write_text(json.dumps(rows,indent=1,ensure_ascii=False),encoding='utf-8')
    total=0
    now=time.monotonic()
    with zipfile.ZipFile(PARTIAL,'x',allowZip64=True) as z:
        for name,r in sorted(rows.items(),key=lambda x:(x[0].startswith('Client/'), x[0])):
            record=zipfile.ZipInfo(NAME+'/'+name,date_time=(2026,12,29,0,0,0))
            record.file_size=r['bytes']
            record.create_system=0
            record.external_attr=32
            h=hashlib.sha256()
            with (GAME/name).open('rb',buffering=1024*1024) as stream:
                head=stream.read(2<<20)
                # Do not inflate distribution size by deflating already compressed game chunks.
                if len(zlib.compress(head,1))<len(head)*0.975:
                    record.compress_type=zipfile.ZIP_DEFLATED
                    record._compresslevel=2
                with z.open(record,'w',force_zip64=record.file_size>=(1<<31)-1) as dest:
                    chunk=head
                    while chunk:
                        h.update(chunk)
                        dest.write(chunk)
                        total+=len(chunk)
                        if time.monotonic()-now>=35:
                            print('Packed',total,'bytes',flush=True);now=time.monotonic()
                        chunk=stream.read(8<<20)
            assert h.hexdigest()==r['sha256'],name
    print('Packed',len(rows),'files, archive bytes',PARTIAL.stat().st_size,flush=True)

def verify(archive,rows):
    total=0
    tick=time.monotonic()
    with zipfile.ZipFile(archive,'r') as z:
        assert not z.comment and len(z.infolist())==len(rows)
        assert set(z.namelist())=={NAME+'/'+n for n in rows}
        for f in z.infolist():
            assert not f.comment and not f.is_dir() and not (f.flag_bits & 1)
            name=f.filename.split('/',1)[1]
            r=rows[name]
            assert f.file_size==r['bytes']
            with z.open(f) as stream:
                sha=hashlib.file_digest(stream,'sha256').hexdigest()
                assert sha==r['sha256'],name
            total+=f.file_size
            if time.monotonic()-tick>=35:
                print('Readback',total,'bytes',flush=True);tick=time.monotonic()
    print('Validated all ZIP contents',len(rows),total,flush=True)
    checksum=digest(archive)
    if archive==PARTIAL:
        assert not ARCHIVE.exists()
        archive.rename(ARCHIVE)
    result={'name':ARCHIVE.name,'sha256':checksum,'compressed':ARCHIVE.stat().st_size,'expanded':total,'files':len(rows)}
    (SCRATCH/'release-receipt.json').write_text(json.dumps(result,indent=2)+'\n','utf8')
    print(result,flush=True)

def add_prerequisite():
    # The original ZIP was already being written when the DLL import check
    # completed. Extend only our verified, as-yet-undelivered artifact.
    rows=inventory()
    prev=load(SCRATCH/'sealed-files.json')
    current=load(SCRATCH/'release-receipt.json')
    assert current['name']==ARCHIVE.name and current['files']==len(prev)==776
    assert set(rows)-set(prev)=={VC} and all(rows[k]==v for k,v in prev.items())
    secure(ARCHIVE)
    assert not PARTIAL.exists() and ARCHIVE.stat().st_size==current['compressed']
    assert digest(ARCHIVE)==current['sha256']
    with zipfile.ZipFile(ARCHIVE,'r') as z:
        assert z.namelist() and set(z.namelist())=={NAME+'/'+n for n in prev}
        start=z.start_dir
        z.fp.seek(start)
        footer=z.fp.read()
    assert len(footer)<1024*1024 and footer.startswith(b'PK\x01\x02')
    (SCRATCH/'previous-directory.bin').write_bytes(footer)
    (SCRATCH/'previous-zip.json').write_text(json.dumps({**current,'directory':start}),'utf8')
    ARCHIVE.rename(PARTIAL)
    try:
        with zipfile.ZipFile(PARTIAL,'a',allowZip64=True) as z:
            entry=zipfile.ZipInfo(NAME+'/'+VC,date_time=(2026,12,29,0,0,0))
            entry.create_system=0
            entry.external_attr=32
            content=(GAME/VC).read_bytes()
            assert hashlib.sha256(content).hexdigest()==VC_HASH
            z.writestr(entry,content,compress_type=zipfile.ZIP_STORED)
    except Exception:
        with PARTIAL.open('r+b') as f:
            f.seek(start)
            f.write(footer)
            f.truncate()
        assert digest(PARTIAL)==current['sha256']
        PARTIAL.rename(ARCHIVE)
        raise
    (SCRATCH/'sealed-files.json').write_text(json.dumps(rows,indent=1,ensure_ascii=False),encoding='utf-8')
    verify(PARTIAL,rows)

if __name__=='__main__':
    mode=sys.argv[1] if len(sys.argv)>1 else 'check'
    if mode=='add-prerequisite':add_prerequisite()
    elif mode=='verify':
        verify(PARTIAL if PARTIAL.exists() else ARCHIVE,load(SCRATCH/'sealed-files.json'))
    elif mode=='pack':
        rows=inventory()
        zipit(rows)
        verify(PARTIAL,rows)
    else:inventory()
