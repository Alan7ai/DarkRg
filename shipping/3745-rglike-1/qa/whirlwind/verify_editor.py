"""Run the accepted Lab GAS experiment on both compiled, local dungeon managers."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
BRANCH = HERE.parents[1]
SOURCE = BRANCH / 'research/lower-floor-3744'
LAB = BRANCH.parent / '3745-Lab/lab'
OUTPUT = BRANCH / 'rglike/logs/whirlwind-ue'
MANAGERS = ('BP_DNDTransit3723', 'BP_DNDRglRun3745')
sys.dont_write_bytecode = True
sys.path.insert(0, str(BRANCH / 'framework/ue'))
import build


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def run():
    assert BRANCH.name == '3745-rglike-1' and SOURCE.resolve() == SOURCE
    assert OUTPUT.resolve() == OUTPUT
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in ('whirlwind.py', 'whirlwind-v2.json'):
        assert sha(BRANCH / 'framework/ue/cooldown' / name) == sha(
            LAB / 'baseline/e47fccdf/lab/cooldown' / name)
    # UE's file cache has a 119-character root directory limit on Windows.
    with tempfile.TemporaryDirectory(dir=BRANCH / 'qa', prefix='ww-') as folder:
        parent = Path(folder)
        assert parent.resolve().parent == BRANCH / 'qa'
        # The original fixture requires its own disposable check-* project.
        # Use the same scripts and no Lab manager, profile, saved game or game client.
        for src in ('duel/whirlwind_scene.py', 'duel/data_cooldown_fixture.py', 'cooldown/lab_gas_fixture.py'):
            dest = parent / src
            dest.parent.mkdir(exist_ok=True)
            shutil.copyfile(LAB / 'qa' / src, dest)
            assert sha(dest) == sha(LAB / 'qa' / src)
        work = parent / 'duel/check-ue'
        assert len(str(work / 'DerivedDataCache')) <= 119
        for relative in ('Config', 'Temp', 'User'):
            (work / relative).mkdir(parents=True)
        project = work / 'ManagerCheck.uproject'
        shutil.copyfile(SOURCE / 'LowerFloor3744.uproject', project)
        for src in (SOURCE / 'Config').glob('*.ini'):
            data = src.read_text(encoding='utf-8-sig').replace(SOURCE.as_posix(), work.as_posix())
            (work / 'Config' / src.name).write_text(data, encoding='utf8')
        for src in (SOURCE / 'Content').rglob('*.uasset'):
            if src.name.startswith(('SM_', 'MI_', 'M_')):
                continue
            assert src.resolve() == src
            dest = work / src.relative_to(SOURCE)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
        for name in MANAGERS:
            asset = Path('Content/DNDLocal/LowerFloor') / (name + '.uasset')
            digest = sha(SOURCE / asset)
            assert sha(work / asset) == digest
            log = OUTPUT / (name + '.log')
            args = [build.ue.ENGINE / 'UnrealEditor-Cmd.exe', project, '-unattended', '-nop4',
                    '-nullrhi', '-notrace', '-traceautostart=false', '-NoZenAutoLaunch',
                    '-NoAnalytics', '-NoCrashDialog', '-NoCrashReporter', '-DDC=IdleSleep3716',
                    '-culture=en', f'-UserDir={work}/User', f'-abslog={log}', '-run=pythonscript',
                    '-script=' + (HERE / 'verify_scene.py').as_posix()]
            with (OUTPUT / (name + '-console.log')).open('wb') as out:
                result = subprocess.run(args, cwd=work, stdout=out, stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS,
                    env={**os.environ, 'UE_DISABLE_ANALYTICS':'1', 'LAB_DUEL_PROJECT':str(work),
                         'TEMP':str(work / 'Temp'), 'TMP':str(work / 'Temp'), 'QA_MANAGER':name})
            report = work / (name + '.json')
            if report.exists():
                shutil.copyfile(report, OUTPUT / report.name)
            assert result.returncode == 0 and report.exists(), (result.returncode, log)
            evidence = json.loads(report.read_text(encoding='utf8'))
            assert evidence['passed'] and evidence['manager'] == name and not evidence['game_client']
            assert digest == sha(work / asset) == sha(SOURCE / asset) == evidence['manager_sha256']
            print(name, digest, evidence['separate_skill_effect'], flush=True)


if __name__ == '__main__':
    kernel = ctypes.WinDLL('kernel32')
    kernel.SetErrorMode(kernel.GetErrorMode() | 0x8003)
    run()
