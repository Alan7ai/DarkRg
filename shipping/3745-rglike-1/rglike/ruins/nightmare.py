"""T3 adds a private band to eligible spawners. Native selection and loot stay in charge."""
import base64
import collections
import hashlib
import json
from pathlib import Path
import re
import struct
import subprocess
import tempfile
from types import SimpleNamespace

import stash_icons as containers

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
HIGH = dict(ruins=3021, crypt=3022, inferno=3023)
SHIFT = 4300  # must match GradeResource3744.hpp
PREFIX = '../../../DungeonCrawler/Content/DungeonCrawler/Data/Generated/V2/Spawner/Spawner/'
STOCK = containers.STOCK.with_name('pakchunk500-Windows.utoc')


def content(file):
    return json.loads(file.read_text(encoding='utf-8-sig'))


def creature(row):
    return row['monster'] or (row['props'] if (row['props'] or '').startswith('Id_Props_SpiderPot') else '')


def family(row):
    return re.sub('_(Common|Elite|Nightmare|Unique)$', '', creature(row) or '')


def plan():
    """Re-derive the native index from the actual selection deck and all room layers."""
    rows = content(ROOT/'qa/grade-rows/grade-rows.json')['resources']
    placements = content(ROOT/'framework/generation/spawner-grades.json')['placements']
    rooms = content(ROOT/'rglike/rooms/rooms.json')['floors']
    by_id = collections.defaultdict(dict)
    selection = {}
    private = {high + SHIFT for high in HIGH.values()}
    assert not any(private.intersection(r['grades']) for d in rows.values() for r in d['rows'])
    for floor, high in HIGH.items():
        ids = {key for room in rooms[floor]['normal'] + rooms[floor]['boss']
               for layer in placements[floor][room['id']]['layers'].values() for key in layer}
        eligible = []
        for name in sorted(ids):
            source = rows[name]['rows']
            # Only a same-family reference in this package can be substituted.
            targets = {family(r): i for i, r in enumerate(source) if creature(r).endswith('_Nightmare')}
            choices = {i: targets.get(family(r), i) for i, r in enumerate(source) if high in r['grades']}
            if not any(source[i]['rate'] and creature(source[i]) != creature(source[j])
                       for i, j in choices.items()):
                continue
            assert all(r['grades'] for r in source), name
            eligible.append(name)
            by_id[name][high] = choices
        selection[floor] = eligible
    assert selection == content(HERE/'nightmare.json')['floors'], 'T3 runtime and resource maps differ'
    return rows, by_id


def split_rows(name, data, baseline):
    """Check unversioned properties, indices, zero masks and lengths against the independent UE reader."""
    assert hashlib.sha256(data).hexdigest().upper() == baseline['sha256'], name
    host = containers.host
    h = host.host_tools.offsets(data)
    assert h[9] - h[8] == 72 and data[h[12]:h[1]] == bytes(4), name
    names = host.zen.decode(data, 60)[0]
    assert struct.unpack_from('<Q', data, h[8])[0] == 0
    body = host.host_tools.payload(data, h, 0)
    assert data[h[1]:] == body + bytes.fromhex('c1832a9e')
    assert struct.unpack_from('<HI', body) == (0x500, len(baseline['rows']))
    cursor, parts = 6, []
    for row in baseline['rows']:
        n = len(row['grades'])
        offset = 28 + n * 4
        end = cursor + offset + (68 if row['rate'] else 64)
        part = body[cursor:end]
        assert part[:4] == bytes.fromhex('8013c000' if row['rate'] else '8013e000')
        assert struct.unpack_from('<'+'I'*(1+n), part, 24) == (n, *row['grades'])
        for pos, field in ((4, 'lookup'), (offset, 'loot'), (offset+20, 'monster'), (offset+40, 'props')):
            folder, num0, obj, num1, sub = struct.unpack_from('<IIIII', part, pos)
            assert num0 == num1 == sub == 0 and names[obj][0] == (row[field] or 'None'), (name, field)
            if row[field]:
                assert names[folder][0].endswith('/' + row[field]), name
        if row['rate']:
            assert struct.unpack_from('<I', part, offset + 60)[0] == row['rate']
        assert part[-4:] == bytes(4)
        parts.append((part[:24], part[offset:]))
        cursor = end
    assert len(body) - cursor == 24
    return h, body, parts


def extend(name, data, baseline, bands):
    h, body, parts = split_rows(name, data, baseline)
    expected, appended = list(baseline['rows']), bytearray()
    for high, choices in sorted(bands.items()):
        for i, j in choices.items():
            row, donor = expected[i], expected[j]
            head, tail = parts[i]
            clone = dict(row, grades=[high + SHIFT])
            if creature(row) != creature(donor):
                assert family(row) and family(row) == family(donor)
                assert creature(donor).endswith('_Nightmare')
                field, pos = ('monster', 20) if row['monster'] else ('props', 40)
                assert donor[field] == creature(donor)
                clone[field] = donor[field]
                tail = tail[:pos] + parts[j][1][pos:pos+20] + tail[pos+20:]
            expected.append(clone)
            appended.extend(head + struct.pack('<II', 1, high + SHIFT) + tail)
    assert appended
    # Keep original rows byte-identical, including blank alternatives and their drop tables.
    result = bytearray(data[:h[1]] + body[:-24] + appended + body[-24:] + data[-4:])
    struct.pack_into('<I', result, h[1] + 2, len(expected))
    struct.pack_into('<Q', result, h[8] + 8, len(body) + len(appended))
    return SimpleNamespace(packages=(), data=bytes(result)), expected


def exports(ids, container=None):
    with tempfile.TemporaryDirectory(dir=ROOT/'research/lower-floor-3744/Saved/Package3744') as tmp:
        listing = Path(tmp)/'ids.json'
        listing.write_text(json.dumps(sorted(ids)), encoding='utf8')
        args = ['pwsh', '-NoProfile', '-NonInteractive', '-File', HERE/'tier-assets.ps1', '-ListFile', listing]
        if container:
            args += ['-VerifyContainer', container]
        rows = [json.loads(line) for line in subprocess.check_output(args, timeout=180).splitlines()]
        assert [r['id'] for r in rows] == sorted(ids)
        return rows


def prepare():
    baseline, by_id = plan()
    additions, expected = {}, {}
    for entry in exports(by_id):
        name, chunk = entry['id'], entry['chunk']
        assert entry['container'] == STOCK.name and chunk not in additions
        package, rows = extend(name, base64.b64decode(entry['bytes']), baseline[name], by_id[name])
        additions[chunk] = (PREFIX + name + '.uasset', package)
        expected[name] = dict(chunk=chunk, sha256=containers.sha(package.data).upper(), rows=rows)
    return additions, expected


def verify(container, expected):
    actual = exports(expected, container)
    for row in actual:
        item = expected[row['id']]
        for field in ('chunk', 'sha256', 'rows'):
            assert row[field] == item[field], (row['id'], field)
    return {r['id']: {k: r[k] for k in ('chunk', 'sha256')} for r in actual}


def install(ue, toc, paths):
    additions, expected = prepare()
    verified = {}
    def check(trial):
        verified.update(verify(trial, expected))
    record = containers.merge_widgets(ue, toc, paths, additions, 'rgl-t3',
                                      stock_toc=STOCK, verify_trial=check)
    record.update(assets=verified, highBands=HIGH, privateShift=SHIFT, userTested=False)
    (ue.WORK/'rgl-nightmare.json').write_text(json.dumps(record, indent=2)+'\n', encoding='utf8')
    print('T3 spawner data and original loot rows verified', len(verified))
