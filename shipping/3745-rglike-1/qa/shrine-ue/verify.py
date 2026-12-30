"""Check the mounted gameplay candidate against the FBX and native collision proof."""
import json
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "framework/ue"))
import shrine_collision as sc


def inline_shaders(data):
    # UE 5.8 FMaterialResourceMemoryWriter writes a local name table.
    # FShaderMapBase::Serialize then writes a four-byte share flag, shader
    # platform FName and resource hash. Inline resources have equal numbers
    # of eight-byte shader hashes and actual code records.
    key = b"FMaterialShaderMapContent\0"
    first = data.index(key)
    count, = struct.unpack_from("<I", data, first - 8)
    assert 0 < count < 4096
    at = first - 4
    names = []
    for _ in range(count):
        length, = struct.unpack_from("<I", data, at)
        assert 0 < length < 2048 and data[at + 3 + length] == 0
        names.append(data[at + 4:at + 3 + length])
        at += 8 + length
    marker = struct.pack("<III", 0, names.index(b"PCD3D_SM6"), 0)
    while (at := data.find(marker, at)) >= 0:
        at += len(marker)
        if at + 12 >= len(data):
            break
        entries, = struct.unpack_from("<I", data, at + 8)
        end = at + 12 + 8 * entries
        if 0 < entries < 20000 and end + 4 < len(data):
            if struct.unpack_from("<I", data, end)[0] == entries:
                return entries
    raise ValueError("No self-contained PCD3D_SM6 shader records")


def verify_render(data, lods):
    """Inspect the cooked buffers, including both original pedestal UV channels."""
    reference = json.loads((HERE.parent / "shrine-reference/shrine.json").read_text(encoding="utf-8"))
    assert reference["sm_sha256"] == sc.PIN
    previous = 0
    for index, row in enumerate(lods):
        n, sections = row["vertices"], row["sections"]
        marker = struct.pack("<IIIII", 0x8050000, 12, n, 12, n)
        at = data.index(marker, previous)
        previous = at + len(marker)
        lod = data.rfind(struct.pack("<BBI", 5, 8, sections), max(0, at - 500), at)
        assert lod >= 0
        records = [struct.unpack_from("<5I", data, lod + 6 + 40 * i) for i in range(sections)]
        assert [r[0] for r in records] == list(range(sections))
        assert all(0 <= r[3] <= r[4] < n and r[2] > 0 for r in records)
        row["triangles"] = sum(r[2] for r in records)
        if index:
            continue
        pos = previous
        tangents = pos + 12 * n + 2
        assert struct.unpack_from("<6I", data, tangents) == (2, n, 0, 0, 8, n)
        uv = tangents + 24 + 8 * n
        assert struct.unpack_from("<II", data, uv) == (4, 2 * n)
        uv += 8
        colors = uv + 8 * n + 2
        assert struct.unpack_from("<4I", data, colors) == (4, n, 4, n)
        assert len(set(data[colors + 16:colors + 16 + 4 * n:4])) > 16
        points = [struct.unpack_from("<3f", data, pos + 12 * j)
                  + struct.unpack_from("<4e", data, uv + 8 * j)
                  for j in range(records[0][3], records[0][4] + 1)]
        # The seam at 16.66 cm is capped in the posed FBX. Every source vertex
        # below it must appear in section zero with its UV0 and UV1 intact.
        base = [v + reference["uv"][i] + reference["uv1"][i]
                for i, v in enumerate(reference["vertices"]) if v[2] < 16.65]
        assert len(base) == 692
        for source in base:
            assert any(all(abs(a - b) < .0001 for a, b in zip(source, point)) for point in points), source
    return len(base)


def audit():
    stock = sc.original()
    toc, = (ROOT / "runtime/lower-floor-3744/gameplay").glob("pakchunk3744-*.utoc")
    author = json.loads((HERE / "author.json").read_text(encoding="utf-8"))
    report = json.loads((HERE / "collision.json").read_text(encoding="utf-8"))
    assert author["sourceSHA256"] == sc.sha((HERE.parent / "shrine-model/GPTFortune.fbx").read_bytes())
    assert author["asset"] == sc.MESH_PATH + "." + sc.MESH
    assert author["hulls"] == 9 and len(author["lods"]) == 4
    final_sha = sc.sha(toc.with_suffix(".ucas").read_bytes())
    if final_sha != report["containerSHA256"]:
        icons = json.loads((HERE.parent / "stash-price/icons.json").read_text(encoding="utf-8"))
        assert icons["previousContainerSHA256"] == report["containerSHA256"]
        assert icons["containerSHA256"] == final_sha
        assert icons["verifiedOtherChunks"] == icons["originalStoreRows"]
    data = subprocess.check_output([sc.host.RETOC, "get", toc, report["chunk"]])
    assert sc.sha(data) == report["meshSHA256"]
    mesh = sc.host.Package(data)
    sc.check_layout(mesh, stock)
    sc.verify_stock(mesh, stock)
    assert {name for name, _ in mesh.packages} == {sc.BASE, *sc.MATERIALS}
    assert mesh.payload(2) != stock.payload(2)
    matched = verify_render(mesh.payload(2), author["lods"])
    manifest = ROOT / "research/lower-floor-3744/Saved/Package3744/runtime/readback/manifest.json"
    paths = json.loads(manifest.read_text(encoding="utf-8"))["chunk_paths"]
    shaders = {}
    for material in sorted(sc.MATERIALS):
        key, = [key for key, path in paths.items() if path.endswith(material[5:] + ".uasset")]
        material_data = subprocess.check_output([sc.host.RETOC, "get", toc, key])
        shaders[material] = inline_shaders(material_data)
    assert sc.sha(stock.data) == report["nativeSHA256"]
    assert all(report["nativePayloads"][stock.name(i)] == sc.sha(stock.payload(i)) for i in (0, 1))
    print(json.dumps(dict(asset=author["asset"], sourceSHA256=author["sourceSHA256"],
                          bounds=author["bounds"], lods=author["lods"], hulls=author["hulls"],
                          originalBaseVerticesAndUV=matched,
                          nativeCollision=True, nativeNavigation=True, embeddedShaders=shaders,
                          gameplaySHA256=final_sha),
                     indent=2))


if __name__ == "__main__":
    audit()
