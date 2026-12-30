"""Add self-authored, soft-referenced stock to the private mode package only."""

from pathlib import Path
from types import SimpleNamespace
import hashlib
import json
import struct
import subprocess

from . import stock_zen

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PREFIX = "../../../DungeonCrawler/Content/"


def cook():
    rows = json.loads(subprocess.check_output(["node", HERE / "offer_rows.cjs"], cwd=ROOT))
    assert {row["side"] for row in rows} == {"buy", "sell"} and len({row["uniqueId"] for row in rows}) == len(rows)
    packages = stock_zen.build_packages(rows)
    ids = {name: row["id"] for name, row in stock_zen._hashes(packages).items()}
    assert set(ids) == set(packages) and len(set(ids.values())) == len(packages) == len(rows)
    additions = {}
    for name, payload in packages.items():
        assert name.startswith(stock_zen.STOCK_ROOT)
        key = struct.pack("<Q", ids[name]).hex() + "00000001"
        additions[key] = (PREFIX + name.removeprefix("/Game/") + ".uasset",
                          SimpleNamespace(packages=(), data=payload))
    return ids, additions


def verify_stock(toc):
    out = subprocess.check_output([
        "pwsh", "-NoLogo", "-NonInteractive", "-NoProfile", "-File",
        HERE / "verify-stock.ps1", "-VerifyContainer", toc,
    ], cwd=ROOT, timeout=360)
    report = json.loads(out.decode("utf-8-sig"))
    assert report, "Empty stock verification"
    return report


def install(ue, toc, paths):
    import stash_icons
    assert ROOT.name == "3745-rglike-1" and toc.parent.resolve() == (ue.WORK / "runtime").resolve()
    ids, additions = cook()
    verified = []

    def check(trial):
        verified.append(verify_stock(trial))

    report = stash_icons.merge_widgets(ue, toc, paths, additions, "rgl-stock",
                                        local_stock=ids, verify_trial=check)
    assert len(verified) == 1
    report.update(verified=verified[0], packages=len(ids),
                  dataSHA256=hashlib.sha256(b"".join(additions[key][1].data for key in sorted(additions))).hexdigest())
    (ue.WORK / "rgl-stock.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf8")
    print("Roguelike local merchant stock verified", report["packages"], report["dataSHA256"])
