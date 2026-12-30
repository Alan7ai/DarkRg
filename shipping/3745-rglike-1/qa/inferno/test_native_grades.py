"""Compile the candidate's real grade and actor-selection headers offline."""
import hashlib
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CANDIDATE = HERE.parents[1]
PROJECT = CANDIDATE.parents[1]
NATIVE = CANDIDATE / 'framework/native'
sys.path[:0] = [str(NATIVE), str(PROJECT / 'tools')]
sys.dont_write_bytecode = True
import actor_catalog
import client_sources
from compile_gameplay import once


def pinned_read(relative, digest):
    local = CANDIDATE / relative
    if not local.is_file():
        local = PROJECT / relative
    data = local.read_bytes()
    assert hashlib.sha256(data).hexdigest().upper() == digest, relative
    return data.decode('utf-8-sig').replace('\r\n', '\n')


def run():
    zig = PROJECT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
    generator = importlib.import_module('map-ui-3701-build-repeat')
    generator.CATALOG = CANDIDATE / 'research/evidence/ruins-5x5-20261108/generator/catalog.json'
    with tempfile.TemporaryDirectory(dir=HERE, prefix='native-grades-') as temporary:
        work = Path(temporary)
        header = (PROJECT / 'tools/map-ui-3701-round.hpp').read_text(encoding='utf-8-sig')
        (work / 'map-ui-3701-round.hpp').write_text(client_sources.layout_header(header), encoding='utf-8')
        (work / 'round-catalog.generated.inc').write_text(generator.catalog_header(), encoding='utf-8')
        classes = actor_catalog.resolved_classes(pinned_read)
        rows = json.loads((CANDIDATE / 'framework/generation/spawner-grades.json').read_text(encoding='utf-8-sig'))
        ids = {row['resources']['MonsterId'] for asset in rows['resources'].values()
               for row in asset['rows'] if 'MonsterId' in row['resources']}
        assert len(classes) == 167 and classes.keys() == ids
        source = work / 'actor-catalog-3744.cpp'
        source.write_text(actor_catalog.client_source(pinned_read, once), encoding='utf-8')
        configured = set(classes.values()) | actor_catalog.npc_classes(pinned_read)
        (work / 'actor-classes.inc').write_text(''.join(f'    "{name}",\n' for name in sorted(configured)), encoding='utf-8')
        subprocess.run(['node', str(NATIVE / 'portal-fixtures.cjs'),
                        str(work / 'portals.hpp'), str(work / 'plans.inc')], cwd=CANDIDATE, check=True)
        env = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(work / 'cache'),
                   ZIG_GLOBAL_CACHE_DIR=str(work / 'global-cache'))
        test_program = work / 'test.exe'
        for split in (False, True):
            if split:
                script = """const {buildClientGrades}=require('./framework/generation/client-grades.cjs');
const policy=n=>({boss:n,chest:n,ground:n,destructible:n});
console.log(JSON.stringify(buildClientGrades({ruins:policy(2021),crypt:policy(2022)})))"""
                policy = json.loads(subprocess.check_output(['node','-e',script], cwd=CANDIDATE))
            else:
                policy = None
            (work / 'floor-grades.generated.inc').write_text(client_sources.grade_config(policy), encoding='utf-8')
            options = ['-DDND_TEST_SPLIT_GRADES'] if split else []
            subprocess.run([str(zig),'c++','-std=c++17','-O2','-DDND_TEST_CLASS_3744', *options,
                            '-I',str(work),'-I',str(NATIVE),str(NATIVE / 'ProductionTests.cpp'),
                            str(source),'-o',str(test_program)], cwd=CANDIDATE, env=env, check=True)
            subprocess.run([str(test_program)], cwd=work, check=True)
            print('Native three-floor grade and actor selection passed:', 'split grades' if split else 'active grades')


if __name__ == '__main__':
    run()
