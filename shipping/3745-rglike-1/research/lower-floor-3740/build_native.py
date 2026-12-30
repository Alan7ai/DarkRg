"""Build the single-player courier adapter against the client used by floor 3740."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root / "collaboration/dnd-local/native"))
import linker

parent = root / "runtime/lower-floor-3724/npc/DungeonCrawler.exe"
parent_hash = "6071b0f93f05eab6b62b1de24c8dfd43b3d8944d4e24c4e8c85a350215c6924b"
symbol = "DndFixedLocalCourierInteraction3740"


def build():
    image = bytearray(parent.read_bytes())
    if hashlib.sha256(image).hexdigest() != parent_hash:
        raise ValueError("Unexpected local NPC client")
    obj = here / "Saved/native_courier_box.obj"
    zig = root / "tools/portable/zig-x86_64-windows-0.14.1/zig.exe"
    subprocess.run([zig, "c++", "-target", "x86_64-windows-gnu", "-std=c++17", "-O2",
                    "-ffreestanding", "-fno-builtin", "-fno-exceptions", "-fno-rtti",
                    "-fno-stack-protector", "-mno-stack-arg-probe", "-c",
                    here / "native_courier_box.cpp", "-o", obj], check=True, env=dict(os.environ,
                    ZIG_LOCAL_CACHE_DIR=str(root / "tools/zig-local-cache"),
                    ZIG_GLOBAL_CACHE_DIR=str(root / "tools/zig-global-cache")))
    # This NPC-specific virtual has an empty body followed by alignment padding.
    # Preserve the original ability call frame when dispatching to its replacement.
    linker.CALLS = [(0x65EDCA0, "c20000cccc", symbol)]
    result = linker.link(image, obj.read_bytes())
    site, = result["patches"]
    at = site["fileOffset"]
    assert image[at] == 0xE8
    image[at] = 0xE9
    out = root / "runtime/lower-floor-3740/native"
    out.mkdir(exist_ok=True)
    exe = out / "DungeonCrawler.exe"
    temporary = exe.with_suffix(".new")
    temporary.write_bytes(image)
    linker.check_mapping(temporary)
    temporary.replace(exe)
    manifest = dict(version=3740, client=dict(path=exe.relative_to(root).as_posix(),
                    sha256=hashlib.sha256(image).hexdigest(), parentSHA256=parent_hash))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(manifest["client"]["sha256"])


if __name__ == "__main__":
    build()
