"""Build the Ruins layout and portal selector as a standalone Windows object."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "research/lower-floor-3744/Saved/Native"
CATALOG = ROOT / "research/evidence/ruins-5x5-20261108/generator/catalog.json"
ZIG = ROOT / "tools/portable/zig-x86_64-windows-0.14.1/zig.exe"
HEADER = "RuinsCatalog3744.generated.hpp"
TARGET = "DungeonRuins3744.obj"


def catalog_header():
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    modules = catalog["modules"]
    if catalog["moduleType"] != 5 or not 25 <= len(modules) <= 32:
        raise ValueError("Unexpected Ruins native catalog")
    records, cases = [], []
    for index, module in enumerate(modules):
        width, height = module["size"]
        footprint = {(x, y) for y in range(height) for x in range(width)}
        if not footprint or set(map(tuple, module["footprint"])) != footprint:
            raise ValueError(f"Unsupported native footprint: {module['moduleId']}")
        packages = [module["layers"][layer] for layer in ("A", "D")]
        if not all(re.fullmatch(r"/Game/[A-Za-z0-9_/]+", package) for package in packages):
            raise ValueError(f"Invalid native package: {module['moduleId']}")
        conditions = []
        for layer, name in enumerate(("A", "D")):
            numbers = sorted(set(module["portalActorNumbersByLayer"].get(name, [])))
            if any(not 1 <= number <= 65535 for number in numbers):
                raise ValueError(f"Invalid native portal identity: {module['moduleId']}")
            if numbers:
                ids = " || ".join(f"number == {number}" for number in numbers)
                conditions.append(f"(layer == {layer} && ({ids}))")
        if not conditions:
            raise ValueError(f"No native portal available: {module['moduleId']}")
        records.append(f'    {{{{u"{packages[0]}", u"{packages[1]}"}}, {width}, {height}}},')
        cases.append(f"        case {index}: return " + " || ".join(conditions) + ";")
    return "\n".join([
        "// Generated from the 5×5 Ruins catalog. Preserve its row order.",
        "constexpr CatalogModule Catalog[] = {", *records, "};", "",
        "constexpr bool validPortalNumber(unsigned module, unsigned layer, unsigned number) noexcept {",
        "    switch (module) {", *cases, "        default: return false;", "    }", "}", "",
    ])


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    options = [
        "c++", "-target", "x86_64-windows-gnu", "-std=c++17", "-O2", "-ffreestanding", "-fno-builtin",
        "-fno-exceptions", "-fno-rtti", "-fno-stack-protector", "-mno-stack-arg-probe",
        "-Wall", "-Wextra", "-Werror", "-pedantic", "-g0", "-c",
    ]
    environment = {
        **os.environ,
        "ZIG_LOCAL_CACHE_DIR": str(OUT / "cache"),
        "ZIG_GLOBAL_CACHE_DIR": str(ROOT / "tools/zig-global-cache"),
    }
    with tempfile.TemporaryDirectory(prefix="ruins-", dir=OUT) as temporary:
        work = Path(temporary)
        (work / HEADER).write_text(catalog_header(), encoding="utf-8")
        for source, object_name in (
            ("DungeonRuins3744Tests.cpp", "DungeonRuins3744Tests.obj"),
            ("DungeonRuins3744.cpp", TARGET),
        ):
            subprocess.run([ZIG, *options, "-I", work, HERE / source, "-o", work / object_name],
                           cwd=ROOT, env=environment, check=True)
        generated = OUT / "source/framework/native" / HEADER
        generated.parent.mkdir(parents=True, exist_ok=True)
        (work / HEADER).replace(generated)
        product = OUT / TARGET
        (work / TARGET).replace(product)
    print("Compiled Ruins DLAYOUT2 selector and its compile-time tests", product)
    return product


if __name__ == "__main__":
    build()
