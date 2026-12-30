"""Place, cook and package the local 3716 manager using the installed UE editor."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess


BRANCH = Path(__file__).resolve().parent
ROOT = BRANCH.parents[1]
PROJECT = BRANCH / 'IdleSleep3716.uproject'
ENGINE = Path(__import__('os').environ['DND_ENGINE_ROOT'])/'Binaries/Win64'
WORK = BRANCH / 'Saved/Package3716'
COOK = BRANCH / 'Saved/Cooked/Windows'
PACKAGE_DIR = Path('DNDLocal/Performance')
STEM = 'pakchunk3717-Windows_3_P'
OUT = ROOT / 'runtime/idle-sleep-3716/manager'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
REQUIRED = {'BP_DNDIdleSleep.uasset', 'L_IdleSleep3716.umap'}


def run(name, argv):
    temp = BRANCH / 'Temp'
    temp.mkdir(exist_ok=True)
    env = {**os.environ, 'TMP': str(temp), 'TEMP': str(temp), 'UE_DISABLE_ANALYTICS': '1'}
    with (WORK / f'{name}.log').open('wb') as log:
        subprocess.run(argv, env=env, cwd=BRANCH, stdout=log, stderr=subprocess.STDOUT, check=True)


def editor(name, *options):
    run(name + '-console', [ENGINE / 'UnrealEditor-Cmd.exe', PROJECT, '-unattended',
        '-nop4', '-nullrhi', '-notrace', '-traceautostart=false', '-NoZenAutoLaunch',
        '-NoAnalytics', '-NoCrashDialog', '-DDC=IdleSleep3716', f'-UserDir={BRANCH}/User',
        f'-abslog={WORK}/{name}.log', *options])


def build_container(directory, files, stem):
    content = COOK / PROJECT.stem / 'Content'
    metadata = content.parent / 'Metadata'
    assets = [p for p in files if p.suffix in ('.uasset', '.umap')]
    directory.mkdir(parents=True, exist_ok=True)
    response = directory / 'response.txt'
    response.write_text(''.join(f'"{p}" "../../../DungeonCrawler/Content/{p.relative_to(content).as_posix()}"\n'
                                for p in files), encoding='utf-8')
    toc = directory / f'{stem}.utoc'
    commands = directory / 'commands.txt'
    commands.write_text(f'-Output="{toc}" -ContainerName={stem} -ResponseFile="{response}"\n', encoding='utf-8')
    run('build-' + stem, [ENGINE / 'UnrealPak.exe', f'-CreateGlobalContainer={directory}/build-only-global.utoc',
        f'-CookedDirectory={COOK}', f'-PackageStoreManifest={metadata}/packagestore.manifest',
        f'-ScriptObjects={metadata}/scriptobjects.bin', f'-Commands={commands}', '-unattended',
        '-nop4', '-notrace', '-NoCrashDialog', '-NoAnalytics', f'-UserDir={BRANCH}/User',
        f'-abslog={directory}/UnrealPak.log'])
    run('verify-' + stem, [RETOC, 'verify', toc])
    readback = directory / 'readback'
    run('readback-' + stem, [RETOC, 'unpack-raw', toc, readback])
    paths = json.loads((readback / 'manifest.json').read_text())['chunk_paths']
    expected = {'../../../DungeonCrawler/Content/' + p.relative_to(content).as_posix() for p in assets}
    if set(paths.values()) != expected or any(not (readback / 'chunks' / k).stat().st_size for k in paths):
        raise ValueError('Cooked asset set differs from the container readback')
    return toc, paths


def verify_script_imports(paths):
    # The stock editor includes modules and Blueprint functions absent in Shipping.
    # Resolve every serialized script reference against this game's own global table.
    game_global = ROOT / 'runtime/client/DungeonCrawler/Content/Paks/global.utoc'
    dump = subprocess.check_output([RETOC, 'print-script-objects', game_global])
    available = {int(x) for x in re.findall(rb'global_index:\s+Some\((\d+)\)', dump)}
    if not available:
        raise ValueError('Could not read game script objects')
    report = {}
    for key, path in paths.items():
        data = (WORK / 'runtime/readback/chunks' / key).read_bytes()
        header = struct.unpack_from('<15I', data)
        references = {value for (value,) in struct.iter_unpack('<Q', data[header[7]:header[8]])}
        for offset in range(header[8], header[9], 72):
            references.update(struct.unpack_from('<4Q', data, offset + 24))
        required = {value for value in references if value >> 62 == 1}
        missing = required - available
        if not required or missing:
            raise ValueError(f'{path}: missing game script references {sorted(missing)}')
        report[path] = len(required)
    (WORK / 'game-script-imports.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')


def pack():
    content = COOK / PROJECT.stem / 'Content'
    files = sorted(p for p in (content / PACKAGE_DIR).rglob('*') if p.is_file())
    if not (REQUIRED | {'BP_DNDIdleSample.uasset'}).issubset(p.name for p in files):
        raise ValueError('The cooked manager Blueprint, sample record and donor level are required')
    _, paths = build_container(WORK, files, 'IdleSleepDonor')
    readback = WORK / 'readback'
    level_id = next(k for k, p in paths.items() if p.endswith('/L_IdleSleep3716.umap'))
    if b'BP_DNDIdleSleep' not in (readback / 'chunks' / level_id).read_bytes():
        raise ValueError('Cooked level lost its manager reference')
    # The existing 3714 host receives the actor. Only the two runtime classes ship here.
    runtime_files = [p for p in files if p.stem in ('BP_DNDIdleSleep', 'BP_DNDIdleSample')]
    toc, packed_paths = build_container(WORK / 'runtime', runtime_files, STEM)
    verify_script_imports(packed_paths)
    OUT.mkdir(parents=True, exist_ok=True)
    template_pak = ROOT / 'runtime/ruins-cull-distance-host-3692/pakchunk3692-Windows_2_P.pak'
    if hashlib.sha256(template_pak.read_bytes()).hexdigest() != 'ef29eaf11272d9526b3975edb8492270079f641c8b9c254178350d2cdda987f7':
        raise ValueError('Unexpected companion pak')
    manifest = []
    for source in [template_pak, toc.with_suffix('.ucas'), toc]:
        destination = OUT / (STEM + source.suffix)
        shutil.copyfile(source, destination)
        manifest.append(dict(File=destination.name, Hash=hashlib.sha256(destination.read_bytes()).hexdigest().upper()))
    (OUT / 'checkpoint-hashes.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')
    print('\n'.join(sorted(packed_paths.values())))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('stage', choices=['place', 'cook', 'pack', 'all'])
    stage = parser.parse_args().stage
    WORK.mkdir(parents=True, exist_ok=True)
    if stage in ('place', 'all'):
        editor('place', '-run=pythonscript', f'-script={BRANCH}/place_manager.py')
    if stage in ('cook', 'all'):
        editor('cook', '-run=cook', '-targetplatform=Windows', '-unversioned', '-map=/Game/DNDLocal/Performance/L_IdleSleep3716',
               f'-CookDir={BRANCH}/Content/{PACKAGE_DIR.as_posix()}', '-SkipZenStore',
               f'-OutputDir={BRANCH}/Saved/Cooked/[Platform]')
    if stage in ('pack', 'all'):
        pack()
