"""Resolve Health against the game's declared GAS class in our own cooked GE.

UE's generic authoring project supplies the test attribute set but has no
DungeonCrawler module. One import in this locally authored gameplay effect
supplies the owner of both the Health FFieldPath and AttributeOwner. Validate
the exact class names and outers against the target's script-objects table.
No game packages are ever edited by this step.
"""
from pathlib import Path
import hashlib
import json
import re
import shutil
import struct
import subprocess
import tempfile

ASSET = '../../../DungeonCrawler/Content/DNDLocal/LowerFloor/GE_DNDRglFinish3745.uasset'
EDITOR_OWNER = 7985345887037240795
GAME_OWNER = 7477667306553171852
SCRIPT = re.compile(r'^([^\r\n]+):\r?\n\s+global_index:\s+Some\((\d+)\)\r?\n\s+outer_index:\s+(?:Some\((\d+)\)|None)', re.M)


def imports(body):
    offsets = struct.unpack_from('<15I',body)
    assert 60 <= offsets[7] < offsets[8] <= offsets[9] <= len(body)
    return {n:struct.unpack_from('<Q',body,n)[0] for n in range(offsets[7],offsets[8],8)}


def bind(body, metadata):
    objects = {int(n):(name,int(outer or 0)) for name, n, outer in SCRIPT.findall(metadata)}
    for entry, name, owner in [(EDITOR_OWNER, 'AbilitySystemTestAttributeSet', '/Script/GameplayAbilities'),
                               (GAME_OWNER, 'DCAttributeSet','/Script/DungeonCrawler')]:
        actual, parent = objects[entry]
        assert actual == name and objects[parent] == (owner,0), (name, actual, parent)
    assert b'GE_DNDRglFinish3745' in body and b'Health' in body and b'RglFatalDelta' in body
    indexes = imports(body)
    assert GAME_OWNER not in indexes.values()
    slot, = [off for off,v in indexes.items() if v==EDITOR_OWNER]
    changed = body[:slot]+struct.pack('<Q',GAME_OWNER)+body[slot+8:]
    assert imports(changed) == {**indexes, slot:GAME_OWNER}
    return changed, slot


def install(ue, toc, paths):
    key, = [key for key,name in paths.items() if name == ASSET]
    original = toc.parent / 'readback'
    source = original / 'chunks' / key
    data = source.read_bytes()
    registry = ue.ROOT / 'runtime/client/DungeonCrawler/Content/Paks/global.utoc'
    metadata = subprocess.check_output([ue.RETOC,'print-script-objects',registry]).decode('utf8')
    changed, slot = bind(data, metadata)
    with tempfile.TemporaryDirectory(dir=ue.WORK) as d:
        work = Path(d)
        trial = work / toc.name
        raw = work / 'raw'
        shutil.copytree(original,raw)
        (raw/'chunks'/key).write_bytes(changed)
        ue.run('rgl-fatal-pack',[ue.RETOC,'pack-raw',raw,trial])
        ue.run('rgl-fatal-verify',[ue.RETOC,'verify',trial])
        readback = work / 'check'
        ue.run('rgl-fatal-readback',[ue.RETOC,'unpack-raw',trial,readback])
        assert json.loads((readback/'manifest.json').read_text()) == json.loads((original/'manifest.json').read_text())
        files = list((original/'chunks').iterdir())
        assert len(files)==len(list((readback/'chunks').iterdir()))
        for path in files:
            assert (readback/'chunks'/path.name).read_bytes() == (changed if path==source else path.read_bytes()),path
        for ext in ('.ucas','.utoc'):
            trial.with_suffix(ext).replace(toc.with_suffix(ext))
        (readback/'chunks'/key).replace(source)
    assert subprocess.check_output([ue.RETOC, 'get', toc, key]) == changed
    record = dict(asset=ASSET,slot=slot,owner='DCAttributeSet.Health',source=hashlib.sha256(data).hexdigest(),
                  cooked=hashlib.sha256(changed).hexdigest(),unchangedChunks=len(files)-1)
    (ue.WORK/'rgl-fatal-binding.json').write_text(json.dumps(record,indent=2),encoding='utf8')
