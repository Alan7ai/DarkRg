"""Save the previous signed-off development inputs, then apply just the shared game changes."""
import json,hashlib,shutil,sys,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
DEV=ROOT/'candidates/3745-rglike-1'
TMP=ROOT/'out/rglike-player'
SRC=TMP/'work'
E=DEV/'runtime/lower-floor-3744'
target=DEV/'rglike/logs/rollback-dcf8200a'
def digest(f):
    with f.open('rb') as h:return hashlib.file_digest(h,'sha256').hexdigest()
def load(f):return json.loads(f.read_text(encoding='utf-8-sig'))
archive=load(DEV/'rglike/logs/release-20261229-tier-market.json')['archive']
assert target.resolve()==target and DEV.resolve()==DEV
assert load(TMP/'development-original-check.log')['preflightPassed'] is True
state=load(DEV/'runtime/firewall-test-state.json')
assert 'game_stopped' in state['State'] and state.get('Detail',{}).get('GameRunning') is not True
for k,sha in archive.items(): assert digest(E/k)==sha,k
files={r['path']:r['sha256'] for r in load(E/'launcher-hashes.json')['files']}
assert len(files)==2902
for r in load(E/'deployment-hashes.json'): assert files[r['path']]==r['sha256']
changes={}
for source,names in {
 'reward':'core/plan.cjs core/plan.test.cjs gear_pool/offers.cjs gear_pool/offers.test.cjs ue_gear/prepare.cjs ue_gear/prepare.test.cjs',
 'stones-data':'shop/catalog-buy.cjs shop/catalog-pricing.md shop/catalog.cjs shop/catalog.test.cjs shop/offer_rows.cjs shop/offer_rows.test.cjs shop/stock_zen.py shop/verify-stock.ps1',
 'stones-runtime':'launch/proof.cjs shop/shelf_test.py ue_gear/BoothPolicy3745.hpp ue_gear/test_mailbox.cpp tests/merchant_session/test.cpp tests/merchant_session/verify.cjs tests/standalone_world/merchant.py'
}.items():
    for s in names.split():
        n='rglike/'+s
        path=SRC/source/n
        assert path.is_file() and path.resolve()==path
        assert (DEV/n).is_file() and digest(path)!=digest(DEV/n),n
        changes[n]=path
assert len(changes)==21
prev=load(DEV/'rglike/logs/rollback-f705e179/rollback.json')
for name in set(prev['files'])|set(prev['added'])|set(changes):
    if (DEV/name).is_file(): files.setdefault(name,None)
for f in [*(DEV/'research/lower-floor-3744/Content/DNDLocal').rglob('*.uasset'),*(E/'native').glob('*'),*(E/'gameplay').glob('*'),DEV/'qa/deploy/observer-native-receipt.json',E/'launcher-hashes.json',E/'deployment-hashes.json']:
    if f.is_file():files.setdefault(f.relative_to(DEV).as_posix(),None)
for n,s in files.items():
    assert (DEV/n).resolve()==DEV/n and DEV in (DEV/n).parents and not any(c in n.lower() for c in ('client-profile/','role-backup','/runs/','backend/data/','.sqlite','rglike/logs/','/saves/'))
    d=digest(DEV/n);assert s is None or d==s,n
    files[n]=d
print('Verified all original inputs',len(files),flush=True)
result={'before':archive['launcher-hashes.json'],'files':files,'added':[]}
if not (target/'rollback.json').is_file():
    target.mkdir(parents=True,exist_ok=True)
    for k,s in sorted(files.items()):
        dst=target/k
        assert dst.resolve()==dst
        dst.parent.mkdir(parents=True,exist_ok=True)
        if not dst.exists():shutil.copy2(DEV/k,dst)
        assert digest(dst)==s,k
    (target/'rollback.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
else:
    assert load(target/'rollback.json')==result
    assert all(digest(target/n)==s for n,s in files.items())
print('Saved previous program:',len(files),'files',flush=True)
if '--apply' in sys.argv:
    for k,path in changes.items():
        assert digest(DEV/k)==files[k],k
        assert digest(target/k)==files[k],k
    for k,path in changes.items():
        to=DEV/k
        tmp=to.with_name(to.name+'.rgl-temp')
        assert not tmp.exists()
        shutil.copyfile(path,tmp)
        assert digest(tmp)==digest(path)
        tmp.replace(to)
    (TMP/'candidate-changes.json').write_text(json.dumps({k:digest(path) for k,path in changes.items()},indent=2),'utf8')
    print('Applied',len(changes),'shared inputs')
