"""Read-only cross-check of the 3687 map's four CALLs and native slot inputs."""
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'runtime/ruins-3x3-client-3687'
PARENT = ROOT / 'runtime/ruins-sky-hr-client-3686/DungeonCrawler.exe'
CASE = ROOT / 'research/evidence/ruins-3x3-20261108/layout'
sys.dont_write_bytecode = True


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pe(image):
    offset, = struct.unpack_from('<I', image, 60)
    assert image[offset:offset + 4] == b'PE\0\0'
    count, = struct.unpack_from('<H', image, offset + 6)
    opt = offset + 24
    size, = struct.unpack_from('<H', image, offset + 20)
    sections = {}
    for i in range(count):
        name, vs, va, zs, raw, _, _, _, _, flags = struct.unpack_from(
            '<8s6I2HI', image, opt + size + 40*i)
        sections[name.rstrip(b'\0')] = (vs, va, zs, raw, flags)
    return opt, sections


def file_offset(sections, rva, length):
    for _, va, zs, raw, _ in sections.values():
        if va <= rva and rva + length <= va + zs:
            return raw + rva - va
    raise ValueError(f'No raw mapping for {rva:x}')


def main():
    old = PARENT.read_bytes()
    new = (OUTPUT / 'DungeonCrawler.exe').read_bytes()
    patch = json.loads((OUTPUT / 'patch.json').read_bytes())
    assert sha(old) == patch['parentSHA256'] and sha(new) == patch['candidateSHA256']
    old_opt, old_sections = pe(old)
    new_opt, new_sections = pe(new)
    assert old_opt == new_opt and set(old_sections) == set(new_sections)
    expected = {0x63DA5CB, 0x3980E21, 0x3980EB8, 0x666EDA0}
    assert {int(row['rva'], 16) for row in patch['patches']} == expected
    fix_size, fix_va, _, fix_raw, fix_flags = new_sections[b'.fixdn']
    assert fix_flags == 0x60000020
    code_rva = int(patch['codeRva'], 16)
    code_off = file_offset(new_sections, code_rva, patch['codeBytes'])
    assert code_off + patch['codeBytes'] == fix_raw + fix_size
    assert sha(new[code_off:code_off + patch['codeBytes']]) == patch['codeSHA256']
    offsets = {}
    for row in patch['patches']:
        rva = int(row['rva'], 16)
        off = file_offset(new_sections, rva, 5)
        assert off == row['fileOffset'] == file_offset(old_sections, rva, 5)
        before, after = old[off:off + 5], new[off:off + 5]
        assert before.hex() == row['before'] and after.hex() == row['after']
        assert before[0] == after[0] == 0xE8
        dest = rva + 5 + struct.unpack_from('<i', after, 1)[0]
        assert dest == int(row['entryRva'], 16) and code_rva <= dest < fix_va + fix_size
        offsets[off] = before
    for name, (old_vs, old_va, old_zs, old_raw, old_flags) in old_sections.items():
        vs, va, zs, raw, flags = new_sections[name]
        assert (old_va, old_raw, old_flags) == (va, raw, flags)
        if name in (b'.fixdn', b'.dnim'):
            assert new[raw:raw + old_vs] == old[raw:raw + old_vs]
        else:
            assert (vs, zs) == (old_vs, old_zs)
            cursor = raw
            for off in sorted(off for off in offsets if raw <= off < raw + zs):
                assert new[cursor:off] == old[cursor:off]
                cursor = off + 5
            assert new[cursor:raw + zs] == old[cursor:raw + zs]

    for site in (0x3980EBD, 0x666F9CF, 0x666DF9D, 0x6661073):
        off = file_offset(new_sections, site, 7)
        assert new[off:off + 7] == old[off:off + 7]
    old_va, old_length = struct.unpack_from('<II', old, old_opt + 136)
    new_va, new_length = struct.unpack_from('<II', new, new_opt + 136)
    assert old_va == new_va
    new_exception = file_offset(new_sections, new_va, new_length)
    old_exception = file_offset(old_sections, old_va, old_length)
    assert new[new_exception:new_exception + old_length] == old[old_exception:old_exception + old_length]
    appended = list(struct.iter_unpack('<III', new[new_exception + old_length:new_exception + new_length]))
    assert [list(row) for row in appended] == patch['runtimeFunctions']
    assert all(a[1] <= b[0] for a, b in zip(appended, appended[1:]))
    for start, end, unwind in appended:
        assert code_rva <= start < end <= fix_va + fix_size
        assert code_rva <= unwind < fix_va + fix_size
        assert new[file_offset(new_sections, unwind, 1)] & 7 == 1

    layout_raw = (OUTPUT / 'layout.json').read_bytes()
    layout = json.loads(layout_raw)
    assert sha(layout_raw) == patch['layoutSHA256']
    evidence = (ROOT / layout['assetManifest']).read_bytes()
    assert sha(evidence) == layout['assetManifestSHA256']
    inventory = json.loads(evidence)
    by_id = {asset['moduleId']: asset for asset in inventory['modules']}
    offsets = inventory['towerSecondCellDeltaByRotation']
    cells = {}
    ids = set()
    starts = {}
    for block in layout['blocks']:
        module = block['moduleId']
        asset = by_id[module]
        assert module not in ids and block['size'] == asset['size'] and block['layers'] == asset['layers']
        assert block['portalActorNumber'] in asset['portalActorNumbers']
        ids.add(module)
        x, y = block['anchor']
        assert 0 <= block['rotation'] < 4
        footprint = [[x, y]]
        if module == inventory['requiredModuleId']:
            dx, dy = offsets[block['rotation']]
            footprint.append([x + dx, y + dy])
        assert footprint == block['occupied']
        for cell in map(tuple, footprint):
            assert cell not in cells and all(0 <= v < 3 for v in cell)
            cells[cell] = module
        starts[module] = sum(p['layer'] == 'D' for p in asset['nativePlayerStarts'])
    assert len(ids) == 8 and len(cells) == 9 and inventory['requiredModuleId'] in ids and sum(starts.values()) > 0

    spec = importlib.util.spec_from_file_location('selector', ROOT / 'tools/ruins-3x3-select.py')
    selector = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(selector)
    verified = selector.select(inventory['modules'], int(layout['seed']))
    assert verified['blocks'] == layout['blocks'] and verified['seams'] == layout['seams']
    header = (OUTPUT / 'ruins-3x3-plan.hpp').read_bytes()
    assert sha(header) == patch['generatedPlanSHA256'] and (OUTPUT / 'ruins-3x3-plan.hpp').read_text(encoding='utf-8') == selector.cpp_plan(verified)
    samples = []
    for seed in (0, 1, 2, 3, 4, 5, 42, 8675309):
        test = selector.select(inventory['modules'], seed)
        assert test == selector.select(inventory['modules'], seed)
        occupied = [tuple(cell) for block in test['blocks'] for cell in block['occupied']]
        assert len(occupied) == len(set(occupied)) == 9 and len(test['seams']) == 11
        samples.append({'seed': seed, 'bridgeRotation': test['blocks'][0]['rotation']})
    assert {test['bridgeRotation'] for test in samples} == {0, 1, 2, 3}

    result = {
        'candidateSHA256': sha(new), 'parentSHA256': sha(old),
        'exactFourCallsites': sorted(hex(site) for site in expected),
        'originalSectionBytesVerified': True, 'originalGradeAndFailureHooksPreserved': True,
        'unwindRowsVerified': len(appended), 'windowsImageMapping': patch['nativeImageMapping'],
        'selectedSeed': layout['seed'], 'uniqueNativeModules': len(ids), 'uniqueGridCells': len(cells),
        'verifiedAssetPortalPoints': len(ids), 'measuredAdjacentSeams': len(verified['seams']),
        'authoredDPlayerStartsByModule': starts, 'additionalSelectorCases': samples,
        'runtimeAcceptance': 'pending isolated client test',
    }
    with (CASE / '3687-static-verification.json').open('x', encoding='utf-8') as output:
        json.dump(result, output, indent=2)
        output.write('\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
