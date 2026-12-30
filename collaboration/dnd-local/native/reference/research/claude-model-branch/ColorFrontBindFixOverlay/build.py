"""Restore native-side body joint mapping without touching the ColorFront skin weights."""
from collections import Counter
import json
import math
from pathlib import Path
import runpy
import shutil
import struct as s
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'ColorFrontVariantsOverlay'))
from mesh import CLAUDE, FORMATS, ROOT, bone_table, buffers, decode, layout, sections, u32

EVIDENCE = ROOT / 'research/evidence/colorfront-bindfix-20261108'
FIRST = ROOT / 'research/evidence/colorfront-20261108'
SHA = CLAUDE['sha']
RETOC = CLAUDE['RETOC']
NUMBERS = {'Claude': 3684, 'Gpt': 3685}
MATRIX = runpy.run_path(str(ROOT / 'tools/bind-deepseek-footman-glb.py'))


def readback(folder):
    return (json.loads((folder / 'manifest.json').read_text()),
            {path.name: path.read_bytes() for path in (folder / 'chunks').iterdir()})


def parse_mesh(mesh, config):
    header, hashes, *_ = layout(mesh)
    names, _, end = decode(mesh, 300)
    bulk = end + 8 + u32(mesh, end)
    assert hashes - bulk == 72 and u32(mesh, bulk) == 64
    index = header + s.unpack_from('<q', mesh, bulk + 8)[0] + 2
    width = mesh[index]
    index_count = u32(mesh, index + 5)
    position = index + 9 + index_count * width + 16
    vertices = u32(mesh, position - 4)
    channels = u32(mesh, position + 12 * vertices + 2)
    _, arrays, _, _ = buffers(mesh, index, position, vertices, width, channels)
    bone, _, bone_count, _ = config['bones']
    prior_header = 5642 if config['material_count'] == 1 else 5852
    offset_delta = header - prior_header + 44 * len(config['weapon_slots'])
    section_offset = config['body'][3] + offset_delta
    parts, _ = sections(mesh, section_offset)
    rows, pose = bone_table(mesh, bone + offset_delta, bone_count, names)
    graph = [(names[name][0], parent) for name, _, parent in rows]
    return (arrays, mesh[index + 9:position - 16], parts, section_offset, graph,
            mesh[pose:pose + 80 * bone_count])


def influence_tally(mesh, skin, parts, graph, fixed_parts, points, joint_centers):
    changed_vertices = 0
    swaps = Counter()
    hand_axis = joint_centers['hand_l'][0] - joint_centers['hand_r'][0]
    midline = (joint_centers['hand_l'][0] + joint_centers['hand_r'][0]) / 2
    assert abs(hand_axis) > 40
    axis_sign = math.copysign(1, hand_axis)
    old_hand_mass, new_hand_mass = Counter(), Counter()
    # A one-hand 10 cm translation gives each vertex displacement weight*10 cm.
    # Tally each old and fixed joint's influence by anatomical side of the geometry.
    for old, new in zip(parts, fixed_parts, strict=True):
        _, _, _, begin, size, old_bones, _ = old
        new_bones = new[5]
        for vertex, weights in enumerate(s.iter_unpack('<8B', mesh[skin + 8 * begin:skin + 8 * (begin + size)]), begin):
            assert sum(weights[4:]) == 255
            changed = False
            side = 'l' if (points[vertex][0] - midline) * axis_sign > 0 else 'r'
            for local, weight in zip(weights[:4], weights[4:], strict=True):
                if weight == 0:
                    continue
                a, b = graph[old_bones[local]][0], graph[new_bones[local]][0]
                if a != b:
                    swaps[(a, b)] += 1
                    changed = True
                if a in ('hand_l', 'hand_r'):
                    old_hand_mass[(a, side)] += weight
                if b in ('hand_l', 'hand_r'):
                    new_hand_mass[(b, side)] += weight
            changed_vertices += changed
    hands = {}
    for hand in ('hand_l', 'hand_r'):
        side = hand[-1]
        old_total = sum(value for (joint, _), value in old_hand_mass.items() if joint == hand)
        new_total = sum(value for (joint, _), value in new_hand_mass.items() if joint == hand)
        old_fraction = old_hand_mass[(hand, side)] / old_total
        new_fraction = new_hand_mass[(hand, side)] / new_total
        assert old_fraction < 0.01 and new_fraction > 0.99, (hand, old_fraction, new_fraction)
        hands[hand] = {'failedDisplacementSameSideFraction': old_fraction,
                       'fixedDisplacementSameSideFraction': new_fraction,
                       'failedDisplacementWeightSum': old_total, 'fixedDisplacementWeightSum': new_total}
    return {'changedVertices': changed_vertices, 'changedNonzeroInfluences': sum(swaps.values()),
            'affectedInfluencesByJoint': {f'{a}->{b}': count for (a, b), count in sorted(swaps.items())},
            'handMotionProbe': {'kind': 'single-joint translation, 10 cm; static probe, not animation playback',
                                'centersCm': joint_centers, 'midlineXcm': midline, 'hands': hands}}


def correct_body(failed, donor, config):
    arrays, indices, parts, section_offset, graph, pose = parse_mesh(failed, config)
    stock_arrays, stock_indices, stock_parts, _, stock_graph, stock_pose = parse_mesh(donor, config)
    assert indices == stock_indices and graph == stock_graph and pose == stock_pose
    assert len(parts) == len(stock_parts)
    vertex_count = sum(part[4] for part in parts)
    assert failed[arrays[3]:arrays[3] + 8 * vertex_count] == donor[stock_arrays[3]:stock_arrays[3] + 8 * vertex_count]
    points = tuple(s.iter_unpack('<3f', failed[arrays[0]:arrays[0] + 12 * vertex_count]))
    donor_points = s.iter_unpack('<3f', donor[stock_arrays[0]:stock_arrays[0] + 12 * vertex_count])
    distance = max(math.dist(a, b) for a, b in zip(points, donor_points, strict=True))
    assert distance < 0.001
    patched = bytearray(failed)
    offsets = []
    offset = section_offset + 4
    for source, stock in zip(parts, stock_parts, strict=True):
        assert source[:5] == stock[:5]
        assert len(source[5]) == len(stock[5])
        for index, (a, b) in enumerate(zip(source[5], stock[5], strict=True)):
            if a == b:
                continue
            # Each difference must be a left/right swap on body section 0.
            an, bn = graph[a][0], graph[b][0]
            assert source[0] == 0 and an[:-2] == bn[:-2] and {an[-2:], bn[-2:]} == {'_l', '_r'}
            where = offset + 37 + 2 * index
            assert s.unpack_from('<H', failed, where)[0] == a
            s.pack_into('<H', patched, where, b)
            offsets.append({'offset': where, 'oldHex': failed[where:where + 2].hex(),
                            'newHex': patched[where:where + 2].hex(), 'from': an, 'to': bn})
        offset += len(source[6])
    assert len(offsets) == 12
    fixed = bytes(patched)
    fixed_parts = parse_mesh(fixed, config)[2]
    assert [part[5] for part in fixed_parts] == [part[5] for part in stock_parts]
    allowed = {byte for patch in offsets for byte in range(patch['offset'], patch['offset'] + 2)}
    assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(failed, fixed, strict=True)))

    world = []
    hand_centers = {}
    for (label, parent), row in zip(graph, s.iter_unpack('<10d', pose), strict=True):
        matrix = MATRIX['local'](dict(rotation=row[:4], translation=row[4:7], scale=row[7:]))
        world.append(MATRIX['mul'](world[parent], matrix) if parent >= 0 else matrix)
        if label in ('hand_l', 'hand_r'):
            hand_centers[label] = [world[-1][i][3] for i in range(3)]
    count = config['material_count']
    tally = influence_tally(failed, arrays[3], parts[:count], graph, fixed_parts[:count], points, hand_centers)
    return fixed, {'boneMapEdits': offsets, 'failedMeshSHA256': SHA(failed), 'verifiedDonorMeshSHA256': SHA(donor),
                   'fixedMeshSHA256': SHA(fixed), 'maxGeometryDifferenceCmToDonor': distance, **tally}


def build(name):
    number = NUMBERS[name]
    branch = ROOT / f'research/{name.lower()}-model-branch'
    output = branch / 'ColorFrontBindFixOverlay'
    evidence = EVIDENCE / name
    failed_meta, failed = readback(FIRST / name / 'candidate-readback')
    original_meta, original = readback(FIRST / name / 'zen/readback')
    named_meta, named = readback(evidence / 'zen/readback')
    prior_meta, prior = readback(branch / 'GameFacingMonsterOverlay/readback')
    failed_paths, original_paths = failed_meta['chunk_paths'], original_meta['chunk_paths']
    named_paths, prior_paths = named_meta['chunk_paths'], prior_meta['chunk_paths']
    mesh_id, = [key for key, path in failed_paths.items() if path.endswith(f'/SkeletalMeshes/{name}ColorFront.uasset')]
    donor_id, = [key for key, path in prior_paths.items() if path.endswith(f'/SkeletalMeshes/{name}GameFacing.uasset')]
    fixed, facts = correct_body(failed[mesh_id], prior[donor_id], FORMATS[name])

    def store_id(chunks):
        key, = [key for key in chunks if key.endswith('00000006')]
        return key

    failed_store, source_store, new_store = map(store_id, (failed, original, named))
    records, _, _ = CLAUDE['store_records'](failed[failed_store])
    old_records = CLAUDE['store_records'](original[source_store])[0]
    new_records, prefix, suffix = CLAUDE['store_records'](named[new_store])
    assert old_records == new_records
    unchanged = {key: path for key, path in original_paths.items() if not path.endswith('.ushaderbytecode')}
    assert unchanged == {key: path for key, path in named_paths.items() if not path.endswith('.ushaderbytecode')}
    assert all(original[key] == named[key] for key in unchanged)
    shader_path = f'../../../DungeonCrawler/Content/ShaderArchive-DungeonCrawler_Chunk{number}-PCD3D_SM6-PCD3D_SM6.ushaderbytecode'
    shader_id, = [key for key, path in named_paths.items() if path == shader_path]
    # The named stage supplies only the new shader chunks; reuse every existing asset verbatim except the bone map.
    unnamed = [key for key in named if key not in named_paths and key != new_store]
    assert unnamed and all(key.endswith('00000009') for key in unnamed)
    old_shader_groups = Counter(SHA(data) for key, data in failed.items() if key.endswith('00000009'))
    assert old_shader_groups == Counter(SHA(named[key]) for key in unnamed)
    assets = {key: path for key, path in failed_paths.items() if not path.endswith('.ushaderbytecode')}
    chunks = {key: failed[key] for key in assets}
    chunks.update({key: named[key] for key in (*unnamed, shader_id)})
    chunks[mesh_id] = fixed
    chunks[new_store] = CLAUDE['make_store'](records, prefix, suffix)
    assert CLAUDE['store_records'](chunks[new_store])[0] == records
    assert len(chunks) == len(failed)
    manifest = {**named_meta, 'chunk_paths': {**assets, shader_id: shader_path}}
    raw = evidence / 'candidate-raw'
    read_dir = evidence / 'candidate-readback'
    (raw / 'chunks').mkdir(parents=True)
    for key, data in chunks.items():
        (raw / 'chunks' / key).write_bytes(data)
    (raw / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    stem = f'pakchunk{number}-Windows_1_P'
    toc = output / (stem + '.utoc')
    with (evidence / 'build.log').open('w', encoding='utf-8') as log:
        for command in (('pack-raw', raw, toc), ('verify', toc), ('unpack-raw', toc, read_dir), ('info', toc)):
            subprocess.run([RETOC, *command], check=True, stdout=log, stderr=subprocess.STDOUT)
    actual_manifest, actual = readback(read_dir)
    assert actual_manifest == manifest and actual == chunks
    assert {key for key in assets if actual[key] != failed[key]} == {mesh_id}
    previous_number = number - 3
    shutil.copyfile(branch / f'ColorFrontVariantsOverlay/pakchunk{previous_number}-Windows_1_P.pak', output / (stem + '.pak'))
    files = [{'File': file.name, 'Hash': SHA(file.read_bytes()).upper()}
             for file in (output / f'{stem}.{ext}' for ext in ('pak', 'utoc', 'ucas'))]
    report = {**facts, 'sourceCandidate': previous_number, 'fixedCandidate': number, 'meshChunk': mesh_id,
              'shaderChunk': shader_id, 'shaderGroupPayloadsMatchSource': True, 'storeChunk': new_store,
              'unchangedAssetChunks': len(assets) - 1, 'chunkSHA256': {key: SHA(data) for key, data in sorted(actual.items())},
              'files': files, 'clientAcceptance': 'pending'}
    (output / 'verification.json').write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    (output / 'checkpoint-hashes.json').write_text(json.dumps(files, indent=2) + '\n', encoding='utf-8')
    print(f'{name}: {facts["changedVertices"]} vertices, {facts["changedNonzeroInfluences"]} influences corrected, {len(chunks)} chunks verified')


if __name__ == '__main__':
    for title in sys.argv[1:] or NUMBERS:
        build(title)
