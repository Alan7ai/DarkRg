"""Append the native equipment view refresh to the accepted R3 payload."""

import importlib
import sys

sys.dont_write_bytecode = True
build = importlib.import_module("affix-rework-3711-build")
build.PARENT = build.EVIDENCE / "candidate-r3/DungeonCrawler.exe"
build.PARENT_SHA = "958f0320366b6826fecf76f9920c8b07ebe955ef3dcaec9f95397d02f674435f"
build.SOURCE = build.ROOT / "tools/affix-rework-3711-equipped.cpp"
build.SITES = ((0x61D7CC5, "e976ef9400", "DndFixedAffixEquipment", 0xE9),)
build.RAW_PATCHES = ()
build.RESERVE_UNWIND = False

if __name__ == "__main__":
    build.main()
