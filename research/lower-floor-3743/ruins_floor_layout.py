"""Check retired Ruins packages against the published layout and its footprint."""

import json
from pathlib import Path, PurePosixPath
import re
import struct


HERE = Path(__file__).resolve().parent
RUINS = "/Game/DungeonCrawler/Maps/Dungeon/Modules/Ruins/"
CATALOG = HERE.parent / "evidence/ruins-5x5-20261108/generator/catalog.json"
FIXED = {RUINS + "Ruins_Cursed_Env", *(RUINS + "Ruins_Bath/Ruins_Bath_" + layer for layer in "ADS")}
INSTANCE = re.compile(r"(.+)/DCLayout_([1-9][0-9]*)_([^/]+)_([0-4])_([0-4])_([0-3])")


def verify_layout_packages(packages):
    """Require every grid cell and every A/D/S handle in a single generation."""
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))["modules"]
    layers_by_path = {path: (module["moduleId"], layer) for module in catalog for layer, path in module["layers"].items()}
    footprints = {module["moduleId"]: module["footprint"] for module in catalog}
    generations, blocks = set(), {}
    for package in set(packages) - FIXED:
        match = INSTANCE.fullmatch(package)
        if not match:
            raise ValueError(f"Unexpected Ruins stream package {package}")
        folder, serial, asset, x, y, rotation = match.groups()
        authored_path = f"{folder}/{asset}"
        if authored_path not in layers_by_path:
            raise ValueError(f"Unrecognized Ruins layer {authored_path}")
        module, layer = layers_by_path[authored_path]
        generations.add(int(serial))
        blocks.setdefault((module, int(x), int(y), int(rotation)), set()).add(layer)
    if len(generations) != 1:
        raise ValueError("Retirement must cover one Ruins layout generation")

    covered = set()
    for (module, x, y, rotation), layers in blocks.items():
        if layers != set("ADS"):
            raise ValueError(f"Missing stream layers for {module} at {(x, y)}")
        cells = set()
        for dx, dy in footprints[module]:
            for _ in range(rotation):
                dx, dy = dy, -dx
            cells.add((x + dx, y + dy))
        if covered & cells:
            raise ValueError(f"Overlapping Ruins footprints at {covered & cells}")
        covered.update(cells)
    if covered != {(x, y) for x in range(5) for y in range(5)}:
        raise ValueError("Retired Ruins instances do not cover the published 5×5 floor")
    return generations.pop()


def read_layout_packages(path):
    """Decode the publisher's DLAYOUT1 artifact from this client run."""
    data = path.read_bytes()
    if len(data) != 256 or data[:8] != b"DLAYOUT1":
        raise ValueError(f"Invalid published Ruins layout artifact {path}")
    generation, = struct.unpack_from("<Q", data, 16)
    count, = struct.unpack_from("<I", data, 48)
    if not 0 < generation <= 0x7FFFFFFF or count not in (24, 25):
        raise ValueError(f"Invalid Ruins layout dimensions or generation in {path}")
    modules = json.loads(CATALOG.read_text(encoding="utf-8"))["modules"]
    packages = set()
    for index in range(count):
        module, x, y, rotation = data[56 + 8 * index:60 + 8 * index]
        if module >= len(modules):
            raise ValueError(f"Invalid Ruins module at block {index} in {path}")
        for layer in "ADS":
            source = PurePosixPath(modules[module]["layers"][layer])
            packages.add(str(source.with_name(f"DCLayout_{generation}_{source.name}_{x}_{y}_{rotation}")))
    if len(packages) != 3 * count or verify_layout_packages(packages) != generation:
        raise ValueError(f"Invalid Ruins stream package set in {path}")
    return packages


def verify_saved_layout(events, directory):
    packages = {line.partition("=")[2] for line in events if line.startswith("Floor1Instance=")}
    generation = verify_layout_packages(packages)
    source = f"layout-source-{generation}.bin"
    folders = (directory, directory.parent) if directory.name.startswith("round-") else (directory,)
    for folder in folders:
        publication = folder / source
        if publication.is_file():
            if packages - FIXED != read_layout_packages(publication):
                raise ValueError(f"Ruins packages differ from {publication}")
            return generation
    raise FileNotFoundError(f"No published layout {source} for round {directory}")
