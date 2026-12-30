"""Embed the authored UMG control in the original Arena detail hierarchy."""
import struct

import stash_icons as ui
from arena.tier_widget import FOLDER, HOST, NAME

PACKAGE = FOLDER + "/" + NAME
INSTANCE = 187  # Private 54-unit spacer between the two statistics groups.
SLOT = 228
MOVED = (239, *range(220, 227), *range(229, 235))
VISIBLE = (227, 235, 236, 237, 238, SLOT)
HIDDEN = (218, 219, 217, *MOVED)


def inputs(toc, paths):
    def package(name):
        path = "../../../DungeonCrawler/Content/DNDLocal/LowerFloor/" + name + ".uasset"
        key, = [key for key, value in paths.items() if value == path]
        return ui.host.Package((toc.parent / "readback" / "chunks" / key).read_bytes())
    return package(HOST), package(NAME)


def mount(panel, donor, blueprint):
    assert panel.name(INSTANCE) == "Spacer" and panel.outer(INSTANCE) == 246
    assert panel.name(SLOT) == "VerticalBoxSlot" and panel.outer(SLOT) == 216
    assert panel.payload(SLOT)[-12:] == struct.pack("<III", 217, INSTANCE + 1, 0)
    assert panel.deps(INSTANCE) == ([1, 0, 1, 0], (247, SLOT + 1))
    assert panel.name(215) == panel.name(216) == "VerticalBox"
    assert panel.payload(160)[-5:] == b"\x01" + bytes(4)
    assert panel.name(188) == "Bind_MatchTypeStatisticsText"
    assert panel.payload(239)[-8:] == struct.pack("<II", 189, 0)
    assert panel.payload(238)[-8:] == struct.pack("<II", 245, 0)
    assert panel.payload(227)[-8:] == struct.pack("<II", 181, 0)
    assert panel.payload(184)[-8:] == struct.pack("<II", 196, 0)
    rows = [r.copy() for r in panel.rows]
    bodies = [panel.payload(i) for i in range(len(rows))]
    deps = [panel.deps(i) for i in range(len(rows))]
    names, packages = panel.names.copy(), panel.packages.copy()
    hashes, imports = panel.hashes.copy(), panel.imports.copy()

    # Keep every original bound statistic in the tree. Its native updater can
    # still set the title, but cannot reveal the collapsed schedule ancestor.
    def slots(box, old, new, parent):
        def body(items):
            return b"\0\x05" + struct.pack("<I", len(items)) + b"".join(
                struct.pack("<I", x + 1) for x in items) + struct.pack("<II", parent + 1, 0)
        assert bodies[box] == body(old)
        bodies[box] = body(new)
        deps[box] = ([1, 0, len(new) + 1, 0], (247, *(i + 1 for i in new), parent + 1))

    slots(215, (218, 219, 217), HIDDEN, 167)
    slots(216, (227, 235, 236, 237, 238, 239, *range(220, 227), *range(228, 235)), VISIBLE, 3)
    for i in MOVED:
        assert panel.name(i) == "VerticalBoxSlot" and panel.outer(i) == 216
        assert panel.bundles.index((215, 0)) < panel.bundles.index((i, 0))
        assert bodies[i][-12:-8] == struct.pack("<I", 217)
        struct.pack_into("<Q", rows[i], 24, 215)
        bodies[i] = bodies[i][:-12] + struct.pack("<I", 216) + bodies[i][-8:]
        counts, (owner, content) = deps[i]
        assert owner == 217
        deps[i] = counts, (216, content)
    # Centre the 580-unit control in the 700-unit native column.
    bodies[SLOT] = b"\x02\x09\x02\x02" + bodies[SLOT][-12:]
    assert bodies[217][:4] == bodies[SLOT][:4]

    instance, = [i for i in range(len(donor.rows)) if donor.name(i) == "TierInstance"]
    owner = donor.outer(instance)
    assert donor.name(owner) == "WidgetTree"
    counts, refs = donor.deps(instance)
    assert counts == [1, 2, 1, 0] and refs[0] == owner + 1, (counts, refs)
    assert donor.name(refs[-1] - 1).endswith("Slot")
    payload = donor.payload(instance)
    old_slot = struct.pack("<i", refs[-1])
    assert payload[-4:] == bytes(4) and len(payload) < 32 and payload[:-4].count(old_slot) == 1, payload.hex()
    bodies[INSTANCE] = payload.replace(old_slot, struct.pack("<I", SLOT + 1), 1)
    package, = [x for x in donor.packages if x[0] == PACKAGE]
    assert package not in packages
    packages.append(package)
    public = {struct.unpack_from("<Q", row, 56)[0]: blueprint.name(i)
              for i, row in enumerate(blueprint.rows) if struct.unpack_from("<Q", row, 56)[0]}
    mapped = {}
    for at, name in ((32, NAME + "_C"), (48, "Default__" + NAME + "_C")):
        ref, = struct.unpack_from("<Q", donor.rows[instance], at)
        assert ref >> 62 == 2 and donor.packages[(ref >> 32) & 0x3fffffff] == package
        key = donor.hashes[ref & 0xffffffff]
        assert public[key] == name
        new_ref = (2 << 62) | ((len(packages) - 1) << 32) | ui.host.append_once(hashes, key)
        mapped[ref] = -1 - ui.host.append_once(imports, new_ref)
        struct.pack_into("<Q", rows[INSTANCE], at, new_ref)
    deps[INSTANCE] = counts, (247, *(mapped[donor.imports[-1 - r]] for r in refs[1:3]), SLOT + 1)
    name, number = struct.unpack_from("<II", donor.rows[instance], 16)
    assert donor.names[name] not in names
    struct.pack_into("<II", rows[INSTANCE], 16, ui.host.append_once(names, donor.names[name]), number)
    out = assemble(panel, rows, bodies, deps, names, packages, hashes, imports)
    assert out.name(INSTANCE) == "TierInstance" and out.bundles == panel.bundles
    assert out.packages == packages and out.names == names
    assert out.hashes == hashes and out.imports == imports
    for i in range(len(rows)):
        assert out.payload(i) == bodies[i] and out.deps(i) == deps[i]
        assert out.rows[i][16:] == rows[i][16:]
        if i not in (*MOVED, INSTANCE, SLOT, 215, 216):
            assert out.payload(i) == panel.payload(i) and out.deps(i) == panel.deps(i)
    return out


def assemble(panel, rows, bodies, deps, names, packages, hashes, imports):
    zen = ui.host.zen
    names_data = zen.batch(names, panel.version)
    pad = (-(60 + len(names_data))) % 8
    old_end = panel.name_end + 8 + struct.unpack_from("<Q", panel.data, panel.name_end)[0]
    header = bytearray(panel.data[:60] + names_data + struct.pack("<Q", pad) + bytes(pad)
                       + panel.data[old_end:panel.h[6]])
    payload = bytearray()
    dep_headers, entries = bytearray(), bytearray()
    for row, body, (counts, refs) in zip(rows, bodies, deps, strict=True):
        assert sum(counts) == len(refs)
        struct.pack_into("<QQ", row, 0, len(payload), len(body))
        payload.extend(body)
        dep_headers.extend(struct.pack("<i4I", len(entries) // 4, *counts))
        entries.extend(struct.pack(f"<{len(refs)}i", *refs))
    suffix = panel.data[panel.pkg_end:panel.h[1]]
    assert suffix == bytes(4 * len(panel.packages))
    segments = (struct.pack(f"<{len(hashes)}Q", *hashes), struct.pack(f"<{len(imports)}Q", *imports),
                b"".join(rows), panel.section(9), dep_headers, entries,
                zen.batch(packages, panel.pkg_version) + suffix + bytes(4))
    for i, data in enumerate(segments, 6):
        struct.pack_into("<I", header, 4*i, len(header))
        if i == 9:
            struct.pack_into("<II", header, 52, len(header), len(header))
        header.extend(data)
    struct.pack_into("<I", header, 4, len(header))
    return ui.host.Package(bytes(header + payload) + panel.data[-4:])
