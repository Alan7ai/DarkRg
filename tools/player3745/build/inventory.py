"""Build the read-only content list for the player. Never take user-writable files."""
from pathlib import Path
import json,hashlib,sys
BASE=Path(__file__).resolve().parents[3]
SCRATCH=BASE/'out/rglike-player'
OUT=SCRATCH/'game'
client_base=Path(sys.argv[sys.argv.index('--client-root')+1]).resolve(strict=True) if '--client-root' in sys.argv else OUT
prep='--syntax' in sys.argv
rows=[] if prep else json.loads((SCRATCH/'client-inventory.json').read_text('utf-8-sig'))
expected=json.loads((SCRATCH/'world-inventory.json').read_text('utf-8-sig'))
for key,name in [('world','World.bin'),('runtime','node.exe')]:
    p=OUT/'Core'/name
    assert hashlib.sha256(p.read_bytes()).hexdigest()==expected[key]
    rows.append({'path':'Core/'+name,'bytes':p.stat().st_size,'sha256':expected[key]})
assert prep or len(rows)==530
text=['internal static class Content {','internal static readonly (string Name, long Bytes, string Hash, bool Critical)[] Files = {']
for i,row in enumerate(rows):
    n=row['path']
    if not prep:
        base=client_base if n.startswith('Client/') else OUT
        file=(base/n).resolve(strict=True)
        assert not Path(n).is_absolute() and '..' not in Path(n).parts and file.is_relative_to(base) and file.is_file() and file.stat().st_size==row['bytes']
    critical=i>=482 or n.startswith('Core/')
    text.append('('+json.dumps(n)+','+str(row['bytes'])+'L,"'+row['sha256']+'",'+str(critical).lower()+'),')
text+=['};','}']
(SCRATCH/'compiled'/'Content.cs').write_text('\n'.join(text),'utf8')
print('Game catalog:',len(rows),'files')
