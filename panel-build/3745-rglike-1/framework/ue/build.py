"""Build only the local transition asset in an isolated commandlet project."""
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PROJECT = ROOT.parents[1]
PRIOR = PROJECT/'research/lower-floor-3743'
DIR = ROOT/'research/lower-floor-3744'
OUT = ROOT/'runtime/lower-floor-3744/gameplay'
LOCAL = Path('Content/DNDLocal/LowerFloor')
PERF = Path('Content/DNDLocal/Performance')
RANGE = 'BP_DNDIdleSleep'
DONOR = 'L_IdleSleep3716'
NAME = 'BP_DNDTransit3723'
INPUT_ASSETS = ('IA_DNDDevF13745', 'IMC_DNDDevF13745')
ORDINARY_ASSETS = (NAME, 'WBP_DNDCryptMap3744', 'WBP_DNDDevTools3745', *INPUT_ASSETS)
sys.path.insert(0,str(ROOT/'rglike'))
from ue_input.author_input import ASSETS as RGL_INPUT
from ue_ui.art import ASSETS as RGL_ART
from arena import art as MODE_ART
RGL_DEV = ('IA_DNDRglDevF23745','IMC_DNDRglDevF23745','WBP_DNDRglDevTools3745',
           'BP_DNDRglHitWatch3745','GE_DNDRglFinish3745')
RGL_ASSETS = ('BP_DNDRglRun3745','BP_DNDRglHold3745','WBP_DNDRglikeChoices','WBP_DNDRglRoomMap',
              'WBP_DNDRglMarket','WBP_DNDRglTier3745','WBP_DNDRglTierHost3745',*RGL_INPUT,*RGL_DEV)
ASSETS = (*ORDINARY_ASSETS,*RGL_ASSETS)
assert len(ASSETS)==len(set(ASSETS))
SHRINE = Path('Content/DungeonCrawler/Props/Common/Statue/Meshes')
SHRINE_STEM = 'SM_Cursed_Shrine_Fortune_01'
STONE = Path('Content/DNDLocal/Shrine')
STONE_MATERIALS = ('M_GPTIvory','M_GPTLimestone','M_GPTBasalt')
WITH_FORTUNE = '--stock-fortune' not in sys.argv
NAV = 'L_CryptHallwayNav3742'
STEM = 'pakchunk3744-Windows_22_P'
spec=importlib.util.spec_from_file_location('pack',PROJECT/'research/idle-sleep-3716/build_content.py')
ue=importlib.util.module_from_spec(spec)
spec.loader.exec_module(ue)
ue.BRANCH = DIR
ue.PROJECT = DIR/'LowerFloor3744.uproject'
ue.WORK = DIR/'Saved/Package3744'
ue.COOK = DIR/'Saved/Cooked/Windows'
os.environ['PYTHONDONTWRITEBYTECODE']='1'

def register_rgl_tags():
    from ue_traits import traits_adapter
    from cooldown import register_editor_tag
    tags=DIR/'Config/DefaultGameplayTags.ini'
    body=tags.read_text(encoding='utf-8-sig')
    # The editor project is isolated from the installed game's tag dictionary.
    # Register its native interaction tags before compiling any K2 literal.
    from shared_runtime import editor_tags
    interaction_tags=(*editor_tags(),'State.Interactable.Activated','State.Interactable.Deactivated',
                      'Ability.Props.Open','Ability.Props.Close','Event.Interact.Trigger.Primary')
    extra=[f'+GameplayTagList=(Tag="{tag}",DevComment="RGL local editor validation")'
           for tag in dict.fromkeys((*traits_adapter.gameplay_tags(),*interaction_tags))
           if f'Tag="{tag}"' not in body]
    if extra:
        tags.write_text(body.rstrip()+'\n'+'\n'.join(extra)+'\n',encoding='utf8')
    register_editor_tag(tags)

def setup():
    shared = PROJECT/'collaboration/dnd-local/shared_gameplay/sync.cjs'
    if shared.is_file():
        subprocess.run(['node',str(shared),'check'],check=True)
    if str(HERE) not in sys.path:
        sys.path.insert(0,str(HERE))
    from shared_runtime import editor_tags
    ue.WORK.mkdir(exist_ok=True,parents=True)
    shutil.copyfile(PRIOR/'LowerFloor3743.uproject',ue.PROJECT)
    shutil.copytree(PRIOR/'Config', DIR/'Config',dirs_exist_ok=True)
    ini=DIR/'Config/DefaultEngine.ini'
    ini.write_text(ini.read_text(encoding='utf-8-sig').replace(PRIOR.as_posix(),DIR.as_posix()),encoding='utf-8')
    # Allow the standalone editor to validate an existing game tag. No
    # GameplayTags ini is installed in the game by this package.
    tags = DIR/'Config/DefaultGameplayTags.ini'
    content = tags.read_text(encoding='utf-8-sig')
    for tag in ('State.Immune.Damage', 'Type.Monster.Class.Boss', 'Mode.Death',
                'State.Interactable.Locked', 'State.Interactable.Close', 'State.Special.BossKilled',
                'State.Interactable.On', 'State.Interactable.Off', 'Ability.Props.On',
                'State.Interactable.Open', 'Ability.Props.Off',
                'State.Character.Act.Skill.Animating', 'State.Character.Act.Skill.Activate',
                'State.ActorStatus.Buff.Rupture', 'State.ActorStatus.Buff.VictoryStrike',
                'State.ActorStatus.Buff.WeakpointAttack', 'State.ActorStatus.Buff.CutThroat',
                'State.ActorStatus.Buff.Hide', 'State.ActorStatus.Buff.Invisible.Cloaking',
                'State.ActorStatus.Buff.Stealth.Steps', 'State.ActorStatus.Buff.Invisible.Perfect', *editor_tags()):
        if f'Tag="{tag}"' not in content:
            content = content.rstrip() + f'\n+GameplayTagList=(Tag="{tag}",DevComment="Local editor validation")\n'
    tags.write_text(content,encoding='utf-8')
    # Previously compiled RGL assets may also be loaded during ordinary authoring.
    register_rgl_tags()
    shutil.copytree(PRIOR/'Content',DIR/'Content',dirs_exist_ok=True,ignore=shutil.ignore_patterns(NAME+'.uasset'))
    # The legacy bootstrap still creates these three actors. Only their
    # references are needed for authoring, their existing packs stay authoritative.
    (DIR/PERF).mkdir(parents=True,exist_ok=True)
    for file in (PROJECT/'research/lower-floor-3723'/LOCAL).glob('BP_DND*.uasset'):
        if file.stem!=NAME:
            shutil.copyfile(file, DIR/LOCAL/file.name)
    shutil.copyfile(PROJECT/'research/idle-sleep-3721'/PERF/'BP_DNDIdleSample.uasset',
                    DIR/PERF/'BP_DNDIdleSample.uasset')

def editor(name,*args):
    temp = DIR/'Temp'
    temp.mkdir(exist_ok=True)
    log=ue.WORK/(name+'.log')
    cmd=[ue.ENGINE/'UnrealEditor-Cmd.exe',ue.PROJECT,'-unattended','-nop4','-nullrhi','-notrace',
         '-traceautostart=false','-NoZenAutoLaunch','-NoAnalytics','-NoCrashDialog','-NoCrashReporter',
         '-DDC=IdleSleep3716','-culture=en',f'-UserDir={DIR}/User',f'-abslog={log}',*args]
    with (ue.WORK/(name+'-console.log')).open('wb') as console:
        status=subprocess.run(cmd,cwd=DIR,stdout=console,stderr=subprocess.STDOUT,
            creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS,
            env={**os.environ,'TEMP':str(temp),'TMP':str(temp),'UE_DISABLE_ANALYTICS':'1'}).returncode
    content=log.read_text(encoding='utf-8',errors='replace')
    if status or 'LogBlueprint: Error:' in content or 'Traceback (most recent call last)' in content:
        print('\n'.join(x[:400] for x in content.splitlines() if 'Error:' in x or 'Traceback' in x)[-1800:])
        raise RuntimeError(f'{name} failed {status} ({log})')

def author():
    setup()
    assets=[DIR/LOCAL/(name+'.uasset') for name in ORDINARY_ASSETS]+[DIR/PERF/(RANGE+'.uasset')]
    with tempfile.TemporaryDirectory(dir=ue.WORK) as t:
        for asset in assets:
            if asset.exists(): asset.replace(Path(t)/asset.name)
        wrapper=Path(t)/'wrapper.py'
        wrapper.write_text(f'import gc, runpy\nns=runpy.run_path({str(HERE/"author.py")!r})\nns.clear()\ngc.collect()\n',encoding='utf-8')
        try:
            # A separate editor process discovers the saved action when
            # building its initial Blueprint action registry.
            editor('dev-input-author','-run=pythonscript',f'-script={HERE}/dev_widget.py')
            assert all((DIR/LOCAL/(name+'.uasset')).is_file() for name in INPUT_ASSETS)
            editor('author','-run=pythonscript',f'-script={wrapper}')
            editor('range-author','-run=pythonscript',f'-script={HERE}/range_author.py')
            assert all(asset.stat().st_size>0 for asset in assets)
        except BaseException:
            for asset in assets:
                prev=Path(t)/asset.name
                if prev.exists():prev.replace(asset)
            raise
    print('Compiled',assets)

def place():
    # The placed actor's unversioned skip counts depend on the compiled class.
    # Always serialize its instance using the same class used by this build.
    placement=PROJECT/'research/idle-sleep-3716/place_manager.py'
    editor('range-place','-run=pythonscript',f'-script={placement}')
    assert (DIR/PERF/(DONOR+'.umap')).is_file()

def author_fortune():
    editor('shrine-author','-run=pythonscript',f'-script={HERE}/shrine_author.py')
    report=json.loads((ROOT/'qa/shrine-ue/author.json').read_text(encoding='utf-8'))
    assert report['sourceSHA256']==hashlib.sha256((ROOT/'qa/shrine-model/GPTFortune.fbx').read_bytes()).hexdigest()
    assert len(report['lods'])==4 and report['hulls']==9

def author_mode_art():
    directory = ROOT/'rglike/arena'
    subprocess.run(['pwsh','-NoProfile','-NonInteractive','-File',directory/'prepare-art.ps1',
                    '-OutputDirectory',MODE_ART.SOURCE],check=True,timeout=90)
    editor('lobby-art','-run=pythonscript',f'-script={directory}/art.py')

def cook():
    author_mode_art()
    opts=[f'-CookDir={DIR/MODE_ART.ROOT/folder}' for _,folder,*_ in MODE_ART.ART]
    if WITH_FORTUNE:
        # Keep the stone shaders in their materials. Do not replace the
        # original global shader archive or the base material in the game.
        opts.extend([f'-CookDir={DIR/SHRINE}',
                     '-ini:Game:[/Script/UnrealEd.ProjectPackagingSettings]:bShareMaterialShaderCode=False'])
    editor('cook','-run=cook','-targetplatform=Windows','-unversioned',
           '-map=/Engine/Maps/Entry+/Game/DNDLocal/LowerFloor/'+NAV+'+/Game/DNDLocal/Performance/'+DONOR,
           f'-CookDir={DIR}/Content/DNDLocal','-SkipZenStore',f'-OutputDir={DIR}/Saved/Cooked/[Platform]',*opts)

def pack():
    directory = ue.COOK / ue.PROJECT.stem / LOCAL
    files = sorted(p for name in (*ASSETS, NAV) for p in directory.glob(name+'.*'))
    art = directory.parent / 'Roguelike'
    for name in RGL_ART:
        assert (art/(name+'.uasset')).is_file(),name
        files.extend(sorted(art.glob(name+'.*')))
    for _,folder,name,*_ in MODE_ART.ART:
        source=ue.COOK / ue.PROJECT.stem / MODE_ART.ROOT / folder
        assert (source/(name+'.uasset')).is_file(),name
        files.extend(sorted(source.glob(name+'.*')))
    perf = ue.COOK / ue.PROJECT.stem / PERF
    assert (perf/(RANGE+'.uasset')).is_file()
    files.extend(sorted(perf.glob(RANGE+'.*')))
    assert all(directory.joinpath(name+'.uasset') in files for name in ASSETS)
    assert directory.joinpath(NAV+'.umap') in files
    if WITH_FORTUNE:
        for folder, name in [(SHRINE,SHRINE_STEM), *((STONE,n) for n in STONE_MATERIALS)]:
            source=ue.COOK / ue.PROJECT.stem / folder
            assert (source/(name+'.uasset')).is_file(),name
            files.extend(sorted(source.glob(name+'.*')))
    pack_dir=ue.WORK/'runtime'
    with tempfile.TemporaryDirectory(dir=ue.WORK) as t:
        readback=pack_dir/'readback'
        if readback.exists():
            if readback.resolve()!=readback or readback.is_symlink(): raise ValueError('Unexpected readback path')
            readback.rename(Path(t)/'readback')
        toc,paths=ue.build_container(pack_dir,files,STEM)
        from fatal import health_binding
        health_binding.install(ue,toc,paths)
        ue.verify_script_imports(paths)
        if WITH_FORTUNE:
            import shrine_collision
            shrine_collision.install(ue,toc,paths,mode_art=True)
            ue.verify_script_imports(paths)
        if os.environ.get('DND3745_STOCK_STASH_ICONS')!='1':
            import stash_icons
            stash_icons.install(ue,toc,paths)
            ue.verify_script_imports(paths)
        from arena import arena_panel
        arena_panel.install(ue,toc,paths)
        ue.verify_script_imports(paths)
        from ruins import nightmare
        nightmare.install(ue,toc,paths)
        ue.verify_script_imports(paths)
        from shop import stock_install
        stock_install.install(ue, toc, paths)
        ue.verify_script_imports(paths)
    OUT.mkdir(parents=True,exist_ok=True)
    receipt=[]
    for source in (PROJECT/'runtime/lower-floor-3723/gameplay/pakchunk3723-Windows_3_P.pak',toc.with_suffix('.ucas'),toc):
        target=OUT/(STEM+source.suffix)
        stage=target.with_name(target.name+'.new')
        shutil.copyfile(source,stage)
        receipt.append(dict(File=target.name,Hash=hashlib.sha256(stage.read_bytes()).hexdigest().upper()))
        stage.replace(target)
    tmp=OUT/'checkpoint-hashes.new'
    tmp.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    tmp.replace(OUT/'checkpoint-hashes.json')
    pack_host()
    print(receipt)

def pack_host():
    import range_host
    range_host.publish(ue,OUT/(STEM+'.utoc'),ue.COOK/ue.PROJECT.stem/PERF,DONOR,RANGE)

if __name__=='__main__':
    kernel=ctypes.WinDLL('kernel32')
    kernel.SetErrorMode(kernel.GetErrorMode()|0x8003)
    for step in [s for s in sys.argv[1:] if s!='--stock-fortune'] or ['author','check','place','shrine','cook','pack']:
        if step=='author':author()
        elif step=='place':place()
        elif step=='check':
            fixture=subprocess.check_output(['node',str(HERE.parent/'core/bridge.cjs')],cwd=ROOT)
            (ue.WORK/'plan-fixtures.json').write_bytes(fixture)
            editor('check','-run=pythonscript',f'-script={HERE}/check.py')
        elif step=='shrine':
            if WITH_FORTUNE:author_fortune()
        elif step=='cook':cook()
        elif step=='pack':pack()
        elif step=='host':pack_host()
        elif step=='verify-host':
            import range_host
            range_host.verify(OUT/(STEM+'.utoc'))
        else:raise ValueError(step)
