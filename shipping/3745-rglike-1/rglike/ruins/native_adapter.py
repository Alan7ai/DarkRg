"""Add the bound single-room contract to the existing local layout generator."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "research/evidence/ruins-5x5-20261108/generator/catalog.json"
MAGIC = int.from_bytes(b"DLRGL001", "little")
BATH = "Id_DungeonModule_Ruins_Bath"


def replace(source, marker, content):
    if source.count(marker) != 1:
        raise ValueError(f"Unexpected local layout build anchor: {marker!r}")
    return source.replace(marker, content)


def adapt_header(source, module_index):
    marker = "inline bool ValidateInput(const LayoutInput& layout, Key expected) {"
    rgl = f"""#define DND_RGL_STAGE_BINDING_3745 1
constexpr Address RglOpeningMagic = 0x{MAGIC:016x}ULL;
constexpr unsigned RglOpeningBath = {module_index};
static_assert(Catalog[RglOpeningBath].width == 1 && Catalog[RglOpeningBath].height == 1);
static_assert(GridWidth == 5 && GridHeight == 5);

inline bool ValidateRglOpening(const LayoutInput& layout, Key expected) {{
    if (!SameKey(layout.key, expected) || !ValidKey(expected) ||
        layout.count != 1 || layout.reserved) return false;
    const auto& bath = layout.rows[0];
    if (bath.module != RglOpeningBath || bath.x != 2 || bath.y != 2 ||
        bath.rotation || bath.portalLayer || bath.reserved || bath.portalActorNumber) return false;
    for (unsigned i = 1; i < MaxModules; ++i) {{
        const auto& row = layout.rows[i];
        if (row.module || row.x || row.y || row.rotation ||
            row.portalLayer || row.reserved || row.portalActorNumber) return false;
    }}
    return true;
}}

inline bool HasRglOpening(const State& state) {{
    // Only ValidateRglOpening admits a one-room plan to StorePlan.
    return ValidKey(state.key) && state.count == 1;
}}

"""
    return replace(source, marker, rgl + marker +
                   "\n    if (layout.magic == RglOpeningMagic) return ValidateRglOpening(layout, expected);")


def adapt_assets(source):
    marker = "    for (unsigned i = 0; i < ModuleCount; ++i) {"
    # Always retain the common world binding and its other resource consumers.
    # Only omit the configured ordinary red/blue portal entries for this opening.
    return replace(source, marker,
                   "    const unsigned portalCount = HasRglOpening(LayoutState(image)) ? 0 : ModuleCount;\n"
                   "    for (unsigned i = 0; i < portalCount; ++i) {")


def adapt_repeat(source):
    # The inherited generator broadens ModuleCount to the active plan count.
    # Adapt the local portal-loop input using that same active count.
    marker = "    assets = replace(assets, 'i < ModuleCount', 'i < LayoutState(image).count')"
    return replace(source, marker,
                   "    assets = replace(assets, ': ModuleCount;', ': LayoutState(image).count;')")


def prepare(tools):
    """Called after client_sources.prepare() on the disposable build inputs."""
    with CATALOG.open(encoding="utf-8-sig") as stream:
        catalog = json.load(stream)
    if catalog["moduleType"] != 5:
        raise ValueError("Unexpected local Ruins catalog type")
    indices = [index for index, module in enumerate(catalog["modules"])
               if module["moduleId"] == BATH and module["size"] == [1, 1]]
    if len(indices) != 1 or indices[0] >= 32:
        raise ValueError("Expected one 1×1 Bath in the local Ruins catalog")
    changes = (
        ("map-ui-3701-round.hpp", lambda text: adapt_header(text, indices[0])),
        ("ruins-5x5-runtime-assets.hpp", adapt_assets),
        ("map-ui-3701-build-repeat.py", adapt_repeat),
    )
    staged = {
        tools / name: transform((tools / name).read_text(encoding="utf-8-sig"))
        for name, transform in changes
    }
    for file, text in staged.items():
        file.write_bytes(text.encode("utf-8"))
