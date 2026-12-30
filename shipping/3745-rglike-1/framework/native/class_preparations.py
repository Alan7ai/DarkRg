"""Extend the project's two existing selected-role calls in a private build tree."""
from hashlib import sha256
from pathlib import Path
from shutil import copyfile


HERE = Path(__file__).resolve().parent
HEADERS = {
    'SelectedRole730.cpp': '7fed4fb76475ed373a905ecaf39bbbc57894412e537ac3c0bc19df5209482036',
    'SelectedLoadout1020.hpp': 'c2f8fdeda2777eeefee923b0accb557732bca6ff4ff9b0f979081324f1430aca',
    'SelectedRoleUser850.hpp': '737d34e26cbda653defa88d551272eaabf22a948fb8654fa3c89d0a9e990741c',
    'TutorialSelectedAccount2787.hpp': 'b0ecb93b7c819c5f753592d56756ad3799900f059a8fe674542a6e51b9c5992e'
}


def prepare(source, destination):
    destination.mkdir(parents=True,exist_ok=True)
    for name, checksum in HEADERS.items():
        original = (source/name).read_bytes()
        if sha256(original).hexdigest() != checksum:
            raise ValueError('Unexpected local selected-role source ' + name)
        if name != 'TutorialSelectedAccount2787.hpp':
            (destination/name).write_bytes(original)
            continue
        # Add the three input views to the same borrowed DTO immediately before
        # the existing native copy constructor. Keep the original lifetime and
        # validation paths, including the selected class and account checks.
        text = original.decode('utf-8-sig').replace('\r\n','\n')
        signature = 'const TutorialAccountCopyApi2787* api){'
        copy = ' RoleAccount730 owned;api->constructCopy(&owned,&borrowed);'
        if text.count(signature)!=1 or text.count(copy)!=1:
            raise ValueError('Selected-role account producer changed')
        text = text.replace(signature,
            'const TutorialAccountCopyApi2787* api,const RoleArray1020* prepared,RoleU32 mask){')
        text = text.replace(copy, ''' for(unsigned kind=0;kind<3;++kind) if(mask & (1u<<kind))
  *reinterpret_cast<RoleArray1020*>(borrowed.bytes+0x118+16*kind)=prepared[kind];
''' + copy)
        (destination/'AccountWithPreparations3745.hpp').write_bytes(text.encode())
    copyfile(HERE/'ClassPreparations3745.cpp',destination/'ClassPreparations3745.cpp')


def client_module():
    # The two call sites belong to our local 3652 role adapter. Their original
    # callees remain intact. No change to game dispatch, spell or cast logic.
    return dict(source='reference/preparations/ClassPreparations3745.cpp', hooks=[
        dict(rva='0x150012bf',expected='e87c0b0000',symbol='DndFixedPrepareClass3745',opcode=232),
        dict(rva='0x15009f42',expected='e84992ffff',symbol='DndFixedApplyClass3745',opcode=232)
    ])
