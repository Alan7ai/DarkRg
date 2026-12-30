"""Transfer the stock Ruins CullDistanceVolume closure into the verified 3691 host."""
import hashlib
import json
import shutil
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PARENT = ROOT / 'runtime/ruins-nav-bounds-host-3691'
OUTPUT = ROOT / 'runtime/ruins-cull-distance-host-3692'
DONOR = ROOT / 'research/evidence/ruins-sky-20261108/Ruins_5x5_R_P.bin'
CLIENT = ROOT / 'runtime/ruins-5x5-client-3690/DungeonCrawler.exe'
RETOC = ROOT / 'tools/retoc-v0.1.5/retoc.exe'
CHUNK = 'e7f85a26470a8dd400000001'
PARENT_STORE = '4f2b86b1dda73d9400000006'
STEM = 'pakchunk3692-Windows_2_P'
PARENT_SHA = '01e7d52dd699e2f8c6fe247343ba89c754507aebc71917e4612dff558b52b9e3'
DONOR_SHA = '4914b3e6c4f1bebf107d4419f5cf82a2713a143d3d5df17a4059f138bb70999a'
CLIENT_SHA = 'e98dcc6982ab5a28b985f62eacad9b11fac09cbf39d2572cf4cb84805fde573b'
# retoc derives the TOC's container ID from the output filename stem.
CONTAINER = 0x8AA56B7A98501DE5
STORE_CHUNK = struct.pack('<Q', CONTAINER).hex() + '00000006'
FOOTER = bytes.fromhex('c1832a9e')
LEVEL = 28
DONOR_LEVEL = 24
# Indices in export metadata are zero based. FPackageIndex payload/dependency
# references are one based. Only the actor itself enters ULevel::Actors.
EXPORTS = {15:44, 11:45, 2:46, 29:47}
# offset -> donor FPackageIndex. Remaining serialized fields are kept verbatim.
PAYLOAD_REFS = {15:{57:30,61:12,67:12}, 11:{4:30,8:3}, 2:{}, 29:{}}
SCRIPT_ADDITIONS = (0x526726396AF6C7C3, 0x67E236D0C0D910A1, 0x5B5E8D6A01D25FEF)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def offsets(data):
    return struct.unpack_from('<15I', data)


def dep_row(data, header, index):
    first, *counts = struct.unpack_from('<i4I', data, header[10]+20*index)
    refs = struct.unpack_from(f'<{sum(counts)}i', data, header[11]+4*first) if sum(counts) else ()
    return first, counts, refs


def payload(data, header, index):
    row = header[8]+72*index
    offset, size = struct.unpack_from('<QQ', data, row)
    return data[header[1]+offset:header[1]+offset+size]


def edit(host, donor, zen, level_parser):
    assert sha(host) == PARENT_SHA and sha(donor) == DONOR_SHA
    head = offsets(host)
    stock = offsets(donor)
    _, cooked_header, _, _, _, _, hashes, imports, exports, bundles, dep_headers, dep_refs, packages, _, _ = head
    host_names, version, old_name_end = zen.decode(host, 60)
    stock_names, stock_version, _ = zen.decode(donor, 60)
    assert version == stock_version
    assert len(host_names) == 62 and len(host[exports:bundles]) == 44*72
    assert host[-4:] == donor[-4:] == FOOTER
    assert stock_names[42][0] == 'CullDistanceVolume' and stock_names[42] not in host_names
    new_names = host_names + [stock_names[42]]
    name_index = {entry:index for index,entry in enumerate(new_names)}
    packed_names = zen.batch(new_names, version)
    pad = (-(60+len(packed_names))) % 8
    old_pad = struct.unpack_from('<Q', host, old_name_end)[0]
    result = bytearray(host[:60]+packed_names+struct.pack('<Q',pad)+bytes(pad)+
                       host[old_name_end+8+old_pad:hashes])

    old_imports = set(struct.unpack(f'<{(exports-imports)//8}Q', host[imports:exports]))
    assert not old_imports.intersection(SCRIPT_ADDITIONS)
    new_imports = host[imports:exports]+struct.pack('<3Q',*SCRIPT_ADDITIONS)
    assert all(x >> 62 == 1 for x in SCRIPT_ADDITIONS)
    rows = bytearray(host[exports:bundles])
    local = {DONOR_LEVEL:LEVEL, **EXPORTS}
    actor_ref = EXPORTS[15]+1
    old_level = payload(host, head, LEVEL)
    children = {
        index+1 for index in range(44)
        if struct.unpack_from('<Q',rows,index*72+24)[0] == LEVEL
        and host_names[struct.unpack_from('<I',rows,index*72+16)[0]][0] != 'Model'
    }
    level_count_at = 34
    actors = level_parser.locate_actor_array(old_level, children, level_count_at, 12)
    actor_end = level_count_at+4+4*len(actors)
    new_level = (old_level[:level_count_at]+struct.pack('<I',len(actors)+1)+
                 old_level[level_count_at+4:actor_end]+struct.pack('<i',actor_ref)+old_level[actor_end:])
    level_start = struct.unpack_from('<Q',rows,LEVEL*72)[0]
    parent_body = host[cooked_header:-4]
    body = bytearray(parent_body[:level_start]+new_level+parent_body[level_start+len(old_level):])
    for i in range(44):
        at = i*72
        start = struct.unpack_from('<Q',rows,at)[0]
        if start > level_start:
            struct.pack_into('<Q',rows,at,start+4)
        if i == LEVEL:
            struct.pack_into('<Q',rows,at+8,len(new_level))

    patched = {}
    for old_index, index in EXPORTS.items():
        row_start = stock[8]+72*old_index
        row = bytearray(donor[row_start:row_start+72])
        old_name, number, outer, klass, super_ref, template, public_hash = struct.unpack_from('<II5Q',row,16)
        assert outer in local and super_ref == 0xFFFFFFFFFFFFFFFF and public_hash == 0
        assert klass in old_imports.union(SCRIPT_ADDITIONS) and template in old_imports.union(SCRIPT_ADDITIONS)
        native = payload(donor,stock,old_index)
        edited = bytearray(native)
        for at, before in PAYLOAD_REFS[old_index].items():
            assert struct.unpack_from('<i',edited,at)[0] == before
            struct.pack_into('<i',edited,at,local[before-1]+1)
        assert len(rows) == 72*index
        struct.pack_into('<QQIIQ',row,0,len(body),len(edited),name_index[stock_names[old_name]],number,local[outer])
        rows.extend(row)
        body.extend(edited)
        patched[old_index] = bytes(edited)

    first, counts, level_deps = dep_row(host,head,LEVEL)
    assert counts == [1,0,12,0] and set(level_deps[1:]) == children | {33}
    insert_ref = first+sum(counts)
    headers = bytearray(host[dep_headers:dep_refs])
    refs = bytearray(host[dep_refs:packages])
    refs[4*insert_ref:4*insert_ref] = struct.pack('<i',actor_ref)
    struct.pack_into('<I',headers,20*LEVEL+12,counts[2]+1)
    for i in range(44):
        ref_start = struct.unpack_from('<i',headers,i*20)[0]
        if ref_start >= insert_ref:
            struct.pack_into('<i',headers,i*20,ref_start+1)
    for old_index in EXPORTS:
        _, native_counts, native_refs = dep_row(donor,stock,old_index)
        assert all(ref>0 and ref-1 in local for ref in native_refs)
        moved = tuple(local[ref-1]+1 for ref in native_refs)
        headers.extend(struct.pack('<i4I',len(refs)//4,*native_counts))
        refs.extend(struct.pack(f'<{len(moved)}i',*moved))

    # Use the donor's relative command order including the Level serialize
    # boundary. Existing host commands stay in the same order.
    commands = list(struct.iter_unpack('<II',host[bundles:dep_headers]))
    stock_commands = list(struct.iter_unpack('<II',donor[stock[9]:stock[10]]))
    stock_level = stock_commands.index((DONOR_LEVEL,1))
    before_level = [(EXPORTS[i],cmd) for i,cmd in stock_commands[:stock_level] if i in EXPORTS]
    after_level = [(EXPORTS[i],cmd) for i,cmd in stock_commands[stock_level+1:] if i in EXPORTS]
    assert before_level == [(44,0),(45,0),(46,0),(47,0),(46,1),(45,1),(44,1)]
    assert after_level == [(47,1)]
    level_command = commands.index((LEVEL,1))
    commands[level_command:level_command+1] = before_level+[(LEVEL,1)]+after_level
    commands_raw = b''.join(struct.pack('<II',*command) for command in commands)
    sections = (host[hashes:imports],new_imports,rows,commands_raw,headers,refs,host[packages:cooked_header])
    for field, section in zip(range(24,52,4),sections):
        struct.pack_into('<I',result,field,len(result))
        if field == 36:
            struct.pack_into('<II',result,52,len(result),len(result))
        result.extend(section)
    struct.pack_into('<I',result,4,len(result))
    result.extend(body+FOOTER)
    verify_transplant(host, donor, bytes(result), old_level, new_level, actors, patched)
    return bytes(result)


def verify_transplant(host, donor, edited, old_level, new_level, actors, patched):
    head = offsets(host)
    stock = offsets(donor)
    out = offsets(edited)
    assert (out[9]-out[8])//72 == 48 and out[10]-out[9] == 8*96
    assert edited[out[12]:out[1]] == host[head[12]:head[1]]
    for i in range(44):
        old_row = host[head[8]+72*i:head[8]+72*(i+1)]
        new_row = edited[out[8]+72*i:out[8]+72*(i+1)]
        assert old_row[16:] == new_row[16:]
        assert payload(edited,out,i) == (new_level if i == LEVEL else payload(host,head,i))
        _, counts, refs = dep_row(host,head,i)
        _, new_counts, new_refs = dep_row(edited,out,i)
        if i == LEVEL:
            assert new_counts == [1,0,13,0] and new_refs == refs+(45,)
        else:
            assert (counts,refs) == (new_counts,new_refs)
    assert len(new_level) == len(old_level)+4
    assert struct.unpack_from('<I13i',new_level,34) == (13,*actors,45)
    for old_index,new_index in EXPORTS.items():
        assert payload(edited,out,new_index) == patched[old_index]
        _, old_counts, old_refs = dep_row(donor,stock,old_index)
        _, new_counts, new_refs = dep_row(edited,out,new_index)
        expected_refs = tuple(LEVEL+1 if ref-1==DONOR_LEVEL else EXPORTS[ref-1]+1 for ref in old_refs)
        assert old_counts == new_counts and new_refs == expected_refs
    assert struct.unpack_from('<3d',payload(edited,out,5),15) == (100.,100.,32.)


def main():
    from importlib import import_module
    zen = import_module('build-stables-sky-3635')
    level_parser = import_module('stables-sky-level')
    assert sha(CLIENT.read_bytes()) == CLIENT_SHA
    parent_raw = PARENT/'raw'
    host = (parent_raw/'chunks'/CHUNK).read_bytes()
    edited = edit(host,DONOR.read_bytes(),zen,level_parser)
    parent_store = (parent_raw/'chunks'/PARENT_STORE).read_bytes()
    assert struct.unpack_from('<IIQ',parent_store,0) == (0x496F436E,5,0x943DA7DDB1862B4F)
    store = parent_store[:8]+struct.pack('<Q',CONTAINER)+parent_store[16:]
    raw = OUTPUT/'raw'
    chunks = raw/'chunks'
    chunks.mkdir(parents=True)
    (chunks/CHUNK).write_bytes(edited)
    (chunks/STORE_CHUNK).write_bytes(store)
    shutil.copyfile(parent_raw/'manifest.json',raw/'manifest.json')
    shutil.copyfile(PARENT/'pakchunk3691-Windows_2_P.pak',OUTPUT/f'{STEM}.pak')
    toc = OUTPUT/f'{STEM}.utoc'
    log = ''
    for args in (('pack-raw',raw,toc),('verify',toc),('info',toc)):
        log += subprocess.check_output([RETOC,*args],text=True,stderr=subprocess.STDOUT)
    assert 'packages: 1' in log and f'FIoContainerId({CONTAINER:x})' in log
    for chunk,content in ((CHUNK,edited),(STORE_CHUNK,store)):
        assert subprocess.check_output([RETOC,'get',toc,chunk]) == content
    (OUTPUT/'pack-verification.log').write_text(log,encoding='utf-8')
    hashes = [{'File':f'{STEM}.{ext}','Hash':sha((OUTPUT/f'{STEM}.{ext}').read_bytes()).upper()}
              for ext in ('ucas','pak','utoc')]
    (OUTPUT/'checkpoint-hashes.json').write_text(json.dumps(hashes,indent=2)+'\n',encoding='utf-8')
    manifest = {
        'revision':3692,'parentHostRevision':3691,'parentHostSHA256':PARENT_SHA,
        'donorSHA256':DONOR_SHA,'candidateHostSHA256':sha(edited),
        'compatibleClientSHA256':CLIENT_SHA,'packageChunk':CHUNK,'containerId':hex(CONTAINER),
        'parentLevel':LEVEL,'addedActors':[44],'donorToHostExports':EXPORTS,
        'cullDistancePairs':[[150,3200],[151,6400],[600,6400],[601,7500]],
        'nativeExtentUU':[40000,15000,2500],'newScriptImports':[hex(x) for x in SCRIPT_ADDITIONS],
        'parentNonLevelPayloadsByteIdentical':True,'parentPackageDependenciesByteIdentical':True,
        'rollback':'Stage 3691 host instead of 3692. Both use the same existing 3690 EXE.',
        'gameLaunched':False,'runtimeValidated':False,'packFiles':hashes,
    }
    (OUTPUT/'patch.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print(OUTPUT, manifest['candidateHostSHA256'], hashes)


if __name__ == '__main__':
    main()
