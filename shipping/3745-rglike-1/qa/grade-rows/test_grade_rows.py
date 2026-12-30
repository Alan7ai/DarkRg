"""Run the 3745 spawner classifier and resource selector on offline row shapes.

Run with python -B candidates/3745/qa/grade-rows/test_grade_rows.py.
Only generated rule tables and a standalone test harness are compiled.
"""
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
ZIG = PROJECT / 'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
FLOORS = ('ruins', 'crypt', 'inferno')
sys.dont_write_bytecode = True
sys.path.insert(0, str(NATIVE))
import client_sources


def classifier():
    base = PROJECT / 'collaboration/dnd-local/native/reference/tools/ruins-sky-hr-grade-3686.hpp'
    generated = client_sources.grade(base.read_text(encoding='utf-8-sig'))
    begin = generated.index('static GradeInput SpawnerInput(')
    end = generated.index('\nstatic int Grade(', begin)
    assert generated.count('SpawnerInput(resource)') == 1
    return generated[begin:end]


def policies():
    script = """
    const {buildClientGrades} = require('./framework/generation/client-grades.cjs');
    const normal = v => ({monster:v, boss:v, loot:v});
    console.log(JSON.stringify({
      active: buildClientGrades(),
      normal: buildClientGrades({ruins:normal(2021),crypt:normal(2022),inferno:normal(2023)})
    }));
    """
    return json.loads(subprocess.check_output(['node', '-e', script], cwd=CANDIDATE))


def cases(snapshot, policy):
    resources = snapshot['resources']
    assert len(resources) == snapshot['resourceCount']
    slots = {}
    for floor in FLOORS:
        imported = {name for ids in snapshot['moduleImports'][floor].values() for name in ids}
        # Independent of grades.cjs. Include fixed monster entries and all graded
        # placements. NPC-only selectors keep their existing fallback.
        expected = {name for name in imported if '_NPC_' not in name and (
            '_Monster_' in name or any(any(r['grades']) for r in resources[name]['rows']))}
        rules = policy['resources'][floor]
        assert 0 < len(rules) <= 192
        slots[floor] = {r['id']: i for i, r in enumerate(rules) if r['id'].lower().startswith('id_spawner_')}
        assert expected == slots[floor].keys(), (floor, expected ^ slots[floor].keys())
        assert len({r['id'].lower() for r in rules}) == len(rules)

    for name, asset in resources.items():
        rows = asset['rows']
        assert len(rows) == asset['rowCount'] and 0 < len(rows) <= 1024, name
        assert asset['emptyRows'] == [i for i, r in enumerate(rows)
                                     if not any(r.get(k) for k in ('monster', 'props', 'lookup', 'loot', 'holder'))]
        shape = ''.join(str(bool(r['monster']) + 2 * bool(r['props'])) for r in rows)
        pure = all(r['monster'] and not r['props'] for r in rows)
        targets = []
        for floor in FLOORS:
            slot = slots[floor].get(name, -1)
            grade = 0
            if slot >= 0:
                rule = policy['resources'][floor][slot]
                grades = {g for r in rows for g in r['grades'] if g}
                grade = policy['settings'][floor][rule['source']] if grades else 0
                assert rule['grade'] == grade and (not grade or grade in grades), (floor, name, grade)
            targets.append('{%d,%d}' % (slot, grade))
        yield '{%s,"%s",%s,{%s}},' % (json.dumps(name), shape, str(pure).lower(), ','.join(targets))


def run():
    snapshot = json.loads((HERE / 'grade-rows.json').read_bytes())
    with tempfile.TemporaryDirectory(dir=HERE, prefix='offline-') as temporary:
        work = Path(temporary)
        (work / 'classifier.inc').write_text(classifier(), encoding='utf-8')
        env = dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(work / 'cache'),
                   ZIG_GLOBAL_CACHE_DIR=str(work / 'global-cache'))
        for label, policy in policies().items():
            print(label, policy['catalogHash'][:8], flush=True)
            (work / 'rules.inc').write_text(client_sources.grade_config(policy), encoding='utf-8')
            (work / 'cases.inc').write_text('\n'.join(cases(snapshot, policy)), encoding='utf-8')
            exe = work / 'offline-rows.exe'
            subprocess.run([ZIG, 'cc', '-x', 'c++', '-std=c++17', '-O1', '-fno-exceptions', '-fno-rtti',
                            '-DDND_TEST_CLASS_3744', '-I', work, '-I', NATIVE,
                            HERE / 'grade_rows.cpp', '-o', exe], cwd=work, check=True, env=env)
            subprocess.run([exe], cwd=work, check=True)


if __name__ == '__main__':
    run()
