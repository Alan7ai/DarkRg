"""Prepare only a clean player workspace. No change to test roots or player profiles."""
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parents[3]
BUILD=ROOT/'shipping/3745-rglike-1'
DEV=ROOT/'candidates/3745-rglike-1'
assert BUILD.is_dir() and BUILD.resolve()==BUILD and DEV.resolve()==DEV
def edit(rel,replacements):
    content=(DEV/rel).read_text(encoding='utf-8-sig')
    for k,v in replacements:
        assert content.count(k)==1,k
        content=content.replace(k,v)
    (BUILD/rel).write_bytes(content.encode('utf8'))
edit('framework/native/client_sources.py',[("profile=(ROOT/'runtime/lower-floor-3744/client-profile/Saved/SaveGames').as_posix()",
                                           "profile='../../../../Data/runtime/lower-floor-3744/client-profile/Saved/SaveGames'")])
edit('framework/native/client_build.py',[('    product.write_bytes(final_image)',r'''    # Replace only our five older local diagnostic directory constants.
    # These strings refer to the development installation and are not needed for play.
    # Keep fixed sizes, ownership checks, game data and original game code intact.
    old=(str(PROJECT/'runtime/runs/FirewallStartup-')+'\0').encode('utf-16-le')
    local=('..\\..\\..\\..\\Data\\runtime\\runs\\FirewallStartup-'+'\0').encode('utf-16-le')
    assert len(local)<=len(old) and final_image.count(old)==5
    final_image=final_image.replace(old,local.ljust(len(old),b'\0'))
    assert str(PROJECT).encode('utf-16-le') not in final_image
    product.write_bytes(final_image)''')])
edit('rglike/launch/scope.cjs',[("path.basename(path.dirname(root)), 'candidates'","path.basename(path.dirname(root)), 'shipping'")])
edit('qa/deploy/refresh-observer.cjs',[
    ("const parentRun=path.join(baseline,'candidates','3745','runtime','runs')",
     "const parentRun=path.join(baseline,'candidates','3745-rglike-1','runtime','runs')"),
    ("update(source,code);",
     "code=require('../../../../tools/player3745/build/portable-profile.cjs').portableProfile(code,bytesAt,baseline);\nupdate(source,code);")
])
# Seed the module identity checks from the reviewed test build.
for f in ('runtime/TwoModuleSelectedRole3744.cs','qa/deploy/observer-native-receipt.json'):
    shutil.copy2(DEV/f,BUILD/f)
