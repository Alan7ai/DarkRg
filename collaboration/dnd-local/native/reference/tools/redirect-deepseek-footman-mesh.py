"""Rebind only the ordinary Footman blueprint's existing mesh import."""
import hashlib
import struct

BASELINE_SHA = 'f04e043142ea0eff55c9c4441b0e9a33fa80183bd02d9b2977d46f79d6b315ad'
ORIGINAL = b'/Game/DungeonCrawler/Characters/Monster/Skeleton/SkeletonFootman/Meshes/SK_SkeletonFootman'


def redirect(blueprint, cooked_name, cooked_name_hash, mesh_export_hash):
    """Accept a verified cooked SkeletalMesh package name and public export hash."""
    if hashlib.sha256(blueprint).hexdigest() != BASELINE_SHA:
        raise ValueError('Unexpected ordinary Footman blueprint')
    if not cooked_name.startswith(b'/Game/') or not cooked_name.isascii() or len(cooked_name) >= 32768:
        raise ValueError('Invalid cooked asset path')
    if len(cooked_name_hash) != 8 or not 0 < mesh_export_hash < 2**64:
        raise ValueError('Expected cooked package and public export hashes')
    header = struct.unpack_from('<I',blueprint,4)[0]
    batch = struct.unpack_from('<I',blueprint,48)[0]
    count,size,_ = struct.unpack_from('<IIQ',blueprint,batch)
    lengths = batch+16+8*count
    words = struct.unpack_from(f'>{count}H',blueprint,lengths)
    assert not any(word&0x8000 for word in words) and sum(words)==size
    start = lengths+2*count+sum(words[:4])
    assert blueprint[start:start+words[4]]==ORIGINAL
    updated=bytearray(blueprint[:start]+cooked_name+blueprint[start+words[4]:])
    delta=len(cooked_name)-words[4]
    struct.pack_into('<I',updated,4,header+delta)
    struct.pack_into('<I',updated,batch+4,size+delta)
    updated[batch+16+4*8:batch+16+5*8]=cooked_name_hash
    struct.pack_into('>H',updated,lengths+8,len(cooked_name))
    assert struct.unpack_from('<Q',updated,3632+114*8)[0]==0x8000000400000037
    struct.pack_into('<Q',updated,3152+55*8,mesh_export_hash)
    assert updated[header+delta:]==blueprint[header:]
    return bytes(updated)
