"""Append the original Ruins environment stream to the verified Bath host."""
import hashlib
import importlib.util
import json
import shutil
import struct
import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runtime/ruins-sky-host-3680'
INPUT = ROOT / 'runtime/tutorial-room-candidate-3454/raw'
DONOR = ROOT / 'research/evidence/ruins-sky-20261108/Ruins_5x5_R_P.bin'
STEM = 'pakchunk3680-Windows_2_P'
CHUNK = 'e7f85a26470a8dd400000001'
CONTAINER_ID = 0xC46F07405DAE3B89
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
PAK_TEMPLATE = ROOT / 'runtime/refectory-portal-container-2981/pakchunk2893-Windows_0_P.pak'
SOURCE_SHA = '3ffc6fc9a7e482cdea7f25731df666ef2834b61eeba0aa0a98a2afa41625429d'
DONOR_SHA = '4914b3e6c4f1bebf107d4419f5cf82a2713a143d3d5df17a4059f138bb70999a'
ENV = '/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/Ruins_Cursed_Env'
FOOTER = bytes.fromhex('c1832a9e')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def offsets(data):
    return struct.unpack_from('<15I', data)


def edit_package(host, ruins):
    assert digest(host) == SOURCE_SHA and digest(ruins) == DONOR_SHA
    spec = importlib.util.spec_from_file_location('zen', ROOT / 'tools/build-stables-sky-3635.py')
    zen = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(zen)
    _, header, _, _, _, _, hashes, imports, exports, bundles, dep_rows, dep_refs, packages, _, _ = offsets(host)
    dh = offsets(ruins)
    host_names, version, old_end = zen.decode(host, 60)
    native_names, native_version, _ = zen.decode(ruins, 60)
    assert version == native_version and len(host_names) == 60
    additions = [native_names[i] for i in (12, 26)]
    assert [name for name, _ in additions] == [ENV, 'Ruins_Cursed_Env']
    assert all(entry not in host_names for entry in additions)
    names = zen.batch(host_names + additions, version)
    old_pad = struct.unpack_from('<Q', host, old_end)[0]
    pad = (-(60 + len(names))) % 8
    result = bytearray(host[:60] + names + struct.pack('<Q', pad) + bytes(pad)
                       + host[old_end + 8 + old_pad:hashes])

    export_rows = bytearray(host[exports:bundles])
    assert len(export_rows) == 43 * 72
    world = 42
    world_offset, world_size = struct.unpack_from('<QQ', export_rows, world * 72)
    host_body = host[header:-4]
    assert host[-4:] == FOOTER and world_offset + world_size == len(host_body)
    world_payload = host_body[world_offset:]
    assert len(world_payload) == 30 and struct.unpack_from('<4I', world_payload, 14) == (3, 30, 31, 32)
    body = bytearray(host_body[:world_offset] + world_payload[:14] + struct.pack('<5I', 4, 30, 31, 32, 44))
    struct.pack_into('<Q', export_rows, world * 72 + 8, world_size + 4)

    native_row = ruins[dh[8] + 27 * 72:dh[8] + 28 * 72]
    native_offset, native_size, native_name, native_number, native_outer = struct.unpack_from('<QQIIQ', native_row)
    assert (native_size, native_name, native_number, native_outer) == (44, 52, 4, 49)
    assert native_row[32:] == export_rows[31 * 72 + 32:32 * 72]
    stream_payload = bytearray(ruins[dh[1] + native_offset:dh[1] + native_offset + native_size])
    assert struct.unpack_from('<4I', stream_payload, 4) == (12, 0, 26, 0)
    struct.pack_into('<4I', stream_payload, 4, 60, 0, 61, 0)
    export_rows.extend(struct.pack('<QQIIQ', len(body), len(stream_payload), 50, native_number, world) + native_row[32:])
    body.extend(stream_payload)

    commands = list(struct.iter_unpack('<II', host[bundles:dep_rows]))
    commands.insert(commands.index((world, 1)), (43, 0))
    commands.insert(commands.index((31, 1)) + 1, (43, 1))
    dependency_rows = bytearray(host[dep_rows:dep_refs])
    references = host[dep_refs:packages]
    first, *counts = struct.unpack_from('<i4I', dependency_rows, 20 * world)
    assert counts == [0, 0, 4, 0] and first + 4 == len(references) // 4
    assert struct.unpack_from('<4i', references, 4 * first) == (29, 30, 31, 32)
    struct.pack_into('<i4I', dependency_rows, 20 * world, first, 0, 0, 5, 0)
    dependency_rows.extend(struct.pack('<i4I', first + 5, 1, 0, 0, 0))
    references += struct.pack('<2i', 44, 43)

    segments = (host[hashes:imports], host[imports:exports], export_rows,
                b''.join(struct.pack('<II', *command) for command in commands),
                dependency_rows, references, host[packages:header])
    for field, segment in zip(range(24, 52, 4), segments):
        struct.pack_into('<I', result, field, len(result))
        if field == 36:
            struct.pack_into('<II', result, 52, len(result), len(result))
        result.extend(segment)
    struct.pack_into('<I', result, 4, len(result))
    result.extend(body + FOOTER)
    assert result[offsets(result)[1]:offsets(result)[1] + world_offset] == host_body[:world_offset]
    return bytes(result), world_payload, bytes(body[world_offset:world_offset + world_size + 4]), bytes(stream_payload)


def store_for_host():
    source = (INPUT / 'chunks/b8ccc8a1960d738e00000006').read_bytes()
    count = struct.unpack_from('<I', source, 16)[0]
    package = int.from_bytes(bytes.fromhex(CHUNK)[:8], 'little')
    index = struct.unpack_from(f'<{count}Q', source, 20).index(package)
    start = 24 + 8 * count
    offset = start + 16 * index
    dep_count, dep_offset, soft_count, _ = struct.unpack_from('<4I', source, offset)
    assert soft_count == 0
    deps = source[offset + dep_offset:offset + dep_offset + 8 * dep_count]
    entries = struct.pack('<4I', dep_count, 16, 0, 0) + deps
    header = struct.pack('<IIQIQI', 0x496F436E, 5, CONTAINER_ID, 1, package, len(entries)) + entries
    size = struct.unpack_from('<I', source, start - 4)[0]
    tail = bytearray(source[start + size:])
    assert len(tail) == 40 and struct.unpack_from('<Q', tail, 28)[0] == 4
    struct.pack_into('<Q', tail, 20, len(header) + 36)
    return header + tail


def main():
    host = (INPUT / 'chunks' / CHUNK).read_bytes()
    candidate, original_world, updated_world, stream = edit_package(host, DONOR.read_bytes())
    store = store_for_host()
    raw = OUT / 'raw'
    chunks = raw / 'chunks'
    chunks.mkdir(parents=True)
    store_chunk = struct.pack('<Q', CONTAINER_ID).hex() + '00000006'
    (chunks / CHUNK).write_bytes(candidate)
    (chunks / store_chunk).write_bytes(store)
    manifest = json.loads((INPUT / 'manifest.json').read_text())
    manifest['chunk_paths'] = {CHUNK: manifest['chunk_paths'][CHUNK]}
    (raw / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
    shutil.copyfile(PAK_TEMPLATE, OUT / f'{STEM}.pak')
    toc = OUT / f'{STEM}.utoc'
    logs = ''
    for args in (('pack-raw', raw, toc), ('verify', toc), ('info', toc)):
        logs += subprocess.check_output([RETOC, *args], text=True, stderr=subprocess.STDOUT)
    assert 'packages: 1' in logs and f'FIoContainerId({CONTAINER_ID:x})' in logs
    for chunk, expected in ((CHUNK, candidate), (store_chunk, store)):
        assert subprocess.check_output([RETOC, 'get', toc, chunk]) == expected
    (OUT / 'pack-verification.log').write_text(logs, encoding='utf-8')
    hashes = [{'File': f'{STEM}.{ext}', 'Hash': digest((OUT / f'{STEM}.{ext}').read_bytes()).upper()}
              for ext in ('ucas', 'pak', 'utoc')]
    (OUT / 'checkpoint-hashes.json').write_text(json.dumps(hashes, indent=2), encoding='utf-8')
    (OUT / 'patch.json').write_text(json.dumps({
        'originalSHA256': SOURCE_SHA, 'donorSHA256': DONOR_SHA, 'candidateSHA256': digest(candidate),
        'worldExport': 42, 'originalWorld': original_world.hex(), 'updatedWorld': updated_world.hex(),
        'appendedStreamExport': 43, 'appendedStreamBody': stream.hex(), 'nativeEnvironmentPackage': ENV,
        'rollback': 'Omit the 3680 overlay. The exact 3454 parent and the native Env remain in their original containers.',
    }, indent=2), encoding='utf-8')
    print(OUT, digest(candidate))


if __name__ == '__main__':
    main()
