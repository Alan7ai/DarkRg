"""Rebuild the local service and desktop component against an unmodified player.
Python 3.11+, Windows x64. This command never starts or changes the game.
"""
from pathlib import Path
import argparse
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys

REPO = Path(__file__).resolve().parents[1]
LOCK = json.loads((REPO/'devkit/baseline.json').read_text('utf-8'))
BRANCH = Path('shipping/3745-rglike-1')
BUILD = Path('tools/player3745/build')
TEXT = {'.py','.cjs','.mjs','.js','.ps1','.cs','.csproj','.h','.hpp','.cpp','.c',
        '.ini','.inc','.cmd','.json','.rc','.manifest','.uproject','.inl','.png'}
SKIP = {'.git','out','bin','obj','logs','data','node_modules','__pycache__','intermediate',
        'saved','deriveddatacache','.vs','local'}

def sha(f):
    with f.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()

def checked(base, key, expected):
    f=(base/key).resolve(strict=True)
    if not f.is_relative_to(base) or not f.is_file() or sha(f)!=expected:
        raise ValueError(f'Wrong player file {key}. Use a clean {LOCK["version"]} directory.')
    return f

def run(args, cwd, env, timeout=300):
    proc=subprocess.run([str(s) for s in args], cwd=cwd, env=env, timeout=timeout,
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    print(proc.stdout.decode('utf-8','replace').rstrip(),flush=True)
    proc.check_returncode()

def copy_sources(dst):
    # Never copy dependencies, local builds, user data or intermediate files.
    for rel in ['tools/player3745','tools/portable-release-20261111',str(BRANCH),
                'devkit','candidates','panel-build','collaboration','research','runtime','tools/DndAssetProbe']:
        folder=REPO/rel
        for cur,dirs,files in os.walk(folder):
            dirs[:]=[d for d in dirs if d.lower() not in SKIP and not d.startswith('.')]
            for name in files:
                f=Path(cur)/name
                if f.suffix.lower() not in TEXT or name.startswith('.') or name.endswith('.local.json'):
                    continue
                if not f.resolve().is_relative_to(REPO) or f.is_symlink():
                    raise ValueError(f'Unexpected link at {f.relative_to(REPO)}')
                out=dst/f.relative_to(REPO)
                out.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(f,out)

def materialize(dest):
    branch=dest/BRANCH
    # Give tests the separate ordinary-mode fixture they were designed for.
    ordinary=dest/'shipping/3745'
    backend=Path('runtime/lower-floor-3744/backend')
    for folder in ('src/store','src/app','src/protocol','config'):
        shutil.copytree(branch/backend/folder,ordinary/backend/folder,
                        ignore=shutil.ignore_patterns('rglike-settle-run.cjs'))
    for f in (dest/'devkit/ordinary-fixture/app').glob('*.cjs'):
        shutil.copyfile(f,ordinary/backend/'src/app'/f.name)
    for f in (dest/'devkit/ordinary-fixture').glob('*.cjs'):
        shutil.copyfile(f,ordinary/backend/'src/store'/f.name)
    research=Path('research/evidence')
    shutil.copytree(branch/research/'descriptors',ordinary/research/'descriptors')
    catalog=research/'3094-native-all-item-catalog.json'
    shutil.copyfile(branch/catalog,ordinary/catalog)
    # Build a coherent editor source tree, keeping the shipping native source.
    editor=dest/'panel-build/3745-rglike-1'
    overlay=dest/'editor-overlay'
    editor.rename(overlay)
    shutil.copytree(branch,editor)
    for f in overlay.rglob('*'):
        rel=f.relative_to(overlay)
        if f.is_file() and rel.parts[:2]!=('framework','native'):
            (editor/rel).parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(f,editor/rel)
    art=dest/'candidates/3745-rglike-1/rglike/ui_art'
    common=dest/'collaboration/dnd-local/shared_gameplay'
    for b in [branch,editor]:
        shutil.copytree(art,b/'rglike/ui_art')
    manifest=json.loads((editor/'framework/shared-gameplay.json').read_text('utf-8-sig'))
    for row in manifest['source']:
        original=common/row['from']
        target=editor/row['file']
        if not original.exists() and target.is_file():
            original.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(target,original)
        if not target.exists() and original.is_file():
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(original,target)
        if sha(original)!=row['sha256'] or sha(target)!=row['sha256']:
            print("Changed shared module:",row['from'],flush=True)
    print('Merged editor sources prepared under src/panel-build/3745-rglike-1.',flush=True)

def build(args):
    if not __debug__ or sys.version_info < (3,11):
        raise ValueError('Python 3.11+ with assertions enabled is required')
    game=args.game.resolve(strict=True)
    if not (game/'Client').is_dir():
        raise ValueError('Select the directory containing Core, Client and DarkRg.exe')
    root=args.work.resolve()
    if root.exists() or root.is_relative_to(game) or root.is_relative_to(REPO):
        raise ValueError('Choose a NEW work directory outside the source and game directories.')
    expected={e['path']:e['sha256'] for e in LOCK['client']}
    for key,digest in LOCK['required'].items(): checked(game,key,digest)
    for key,digest in expected.items():
        if (args.full_check or key.startswith('Core/') or key.endswith('/DungeonCrawler.exe')
                or 'pakchunk3744-Windows_22_P.' in key):
            checked(game,key,digest)
    client=[e for e in LOCK['client'] if e['path'].startswith('Client/')]
    if len(client)!=528 or len(expected)!=530: raise ValueError('Invalid player file inventory')
    node=game/'Core/node.exe'
    root.mkdir(parents=True)
    dest=root/'src'
    copy_sources(dest)
    scratch=dest/'out/rglike-player'
    gen=scratch/'compiled'
    service=scratch/'game/Core'
    (scratch/'work/portable-data').mkdir(parents=True)
    license_path=dest/'tools/portable-backend-20261111/Node-LICENSE.txt'
    license_path.parent.mkdir()
    shutil.copyfile(game/'Core/Node-LICENSE.txt',license_path)
    (scratch/'client-inventory.json').write_text(json.dumps(client),'utf-8')
    env=os.environ.copy()
    for k in ['NODE_OPTIONS','NODE_PATH','NODE_REPL_HISTORY','NODE_COMPILE_CACHE','NODE_V8_COVERAGE',
              'PYTHONOPTIMIZE','PYTHONPATH','DOTNET_STARTUP_HOOKS','DOTNET_ADDITIONAL_DEPS']:
        env.pop(k,None)
    env.update(DOTNET_CLI_HOME=str(root/'dotnet'),DOTNET_NOLOGO='1',DOTNET_CLI_TELEMETRY_OPTOUT='1',
               DOTNET_GENERATE_ASPNET_CERTIFICATE='false',NUGET_PACKAGES=str(root/'nuget'),
               DOTNET_ADD_GLOBAL_TOOLS_TO_PATH='0',PYTHONDONTWRITEBYTECODE='1')
    run([node,'devkit/prepare.cjs',game/'Core/World.bin'],dest,env)
    materialize(dest)
    run([node,BUILD/'world.cjs'],dest,env)
    report=json.loads((scratch/'world-inventory.json').read_text('utf-8'))
    missing=set(LOCK['modules'])-set(report['content'])
    if missing or report['runtime']!=expected['Core/node.exe']:
        raise ValueError(f'Unexpected runtime or missing modules: {sorted(missing)}')
    payload=[service/'World.bin']
    if not args.server_only:
        for f in (dest/'devkit/launcher-input').glob('*.cs'): shutil.copyfile(f,gen/f.name)
        run([sys.executable,'-I','-B',BUILD/'inventory.py','--client-root',game],dest,env)
        source=(gen/'Content.cs').read_text('utf-8')
        role=(gen/'Round.cs').read_text('utf-8')
        profiles=json.loads((dest/BUILD/'inputs/portable-profile-hashes.json').read_text('utf-8-sig'))
        if len(profiles)!=5 or any(p['development'] in role or role.count(p['portable'])!=1 for p in profiles):
            raise ValueError('Portable role reader does not match this launcher.')
        client_hash=expected['Client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe']
        if client_hash not in role or client_hash not in source or report['world'] not in source:
            raise ValueError('Client and service catalog mismatch.')
        project=dest/'tools/player3745/desktop/Play.csproj'
        out=root/'dotnet-build'
        run(['dotnet','build',project,'-c','Release','--nologo','--disable-build-servers','-o',out,
             f'-p:Generated={gen}',f'-p:BaseIntermediateOutputPath={root}/obj/',
             '-p:NuGetAudit=false',f'-p:RestoreSources={root}'],dest,env)
        payload.append(out/'Adventure.dll')
    tests=[]
    if args.test:
        run([sys.executable,'-I','-B','-X','utf8','devkit/check-graphs.py'],dest,env)
        tests.append('ordinary + roguelike authoring scripts (Python only)')
        run([node,BUILD/'check-world.cjs','--rounds'],dest,env,timeout=1200)
        tests.append('synthetic new profile, reopen, normal ruins, T1, T2, T3')
        run([node,BUILD/'check-entry.cjs'],dest,env,timeout=1200)
        tests.append('11 synthetic death, extraction and clear settlements')
        if not args.server_only:
            shutil.copyfile(payload[1],service/'Adventure.dll')
            for name in ['verify-role.ps1','verify-service.ps1']:
                run(['pwsh','-NoProfile','-NonInteractive','-File',BUILD/name],dest,env)
                tests.append(name)
        suites=json.loads((dest/'devkit/tests.json').read_text('utf-8'))
        # Several suites create an isolated game directory. Serialize them to
        # avoid competing for disk I/O during timed local pipe tests.
        run([node,'--test','--test-concurrency=1',*suites],dest/BRANCH,env,timeout=900)
        tests.append('source tests: '+str(len(suites))+' suites')
    target=root/('service-only' if args.server_only else 'overlay')/'Core'
    target.mkdir(parents=True)
    for f in payload: shutil.copyfile(f,target/f.name)
    result={'baseline':LOCK['version'],'date':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'client_files_checked':len(expected) if args.full_check else 'key files only',
            'modules':report['modules'],'data':report['data'],'node':report['build'],'tests':tests,
            'game_started':False,'output':{f.name:sha(target/f.name) for f in payload}}
    (root/'result.json').write_text(json.dumps(result,indent=2)+'\n','utf-8')
    print('Private build:',target)
    print('No game files changed. Do not distribute the staging tree.')
    if args.server_only:print('Testing only. The original launcher will reject a changed service alone.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--game',type=Path,required=True,help='Clean matching player directory (read only)')
    p.add_argument('--work',type=Path,required=True,help='New private directory outside the repository and the game')
    p.add_argument('--full-check',action='store_true',help='Hash all 530 baseline entries, including large asset containers')
    p.add_argument('--test',action='store_true',help='Test loopback lobby and synthetic normal/T1/T2/T3 round publication')
    p.add_argument('--server-only',action='store_true',help='Skip dotnet and produce a test service only')
    build(p.parse_args())
