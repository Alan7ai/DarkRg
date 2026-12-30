"""Compile the minimum portable client reader already used by the accepted game controller."""
from pathlib import Path
import re, hashlib, json, subprocess
BASE=Path(__file__).resolve().parents[3]
SRC=BASE/'shipping/3745-rglike-1'
OUT=BASE/'out/rglike-player/compiled'
OUT.mkdir(exist_ok=True,parents=True)
def load(f): return f.read_text(encoding='utf-8-sig').splitlines(keepends=True)
def put(name,body):
    assert not re.search(r"(?i)[a-z]:[\\/]users[\\/]|private key|[a-z]:[\\/][^\r\n ]*\\runtime\\",body)
    (OUT/name).write_text('#nullable disable\n'+body,'utf-8')
def take(lines, *spans):
    return ''.join(''.join(lines[lo-1:hi]) for lo,hi in spans)
def get(name):return load(SRC/'runtime'/name)
r=get('TwoModuleSelectedRole3744.cs')
assert 'PublishFull(' in r[497] and 'WithTutorialSnapshotReader3032' in r[493]
code=take(r,(1,11),(64,64),(66,411),(425,438),(461,477),(482,485),(494,497))+'}\n'
code=re.sub(r'const string TutorialClientPath=@"[^"]+";', 'static string TutorialClientPath => GameSession.GamePath;',code)
code=re.sub(r'prefix=@"[^"]+";', 'prefix=GameSession.RunsRoot+Path.DirectorySeparatorChar;',code)
receipt=json.loads((SRC/'qa/deploy/observer-native-receipt.json').read_bytes())
assert hashlib.sha256((SRC/'runtime/TwoModuleSelectedRole3744.cs').read_bytes()).hexdigest()==receipt['observerSHA256']
test=SRC/'qa/deploy/Test-ObserverFingerprints3745.ps1'
proof=json.loads(subprocess.check_output(['pwsh','-NoProfile','-NonInteractive','-File',str(test)]))
if (proof.get('Passed') is not True or proof.get('CheckedPEReads',0)<102 or
        proof.get('LiveGameProcessRead') is not False or proof.get('GameLaunched') is not False):
    raise RuntimeError('Player client and role reader did not pass the complete offline check')
print('Offline client verification:',proof['CheckedPEReads'])
for row in json.loads((Path(__file__).parent/'inputs/portable-profile-hashes.json').read_bytes()):
    assert code.count(row['portable'])==1 and row['development'] not in code
assert receipt['nativeBuild']['client']['sha256'] in code
assert 'GameSession.RunsRoot+' in code and 'TutorialClientPath => GameSession.GamePath;' in code
put('Round.cs',code)
shot=get('TutorialSnapshotReader3035.cs')
assert 'ReadInitialization3044(' in shot[191] and 'ReadSource3053(' in shot[235]
put('Inventory.cs',take(shot,(1,14),(192,210),(236,len(shot))))
put('Item.cs',''.join(get('TutorialItemDecoder3033.cs')))
name=get('RuntimeInputGraphScanner.cs')
assert 'TryReadNativeFName(' in name[1942]
identity=load(BASE/'tools/portable-release-20261111/NativeBridge.cs')
helper=('using System.Globalization;\nusing System.Runtime.InteropServices;\nusing System.Text;\n'
        'internal static class DndRuntimeInputGraphScanner {\n'
        +take(identity,(19,20),(120,137))+take(name,(1943,1984))
        +take(identity,(155,223)).replace('private static bool CheckLocalController','internal static bool CheckLocalController'))
put('Identity.cs',helper)
print('Compiled input sources ready:',len(code),len(helper))
