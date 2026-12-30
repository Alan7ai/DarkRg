"""Headless work on the branch's own Unreal authoring project, never the client."""
import ctypes
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

Q=Path(__file__).resolve().parents[1]
D=Q.parent
sys.dont_write_bytecode=True
sys.path[:0]=[str(D/'framework/ue'),str(Q)]
import build
from ue.dev_assets import ASSET_NAMES as DEV_ASSETS
from ue_input import author_input
from ue_minimap.asset import WIDGET_NAME as MAP_WIDGET
from ue_ui.art import ASSETS as ART_ASSETS

assert build.ROOT.resolve()==D and D.name=='3745-rglike-1'
U=build.DIR
LOCAL=U/build.LOCAL
WORK=build.ue.WORK
assert U.is_relative_to(D) and LOCAL.resolve().is_relative_to(D) and WORK.resolve().is_relative_to(D)
assert f'Path={U.as_posix()}/DerivedDataCache, ReadOnly=false' in (U/'Config/DefaultEngine.ini').read_text(encoding='utf-8-sig')
WORK.mkdir(exist_ok=True,parents=True)
MANAGER='BP_DNDRglRun3745'
PLATFORM='BP_DNDRglHold3745'
WIDGET='WBP_DNDRglikeChoices'

def run(name, script, names, folder=LOCAL):
    files=[folder/(n+'.uasset') for n in names]
    with TemporaryDirectory(dir=WORK) as tmp:
        prior=Path(tmp)
        saved=[]
        try:
            for asset in files:
                assert asset.parent.resolve().is_relative_to(U) and asset.suffix=='.uasset'
                if asset.exists():
                    asset.replace(prior/asset.name)
                    saved.append(asset)
            build.editor('rgl-'+name,'-run=pythonscript',f'-script={script.resolve().as_posix()}')
            assert all(a.stat().st_size>0 for a in files)
        except BaseException:
            for a in saved:
                if (prior/a.name).exists():
                    (prior/a.name).replace(a)
            for a in files:
                if a not in saved and a.is_file():
                    a.replace(prior/a.name)
            raise
    print('UE commandlet',name,'okay',[(a.stem,a.stat().st_size) for a in files],flush=True)

def execute(action):
    if action=='dev':
        run('dev',Q/'ue/dev_assets.py',DEV_ASSETS)
        return
    build.register_rgl_tags()
    if action=='input':
        run('input',Q/'ue_input/author_input.py',author_input.INPUT_ASSETS)
    elif action=='art':
        run('art',Q/'ue_ui/art.py',ART_ASSETS,LOCAL.parent/'Roguelike')
    elif action=='effect':
        run('effect',Q/'fatal/effect.py',('GE_DNDRglFinish3745',))
    elif action=='effect-check':
        run('effect-check',Q/'fatal/effect.py',())
    elif action=='watch':
        run('watch',Q/'ue/hit.py',('BP_DNDRglHitWatch3745',))
    elif action=='ui':
        run('ui',Q/'ue/widget.py',(WIDGET,MAP_WIDGET,'WBP_DNDRglMarket','WBP_DNDRglTier3745','WBP_DNDRglTierHost3745'))
    elif action=='pilot':
        run('pilot',Q/'ue/author.py',(author_input.ACTOR,PLATFORM,MANAGER))
    elif action=='probe':
        run('probe',Q/'ue/probe.py',(author_input.ACTOR,PLATFORM))
    elif action=='check':
        fixtures=subprocess.check_output(['node',str(Q/'ue/fixtures.cjs')],cwd=D)
        (WORK/'rgl-fixtures.json').write_bytes(fixtures)
        run('check',Q/'ue/check.py',())
        subprocess.run(['node',str(Q/'tests/journey/check-tier-slots.cjs')],cwd=D,check=True)
    elif action in ('mailbox','mailout','mailin'):
        if action in ('mailout','mailbox'):
            fixtures=subprocess.check_output(['node',str(Q/'ue/fixtures.cjs')],cwd=D)
            (WORK/'rgl-fixtures.json').write_bytes(fixtures)
            run('gear-send',Q/'tests/gear_editor/send.py',())
        if action=='mailbox':
            subprocess.run(['node',str(Q/'tests/reward_roundtrip/editor_mailbox.cjs')],cwd=D,check=True)
        if action in ('mailin','mailbox'):
            run('gear-receive',Q/'tests/gear_editor/receive.py',())
    elif action=='arrival':
        fixtures=subprocess.check_output(['node',str(Q/'ue/fixtures.cjs')],cwd=D)
        (WORK/'rgl-fixtures.json').write_bytes(fixtures)
        run('arrival',Q/'tests/arrival_editor/editor_arrival.py',())
    elif action=='host':
        run('host',D/'framework/ue/range_author.py',(build.RANGE,),U/build.PERF)
    else:
        raise ValueError(action)

if __name__=='__main__':
    kernel=ctypes.WinDLL('kernel32')
    kernel.SetErrorMode(kernel.GetErrorMode()|0x8003)
    for action in sys.argv[1:]:
        execute(action)
