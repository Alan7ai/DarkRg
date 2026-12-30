"""Compile the project's offline gameplay translation units.

Only C++ sources and relocatable objects are generated. Do not overwrite any
previous version, construct a launcher, or change any executable here.
"""
import actor_source
import ruins_source
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[2]
HERE=Path(__file__).resolve().parent
OUT=ROOT/'research/lower-floor-3744/Saved/Native'
SOURCE=OUT/'source'
ZIG=ROOT/'tools/portable/zig-x86_64-windows-0.14.1/zig.exe'
FLAGS=['c++','-target','x86_64-windows-gnu','-std=c++17','-O2','-ffreestanding','-fno-builtin',
       '-fno-exceptions','-fno-rtti','-fno-stack-protector','-mno-stack-arg-probe','-c']
def read(name,pin):
    data=(ROOT/name).read_bytes()
    assert hashlib.sha256(data).hexdigest().upper()==pin,name
    return data.decode('utf-8-sig').replace('\r\n','\n')
def once(text,before,after):
    if text.count(before)!=1:
        raise RuntimeError('Unexpected source boundary '+before[:45])
    return text.replace(before,after)
def section(text,first,last,body):
    a=text.index(first)
    b=text.index(last,a)
    return text[:a]+body+text[b:]

def room_source():
    s=read('research/lower-floor-3740/native_courier_box.cpp','AA4ACA218534413D9693A841CB74DD372E3F5E54CB58E1A852C590515663117D')
    s='''#include "VisitSelection.hpp"
namespace {
dnd::native::CourierHost roomHost{};
dnd::native::Visits ownership{};
bool registering{};
}
extern "C" bool DungeonBindCourier3744(dnd::native::CourierHost host) {
    if(registering || !host.permit || !host.weakKey) return false;
    if(roomHost.permit) return roomHost.permit==host.permit && roomHost.weakKey==host.weakKey;
    roomHost=host;
    return true;
}
''' + s
    s=once(s,'Address AcquireCourierBox(Address image, Address playerInventory) {',
             'Address AcquireCourierBox(Address image, Address playerInventory, Address player, Address courier, unsigned visit) {')
    s=section(s,'    if (const auto existing = find','    const auto boxes =','''    using namespace dnd::native;
    if (!roomHost.permit || !roomHost.weakKey || registering) return 0;
    struct Scope { Scope(){registering=true;} ~Scope(){registering=false;} } guard;
    VisitPermit permit{};
    if (!roomHost.permit(player,playerInventory,courier,visit,&permit) || permit.visit!=visit ||
        permit.playerKey!=roomHost.weakKey(player) || permit.inventoryKey!=roomHost.weakKey(playerInventory) ||
        permit.courierKey!=roomHost.weakKey(courier) || !ownership.enter(permit)) return 0;
    const auto active = find(playerInventory, ExpressmanInventory);
    dnd::native::RegisteredBoxes visits{ownership.wanted()};
''')
    s=section(s,'    Address inactive = 0;','    if (inactive) {','''    for (int index=0; index<count; ++index) {
        const auto box=Read<Address>(boxes,index*sizeof(Address));
        if (!IsCourierBox(image,box,playerInventory)) continue;
        const auto id=Read<std::uint8_t>(box,BoxInventoryId);
        if ((id!=InactiveInventory && id!=ExpressmanInventory) ||
            (id==ExpressmanInventory && box!=active) || !visits.observe(box,roomHost.weakKey(box))) return 0;
    }
    const auto choice=visits.select(active);
    if (choice.action==BoxAction::Reject) return 0;
    if (choice.action==BoxAction::AlreadyActive) return choice.box;
    const Address inactive=choice.box;
''')
    s=once(s,'    return find(playerInventory, ExpressmanInventory) == box ? box : 0;', '''    if (find(playerInventory, ExpressmanInventory)!=box) return 0;
    if (!ownership.created(roomHost.weakKey(box))) {
        *reinterpret_cast<std::uint8_t*>(box + BoxInventoryId) = InactiveInventory;
        return 0;
    }
    return box;''')
    s=once(s,'Address courier, Address page) {','Address courier, Address page, unsigned visit) {')
    s=once(s,'AcquireCourierBox(image, playerInventory);','AcquireCourierBox(image,playerInventory,player,courier,visit);')
    s=section(s,'    if (!roomWorld ||','    const auto controller =','''    if (!roomWorld) return;
    const auto room=Read<portal_round::Name>(roomWorld,ObjectName);
    const unsigned visit=room==portal_round::Intern(image,u"Crypt_DownRooms") ? 1 :
                         room==portal_round::Intern(image,u"Inferno_DownRooms") ? 2 : 0;
    if (!visit) return;

''')
    return once(s,'OpenCourierBox(image, player, courier, page);','OpenCourierBox(image, player, courier, page,visit);')

def build():
    OUT.mkdir(parents=True,exist_ok=True)
    overrides=actor_source.overrides(read,once,section)
    overrides['research/lower-floor-3740/native_courier_box.cpp']=room_source()
    visited={}
    def stage(name):
        src=(ROOT/name).resolve()
        name=src.relative_to(ROOT).as_posix()
        if name in visited:return
        text=overrides[name] if name in overrides else src.read_text(encoding='utf-8-sig')
        visited[name]=hashlib.sha256(text.encode()).hexdigest()
        dst=SOURCE/name
        dst.parent.mkdir(exist_ok=True,parents=True)
        dst.write_bytes(text.encode())
        for inc in re.findall(r'^\s*#\s*include\s*"([^"]+)"',text,re.M):
            child=(src.parent/inc).resolve()
            if child.is_file():stage(child.relative_to(ROOT))
    objects={}
    ruins=ruins_source.build()
    objects[ruins.name]=hashlib.sha256(ruins.read_bytes()).hexdigest()
    for inc in ('DungeonRuins3744.hpp','DungeonRuins3744.cpp','DungeonRuins3744Tests.cpp'):
        visited['framework/native/'+inc]=hashlib.sha256((HERE/inc).read_bytes()).hexdigest()
    catalog=SOURCE/'framework/native'/ruins_source.HEADER
    visited['framework/native/'+catalog.name]=hashlib.sha256(catalog.read_bytes()).hexdigest()
    for name,target,options in [
        ('tools/two-module-observation-3652.cpp','DungeonActors3744.obj',['-DDND_ROLE_CLASS_INPUT','-DDND_ROLE_LOADOUT']),
        ('research/lower-floor-3740/native_courier_box.cpp','DungeonCourier3744.obj',[])]:
        stage(name)
        subprocess.run([ZIG,*FLAGS,*options,'-I',HERE,SOURCE/name,'-o',OUT/target],cwd=ROOT,check=True,
            env=dict(os.environ,ZIG_LOCAL_CACHE_DIR=str(OUT/'cache'),ZIG_GLOBAL_CACHE_DIR=str(ROOT/'tools/zig-global-cache')))
        objects[target]=hashlib.sha256((OUT/target).read_bytes()).hexdigest()
    assert set(overrides)<=visited.keys()
    for inc in ('VisitSelection.hpp','LiveSlots.hpp'):
        visited['framework/native/'+inc]=hashlib.sha256((HERE/inc).read_bytes()).hexdigest()
    archive=ROOT/'runtime/lower-floor-3744/native/DungeonGameplay3744.lib'
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        temporary=Path(work)/archive.name
        subprocess.run([ZIG,'ar','rcsD',temporary,*(OUT/name for name in sorted(objects))],cwd=ROOT,check=True)
        temporary.replace(archive)
    libhash=hashlib.sha256(archive.read_bytes()).hexdigest()
    (OUT/'sources.json').write_text(json.dumps(dict(objects=objects,translationUnits=visited,
        archive=archive.relative_to(ROOT).as_posix(),archiveSha256=libhash,linkedToClient=False),indent=2),encoding='utf-8')
    print('Compiled gameplay sources:',len(visited),objects)

if __name__=='__main__':build()
