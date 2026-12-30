"""Rebuild and check Crypt boundaries from the source A-layer exports."""

import argparse
from collections import defaultdict
import json
from pathlib import Path
import sys


BASE = Path(__file__).resolve().parent.with_name("lower-floor-3742")
if str(BASE) not in sys.path:
    sys.path.append(str(BASE))
from crypt_seams import connectors, read, rot


def audit_layout(layout, exports):
    """Return the complete boundary report for any placement of these modules."""
    cells, markers = {}, {}
    width, height = layout["width"], layout["height"]
    cell_cm = layout["cellCm"]
    ex, ey, ez = layout["origin"]
    if cell_cm != 3200:
        raise ValueError("Crypt source slots require 3200 cm cells")

    for module in layout["modules"]:
        name = module["name"]
        layer = module["layers"][0]
        template = module.get("template", layer.rsplit("/", 1)[-1].removesuffix("_A"))
        if name in markers or module["yaw"] not in (0, 90, 180, 270):
            raise ValueError(f"Invalid module instance or rotation: {name}")
        markers[name] = {}
        x, y = module["x"], module["y"]
        ox, oy, oz = module["loadLocation"]
        turns = module["yaw"] // 90
        footprint = ((-1, 0), (-1, 1), (0, 0), (0, 1)) if template == "CenterTower" else ((0, 0),)
        anchor_x, remainder_x = divmod(ox - ex, cell_cm)
        anchor_y, remainder_y = divmod(oy - ey, cell_cm)
        occupied = {(anchor_x + rx, anchor_y + ry) for rx, ry in (rot(*cell, turns) for cell in footprint)}
        expected = {(cx, cy) for cx in range(x, x + module["width"]) for cy in range(y, y + module["height"])}
        if remainder_x or remainder_y or oz != ez or occupied != expected:
            raise ValueError(f"Streamed footprint differs from grid cells for {name}")
        for cx, cy in occupied:
            if (cx, cy) in cells or not (0 <= cx < width and 0 <= cy < height):
                raise ValueError(f"Overlapping or out-of-bounds module at {(cx, cy)}")
            cells[cx, cy] = name
        for lx, ly, facing, spawner in connectors({"name": template}, exports[layer]):
            rx, ry = rot(lx, ly, turns)
            key = ((ox + rx, oy + ry, oz), rot(*facing, turns))
            if key in markers[name]:
                raise ValueError(f"Ambiguous native markers for {name} at {key}")
            markers[name][key] = spawner

    if len(cells) != width * height or layout["spawnModule"] not in markers:
        raise ValueError("Expected a full layout and a placed spawn module")

    inspected, boundaries, pairs = set(), [], []
    links = defaultdict(set)
    order = {module_name: index for index, module_name in enumerate(markers)}
    for (x, y), name in sorted(cells.items()):
        for dx, dy in ((-1, 0), (0, -1), (1, 0), (0, 1)):
            peer = cells.get((x + dx, y + dy))
            if peer == name or (peer is not None and (dx < 0 or dy < 0)):
                continue
            sides = ((name, (dx, dy)), (peer, (-dx, -dy)))
            slots = []
            for offset in (-800, 800):
                where = (ex + x * cell_cm + dx * 1600 + dy * offset,
                         ey + y * cell_cm + dy * 1600 + dx * offset, ez)
                present = []
                for module_name, facing in sides:
                    key = (where, facing)
                    if key in markers.get(module_name, {}):
                        inspected.add((module_name, key))
                        present.append((module_name, markers[module_name][key]))
                slots.append({"location": where, "nativeSides": present})
                if len(present) != 2:
                    continue
                if all(spawner is None for _, spawner in present):
                    raise ValueError(f"No controllable connector at built-in pair {where}")
                # Preserve the known retained side order for the accepted layout.
                present.sort(key=lambda side: (side[1] is None, order[side[0]]))
                pairs.append({"location": list(where), "modules": [side[0] for side in present],
                              "axis": "X" if dx else "Y", "spawnerNumbers": [side[1] for side in present]})
                links[name].add(peer)
                links[peer].add(name)
            boundaries.append({"modules": [name, peer], "cells": [(x, y), (x + dx, y + dy)], "slots": slots})

    unaccounted = [(name, key) for name, positions in markers.items() for key in positions
                   if (name, key) not in inspected]
    if unaccounted:
        raise ValueError(f"Markers outside the rotated module boundaries: {unaccounted}")

    connected = {layout["spawnModule"]}
    queue = list(connected)
    while queue:
        new = links[queue.pop()] - connected
        connected.update(new)
        queue.extend(new)
    if connected != markers.keys():
        raise ValueError(f"Modules unreachable through native door pairs: {sorted(markers.keys() - connected)}")

    return {"boundaries": boundaries, "doorways": sorted(pairs, key=lambda row: row["location"])}


def layout_score(report):
    """Compare reachable layouts by shared edges, then fewer one-sided slots."""
    inner = [row for row in report["boundaries"] if row["modules"][1] is not None]
    counts = [[len(slot["nativeSides"]) for slot in row["slots"]] for row in inner]
    return (sum(2 in edge for edge in counts), -sum(edge.count(1) for edge in counts),
            sum(edge.count(2) for edge in counts))


def accepted_doorways():
    layout = read(BASE / "crypt-floor.json")
    exports = read(BASE / "crypt-connector-exports.json")
    report = audit_layout(layout, exports)
    if report["doorways"] != layout["seams"]:
        raise ValueError("Crypt doorway plan differs from source placements and streamed transforms")
    return report["doorways"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("layout", nargs="?", type=Path, default=BASE / "crypt-floor.json")
    parser.add_argument("--exports", type=Path, default=BASE / "crypt-connector-exports.json")
    args = parser.parse_args()
    layout = read(args.layout)
    report = audit_layout(layout, read(args.exports))
    report["score"] = layout_score(report)
    if "seams" in layout and report["doorways"] != layout["seams"]:
        raise ValueError("Stored seam plan differs from the raw source markers")
    print(json.dumps(report, indent=2))
