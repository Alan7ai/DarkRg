"""Rebuild the local 3744 gameplay candidate from the project's accepted offline inputs."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from compile_gameplay import ROOT,HERE,ZIG,once,read,ruins_source
import actor_catalog
import client_sources
import class_preparations
sys.path.insert(0,str(ROOT/'rglike'))
from arena import arena_entry
from ruins import native_adapter as rgl_layout
from ue_gear import stage_native as rgl_gear

PROJECT=ROOT.parents[1]
LOCAL=PROJECT/'collaboration/dnd-local'
PARENT=PROJECT/'runtime/lower-floor-3724/npc/DungeonCrawler.exe'
ZIG=PROJECT/'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
BASE='6071b0f93f05eab6b62b1de24c8dfd43b3d8944d4e24c4e8c85a350215c6924b'
ACTOR_CORE_RVA,ACTOR_CORE_SIZE=0x15000000,44400
MODULES=['world-map','highroller-grade','highroller-loot','actor-catalog','highroller-entry','class-preparations','hoard-startup','rgl-gear']
OUT=ROOT/'research/lower-floor-3744/Saved/ClientBuild'
DEST=ROOT/'runtime/lower-floor-3744/native'
def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()
def save(p,d):
    p.write_bytes((json.dumps(d,indent=2)+'\n').encode())
def stage(work):
    game=work/'offline'
    parent=game/'Client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
    parent.parent.mkdir(parents=True)
    shutil.copyfile(PARENT,parent)
    shutil.copytree(LOCAL/'native',work/'native',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    for item in ['scripts/build-native.py','Server/backend/config/affix-rework-3711-operations.v1.json']:
        (work/item).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(LOCAL/item,work/item)
    catalog=work/'Server/Assets/layout-catalog.json'
    catalog.parent.mkdir()
    shutil.copyfile(ruins_source.CATALOG,catalog)
    config=work/'native/modules.json'
    d=json.loads(config.read_bytes())
    # Import the two original loot selectors from the reviewed 3714 project
    # receipt. The 3724 and 3740 clients already include this gameplay module.
    receipt=PROJECT/'runtime/highroller-loot-3714/patch.json'
    assert sha(receipt)=='c1f2432f5fdba8c904dcb8323358265719e695f8a0891259bbea72e0bce85b13'
    legacy=json.loads(receipt.read_bytes())['patches']
    d['modules']['highroller-loot']=dict(source='reference/tools/highroller-loot-3714.cpp',
        hooks=[dict(rva=r['rva'],expected=r['after'],symbol=r['label'],opcode=int(r['after'][:2],16)) for r in legacy])
    d['modules']['actor-catalog']=actor_catalog.client_module()
    d['modules']['class-preparations']=class_preparations.client_module()
    # Keep the engine and game-mode predicates intact. Only the two original
    # Blueprint requests used by BP_HoardBase pass through the local adapter.
    d['modules']['hoard-startup']=dict(source='reference/tools/HoardStartup3745.cpp',hooks=[
        dict(rva='0x6376ccd',expected='e88eeb0600',symbol='DndFixedHoardBegin3745',opcode=232),
        dict(rva='0x63763de',expected='e81d943500',symbol='DndFixedHoardReading3745',opcode=232)])
    class_preparations.prepare(work/'native/reference/runtime', work/'native/reference/preparations')
    d['modules']['rgl-gear']=rgl_gear.stage(work/'native')
    d.update(baselineSHA256=BASE,modules={k:d['modules'][k] for k in MODULES})
    save(config,d)
    tools=work/'native/reference/tools'
    client_sources.prepare(tools)
    rgl_layout.prepare(tools)
    arena_entry.prepare(tools)
    (tools/'actor-catalog-3744.cpp').write_bytes(actor_catalog.client_source(read,once).encode())
    return tools,game

def assemble(work):
    tools,game=stage(work)
    compiled=work/'out/compiled'
    args=[sys.executable,'-B',str(work/'scripts/build-native.py'),'--game-root',str(game),
          '--zig',str(ZIG),'--output',str(compiled)]
    for name in MODULES:args+=['--module',name]
    try:
        subprocess.run(args,cwd=work,check=True)
    except subprocess.CalledProcessError:
        print('Offline adapters compiled before failure:',
              [f.stem for f in sorted(compiled.glob('*.obj'),key=lambda p:p.stat().st_mtime)],file=sys.stderr)
        for log in sorted(compiled.glob('*.log')):
            if log.stat().st_size:
                print(log.name,log.read_text(encoding='utf-8'),file=sys.stderr)
        raise
    receipt=json.loads((compiled/'native-build.json').read_bytes())
    intermediate=compiled/'DungeonCrawler.exe'
    assert receipt['inputSHA256']==BASE and sha(intermediate)==receipt['outputSHA256']
    assert [r['module'] for r in receipt['modules']]==MODULES
    # Reuse the complete 3740 courier build recipe. Keep the staging and release
    # directories local to 3744, with its parent pinned to the preceding receipt.
    script=PROJECT/'research/lower-floor-3740/build_native.py'
    recipe=once(script.read_text(encoding='utf-8-sig'),'out = root / "runtime/lower-floor-3740/native"',
                'out = here / "release"')
    scope=dict(__name__='local_courier',__file__=str(script))
    exec(compile(recipe,str(script),'exec'),scope)
    assert scope['parent_hash']==BASE and scope['parent']==PARENT
    scope.update(here=tools,parent=intermediate,parent_hash=receipt['outputSHA256'])
    (tools/'Saved').mkdir()
    shutil.copyfile(compiled/'round-catalog.generated.inc',tools/'round-catalog.generated.inc')
    scope['build']()
    product=tools/'release/DungeonCrawler.exe'
    client=json.loads((tools/'release/manifest.json').read_bytes())['client']
    assert client['sha256']==sha(product) and client['parentSHA256']==receipt['outputSHA256']
    client['path']=(DEST/product.name).relative_to(ROOT).as_posix()
    sys.path.insert(0,str(LOCAL/'native'))
    from pe import offset
    import stash_ui
    import audio_entries
    final_image,receipt['stashUI']=stash_ui.integrate(product.read_bytes())
    receipt['stashUI']['sourceSHA256']=client['sha256']
    final_image,receipt['audioEntries']=audio_entries.integrate(final_image)
    # Replace only our five older local diagnostic directory constants.
    # These strings refer to the development installation and are not needed for play.
    # Keep fixed sizes, ownership checks, game data and original game code intact.
    old=(str(PROJECT/'runtime/runs/FirewallStartup-')+'\0').encode('utf-16-le')
    local=('..\\..\\..\\..\\Data\\runtime\\runs\\FirewallStartup-'+'\0').encode('utf-16-le')
    assert len(local)<=len(old) and final_image.count(old)==5
    final_image=final_image.replace(old,local.ljust(len(old),b'\0'))
    assert str(PROJECT).encode('utf-16-le') not in final_image
    product.write_bytes(final_image)
    client['sha256']=sha(product)
    actor_core_offset=offset(final_image,ACTOR_CORE_RVA,ACTOR_CORE_SIZE)
    actor_core=final_image[actor_core_offset:actor_core_offset+ACTOR_CORE_SIZE]
    policy=json.loads(subprocess.check_output(['node',str(ROOT/'framework/generation/client-grades.cjs')],cwd=ROOT))
    assert client_sources.grade_config(policy).encode()==(tools/'floor-grades.generated.inc').read_bytes()
    receipt.update(courierSHA256=sha(tools/'native_courier_box.cpp'),client=client,
                   actorCoreSHA256=hashlib.sha256(actor_core).hexdigest(),
                   floorPolicy=sha(ROOT/'framework/generation/active-grades.json'),
                   gradeCatalog=policy['catalogHash'],rglGradeCatalog=client_sources.rgl_grade_config()['catalogHash'],
                   gradeHeader=sha(tools/'floor-grades.generated.inc'),
                   buildSources={f.name:sha(f) for f in [script,HERE/'client_build.py',HERE/'client_sources.py',
                   ROOT/'rglike/ue_gear/carry_overlay.py',ROOT/'rglike/ruins/grade-policy.cjs',
                   ROOT/'rglike/ruins/nightmare.json',
                   HERE/'actor_catalog.py',HERE/'stash_ui.py',HERE/'audio_entries.py',
                   HERE/'class_preparations.py',HERE/'ClassPreparations3745.cpp',
                   HERE/'HoardStartup3745.cpp',HERE/'HoardTrace3745.hpp',
                   ROOT/actor_catalog.RESOURCE_CLASSES,HERE/'DeathRound3744.hpp',
                   HERE/'ShrineCatalog3745.hpp',HERE/'ShrineGroups3745.hpp',
                   HERE/'DenseActors3744.hpp',HERE/'VisitBinding3744.hpp',HERE/'VisitSelection.hpp',
                   HERE/'FloorGrades3744.hpp',HERE/'GradeResource3744.hpp',HERE/'StartGate3745.hpp',
                   ROOT/'rglike/arena/arena_entry.py',ROOT/'rglike/ruins/native_adapter.py',
                   ROOT/'rglike/ue_gear/stage_native.py',ROOT/'rglike/ue_gear/native_compile_check.cpp',
                   *sorted((ROOT/'rglike/ue_gear').glob('*.hpp'))]})
    manifest=dict(version=3744,kind='offline-gameplay',nativeFormat='DLAYOUT2',gameHostAttached=True,
        client=client,archive='runtime/lower-floor-3744/native/DungeonGameplay3744.lib',
        test='runtime/lower-floor-3744/native/Test-Native3744.ps1',source='framework/native/client_build.py',
        baseSHA256=BASE,modules=MODULES+['courier'],gameStarted=False,branch=ROOT.name,
        alternateLayout='DLRGL001')
    save(work/'native-build.json',receipt)
    save(work/'manifest.json',manifest)
    for f in [product,work/'native-build.json',work/'manifest.json']:
        f.replace(DEST/f.name)
    print('3744 client:',client['sha256'])

if __name__=='__main__':
    assert sha(PARENT)==BASE
    OUT.mkdir(exist_ok=True,parents=True)
    with tempfile.TemporaryDirectory(dir=OUT,prefix='mod-') as path:
        assemble(Path(path))
