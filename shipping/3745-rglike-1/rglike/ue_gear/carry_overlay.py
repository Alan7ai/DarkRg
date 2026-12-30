"""Give the private offline collector room for 50 bag and 20 worn items.

Only replace the local project's existing *collector* in the private build.
The original game decides whether the escape succeeded before that collector
runs. Its handler, the entry layout, the first 64 records and all legacy checks
remain unchanged. The separate 3652 project receipt identifies the callback.
"""
import json
from pathlib import Path

SOURCE = Path(__file__).resolve().parent
PROJECT = SOURCE.parents[3]
RECEIPT = 'runtime/tutorial-inventory-candidate-3652/manifest.json'


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(f'Inventory collector input changed at {before!r}')
    return text.replace(before, after)


def local_collector(receipt_path=None):
    receipt = json.loads((receipt_path or PROJECT / RECEIPT).read_bytes())
    [bridge] = [row for row in receipt['extraBridges'] if row['name'] == 'DndTutorialInventoryEscape3032']
    # These are the offline project's own already-deployed collector and ABI.
    # Never introduce a new game entry point or infer one from game binaries.
    expected = dict(name='DndTutorialInventoryEscape3032', rva=0x1500a260,
                    hex='4c8d0d995dffeae9e486ffff', length=12)
    if bridge != expected or receipt['coreVersion'] != 3652:
        raise ValueError('Unrecognized local inventory collector')
    return dict(rva=hex(bridge['rva'] + 7), expected=bridge['hex'][14:],
                symbol='DndFixedRglCarry3745', opcode=233)


def frame_source(source):
    source = once(source, 'struct alignas(8) InventorySnapshot3031 {', '''
#include "CarryLimit3745.hpp"
template<unsigned Slots> struct alignas(8) RglSnapshotFrame3745 {''')
    source = once(source, 'SnapshotRow3031 rows[64];\n};', '''SnapshotRow3031 rows[Slots];
};
using InventorySnapshot3031 = RglSnapshotFrame3745<64>;
using RglCarrySnapshot3745 = RglSnapshotFrame3745<70>;
static_assert(sizeof(InventorySnapshot3031)==32856);
static_assert(sizeof(RglCarrySnapshot3745)==35928);
static_assert(__builtin_offsetof(RglCarrySnapshot3745,rows)==88);
static bool RglCarryBound3745(RoleU64 base);
#define DND_RGL_CARRY_FRAME3745 1''')
    source = once(source, 'InventorySnapshot3031 entry,final;};', '''InventorySnapshot3031 entry;
 RglCarrySnapshot3745 final;
};
static_assert(__builtin_offsetof(TutorialSnapshots3031,entry)==16);
static_assert(__builtin_offsetof(TutorialSnapshots3031,final)==32872);
static_assert(sizeof(TutorialSnapshots3031)==68800);''')
    source = once(source, 'static bool SnapshotInventory3031(',
                  'template<unsigned Slots> static bool SnapshotInventory3031(')
    source = once(source, ' InventorySnapshot3031* out){', ' RglSnapshotFrame3745<Slots>* out){')
    source = once(source, 'out->itemCount+elements.count>64)', '''!rgl_carry3745::canAppend<Slots>(
     inv,out->itemCount,inv==3?out->bagCount:0,unsigned(elements.count),[base]{return RglCarryBound3745(base);}))''')
    source = once(source, ' auto out=final?&snapshots->final:&snapshots->entry;', ''' auto collect=[&](auto* out){''')
    source = once(source, 'component,3,out))out->status=100;\n ++out->sequence;\n}', '''component,3,out)){
  if(final&&out->itemCount>64)out->reserved|=4u;
  out->status=100;
 }
 ++out->sequence;
 };
 if(final)collect(&snapshots->final);else collect(&snapshots->entry);
}''')
    return source


def stage(folder, runtime):
    # Only this translation unit sees the extended template. Other modules
    # continue to compile against the unchanged 64-record entry definition.
    for name in ('TutorialInventoryCurrent3053.cpp', 'TutorialInventoryInitialize3048.cpp',
                 'TutorialInventoryNativeInit3044.cpp', 'TutorialInventoryRoundtrip3032.cpp',
                 'TutorialInventorySnapshot3031.hpp'):
        value = (runtime / name).read_text(encoding='utf-8')
        if name == 'TutorialInventorySnapshot3031.hpp':
            value = frame_source(value)
        elif name == 'TutorialInventoryRoundtrip3032.cpp':
            value = once(value, '#include "TutorialInventoryInput2997.cpp"',
                         '#include "../../runtime/TutorialInventoryInput2997.cpp"')
        elif name == 'TutorialInventoryNativeInit3044.cpp':
            for dependency in ('SelectedRoleUser850.hpp', 'TutorialNativeInit3044.hpp'):
                value = value.replace(f'#include "{dependency}"', f'#include "../../runtime/{dependency}"')
        (folder / name).write_text(value, encoding='utf-8', newline='\n')
    file = folder / 'RglGearSave3745.cpp'
    unit = once(file.read_text(encoding='utf-8'),
                '#include "../../runtime/TutorialInventoryCurrent3053.cpp"', '''#include "TutorialInventoryCurrent3053.cpp"
#include "CarryScope3745.hpp"''')
    file.write_text(unit, encoding='utf-8', newline='\n')
    return local_collector()
