"""Exercise the production startup decision and count decoder without launching the game."""
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE = ROOT / "qa/evidence/hoard-20261226"
ZIG = ROOT.parents[1] / "tools/portable/zig-x86_64-windows-0.14.1/zig.exe"


def read_json(path):
    return json.loads(path.read_bytes())


def cases():
    source = read_json(ROOT / "framework/generation/spawner-grades.json")["resources"]
    native = read_json(EVIDENCE / "config/rows.json")
    props = {row["id"]: row for row in native["props"] if row["class"] == "DCPropsDataAsset"}
    points = read_json(EVIDENCE / "rooms/placements.json")["rows"]
    assert len(points) == len({(row["path"], row["actor"]) for row in points}) == 17
    counts = []
    for point in points:
        item = props[point["PropsId"]]
        assert item["actor"].endswith("/BP_Hoard01_N.BP_Hoard01_N_C")
        assert item["min"] == point["min"] == item["max"] == point["max"]
        assert item["interact"] == "Id_PropsInteract_HoardLoot"
        candidates = source[point["spawner"]]["rows"]
        assert any(all(row["resources"].get(k) == point[k] for k in ("PropsId", "LootDropGroupId"))
                   for row in candidates)
        counts.append(item["min"])
    assert set(counts) == {3, 6, 9}
    bosses = [p for p in points if p["spawner"] == "Id_Spawner_New_Props_Hoard01_9"]
    assert sorted((p["floor"], p["actor"], p["min"]) for p in bosses) == [
        ("crypt", 16, 9), ("inferno", 32, 9)]
    return counts


def main():
    env = dict(os.environ, ZIG_GLOBAL_CACHE_DIR=str(ROOT / "qa/.zig-global"),
               ZIG_LOCAL_CACHE_DIR=str(ROOT / "qa/.zig-local"))
    counts = cases()
    inputs = counts + [5]
    with tempfile.TemporaryDirectory(dir=ROOT / "qa", prefix="hoard-check-") as folder:
        exe = Path(folder) / "hoard-test.exe"
        subprocess.run([str(ZIG), "c++", "-std=c++17", "-O2",
                        "-fno-rtti", "-fno-exceptions", str(HERE / "startup.cpp"), "-o", str(exe)],
                       check=True, env=env)
        out = subprocess.check_output([str(exe), *map(str, inputs)], text=True)
    assert [int(line.split()[0]) for line in out.splitlines()] == inputs
    subprocess.run(["node", "-e", """
        const {decodeCounts}=require('./review-counts.cjs');
        const assert=require('node:assert/strict');
        for (const line of require('fs').readFileSync(0,'utf8').trim().split(/\\s*\\n/)) {
            const [n,counts,last]=line.split(' ');
            const buf=Buffer.alloc(16);
            buf.writeBigUInt64LE(BigInt(counts));
            buf.writeBigUInt64LE(BigInt(last),8);
            const {read,totals}=decodeCounts(buf.toString('base64'));
            assert.equal(totals['initial'+n],1);
            assert.equal(totals.localRequests,1);
            assert.equal(totals.remainingReads,+n);
            assert.equal(totals.zeroReads,1);
            assert.equal(read.floor,'crypt');
            assert.equal(read.suffix,2147344267);
            assert.equal(read.remaining,0);
            assert.deepEqual(read.seen,Array.from({length:+n},(_,i)=>i));
        }
    """], cwd=HERE, input=out, text=True, check=True)
    print(json.dumps(dict(placements=Counter(counts), fallbackFixture=5,
                          readingsReplayed=sum(inputs), clientLaunched=False, actualLoot="unverified")))


if __name__ == "__main__":
    main()
