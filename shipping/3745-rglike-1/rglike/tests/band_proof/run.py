"""Run both native grade build configurations and the archive ownership test offline."""

import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
CANDIDATE = HERE.parents[2]
PROJECT = CANDIDATE.parents[1]
NATIVE = CANDIDATE / 'framework/native'
RGL = CANDIDATE / 'rglike'
REFERENCE = PROJECT / 'collaboration/dnd-local/native/reference/tools'
ZIG = PROJECT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
sys.dont_write_bytecode = True
sys.path[:0] = [str(NATIVE), str(RGL), str(REFERENCE)]

import client_sources
from ruins import native_adapter


def build_inputs(work):
    original = (REFERENCE / 'map-ui-3701-round.hpp').read_text(encoding='utf-8-sig')
    layout = client_sources.layout_header(original)
    # External marker reads use in-memory fixtures. No process or profile is opened.
    layout = client_sources.once(layout, 'inline bool ReadVisitMarker(', 'inline bool RealReadVisitMarker(')
    (work / 'layout-ordinary.hpp').write_text(layout, encoding='utf-8')

    generator = importlib.import_module('map-ui-3701-build-repeat')
    generator.CATALOG = native_adapter.CATALOG
    catalog = json.loads(generator.CATALOG.read_bytes())
    bath, = [i for i, row in enumerate(catalog['modules']) if row['moduleId'] == native_adapter.BATH]
    layout = native_adapter.adapt_header(layout, bath)
    (work / 'layout-dual.hpp').write_text(layout, encoding='utf-8')
    (work / 'round-catalog.generated.inc').write_text(generator.catalog_header(), encoding='utf-8')
    (work / 'floor-grades.generated.inc').write_text(client_sources.grade_config(), encoding='utf-8')
    subprocess.run(['node', HERE / 'fixtures.cjs', work / 'fixtures.inc'], cwd=work, check=True)


def main():
    with tempfile.TemporaryDirectory(dir=HERE, prefix='run-') as directory:
        work = Path(directory)
        build_inputs(work)
        env = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(work / 'cache'),
                   ZIG_GLOBAL_CACHE_DIR=str(work / 'global-cache'))
        for name in ('ordinary', 'dual'):
            exe = work / f'{name}.exe'
            subprocess.run([ZIG, 'c++', '-std=c++17', '-O2', f'-DTEST_DUAL={int(name == "dual")}',
                            '-I', work, '-I', NATIVE, '-I', RGL / 'ue_gear',
                            HERE / 'native.test.cpp', '-o', exe], cwd=work, check=True, env=env)
            subprocess.run([exe], cwd=work, check=True)
    subprocess.run(['pwsh', '-NoProfile', '-File', HERE / 'owner.test.ps1'], cwd=HERE, check=True)


if __name__ == '__main__':
    main()
