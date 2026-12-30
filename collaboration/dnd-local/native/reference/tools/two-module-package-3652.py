"""One default-off tutorial inventory input candidate; no staging or launch.

Uses the existing573 COFF relocator. Adds disjoint RW input, RX code and RO
metadata sections, retaining every old raw offset and all existing relocations.
Only one original business CALL changes; no qualification or exit code changes.
"""
import hashlib
import json
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'runtime/tutorial-inventory-candidate-3006'
PARENT_HASH = 'f9fa01bbaa68d487b5c7d67b70d48677241927dfda39b27c33f92c280efed356'
sha = lambda b: hashlib.sha256(b).hexdigest()
align = lambda n, a: (n+a-1)//a*a


def main():
    native_init = '--native-init' in sys.argv
    native_version=int(sys.argv[sys.argv.index('--native-version')+1]) if '--native-version' in sys.argv else 3044
    assert not native_init or native_version in (3044,3046,3048,3053,3065,3084,3086,3112,3113,3120,3125,3128,3183,3187,3194,3211,3220,3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652)
    snapshot = '--snapshot' in sys.argv or native_init
    contiguous = '--contiguous-image' in sys.argv or native_init
    assert not contiguous or snapshot, 'Contiguous3038 packaging requires the snapshot core'
    version = native_version if native_init else 3038 if contiguous else (3032 if snapshot else 3006)
    output = ROOT / f'runtime/tutorial-inventory-candidate-{version}'
    parent_path = ROOT / 'runtime/client/DungeonCrawler/Binaries/Win64/DungeonCrawler.exe'
    if '--parent' in sys.argv:
        parent_path=(ROOT/sys.argv[sys.argv.index('--parent')+1]).resolve()
        assert parent_path.is_relative_to(ROOT.resolve()), 'Project-local reviewed parent only'
    parent = parent_path.read_bytes()
    assert sha(parent) == PARENT_HASH, 'Restored baseline only'
    image = bytearray(parent)
    pe = struct.unpack_from('<I', image, 60)[0]
    optional = pe+24
    count = struct.unpack_from('<H', image, pe+6)[0]
    table = optional+struct.unpack_from('<H', image, pe+20)[0]
    section_align, file_align = struct.unpack_from('<II', image, optional+32)
    headers = struct.unpack_from('<I', image, optional+60)[0]
    assert count == 13 and table+(count+3)*40 <= headers
    sections = []
    for i in range(count):
        q = table+i*40
        vs, va, size, raw = struct.unpack_from('<IIII', image, q+8)
        sections.append((va, vs, raw, size))

    def offset(rva, size):
        return next(raw+rva-va for va, _, raw, n in sections if va <= rva and rva+size <= va+n)

    folder = ROOT / (f'runtime/tutorial-inventory-input-{native_version}/relocated' if native_init else 'runtime/tutorial-inventory-input-3032/relocated' if snapshot else 'runtime/tutorial-inventory-input-2997/relocated')
    core = json.loads((folder/'manifest.json').read_text())
    parts = {k: (folder/f).read_bytes() for k, f in
             [('Code', 'core.bin'), ('Rdata', 'rdata.bin'), ('Unwind', 'unwind.bin')]}
    for key, value in parts.items():
        assert sha(value) == core[key+'SHA256'] and len(value) == core[key+'Bytes']
    assert core['CodeRva'] == 0x15000000 and core['RdataRva'] == (0x1500b000 if native_version in (3613,3617,3621,3652) else 0x1500a000 if native_version in (3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x15008000) and core['UnwindRva'] == (0x15012000 if native_version in (3613,3617,3621,3652) else 0x15011000 if native_version in (3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x15010000 if native_version==3481 else 0x1500b000 if native_version in (3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x15009000)
    data_rva, data_size = 0x14523000, 0x3f000 if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x1c000 if snapshot else 0xa000
    assert max(va+max(vs, n) for va, vs, _, n in sections) < data_rva
    assert 0x1452c000+704 <= data_rva+data_size < core['CodeRva']
    code = bytearray(parts['Code'])
    bridge_rva = align(core['CodeRva']+len(code), 16)
    code.extend(bytes(bridge_rva-core['CodeRva']-len(code)))
    prefix=b'\x4d\x89\xf9' if native_init and native_version==3046 else b''
    bridge = prefix+b'\x4c\x8d\x05'+struct.pack('<i', -(bridge_rva+len(prefix)+7))
    bridge += b'\xe9'+struct.pack('<i', core['EntryRva']-(bridge_rva+len(bridge)+5))
    code.extend(bridge)
    bridges = []
    if snapshot:
        specifications=[('DndTutorialInitialize3048' if native_init and native_version>=3048 else 'DndTutorialInventoryPawn3032',b'' if native_init and native_version>=3048 else b'\x4c\x89\xea' if native_init else b'\x48\x89\xf2',b'\x4c\x8d\x05'),
                        ('DndTutorialInventoryEscape3032',b'',b'\x4c\x8d\x0d')]
        if native_init:
            specifications += [('DndTutorialBaseCopy3044',b'',b'\x4c\x8d\x05'),
                               ('DndTutorialClassEnum3044',b'\x4c\x89\xea',b'\x4c\x8d\x05'),
                               ('DndTutorialPsCopy3044',b'\x49\x89\xf8',b'\x4c\x8d\x0d')]
        if native_init and native_version in (3183,3187,3194,3211,3220,3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndSwordSelect3350' if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndTutorialMonsterSelect3300' if native_version in (3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndTutorialMonsterClass3183',bytes.fromhex('4989d8'),bytes.fromhex('4c8d0d'))]
        if native_init and native_version in (3194,3211,3220,3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndSwordInit3350' if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndSwordBehaviorReady3296' if native_version in (3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndSwordNativeInit3194',b'',bytes.fromhex('4c8d05'))]
        if native_init and native_version in (3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndSwordAsc3226',b'',bytes.fromhex('4c8d0d'))]
        if native_init and native_version in (3253,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndSwordPhaseApplied3350' if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndSwordPhaseApplied3340' if native_version==3340 else 'DndSwordPhase3320' if native_version==3320 else 'DndSwordController3253',b'',bytes.fromhex('4c8d05'))]
        if native_init and native_version in (3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndSwordGameInfo3372',bytes.fromhex('4889f2'),bytes.fromhex('4c8d05'))]
        if native_init and native_version in (3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndMonsterLateFactory3420',b'',bytes.fromhex('4c8d05'))]
        if native_init and native_version in (3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndMummyBehaviorLoaded3461',b'',bytes.fromhex('4c8d05'))]
        if native_init and native_version in (3520,3542,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndTutorialSpawnerGrade3520',b'',bytes.fromhex('4c8d0d'))]
        if native_init and native_version in (3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndTutorialSpawnerGradeDirect', b'', bytes.fromhex('4c8d0d'))]
        if native_version in (3590,3591):
            specifications += [('DndMonsterSoundRegistration3590', bytes.fromhex('4989f9'), bytes.fromhex('4c8d05'))]
        if native_version == 3591:
            specifications += [('DndMonsterHitSwitch3590', bytes.fromhex('4889f94989e8'), bytes.fromhex('4c8d0d'))]
        if native_version in (3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndHitBloodDirect3592', bytes.fromhex('4c8b4c2458'), bytes.fromhex('4c8d05'))]
        if native_version in (3593,3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndHitBloodSwitch3593', b'', bytes.fromhex('488d05'))]
        if native_version in (3595,3596,3611,3612,3613,3617,3621,3652):
            specifications += [('DndHitPlayback3595', b'', bytes.fromhex('488d15')),
                               ('DndHitProviders3595', b'', bytes.fromhex('4c8d05'))]
        if native_version in (3596,3611,3612,3613,3617,3621,3652):
            resolver = 'DndHitResolve3611' if native_version in (3611,3612,3613,3617,3621,3652) else 'DndHitResolve3596'
            specifications += [(resolver, bytes.fromhex('4c89f24989e9') if native_version in (3611,3612,3613,3617,3621,3652) else bytes.fromhex('4c89f2'), bytes.fromhex('488d05') if native_version in (3611,3612,3613,3617,3621,3652) else bytes.fromhex('4c8d0d')),
                               ('DndHitPost3596', b'', bytes.fromhex('488d05'))]
        if native_version == 3621:
            specifications += [('DndSoundDelegateCleanup3621', b'', bytes.fromhex('488d15'))]
        for name, prefix, register in specifications:
            rva = align(core['CodeRva']+len(code),16)
            code.extend(bytes(rva-core['CodeRva']-len(code)))
            entry = next(row['rva'] for row in core['Functions'] if row['name']==name)
            stub = prefix+register+struct.pack('<i',-(rva+len(prefix)+7))
            stub += b'\xe9'+struct.pack('<i',entry-(rva+len(stub)+5))
            code.extend(stub)
            bridges.append(dict(name=name,rva=rva,hex=stub.hex(),length=len(stub)))
    assert core['CodeRva']+len(code) < core['RdataRva']
    ro = bytearray(parts['Rdata'])
    assert len(ro) <= core['UnwindRva']-core['RdataRva']
    ro.extend(bytes(core['UnwindRva']-core['RdataRva']-len(ro)))
    ro.extend(parts['Unwind'])
    ro.extend(bytes((-len(ro)) % 4))
    leaf_rva = core['RdataRva']+len(ro)
    ro.extend(b'\x01\0\0\0')
    old_exc, old_size = struct.unpack_from('<II', image, optional+136)
    old_rows = parent[offset(old_exc, old_size):offset(old_exc, old_size)+old_size]
    assert old_size % 12 == 0
    old_functions = list(struct.iter_unpack('<III', old_rows))
    assert all(a[0] <= b[0] for a, b in zip(old_functions, old_functions[1:]))
    functions = [tuple(row) for row in core['RuntimeFunctions']]+[(bridge_rva, bridge_rva+len(bridge), leaf_rva)]
    functions += [(row['rva'],row['rva']+row['length'],leaf_rva) for row in bridges]
    functions.sort()
    assert max(row[1] for row in old_functions) < functions[0][0]
    assert all(a[1] <= b[0] for a, b in zip(functions, functions[1:]))
    ro.extend(bytes((-len(ro)) % 16))
    exception_rva = core['RdataRva']+len(ro)
    ro.extend(old_rows)
    ro.extend(b''.join(struct.pack('<III', *row) for row in functions))
    before = bytes.fromhex('e8f7c4c3ff')
    site, at = 0x6a5b234, offset(0x6a5b234, 5)
    assert image[at:at+5] == before
    after = b'\xe8'+struct.pack('<i', bridge_rva-(site+5))
    image[at:at+5] = after
    extra_patches = []
    if snapshot:
        if native_init and native_version>=3048:
            slot=0xbf14e98;at2=offset(slot,8);original2=struct.pack('<Q',0x146805e30)
            assert image[at2:at2+8]==original2
            replacement2=struct.pack('<Q',0x140000000+bridges[0]['rva'])
            image[at2:at2+8]=replacement2
            extra_patches.append(dict(rva=slot,before=original2.hex(),after=replacement2.hex(),originalDir64RelocationRetained=True))
        else:
            site2=0x68068fa;at2=offset(site2,5);before2=bytes.fromhex('e8c1c48aff')
            assert image[at2:at2+5]==before2
            after2=b'\xe8'+struct.pack('<i',bridges[0]['rva']-(site2+5))
            image[at2:at2+5]=after2
            extra_patches.append(dict(rva=site2,before=before2.hex(),after=after2.hex()))
        slot=0xbfcec78;at3=offset(slot,8);original=struct.pack('<Q',0x1466aa000)
        assert image[at3:at3+8]==original
        replacement=struct.pack('<Q',0x140000000+bridges[1]['rva'])
        # Reuse the original DIR64 relocation at this same vtable pointer.
        rr,rn=struct.unpack_from('<II',parent,optional+152);pos=offset(rr,rn);end=pos+rn;found=False
        while pos<end:
            page,size=struct.unpack_from('<II',parent,pos);assert size>=8 and size%2==0
            if page==(slot&~4095):
                found=any(v>>12==10 and page+(v&4095)==slot for (v,) in struct.iter_unpack('<H',parent[pos+8:pos+size]))
            pos+=size
        assert found and pos==end
        if native_init and native_version>=3048:
            pos=offset(rr,rn);found2=False
            while pos<end:
                page,size=struct.unpack_from('<II',parent,pos)
                found2=found2 or any(v>>12==10 and page+(v&4095)==0xbf14e98 for (v,) in struct.iter_unpack('<H',parent[pos+8:pos+size]))
                pos+=size
            assert found2 and pos==end

        image[at3:at3+8]=replacement
        extra_patches.append(dict(rva=slot,before=original.hex(),after=replacement.hex(),originalDir64RelocationRetained=True))
    if native_init:
        for name, site, target in [('DndTutorialBaseCopy3044',0x6805e50,0x64ecb10),
                                   ('DndTutorialClassEnum3044',0x6805fda,0x63e88f0),
                                   ('DndTutorialPsCopy3044',0x6843ad8,0x6a91500)]:
            at=offset(site,5);before=b'\xe8'+struct.pack('<i',target-site-5)
            assert image[at:at+5]==before
            selected_bridge=next(row for row in bridges if row['name']==name)
            after=b'\xe8'+struct.pack('<i',selected_bridge['rva']-site-5)
            image[at:at+5]=after
            extra_patches.append(dict(rva=site,before=before.hex(),after=after.hex(),originalTarget=target))
        if native_version in (3183,3187,3194,3211,3220,3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            monster_site=0x6671962
            monster_at=offset(monster_site,5)
            monster_before=b'\xe8'+struct.pack('<i',0x66a8d50-monster_site-5)
            assert image[monster_at:monster_at+5]==monster_before
            monster_bridge=next(row for row in bridges if row['name']==('DndSwordSelect3350' if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndTutorialMonsterSelect3300' if native_version in (3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndTutorialMonsterClass3183'))
            monster_after=b'\xe8'+struct.pack('<i',monster_bridge['rva']-monster_site-5)
            image[monster_at:monster_at+5]=monster_after
            extra_patches.append(dict(rva=monster_site,before=monster_before.hex(),after=monster_after.hex(),originalTarget=0x66a8d50))
        if native_version in (3194,3211,3220,3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            init_site=0x6671d61;init_target=0x67ae280
            init_at=offset(init_site,5)
            init_before=b'\xe8'+struct.pack('<i',init_target-init_site-5)
            assert image[init_at:init_at+5]==init_before
            init_bridge=next(row for row in bridges if row['name']==('DndSwordInit3350' if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndSwordBehaviorReady3296' if native_version in (3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndSwordNativeInit3194'))
            init_after=b'\xe8'+struct.pack('<i',init_bridge['rva']-init_site-5)
            image[init_at:init_at+5]=init_after
            extra_patches.append(dict(rva=init_site,before=init_before.hex(),after=init_after.hex(),originalTarget=init_target))
        if native_version in (3226,3246,3253,3296,3300,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            site=0x67a8061
            target=0x65b9460
            at=offset(site,5)
            before=b'\xe8'+struct.pack('<i',target-site-5)
            assert image[at:at+5]==before
            asc_bridge=next(row for row in bridges if row['name']=='DndSwordAsc3226')
            after=b'\xe8'+struct.pack('<i',asc_bridge['rva']-site-5)
            image[at:at+5]=after
            extra_patches.append(dict(rva=site,before=before.hex(),after=after.hex(),originalTarget=target))
        if native_version in (3253,3320,3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            controller_site=0x668eb46 if native_version in (3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x6671f49
            controller_target=0x66821c0 if native_version in (3340,3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 0x6669850
            controller_at=offset(controller_site,5)
            controller_before=b'\xe8'+struct.pack('<i',controller_target-controller_site-5)
            assert image[controller_at:controller_at+5]==controller_before
            controller_bridge=next(row for row in bridges if row['name']==('DndSwordPhaseApplied3350' if native_version in (3350,3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652) else 'DndSwordPhaseApplied3340' if native_version==3340 else 'DndSwordPhase3320' if native_version==3320 else 'DndSwordController3253'))
            controller_after=b'\xe8'+struct.pack('<i',controller_bridge['rva']-controller_site-5)
            image[controller_at:controller_at+5]=controller_after
            extra_patches.append(dict(rva=controller_site,before=controller_before.hex(),after=controller_after.hex(),originalTarget=controller_target))
        if native_version in (3372,3385,3397,3408,3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            context_site=0x646a1fa;context_target=0x68e3c10
            context_offset=offset(context_site,5)
            context_before=b'\xe8'+struct.pack('<i',context_target-(context_site+5))
            assert bytes(image[context_offset:context_offset+5])==context_before
            context_bridge=next(row for row in bridges if row['name']=='DndSwordGameInfo3372')
            context_after=b'\xe8'+struct.pack('<i',context_bridge['rva']-(context_site+5))
            image[context_offset:context_offset+5]=context_after
            extra_patches.append(dict(rva=context_site,originalTarget=context_target,before=context_before.hex(),after=context_after.hex()))
        if native_version in (3420,3425,3432,3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            late_site=0x6671f49;late_target=0x6669850
            late_at=offset(late_site,5)
            late_before=b'\xe8'+struct.pack('<i',late_target-late_site-5)
            assert bytes(image[late_at:late_at+5])==late_before
            late_bridge=next(row for row in bridges if row['name']=='DndMonsterLateFactory3420')
            late_after=b'\xe8'+struct.pack('<i',late_bridge['rva']-late_site-5)
            image[late_at:late_at+5]=late_after
            extra_patches.append(dict(rva=late_site,originalTarget=late_target,before=late_before.hex(),after=late_after.hex()))
        if native_version in (3461,3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            async_site=0x67940b4;async_target=0x678ad10
            async_at=offset(async_site,5)
            async_before=b'\xe9'+struct.pack('<i',async_target-async_site-5)
            assert bytes(image[async_at:async_at+5])==async_before
            async_bridge=next(row for row in bridges if row['name']=='DndMummyBehaviorLoaded3461')
            async_after=b'\xe9'+struct.pack('<i',async_bridge['rva']-async_site-5)
            image[async_at:async_at+5]=async_after
            extra_patches.append(dict(rva=async_site,originalTarget=async_target,instruction='JMP',before=async_before.hex(),after=async_after.hex()))
        if native_version in (3466,3473,3477,3479,3481,3497,3520,3542,3549,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            safe_site=0x67955cc;safe_target=0x678ad10
            safe_at=offset(safe_site,5)
            safe_before=b'\xe8'+struct.pack('<i',safe_target-safe_site-5)
            assert bytes(image[safe_at:safe_at+5])==safe_before
            safe_bridge=next(row for row in bridges if row['name']=='DndMummyBehaviorLoaded3461')
            safe_after=b'\xe8'+struct.pack('<i',safe_bridge['rva']-safe_site-5)
            image[safe_at:safe_at+5]=safe_after
            extra_patches.append(dict(rva=safe_site,originalTarget=safe_target,instruction='CALL',before=safe_before.hex(),after=safe_after.hex()))
        if native_version in (3520,3542,3582,3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            grade_site=0x666f9cf;grade_target=0x666ff30
            grade_at=offset(grade_site,5)
            grade_before=b'\xe8'+struct.pack('<i',grade_target-grade_site-5)
            assert bytes(image[grade_at:grade_at+5])==grade_before
            grade_bridge=next(row for row in bridges if row['name']=='DndTutorialSpawnerGrade3520')
            grade_after=b'\xe8'+struct.pack('<i',grade_bridge['rva']-grade_site-5)
            image[grade_at:grade_at+5]=grade_after
            extra_patches.append(dict(rva=grade_site,originalTarget=grade_target,instruction='CALL',before=grade_before.hex(),after=grade_after.hex()))
        if native_version in (3585,3587,3590,3591,3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            direct_bridge = next(row for row in bridges if row['name'] == 'DndTutorialSpawnerGradeDirect')
            selector = 0x69cdb10
            for site in (0x666df9d, 0x6661073):
                at = offset(site, 5)
                before = b'\xe8' + struct.pack('<i', selector - site - 5)
                assert bytes(image[at:at+5]) == before
                after = b'\xe8' + struct.pack('<i', direct_bridge['rva'] - site - 5)
                image[at:at+5] = after
                extra_patches.append(dict(rva=site, originalTarget=selector, instruction='CALL', before=before.hex(), after=after.hex()))
        if native_version in (3590,3591):
            sound_bridge = next(row for row in bridges if row['name'] == 'DndMonsterSoundRegistration3590')
            sound_site, sound_target = 0x678ba1a, 0x63e31d0
            sound_at = offset(sound_site, 5)
            sound_before = b'\xe8' + struct.pack('<i', sound_target - sound_site - 5)
            assert bytes(image[sound_at:sound_at+5]) == sound_before
            sound_after = b'\xe8' + struct.pack('<i', sound_bridge['rva'] - sound_site - 5)
            image[sound_at:sound_at+5] = sound_after
            extra_patches.append(dict(rva=sound_site, originalTarget=sound_target, instruction='CALL', before=sound_before.hex(), after=sound_after.hex()))
        if native_version == 3591:
            hit_bridge = next(row for row in bridges if row['name'] == 'DndMonsterHitSwitch3590')
            for hit_site, original in ((0x63e9177, '488bcf41ffd0'), (0x63e9227, '488bcfff9060060000')):
                hit_before = bytes.fromhex(original)
                hit_at = offset(hit_site, len(hit_before))
                assert bytes(image[hit_at:hit_at+len(hit_before)]) == hit_before, (hex(hit_site), bytes(image[hit_at:hit_at+len(hit_before)]).hex())
                hit_after = b'\xe8' + struct.pack('<i', hit_bridge['rva'] - hit_site - 5) + b'\x90' * (len(hit_before)-5)
                image[hit_at:hit_at+len(hit_before)] = hit_after
                extra_patches.append(dict(rva=hit_site, instruction='CALL', before=hit_before.hex(), after=hit_after.hex()))

        if native_version in (3592,3593,3595,3596,3611,3612,3613,3617,3621,3652):
            blood_bridge = next(row for row in bridges if row['name'] == 'DndHitBloodDirect3592')
            blood_site, blood_target = 0x6404fad, 0x63e8e90
            blood_at = offset(blood_site, 5)
            blood_before = bytes([0xe8]) + struct.pack('<i', blood_target - blood_site - 5)
            assert bytes(image[blood_at:blood_at+5]) == blood_before
            blood_after = bytes([0xe8]) + struct.pack('<i', blood_bridge['rva'] - blood_site - 5)
            image[blood_at:blood_at+5] = blood_after
            extra_patches.append(dict(rva=blood_site, originalTarget=blood_target, instruction='CALL', before=blood_before.hex(), after=blood_after.hex()))
        if native_version in (3593,3595,3596,3611,3612,3613,3617,3621,3652):
            switch_bridge = next(row for row in bridges if row['name'] == 'DndHitBloodSwitch3593')
            switch_site, switch_target = 0x6404fce, 0x63e90f0
            switch_at = offset(switch_site, 5)
            switch_before = bytes([0xe8]) + struct.pack('<i', switch_target - switch_site - 5)
            assert bytes(image[switch_at:switch_at+5]) == switch_before
            switch_after = bytes([0xe8]) + struct.pack('<i', switch_bridge['rva'] - switch_site - 5)
            image[switch_at:switch_at+5] = switch_after
            extra_patches.append(dict(rva=switch_site, originalTarget=switch_target, instruction='CALL', before=switch_before.hex(), after=switch_after.hex()))
        if native_version in (3595,3596,3611,3612,3613,3617,3621,3652):
            for name, audio_site, audio_target in (('DndHitPlayback3595', 0x63e9115, 0x63e0f70),
                                                   ('DndHitProviders3595', 0x63e912e, 0x63e1240)):
                audio_bridge = next(row for row in bridges if row['name'] == name)
                audio_at = offset(audio_site, 5)
                audio_before = bytes([0xe8]) + struct.pack('<i', audio_target - audio_site - 5)
                assert bytes(image[audio_at:audio_at+5]) == audio_before
                audio_after = bytes([0xe8]) + struct.pack('<i', audio_bridge['rva'] - audio_site - 5)
                image[audio_at:audio_at+5] = audio_after
                extra_patches.append(dict(rva=audio_site, originalTarget=audio_target, instruction='CALL', before=audio_before.hex(), after=audio_after.hex()))
        if native_version in (3596,3611,3612,3613,3617,3621,3652):
            for name, trace_site, trace_expected in ((resolver, 0x63e915f, '498bd6ff5030'),
                                                     ('DndHitPost3596', 0x63e919b, 'ff9040060000'),
                                                     ('DndHitPost3596', 0x63e924e, 'ff9040060000')):
                trace_bridge = next(row for row in bridges if row['name'] == name)
                trace_before = bytes.fromhex(trace_expected)
                trace_at = offset(trace_site, len(trace_before))
                assert bytes(image[trace_at:trace_at+len(trace_before)]) == trace_before, hex(trace_site)
                trace_after = bytes([0xe8]) + struct.pack('<i', trace_bridge['rva'] - trace_site - 5) + bytes([0x90])
                image[trace_at:trace_at+len(trace_before)] = trace_after
                extra_patches.append(dict(rva=trace_site, instruction='CALL', before=trace_before.hex(), after=trace_after.hex()))
        if native_version == 3621:
            cleanup_bridge = next(row for row in bridges if row['name'] == 'DndSoundDelegateCleanup3621')
            cleanup_site, cleanup_target = 0x678c5d3, 0x6211900
            cleanup_at = offset(cleanup_site, 5)
            cleanup_before = bytes([0xe8]) + struct.pack('<i', cleanup_target - cleanup_site - 5)
            assert bytes(image[cleanup_at:cleanup_at+5]) == cleanup_before
            cleanup_after = bytes([0xe8]) + struct.pack('<i', cleanup_bridge['rva'] - cleanup_site - 5)
            image[cleanup_at:cleanup_at+5] = cleanup_after
            extra_patches.append(dict(rva=cleanup_site, originalTarget=cleanup_target, instruction='CALL', before=cleanup_before.hex(), after=cleanup_after.hex()))
        # Preserve the main input CALL manifest fields after the local loop.
        site,at=0x6a5b234,offset(0x6a5b234,5)
        before=bytes.fromhex('e8f7c4c3ff');after=b'\xe8'+struct.pack('<i',bridge_rva-site-5)
    added = []
    for name, rva, payload, flags in [
        (b'.dnin', data_rva, bytes(data_size), 0xc0000040),
        (b'.dnic', core['CodeRva'], code, 0x60000020),
        (b'.dnim', core['RdataRva'], ro, 0x40000040)]:
        raw = align(len(image), file_align)
        image.extend(bytes(raw-len(image)))
        size = align(len(payload), file_align)
        image.extend(payload)
        image.extend(bytes(size-len(payload)))
        q = table+(count+len(added))*40
        image[q:q+40] = struct.pack('<8sIIIIIIHHI', name.ljust(8,b'\0'),len(payload),rva,size,raw,0,0,0,0,flags)
        added.append(dict(name=name.decode(),rva=rva,virtualSize=len(payload),raw=raw,rawSize=size,flags=flags))
    packaging_changes = []
    if contiguous:
        # Windows SEC_IMAGE rejects gaps between aligned virtual sections.
        # Fill only virtual zero padding; never move raw payloads or create RWX.
        for i in range(count+2):
            q = table+i*40
            vs, va = struct.unpack_from('<II', image, q+8)
            next_va = struct.unpack_from('<I', image, q+52)[0]
            if align(va+vs, section_align) < next_va:
                packaging_changes.append(dict(offset=q+8,before=vs,after=next_va-va))
                struct.pack_into('<I', image, q+8, next_va-va)
        for row in added:
            q = next(table+i*40 for i in range(count,count+3) if struct.unpack_from('<I',image,table+i*40+12)[0]==row['rva'])
            row['virtualSize'] = struct.unpack_from('<I',image,q+8)[0]
    struct.pack_into('<H', image, pe+6, count+3)
    struct.pack_into('<I', image, optional+56, align(core['RdataRva']+len(ro), section_align))
    struct.pack_into('<I', image, optional+64, 0)
    struct.pack_into('<II', image, optional+136, exception_rva, old_size+12*len(functions))
    struct.pack_into('<I', image, optional+4, struct.unpack_from('<I',parent,optional+4)[0]+added[1]['rawSize'])
    struct.pack_into('<I', image, optional+8, struct.unpack_from('<I',parent,optional+8)[0]+added[0]['rawSize']+added[2]['rawSize'])
    # Check old bytes except precisely enumerated headers and the one CALL.
    normalized = bytearray(image[:len(parent)])
    normalized[at:at+5] = before
    for patch in extra_patches:
        q=offset(patch['rva'],len(bytes.fromhex(patch['before'])))
        normalized[q:q+len(bytes.fromhex(patch['before']))]=bytes.fromhex(patch['before'])
    normalized[pe+6:pe+8] = parent[pe+6:pe+8]
    for q, n in [(optional+4,8),(optional+56,4),(optional+64,4),(optional+136,8),(table+count*40,120)]:
        normalized[q:q+n] = parent[q:q+n]
    for change in packaging_changes:
        if change['offset'] < table+count*40:
            struct.pack_into('<I',normalized,change['offset'],change['before'])
    assert normalized == parent, 'Unexpected old-byte change'
    if '--verify-existing' in sys.argv:
        assert (output/'DungeonCrawler.exe').read_bytes()==image, 'Existing candidate differs from reproducible packaging'
        print(json.dumps(dict(version=version,reproducibleImageSHA256=sha(image),gameExecuted=False)))
        return
    output.mkdir(exist_ok=False)
    candidate = output/'DungeonCrawler.exe'
    candidate.write_bytes(image)
    manifest = dict(version=version,coreVersion=native_version if native_init else 3032 if snapshot else 2997,packagingChanges=packaging_changes,parent=str(parent_path),parentSHA256=PARENT_HASH,
        candidate=str(candidate),patchedSHA256=sha(image),sections=added,
        callSite=hex(site),beforeHex=before.hex(),afterHex=after.hex(),bridgeRva=bridge_rva,
        bridgeHex=bridge.hex(),recordRva=0x1452c000,loadoutRva=data_rva,
        snapshotRva=0x1452d000 if snapshot else None,extraPatches=extra_patches,extraBridges=bridges,
        oldRawOffsetsPreserved=True,oldBytesOutsideEnumeratedChangesPreserved=True,
        oldRuntimeFunctionsPreserved=True,allInputBytesInitiallyZero=True,
        state='default_off_not_staged_not_executed',
        restore='Only stage through a hash-checked idle replacement; restore the pinned parent after the owned process exits.')
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2))
    print(json.dumps(dict(candidate=str(candidate),sha256=manifest['patchedSHA256'],defaultEnabled=False,gameExecuted=False)))


if __name__ == '__main__':
    main()







