"""Build the five-stone client from the accepted 3711 registry image."""

import importlib
import sys

sys.dont_write_bytecode = True
build = importlib.import_module("affix-rework-3711-build")
build.PARENT = build.ROOT / "runtime/affix-rework-3711/DungeonCrawler-registry-r1.exe"
build.PARENT_SHA = "28d34cbd3d6a84a6025a70543197f1a8873af6f3931baa659e0ae7cc0c7d9d35"
build.SOURCE = build.ROOT / "tools/craft-stones-3712-native.cpp"
build.EVIDENCE = build.ROOT / "research/evidence/craft-stones-3712/client"
build.SITES = (
    (0x2C9E570, "e89b0bd61290", "DndFixedAffixRegister", 0xE8),
    (0x6CBC425, "e896ada6ff", "DndFixedAffixTargetEligible", 0xE8),
    (0x6CBC44A, "e8c135d40e", "DndFixedAffixPlaced", 0xE8),
    (0x6CBB180, "e99b48d40e", "DndFixedIgnoreOldSocket", 0xE9),
    (0x6C85C0F, "e81c9ed70e", "DndFixedAffixLabel", 0xE8),
    (0x6CC652D, "e81e9bd30e", "DndFixedAffixRequirements", 0xE8),
    (0x6CB8CA3, "e8b876d40e", "DndFixedAffixConfirmGate", 0xE8),
    (0x6CB8D66, "e8d577d40e", "DndFixedAffixDispatch", 0xE8),
    (0x6771179, "e842f4280f", "DndFixedAffixValidate", 0xE8),
    (0x67711D7, "e854f6280f", "DndFixedAffixWire", 0xE8),
)
build.RAW_PATCHES = ()
build.RESERVE_UNWIND = False
build.INCLUDE_ART = True
build.ROLLBACK = "Restore the exact 3711 registry-r1 EXE and remove the additional 3712 materials and Tags INI."

if __name__ == "__main__":
    build.main()
