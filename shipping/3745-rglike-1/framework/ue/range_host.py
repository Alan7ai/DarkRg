"""Keep the unversioned actor instance and its cooked class from one UE build."""
import hashlib
import importlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT.parents[1]/'tools'))
host = importlib.import_module('idle-sleep-3716-map')
BASE = ROOT.parents[1]/'runtime/idle-sleep-3721/map'
OUT = ROOT/'runtime/lower-floor-3744/map'
PROOF = 'range-binding.json'
MANAGER = '36510aa12d2c48d100000001'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def get(toc, chunk):
    return subprocess.check_output([host.RETOC, 'get', toc, chunk])

def actor_fields(payload):
    # The three fields on the placed instance are references to its root.
    # Parse UE's unversioned header, including empty skip fragments.
    cursor = position = 0
    fields = []
    while True:
        word, = struct.unpack_from('<H', payload, position)
        position += 2
        assert not word & 128, 'Unexpected zero mask on range instance'
        cursor += word & 127
        count = word >> 9
        fields.extend(range(cursor, cursor+count))
        cursor += count
        if word & 256:
            break
    assert len(fields) == 3
    assert struct.unpack_from('<6i', payload, position) == (50,50,1,50,0,1)
    assert payload[position+28:-32] == b'BP_DNDIdleSleep\0'
    return fields

def inspect_pair(directory, gameplay, expected):
    # Compare the actual chunks in the two mounted containers. File integrity
    # alone cannot detect an internally valid level paired with a different BP.
    current = host.Package(get(directory/(host.STEM+'.utoc'), host.CHUNK))
    assert current.name(host.FIRST) == host.CLASS
    actor = current.payload(host.FIRST)
    assert actor_fields(actor) == expected['fields'], 'Unversioned range actor schema mismatch'
    assert sha(actor) == expected['actorSHA256']
    assert sha(current.data) == expected['hostSHA256']
    assert sha(get(gameplay, MANAGER)) == expected['managerSHA256'], 'Different range manager'
    assert sha((directory/(host.STEM+'.ucas')).read_bytes()) == expected['mapContainerSHA256']
    assert sha(gameplay.with_suffix('.ucas').read_bytes()) == expected['gameplayContainerSHA256']
    return current

def publish(ue, gameplay, cooked, level, manager):
    with tempfile.TemporaryDirectory(dir=ue.WORK) as temp:
        work = Path(temp)
        files = sorted(f for name in (level,manager) for f in cooked.glob(name+'.*') if f.is_file())
        toc, paths = ue.build_container(work, files, 'IdleSleepDonor')
        donor_key, = [k for k,p in paths.items() if p.endswith('/'+level+'.umap')]
        assert paths[MANAGER].endswith('/'+manager+'.uasset')
        donor = host.Package(get(toc, donor_key))
        _, payloads = host.transplant_payloads(donor)
        manager_bytes = get(toc, MANAGER)
        assert manager_bytes == get(gameplay, MANAGER), 'Repack gameplay from the same cook first'

        # Use the existing placement pipeline, isolated from all previous releases.
        # Its companion check reads the manager from the real 3744 gameplay pack.
        companion = work/'manager'
        companion.mkdir()
        for ext in ('.utoc','.ucas'):
            shutil.copyfile(gameplay.with_suffix(ext), companion/('pakchunk3717-Windows_3_P'+ext))
        host.DONOR = work/'readback'
        host.OUT = work/'map'
        host.main()
        info = json.loads((host.OUT/'verification.json').read_text(encoding='utf-8'))
        expected = dict(fields=actor_fields(payloads[0]), actorSHA256=sha(payloads[0]),
                        mapContainerSHA256=sha((host.OUT/(host.STEM+'.ucas')).read_bytes()),
                        gameplayContainerSHA256=sha(gameplay.with_suffix('.ucas').read_bytes()),
                        managerSHA256=sha(manager_bytes), hostSHA256=info['hostSHA256'])
        current = inspect_pair(host.OUT, gameplay, expected)
        previous = host.Package(get(BASE/(host.STEM+'.utoc'), host.CHUNK))
        assert len(previous.rows)==len(current.rows)==host.FIRST+2
        for i in range(len(current.rows)):
            if i != host.FIRST:
                assert current.payload(i)==previous.payload(i), 'Unexpected change to export '+str(i)
        (host.OUT/PROOF).write_text(json.dumps(expected,indent=2)+'\n',encoding='utf-8')
        print('Range actor field indices, previous and current:',actor_fields(previous.payload(host.FIRST)),expected['fields'])
        OUT.mkdir(exist_ok=True)
        assert OUT.resolve()==OUT
        for source in sorted(host.OUT.iterdir(), key=lambda p:p.name=='checkpoint-hashes.json'):
            if source.is_file():
                source.replace(OUT/source.name)

def verify(gameplay):
    expected=json.loads((OUT/PROOF).read_text(encoding='utf-8'))
    inspect_pair(OUT,gameplay,expected)
    print('3744 range manager and placed instance verified',expected['fields'])
