"""Build the fixed two-Ruins-module candidate offline from reviewed 3660."""
import hashlib
import json
import os
import random
import secrets
import struct
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[1]
parent = root / 'runtime/tutorial-inventory-candidate-3660-fault-corrected/DungeonCrawler.exe'
prior = root / 'runtime/tutorial-inventory-candidate-3661-fixed-ruins'
output = root / 'runtime/tutorial-inventory-candidate-3661-fixed-ruins-spawnfix'
parent_sha = '8e9283ed2baa95a1b58086bf8dde448c2c9c5122a5c199e1cdb54fa29557dff2'
image = bytearray(parent.read_bytes())
assert hashlib.sha256(image).hexdigest() == parent_sha
assert not output.exists()

def align(value, alignment):
    return (value + alignment - 1) & -alignment

def u32(data, offset):
    return struct.unpack_from('<I', data, offset)[0]

def set32(data, offset, value):
    struct.pack_into('<I', data, offset, value)

def rel32(target, end):
    return struct.pack('<i', target - end)

def load_coff(data, start):
    machine, count, _, symtab, symbols, optional, _ = struct.unpack_from('<HHIIIHH', data)
    assert machine == 0x8664 and optional == 0
    strings = symtab + symbols * 18
    sections = {}
    placements = {}
    payload = bytearray()
    for number in range(1, count + 1):
        row = 20 + 40 * (number - 1)
        name, _, _, size, raw, reloc, _, count_reloc, _, flags = struct.unpack_from(
            '<8sIIIIIIHHI', data, row)
        name = name.rstrip(bytes(1))
        if name.startswith(b'/'):
            offset = strings + int(name[1:])
            name = data[offset:data.index(0, offset)]
        category = name.split(b'$')[0]
        if category not in (b'.text', b'.rdata', b'.xdata', b'.pdata') or not size:
            continue
        body = bytearray(data[raw:raw+size])
        sections[number] = (category, body, reloc, count_reloc)
        if category != b'.pdata':
            alignment = max(1, 1 << (((flags >> 20) & 15) - 1)) if flags & 0x00F00000 else 1
            at = align(len(payload), alignment)
            payload.extend(bytes(at - len(payload)))
            placements[number] = start + at
            payload.extend(body)

    def symbol(index):
        assert index < symbols
        at = symtab + 18 * index
        name, value, section = struct.unpack_from('<8sIh', data, at)
        if name[:4] == bytes(4):
            offset = strings + u32(name, 4)
            name = data[offset:data.index(0, offset)]
        return name.rstrip(bytes(1)), value, section

    unwind = []
    for section, (category, body, reloc, count_reloc) in sections.items():
        for i in range(count_reloc):
            at, index, kind = struct.unpack_from('<IIH', data, reloc+10*i)
            _, value, destination = symbol(index)
            assert destination in placements and at + 4 <= len(body)
            target = placements[destination] + value + struct.unpack_from('<i', body, at)[0]
            if category == b'.pdata':
                assert kind == 3
                set32(body, at, target)
            else:
                assert 4 <= kind <= 9
                ip = placements[section] + at
                payload[ip-start:ip-start+4] = rel32(target, ip + 4 + kind - 4)
        if category == b'.pdata':
            unwind.extend(struct.iter_unpack('<III', body))
    exports = {}
    i = 0
    while i < symbols:
        name, value, section = symbol(i)
        if name.startswith(b'DndFixed'):
            assert section in placements
            exports[name.decode()] = placements[section] + value
        i += 1 + data[symtab + 18*i + 17]
    assert all(start <= a < b <= start + len(payload) and start <= c < start + len(payload)
               for a,b,c in unwind)
    return payload, exports, unwind

pe = u32(image, 60)
opt = pe + 24
count = struct.unpack_from('<H', image, pe+6)[0]
headers = opt + struct.unpack_from('<H', image, pe+20)[0]
raw_align = u32(image, opt+36)
virtual_align = u32(image, opt+32)
sections = {}
for i in range(count):
    at = headers + 40*i
    name, size, va, raw_size, raw, relocs, lines, nrel, nline, flags = struct.unpack_from(
        '<8sIIIIIIHHI', image, at)
    assert not (relocs or lines or nrel or nline)
    sections[name.rstrip(bytes(1))] = (at, size, va, raw_size, raw, flags)

def map_rva(rva, size):
    _, _, v, z, o, _ = next(s for s in sections.values() if s[2] <= rva and rva+size <= s[2]+s[3])
    return o+rva-v

first = min(s[4] for s in sections.values() if s[3])
assert first == u32(image,opt+60) and headers+40*count <= first
assert not any(image[headers+40*count:first])
assert u32(image,pe+12) == 0
certificate, certificate_size = struct.unpack_from('<II', image,opt+144)
assert certificate + certificate_size <= len(image)
debug, debug_size = struct.unpack_from('<II', image,opt+160)
if debug_size:
    assert debug_size % 28 == 0
    o = map_rva(debug, debug_size)
    for entry in range(o,o+debug_size,28):
        raw_debug = u32(image,entry+24)
        if raw_debug:
            assert raw_debug >= first
            set32(image,entry+24,raw_debug+raw_align)
image[first:first] = bytes(raw_align)
set32(image,opt+60,first+raw_align)
if certificate:
    assert certificate >= first
    set32(image,opt+144,certificate+raw_align)
for name,(at,size,va,z,raw,flags) in tuple(sections.items()):
    if raw:
        assert raw >= first
        raw += raw_align
        set32(image,at+20,raw)
    sections[name]=(at,size,va,z,raw,flags)

meta_header, meta_size, meta_rva, meta_raw_size, meta_raw, _ = sections[b'.dnim']
assert meta_raw+meta_raw_size == len(image)
assert not any(image[meta_raw+meta_size:])
core_rva = align(meta_rva+meta_size,virtual_align)
assert core_rva >= u32(image,opt+56)

# Reuse the independent portal planner, including package/actor/seed validation.
output.mkdir()
plan = output/'portal-plan.json'
old_plan = json.loads((prior/'portal-plan.json').read_text())
seed = int(old_plan['seed'])
nonce = int(old_plan['nonce'])
python = root/'multi-agent-collaboration/.local-worker/venv/Scripts/python.exe'
subprocess.run([python,root/'tools/two-module-portal-round-plan.py',plan,
                '--generation','1','--nonce',str(nonce),'--seed',str(seed)], check=True)
portal_plan=json.loads(plan.read_text())
bath,stables=portal_plan['bathActorNumber'],portal_plan['stablesActorNumber']

env=dict(os.environ, ZIG_LOCAL_CACHE_DIR=str(root/'tools/zig-local-cache'),
         ZIG_GLOBAL_CACHE_DIR=str(root/'tools/zig-global-cache'))
obj=output/'core.obj'
subprocess.run([root/'tools/portable/zig-x86_64-windows-0.14.1/zig.exe','c++',
                '-target','x86_64-windows-gnu','-std=c++17','-O2','-ffreestanding',
                '-fno-builtin','-fno-exceptions','-fno-rtti','-fno-stack-protector',
                '-mno-stack-arg-probe',f'-DDND_LAYOUT_NONCE={nonce}ULL',
                f'-DDND_BATH_ACTOR={bath}',f'-DDND_STABLES_ACTOR={stables}',
                '-c',root/'tools/two-module-fixed-integrated-3661.cpp','-o',obj],env=env,check=True)
payload,exports,new_rows=load_coff(obj.read_bytes(),core_rva)

# Replace the experimental always-fault gate with a fault only for the exact
# current World after the integrated second-flush wrapper reports AbortLoad.
payload.extend(bytes(align(len(payload),16)-len(payload)))
gate_rva=core_rva+len(payload)
gate=bytearray()
def emit(hex_bytes): gate.extend(bytes.fromhex(hex_bytes))
def branch(hex_opcode, target):
    emit(hex_opcode)
    gate.extend(rel32(target,gate_rva+len(gate)+4))
def forward(hex_opcode):
    emit(hex_opcode)
    at=len(gate); gate.extend(bytes(4)); return at
branch('4c8d1d',0x14562300)
emit('41833b06')
skip=[forward('0f85')]
emit('4d8b97c00200004d395308')
skip.append(forward('0f85'))
emit('41c70307000000')
branch('4c8d1d',0x14562200)
emit('4d897b084d895310498b8ab001000049894b1841c70301000000488b4d98')
branch('e9',0x39805DA)
resume=gate_rva+len(gate)
for at in skip: gate[at:at+4]=rel32(resume,gate_rva+at+4)
emit('498d8fc0000000')
branch('e9',0x3980EC4)
payload.extend(gate)

exception, exception_size = struct.unpack_from('<II',image,opt+136)
assert exception+exception_size==meta_rva+meta_size
exc=map_rva(exception,exception_size)
old_rows=list(struct.iter_unpack('<III',image[exc:exc+exception_size]))
existing_gate=next(r for r in old_rows if r[0]==0x1500AC00)
new_rows.append((gate_rva,gate_rva+len(gate),existing_gate[2]))
new_rows.sort()
assert old_rows[-1][1] <= new_rows[0][0]
assert all(x[1] <= y[0] for x,y in zip(new_rows,new_rows[1:]))
append=b''.join(struct.pack('<III',*row) for row in new_rows)
new_meta_size=meta_size+len(append)
new_meta_raw_size=align(new_meta_size,raw_align)
assert meta_rva+new_meta_raw_size<=core_rva
image[meta_raw+meta_size:]=append+bytes(new_meta_raw_size-new_meta_size)
set32(image,meta_header+8,new_meta_size)
set32(image,meta_header+16,new_meta_raw_size)
set32(image,opt+140,exception_size+len(append))

patches=[]
def patch(site,target,old_target=None,jump=False):
    size=7 if jump else 5
    at=map_rva(site,size)
    opcode=b'\xe9' if jump else b'\xe8'
    suffix=b'\x90\x90' if jump else b''
    before=bytes(image[at:at+size])
    if old_target is not None:
        assert before==opcode+rel32(old_target,site+5)+suffix,(hex(site),before.hex())
    after=opcode+rel32(target,site+5)+suffix
    image[at:at+size]=after
    patches.append(dict(site=hex(site),before=before.hex(),after=after.hex(),target=hex(target)))

baseline_manifest=json.loads((root/'runtime/tutorial-inventory-candidate-3652/manifest.json').read_text())
old_grade={row['name']:row['rva'] for row in baseline_manifest['entryBridges']} if 'entryBridges' in baseline_manifest else {}
if not old_grade:
    for value in baseline_manifest.values():
        if isinstance(value,list) and value and isinstance(value[0],dict):
            for row in value:
                if row.get('name') in ('DndTutorialSpawnerGrade3520','DndTutorialSpawnerGradeDirect'):
                    old_grade[row['name']]=row['rva']
patch(0x63DA5CB,exports['DndFixedPreTravel'],0x307FFD0)
patch(0x3980E21,exports['DndFixedFirstFlush'],0x1500A400)
patch(0x3980EB8,exports['DndFixedSecondFlush'],0x1500A447)
patch(0x3980EBD,gate_rva,0x1500AC00,jump=True)
patch(0x666EDA0,exports['DndFixedPortalCopy'],0x1500AB84)
patch(0x666F9CF,exports['DndFixedGradeSet'],old_grade['DndTutorialSpawnerGrade3520'])
patch(0x666DF9D,exports['DndFixedGradeDirectA'],old_grade['DndTutorialSpawnerGradeDirect'])
patch(0x6661073,exports['DndFixedGradeDirectB'],old_grade['DndTutorialSpawnerGradeDirect'])
code_raw=len(image)
code_raw_size=align(len(payload),raw_align)
new_header=headers+40*count
assert not any(image[new_header:new_header+40])
struct.pack_into('<8sIIIIIIHHI',image,new_header,b'.fixdn',len(payload),core_rva,
                 code_raw_size,code_raw,0,0,0,0,0x60000020)
struct.pack_into('<H',image,pe+6,count+1)
set32(image,opt+4,u32(image,opt+4)+code_raw_size)
set32(image,opt+8,u32(image,opt+8)+(new_meta_raw_size-meta_raw_size))
set32(image,opt+56,align(core_rva+len(payload),virtual_align))
image.extend(payload+bytes(code_raw_size-len(payload)))
(output/'DungeonCrawler.exe').write_bytes(image)
(output/'manifest.json').write_text(json.dumps({
    'parentSHA256':parent_sha,'candidateSHA256':hashlib.sha256(image).hexdigest(),
    'preflightReasonOffset':'0x70','commitRejectMaskOffset':'0x74','readyRejectMaskOffset':'0x80','startOwnerMaskOffset':'0x98','fixedLayout':'Bath(0,0) + Stables02(1,0), 2x1, rotation0, grade0',
    'nativeSeamPairRva':'0x652bdb0','portalPlan':'portal-plan.json','nativeFaultExit':'preserve stock failure broadcast and travel arbitration',
    'coreRva':hex(core_rva),'coreBytes':len(payload),'coreSHA256':hashlib.sha256(payload).hexdigest(),
    'patches':patches,'exports':exports,'runtimeFunctions':new_rows,'failureGateHex':gate.hex(),
    'records':{'failure':'0x14562200','layout':'0x14562300','portals':'0x14562400'},
    'gameLaunched':False,'runtimeValidated':False,'rollback':'Restore exact native parent using existing controller.'
},indent=2),encoding='utf-8')





