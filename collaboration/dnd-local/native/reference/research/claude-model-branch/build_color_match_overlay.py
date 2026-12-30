"""Run the established native-binding and blueprint edits on fresh container IDs."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
branch = root / "research/claude-model-branch"
replacements = {
    "IoStoreCandidate": "ColorMatchIoStore",
    "NativeBinding/raw": "ColorMatchNativeBinding/raw",
    "MonsterOverlay/raw": "ColorMatchOverlay/raw",
}
for name, old_mesh, old_store in [
    ("claude", "72bceac01765853800000001", "0a69999d4b98ae1300000006"),
    ("gpt", "13c74ed0cd74e27e00000001", "fe6112610273200900000006"),
]:
    raw = root / f"research/{name}-model-branch/ColorMatchIoStore/readback"
    paths = json.loads((raw / "manifest.json").read_text())["chunk_paths"]
    mesh, = [key for key, path in paths.items() if path.endswith(f"/{name.title()}ColorMatch.uasset")]
    store, = [path.name for path in (raw / "chunks").iterdir() if path.name.endswith("00000006")]
    replacements[old_mesh], replacements[old_store] = mesh, store

for filename in ("bind_native_monsters.py", "add_monster_overlays.py"):
    script = (branch / filename).read_text()
    for old, new in replacements.items():
        script = script.replace(old, new)
    exec(compile(script, filename, "exec"), {"__name__": "__main__"})
