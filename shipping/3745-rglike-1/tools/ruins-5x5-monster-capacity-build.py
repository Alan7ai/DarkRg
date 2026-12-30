"""Extend the verified monster-registration capacity in the exact 3688 EXE."""
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-5x5-client-3688/DungeonCrawler.exe'
OUTPUT = ROOT / 'runtime/ruins-5x5-client-3689'
PARENT_SHA = '00c5c2ae16b98a143822636f513431358cb5ebc29e8e950b0260874491281236'
CORE_SHA = 'e4c7b62c55e8932e2bf57c3f58ef269cfc78121d58c678fdd8373e0b00fc06b2'
CORE_RVA, CORE_SIZE = 0x15000000, 44400
OLD_TABLE, NEW_TABLE = 0x14540000, 0x14580000
OLD_CAPACITY, NEW_CAPACITY = 256, 512
HEADER, ROW = 128, 512

# Raw scanner false positives inside a MOVDQU ModRM/SIB and only the low
# bytes of its unrelated 0x10BE145B displacement.
DESTINATION_COLLISIONS = {0x159DE854, 0x159E1311, 0x159E448C}

# Iced-decoded complete instruction windows from the exact 3688 parent.
# Includes the seven loop displacements below the table base, whose first
# runtime index is 7, and the read-only GameInfo references.
ADDRESSES = (
    (0x15005E74, '4c39a600005414', 0x14540000),
    (0x15005E7D, '4c39b608005414', 0x14540008),
    (0x15005E86, '48398e10005414', 0x14540010),
    (0x15005E8F, '488b8618005414', 0x14540018),
    (0x15005E9B, 'c68416f9ff531400', 0x1453FFF9),
    (0x15005EA3, 'c68416faff531400', 0x1453FFFA),
    (0x15005EAB, 'c68416fbff531400', 0x1453FFFB),
    (0x15005EB3, 'c68416fcff531400', 0x1453FFFC),
    (0x15005EBB, 'c68416fdff531400', 0x1453FFFD),
    (0x15005EC3, 'c68416feff531400', 0x1453FFFE),
    (0x15005ECB, 'c68416ffff531400', 0x1453FFFF),
    (0x15005ED3, 'c684160000541400', 0x14540000),
    (0x15005EEC, '4c89a600005414', 0x14540000),
    (0x15005EF3, '4c89b608005414', 0x14540008),
    (0x15005EFA, '48898e10005414', 0x14540010),
    (0x15005F01, '48898618005414', 0x14540018),
    (0x15005F08, '4881be2000541400010000', 0x14540020),
    (0x15005F15, '4883862800541401', 0x14540028),
    (0x15006275, '4881be20005414ff000000', 0x14540020),
    (0x1500631F, '483b8600005414', 0x14540000),
    (0x1500632B, '488b9608005414', 0x14540008),
    (0x15006332, '4c8bbe10005414', 0x14540010),
    (0x1500634C, '4c8dae00005414', 0x14540000),
    (0x15006391, '48898620005414', 0x14540020),
    (0x150065C1, '488b8608005414', 0x14540008),
    (0x150065DA, '8b8610005414', 0x14540010),
    (0x150065E7, '8b8614005414', 0x14540014),
    (0x150065F4, '488b8618005414', 0x14540018),
    (0x15006CBF, '4c3b8e00005414', 0x14540000),
    (0x15006D6D, '4c8da600005414', 0x14540000),
    (0x15006D86, '4c8b8610005414', 0x14540010),
    (0x15006E33, '488b8618005414', 0x14540018),
    (0x15007521, '493b8600005414', 0x14540000),
    (0x150075C3, '4983b92000541400', 0x14540020),
    (0x150075D4, '493b9108005414', 0x14540008),
    (0x150075DD, '4d8b8110005414', 0x14540010),
    (0x150076F6, '488b8e00005414', 0x14540000),
    (0x15007706, '4c8da600005414', 0x14540000),
    (0x150078EE, '4c3bb600005414', 0x14540000),
    (0x150079F5, '488b8e18005414', 0x14540018),
    (0x15007D23, '488d9e00005414', 0x14540000),
    (0x15007F2E, '483b8600005414', 0x14540000),
    (0x15007F82, '488b8618005414', 0x14540018),
    (0x150082E1, '488b8618005414', 0x14540018),
)
LIMITS = (
    (0x15005EDF, '4881fa87000200', HEADER + OLD_CAPACITY*ROW + 7,
     HEADER + NEW_CAPACITY*ROW + 7, 'World reset extent plus unrolled loop index'),
    (0x15005F08, '4881be2000541400010000', OLD_CAPACITY, NEW_CAPACITY, 'Class selection count guard'),
    (0x15006275, '4881be20005414ff000000', OLD_CAPACITY-1, NEW_CAPACITY-1, 'Factory init count guard'),
    (0x15006FBE, '4981fdfe000000', OLD_CAPACITY-2, NEW_CAPACITY-2, 'Play phase loop final prior index'),
    (0x150077D1, '4981fbff000000', OLD_CAPACITY-1, NEW_CAPACITY-1, 'Late factory loop compare'),
    (0x150077D8, 'bbff000000', OLD_CAPACITY-1, NEW_CAPACITY-1, 'Late factory loop clamp'),
    (0x15007DF7, '4981faff000000', OLD_CAPACITY-1, NEW_CAPACITY-1, 'Mummy async loop compare'),
    (0x15007DFE, '41bbff000000', OLD_CAPACITY-1, NEW_CAPACITY-1, 'Mummy async loop clamp'),
)


def load(name, script):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / script)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sha(data):
    return hashlib.sha256(data).hexdigest()


def put_operand(rows, rva, instruction, before, after, purpose):
    expected = bytes.fromhex(instruction)
    row = rows.setdefault(rva, {'before': expected, 'after': bytearray(expected), 'operands': []})
    assert row['before'] == expected
    key = struct.pack('<I', before)
    assert expected.count(key) == 1
    offset = expected.index(key)
    assert row['after'][offset:offset+4] == key
    struct.pack_into('<I', row['after'], offset, after)
    row['operands'].append({'offset': offset, 'before': hex(before), 'after': hex(after), 'purpose': purpose})


def find_operands(image, sections, minimum, maximum):
    found = set()
    for name in (b'.dnic', b'.fixdn'):
        size, va, _, raw, flags = sections[name]
        assert flags & 0x20000000
        code = image[raw:raw+size]
        for offset in range(len(code)-3):
            operand, = struct.unpack_from('<I', code, offset)
            if minimum <= operand < maximum:
                found.add(va + offset)
    return found


def main():
    sys.dont_write_bytecode = True
    pe = load('pe3687', 'ruins-3x3-verify.py')
    parent = PARENT.read_bytes()
    assert sha(parent) == PARENT_SHA
    _, sections = pe.pe(parent)
    vs, va, raw_size, _, flags = sections[b'.dnin']
    table_size = HEADER + NEW_CAPACITY*ROW
    assert flags & 0x80000000 and not flags & 0x20000000
    assert va + raw_size <= NEW_TABLE < NEW_TABLE + table_size <= va + vs
    assert OLD_TABLE + HEADER + OLD_CAPACITY*ROW <= NEW_TABLE
    assert 0x14563000 <= NEW_TABLE
    core_raw = pe.file_offset(sections, CORE_RVA, CORE_SIZE)
    assert sha(parent[core_raw:core_raw+CORE_SIZE]) == CORE_SHA

    rows = {}
    for rva, instruction, before in ADDRESSES:
        put_operand(rows, rva, instruction, before, before + NEW_TABLE - OLD_TABLE, 'Relocate registry address')
    for rva, instruction, before, after, purpose in LIMITS:
        put_operand(rows, rva, instruction, before, after, purpose)

    address_refs = {rva + row['operands'][0]['offset'] for rva, row in rows.items()
                    if row['operands'][0]['purpose'] == 'Relocate registry address'}
    assert len(address_refs) == len(ADDRESSES)
    old_refs = find_operands(parent, sections, OLD_TABLE - 7, OLD_TABLE + HEADER + OLD_CAPACITY*ROW)
    assert old_refs == address_refs, (old_refs - address_refs, address_refs - old_refs)
    assert find_operands(parent, sections, NEW_TABLE - 7, NEW_TABLE + table_size) == DESTINATION_COLLISIONS
    for rva, window in ((0x159DE851, 'f3410f7f875b14be10'),
                        (0x159E130D, 'f3410f7f84245b14be10'),
                        (0x159E4488, 'f3410f7f84245b14be10')):
        before = bytes.fromhex(window)
        at = pe.file_offset(sections, rva, len(before))
        assert parent[at:at+len(before)] == before

    image = bytearray(parent)
    patches = []
    cursor = 0
    for rva, row in sorted(rows.items()):
        before, after = row['before'], bytes(row['after'])
        at = pe.file_offset(sections, rva, len(before))
        assert core_raw <= at and at + len(before) <= core_raw + CORE_SIZE
        assert parent[at:at+len(before)] == before
        assert len(after) == len(before) and before != after
        assert at >= cursor
        image[at:at+len(before)] = after
        cursor = at + len(before)
        patches.append({'rva': hex(rva), 'fileOffset': at, 'before': before.hex(), 'after': after.hex(),
                        'operands': row['operands']})
    assert not find_operands(image, sections, OLD_TABLE - 7, OLD_TABLE + HEADER + OLD_CAPACITY*ROW)
    assert find_operands(image, sections, NEW_TABLE - 7, NEW_TABLE + table_size) == address_refs | DESTINATION_COLLISIONS

    OUTPUT.mkdir()
    candidate = OUTPUT / 'DungeonCrawler.exe'
    candidate.write_bytes(image)
    mapping = load('mapping3686', 'build-ruins-sky-hr-client-3686.py')
    mapping.check_mapping(PARENT)
    mapping.check_mapping(candidate)
    layout = PARENT.parent / 'layout.json'
    patch = {
        'parentSHA256': PARENT_SHA, 'candidateSHA256': sha(image),
        'patches': patches, 'patchedOperandCount': len(ADDRESSES)+len(LIMITS),
        'table': {'oldRva': hex(OLD_TABLE), 'newRva': hex(NEW_TABLE), 'newEndRvaExclusive': hex(NEW_TABLE+table_size),
                  'oldCapacity': OLD_CAPACITY, 'newCapacity': NEW_CAPACITY, 'headerBytes': HEADER, 'rowBytes': ROW},
        'controllerGuard': {'coreRva': hex(CORE_RVA), 'codeBytes': CORE_SIZE,
                            'beforeSHA256': CORE_SHA, 'afterSHA256': sha(image[core_raw:core_raw+CORE_SIZE])},
        'preservedLayout': str(layout.relative_to(ROOT)), 'layoutSHA256': sha(layout.read_bytes()),
        'nativeImageMapping': 'SEC_IMAGE_NO_EXECUTE passed for parent and candidate',
        'gameLaunched': False, 'runtimeValidated': False,
        'rollback': 'Select exact 3688 EXE and its existing 5x5 layout/model overlays.',
    }
    (OUTPUT / 'patch.json').write_text(json.dumps(patch, indent=2) + '\n', encoding='utf-8')
    print(candidate, patch['candidateSHA256'], patch['controllerGuard']['afterSHA256'])


if __name__ == '__main__':
    main()
