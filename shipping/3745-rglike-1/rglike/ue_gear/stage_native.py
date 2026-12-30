"""Stage the reward adapter into the existing isolated native build input."""

from pathlib import Path
from . import carry_overlay


SOURCE = Path(__file__).resolve().parent
HOOK = dict(rva='0x30a000e', expected='e85d9a4bfe', symbol='DndFixedRglRequestSave3745', opcode=232)


def stage(native_root):
    root = Path(native_root).resolve()
    folder = root / 'reference/tools/rglike_gear'
    runtime = root / 'reference/runtime'
    for dependency in ('TutorialInventoryCurrent3053.cpp', 'NativeItemDataV21300.hpp'):
        if not (runtime / dependency).is_file():
            raise FileNotFoundError(runtime / dependency)
    folder.mkdir(parents=True, exist_ok=True)
    names = ('RewardGrant.hpp', 'GearMailbox.hpp', 'SaveEvents.hpp', 'NativeBackpack.hpp',
             'LocalBackpack3745.hpp', 'LocalSaveBridge3745.hpp', 'ShopInventory3745.hpp', 'native_compile_check.cpp',
             'CarryScope3745.hpp', 'CarryLimit3745.hpp', 'StageGrade3745.hpp', 'StageSave3745.hpp',
             'MarketOrder3745.hpp','BoothPolicy3745.hpp', 'MarketSale3745.hpp','RglShopSession3745.hpp')
    for name in names:
        source = (SOURCE / name).read_text(encoding='utf-8')
        source = source.replace('../../../../runtime/', '../../runtime/')
        destination = 'RglGearSave3745.cpp' if name == 'native_compile_check.cpp' else name
        (folder / destination).write_text(source, encoding='utf-8', newline='\n')
    capture = carry_overlay.stage(folder, runtime)
    return dict(source='reference/tools/rglike_gear/RglGearSave3745.cpp', hooks=[dict(HOOK), capture])
