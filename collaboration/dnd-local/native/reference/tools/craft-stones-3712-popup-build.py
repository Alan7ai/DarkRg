"""Append the local crafting constraint text to the accepted 3712 client."""

import importlib
import sys

sys.dont_write_bytecode = True
build = importlib.import_module("affix-rework-3711-build")
build.EVIDENCE = build.ROOT / "research/evidence/craft-stones-3712/client"
build.PARENT = build.EVIDENCE / "candidate-registry-r3/DungeonCrawler.exe"
build.PARENT_SHA = "dcaf764acfdade0ca470dea6825ec567f5b5616f022822a288cd6c026ff723fa"
build.SOURCE = build.ROOT / "tools/craft-stones-3712-popup.cpp"
build.SITES = ((0x6D9B4D6, "e865a2feff", "DndFixedCraftConstraintText", 0xE8),)
build.RAW_PATCHES = ()
build.RESERVE_UNWIND = False
build.ROLLBACK = "Restore the exact accepted 3712 registry-r3 EXE recorded as parentSHA256."

if __name__ == "__main__":
    build.main()
