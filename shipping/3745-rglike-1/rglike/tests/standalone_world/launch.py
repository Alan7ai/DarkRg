"""Make an isolated editor-only fixture project, never copied into the cooked branch."""
from pathlib import Path
import ctypes
import hashlib
import json
import os
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
Q = HERE.parents[1]
D = Q.parent
sys.path.insert(0, str(D / 'framework/ue'))
import build

U = D / 'research/lower-floor-3744'
QA = D / 'research/rgl-standalone-qa'
WORK = QA / 'Saved' / 'Package3744'
PROJECT = QA / 'RglStandalone.uproject'
MARKER = QA / '.standalone-fixture'
TOKEN = 'isolated UE commandlet fixture 3745-rglike-1\n'
COMMANDS = {'prepare': 'make_maps', 'transfer': 'transfer', 'encounters': 'encounters', 'panels': 'panels',
            'adapter': 'fixture_manager', 'catalog': 'fixture_catalog', 'journey': 'journey',
            'endings': 'endings', 'starts': 'early_starts', 'snapshot': 'snapshot',
            'portal-assets': 'portal_assets', 'portal-adapter': 'portal_adapter', 'campaign': 'campaign',
            'host-start': 'host_start', 'join': 'join', 'identity': 'identity',
            'maps': 'hud_maps', 'navmesh': 'navmesh', 'pointer': 'pointer', 'fatal': 'fatal_gas',
            'merchant': 'merchant', 'architecture': 'architecture', 'guards': 'guards',
            'mechanisms': 'mechanisms', 'final-vault': 'final_vault',
            'registration': 'registration', 'gate-sweep': 'gate_sweep',
            'lantern': 'lantern_ue', 'protection': 'protection_ue', 'web': 'web_ue'}
assert D.name == '3745-rglike-1' and U.resolve() == build.DIR.resolve()
assert not QA.is_relative_to(U) and QA.resolve() == QA


def checked(path):
    assert path.is_relative_to(QA) and path.resolve() == path and not path.is_symlink(), path
    return path


def initialize():
    checked(MARKER)
    if not QA.exists():
        QA.mkdir()
        MARKER.write_text(TOKEN, encoding='utf8')
    assert MARKER.read_text(encoding='utf8') == TOKEN
    for directory in (WORK, QA / 'Temp', QA / 'User', QA / 'Content', QA / 'Config'):
        checked(directory).mkdir(exist_ok=True, parents=True)
    origin = U / 'LowerFloor3744.uproject'
    project = json.loads(origin.read_text(encoding='utf-8-sig'))
    project['Description'] = 'Empty synthetic rooms. No playable client.'
    checked(PROJECT).write_text(json.dumps(project, indent=2), encoding='utf8')
    for src in (U / 'Config').glob('*.ini'):
        text = src.read_text(encoding='utf-8-sig').replace(U.as_posix(), QA.as_posix())
        assert U.as_posix() not in text
        if src.name == 'DefaultEngine.ini':
            # QA only. The real portal collision profile is supplied by the game.
            assert 'Name="Aura"' not in text
            text += ('\n[/Script/Engine.CollisionProfile]\n'
                     '+Profiles=(Name="Aura",CollisionEnabled=QueryOnly,ObjectTypeName="WorldDynamic",'
                     'CustomResponses=((Channel="Pawn",Response=ECR_Overlap),(Channel="Camera",Response=ECR_Ignore),'
                     '(Channel="Visibility",Response=ECR_Ignore)),HelpMessage="QA capsule query only.",bCanModify=False)\n')
        checked(QA / 'Config' / src.name).write_text(text, encoding='utf8')
    count = 0
    for src in (U / 'Content').rglob('*.uasset'):
        if src.name.startswith(('SM_', 'MI_', 'M_')):
            continue
        assert src.resolve() == src and src.is_file()
        dest = checked(QA / src.relative_to(U))
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists() or dest.stat().st_size != src.stat().st_size or dest.stat().st_mtime_ns != src.stat().st_mtime_ns:
            shutil.copy2(src, dest)
        count += 1
    actor = Path('Content/DNDLocal/LowerFloor/BP_DNDRglRun3745.uasset')
    digest = hashlib.sha256((U / actor).read_bytes()).hexdigest()
    assert digest == hashlib.sha256((QA / actor).read_bytes()).hexdigest()
    fixtures = subprocess.check_output(['node', str(Q / 'ue/fixtures.cjs')], cwd=D)
    checked(WORK / 'rgl-fixtures.json').write_bytes(fixtures)
    if any(task in ('journey', 'join', 'endings') for task in sys.argv[1:]):
        receipts = checked(WORK / 'qa-gear-replies.json')
        previous = json.loads(receipts.read_bytes()) if receipts.exists() else {}
        decks = [row['deck']['deckDigest'] for row in json.loads(fixtures)]
        if previous.get('version') != 2 or [row.get('deckDigest') for row in previous.get('generations', [])] != decks:
            subprocess.run(['node', str(Q / 'tests/reward_roundtrip/qa_replies.cjs')], cwd=D, check=True)
    print('QA isolated project', count, 'BP SHA256', digest, flush=True)


def run(action):
    target = HERE / (COMMANDS[action] + '.py')
    assert target.is_file() and target.resolve().parent == HERE
    name = 'rgl-qa-' + action
    log = checked(WORK / (name + '.log'))
    console = checked(WORK / (name + '-console.log'))
    tmp = checked(QA / 'Temp')
    cmd = [build.ue.ENGINE / 'UnrealEditor-Cmd.exe', PROJECT, '-unattended', '-nop4', '-nullrhi', '-notrace',
           '-traceautostart=false','-NoZenAutoLaunch','-NoAnalytics','-NoCrashDialog','-NoCrashReporter',
           '-DDC=IdleSleep3716', '-culture=en', f'-UserDir={QA}/User', f'-abslog={log}',
           '-run=pythonscript', f'-script={target.as_posix()}']
    if action == 'navmesh':
        # No editor ticks in this isolated commandlet. Finish the single
        # engine mesh synchronously before the explicit navigation build.
        cmd += ['-asyncstaticmeshcompilation=0',
                '-ini:Engine:[/Script/NavigationSystem.NavigationSystemV1]:bWaitForAsyncLoadingBeforeBuildingNavigationAutomatically=False']
    with console.open('wb') as out:
        result = subprocess.run(cmd, cwd=QA, stdout=out, stderr=subprocess.STDOUT,
                                creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                                env={**os.environ, 'TEMP': str(tmp), 'TMP': str(tmp), 'UE_DISABLE_ANALYTICS': '1'})
    content = log.read_text(encoding='utf8', errors='replace') if log.exists() else console.read_text(errors='replace')
    if result.returncode or 'Traceback (' in content or 'LogBlueprint: Error:' in content or 'LogScript: Warning: Script Msg:' in content:
        print('\n'.join(s[-560:] for s in content.splitlines() if any(
            k in s for k in ('Error:', 'Traceback', 'LogScript: Warning:', 'LogPython:', 'LogWindows:'))) [-2250:])
        raise RuntimeError(f'{name} failed {result.returncode} ({log})')
    if action == 'mechanisms':
        messages = [line for line in content.splitlines() if 'DND RGL native-object-link ' in line]
        for label, count in (('native-door-event-open', 1), ('native-door-event-close', 1),
                             ('native-door-response', 1), ('native-sequence-play', 2),
                             ('native-sequence-reverse', 2), ('native-sequence-response', 4)):
            hits = sum(line.strip().endswith(' ' + label) for line in messages)
            assert hits == count, (label, count, hits, messages[-4:])
    print(name, 'okay', flush=True)


def run_both_branches(action):
    # Mix only the ordinary registration and transit classes from 3745 with
    # the RGL manager in this isolated copy. Never touch the authors' inputs.
    ordinary = D.parent / '3745' / 'research' / 'lower-floor-3744'
    assert ordinary.resolve() == ordinary and MARKER.read_text(encoding='utf8') == TOKEN
    files = ('Content/DNDLocal/LowerFloor/BP_DNDTransit3723.uasset',
             'Content/DNDLocal/Performance/BP_DNDIdleSleep.uasset')
    readback = {}
    try:
        for name in files:
            dest = checked(QA / name)
            source = ordinary / name
            assert source.is_file() and source.resolve()==source
            assert dest.is_file() and dest.read_bytes() == (U / name).read_bytes()
            readback[name] = hashlib.sha256(source.read_bytes()).hexdigest()
            shutil.copy2(source, dest)
            assert hashlib.sha256(dest.read_bytes()).hexdigest() == readback[name]
        run(action)
        readback['Content/DNDLocal/LowerFloor/BP_DNDRglRun3745.uasset'] = hashlib.sha256(
            checked(QA / 'Content/DNDLocal/LowerFloor/BP_DNDRglRun3745.uasset').read_bytes()).hexdigest()
        checked(WORK / ('qa-' + action + '-branches.json')).write_text(json.dumps(readback, indent=2),encoding='utf8')
    finally:
        for name in files:
            if name in readback:
                shutil.copy2(U / name, checked(QA / name))
                assert (U / name).read_bytes() == checked(QA / name).read_bytes()


if __name__ == '__main__':
    kernel = ctypes.WinDLL('kernel32')
    kernel.SetErrorMode(kernel.GetErrorMode() | 0x8003)
    assert len(sys.argv)>1 and all(item in COMMANDS for item in sys.argv[1:]), list(COMMANDS)
    initialize()
    for action in sys.argv[1:]:
        if action in ('registration', 'guards', 'lantern', 'protection', 'web'):
            run_both_branches(action)
        else:
            run(action)
