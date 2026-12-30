"""Exercise the local gameplay headers actually used by the 3744 client."""
from pathlib import Path
from client_build import ROOT,HERE,OUT,DEST,LOCAL,ZIG,ACTOR_CORE_RVA,ACTOR_CORE_SIZE,MODULES,sha
from compile_gameplay import read,once
import sys,os,json,tempfile,importlib,subprocess,hashlib
import actor_catalog
import client_sources
sys.path.insert(0,str(LOCAL/'native'))
sys.path.insert(0,str(LOCAL/'native/reference/tools'))
import pe

def verify_actor_calls(receipt):
    # Tie each entry to the project's original object file, independently of
    # the new module recipe. Verify both users resolve to a single policy.
    base=ROOT/'runtime/tutorial-inventory-input-3652/relocated'
    manifest=json.loads(read('runtime/tutorial-inventory-input-3652/relocated/manifest.json',
        '06F53C28D0135733D2A33A6D6C48BBFBF4360A5FA37E1D21B81FE98A707AF650'))
    core=(base/'core.bin').read_bytes()
    assert hashlib.sha256(core).hexdigest()==manifest['CodeSHA256']
    relocations={row['offset']:row for row in manifest['Relocations'] if row.get('targetSection')==1}
    assert manifest['CodeRva']==ACTOR_CORE_RVA
    patches=receipt['patches']
    assert len(patches)==3
    for pos,patch,expected in zip((22878,23925,32533),patches,actor_catalog.client_module()['hooks'],strict=True):
        site=relocations[pos]
        assert site['target']==('_ZL24TutorialCatalogClass3481PKcj' if pos==22878 else '_ZL25TutorialMonsterFamily3183yyPj')
        assert all(patch[key]==expected[key] for key in ('rva','symbol'))
        assert patch['before']==expected['expected']==core[pos-1:pos+4].hex()
        caller=ACTOR_CORE_RVA+pos-1
        assert int(patch['rva'],16)==caller
        target=caller+5+int.from_bytes(bytes.fromhex(patch['after'])[1:],'little',signed=True)
        assert target==int(patch['entryRva'],16)
        assert int(receipt['codeRva'],16)<=target<int(receipt['codeRva'],16)+receipt['codeBytes']
    assert patches[0]['entryRva']!=patches[1]['entryRva']==patches[2]['entryRva']

def check():
    receipt=json.loads((DEST/'native-build.json').read_bytes())
    binary=DEST/'DungeonCrawler.exe'
    assert sha(binary)==receipt['client']['sha256']
    data=binary.read_bytes()
    role=(ROOT/'runtime/TwoModuleSelectedRole3744.cs').read_text(encoding='utf-8')
    assert receipt['client']['sha256'] in role
    assert [mod['module'] for mod in receipt['modules']]==MODULES
    assert sum(len(mod['patches']) for mod in receipt['modules'])==20
    catalog=receipt['modules'][-1]
    verify_actor_calls(catalog)
    generated=actor_catalog.client_source(read,once).encode()
    assert hashlib.sha256(generated).hexdigest()==catalog['sourceSHA256']
    resources=actor_catalog.resolved_classes(read)
    grade_inputs=json.loads((ROOT/'framework/generation/spawner-grades.json').read_bytes())
    configured={row['resources']['MonsterId'] for resource in grade_inputs['resources'].values()
                for row in resource['rows'] if 'MonsterId' in row['resources']}
    assert resources.keys()==configured
    core_start=pe.offset(data,ACTOR_CORE_RVA,ACTOR_CORE_SIZE)
    assert hashlib.sha256(data[core_start:core_start+ACTOR_CORE_SIZE]).hexdigest()==receipt['actorCoreSHA256']
    assert receipt['actorCoreSHA256'] in role
    for mod in receipt['modules']:
        size=mod['codeBytes']
        start=pe.offset(data,int(mod['codeRva'],16),size)
        assert hashlib.sha256(data[start:start+size]).hexdigest()==mod['codeSHA256']
        assert mod['codeSHA256'] in role
        for row in mod['patches']:
            offset=row['fileOffset']
            assert data[offset:offset+len(row['after'])//2].hex()==row['after']
            assert row['after'].upper() in role and row['before'].upper() not in role
    del data
    with tempfile.TemporaryDirectory(dir=OUT,prefix='verify-') as temporary:
        work=Path(temporary)
        for name in ['map-ui-3701-round.hpp','ruins-5x5-runtime-assets.hpp','ruins-sky-hr-grade-3686.hpp','map-ui-3701-build-repeat.py']:
            (work/name).write_bytes((LOCAL/'native/reference/tools'/name).read_bytes())
        client_sources.prepare(work)
        catalog_source=work/'actor-catalog-3744.cpp'
        catalog_source.write_bytes(generated)
        configured_classes=set(resources.values())|actor_catalog.npc_classes(read)
        (work/'actor-classes.inc').write_text(''.join(f'    "{name}",\n' for name in sorted(configured_classes)),
                                           encoding='utf-8')
        assert sha(work/'native_courier_box.cpp')==receipt['courierSHA256']
        assert sha(work/'floor-grades.generated.inc')==receipt['gradeHeader']
        generator=importlib.import_module('map-ui-3701-build-repeat')
        generator.CATALOG=ROOT/'research/evidence/ruins-5x5-20261108/generator/catalog.json'
        (work/'round-catalog.generated.inc').write_text(generator.catalog_header(),encoding='utf-8')
        subprocess.run(['node',str(HERE/'portal-fixtures.cjs'),str(work/'portals.hpp'),str(work/'plans.inc')],cwd=ROOT,check=True)
        test=work/'test.exe'
        for split in (False,True):
            if split:
                # Compile an independent fixture without touching the shipping policy.
                js="""const {buildClientGrades}=require('./framework/generation/client-grades.cjs');
                const override=v=>({boss:v,chest:v,ground:v,destructible:v});
                console.log(JSON.stringify(buildClientGrades({ruins:override(2021),crypt:override(2022)})))"""
                policy=json.loads(subprocess.check_output(['node','-e',js],cwd=ROOT))
                (work/'floor-grades.generated.inc').write_bytes(client_sources.grade_config(policy).encode())
            options=['-DDND_TEST_SPLIT_GRADES'] if split else []
            subprocess.run([ZIG,'c++','-std=c++17','-O2','-DDND_TEST_CLASS_3744',*options,'-I',work,HERE/'ProductionTests.cpp',catalog_source,'-o',test],cwd=ROOT,
                env=dict(os.environ,ZIG_LOCAL_CACHE_DIR=str(OUT/'cache'),ZIG_GLOBAL_CACHE_DIR=str(ROOT/'tools/zig-global-cache')),check=True)
            subprocess.run([test],cwd=work,check=True)
            print('3744 native resource selections, counts and resets passed:', 'split levels' if split else 'active policy')
if __name__=='__main__':check()
