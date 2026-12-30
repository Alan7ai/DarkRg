"""Retarget the native affix operations in the accepted R4 image to the shared registry."""

import importlib
import sys

sys.dont_write_bytecode = True
build = importlib.import_module("affix-rework-3711-build")
build.PARENT = build.EVIDENCE / "candidate-r4-r1/DungeonCrawler.exe"
build.PARENT_SHA = "ef6aa8ae0c2734423f48637eb4d8b20d556ed1fbea84ed2a8fc8028469536f77"
build.SITES = (
    (0x2C9E570, "e87bded51290", "DndFixedAffixRegister", 0xE8),
    (0x6CBC44A, "e8a108d40e", "DndFixedAffixPlaced", 0xE8),
    (0x6CBB180, "e97b1bd40e", "DndFixedIgnoreOldSocket", 0xE9),
    (0x6C85C0F, "e8fc70d70e", "DndFixedAffixLabel", 0xE8),
    (0x6CC652D, "e8de6dd30e", "DndFixedAffixRequirements", 0xE8),
    (0x6CB8CA3, "e85849d40e", "DndFixedAffixConfirmGate", 0xE8),
    (0x6CB8D66, "e8754ad40e", "DndFixedAffixDispatch", 0xE8),
    (0x6771179, "e8e2c6280f", "DndFixedAffixValidate", 0xE8),
    (0x67711D7, "e8d4c8280f", "DndFixedAffixWire", 0xE8),
)
build.RAW_PATCHES = ()
build.RESERVE_UNWIND = False
build.ROLLBACK = "Restore the exact R4 EXE recorded in parentSHA256."

if __name__ == "__main__":
    build.main()
