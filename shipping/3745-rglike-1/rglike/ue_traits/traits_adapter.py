"""Compile the trusted trait catalog into the independent RGL manager."""

import json
import math
from pathlib import Path
import re


HERE = Path(__file__).resolve().parent
CATALOG = HERE.parent / "traits" / "barbarian.json"
NATIVE_ROOT = "/Game/DungeonCrawler/Core/GameplayAbilitySystem/GameplayEffect/Attribute/Infinite/"
MAX_TRAIT_CLAIMS = 14


def load_recipes(path=CATALOG):
    document = json.loads(path.read_text(encoding="utf-8"))
    if document["version"] != 1:
        raise ValueError("Unrecognized trait catalog")
    recipes = []
    ids = set()
    attributes = set()
    for trait in document["traits"]:
        trait_id = trait["id"]
        limit = trait["maxPicks"]
        effect = trait["effect"]
        attribute = effect["attribute"]
        class_path = effect["classPath"]
        tag = effect["magnitudeTag"]
        delta = effect["delta"]
        native = re.fullmatch(r"(GE_Inf_[A-Za-z0-9_]+)\.\1_C", class_path.removeprefix(NATIVE_ROOT))
        if (not re.fullmatch(r"[a-z][a-z0-9-]+", trait_id) or trait_id in ids
                or not re.fullmatch(r"[A-Za-z][A-Za-z0-9]+", attribute) or attribute in attributes
                or effect["kind"] != "attribute" or not class_path.startswith(NATIVE_ROOT) or not native
                or tag != "Data.SetByCaller." + attribute
                or type(delta) not in (int, float) or not math.isfinite(delta) or delta <= 0
                or type(limit) is not int or not 1 <= limit <= MAX_TRAIT_CLAIMS):
            raise ValueError(f"Invalid native trait recipe for {trait_id}")
        recipes.append((trait_id, attribute, class_path, tag, format(delta, ".12g"), limit))
        ids.add(trait_id)
        attributes.add(attribute)
    if not recipes:
        raise ValueError("Empty trait catalog")
    return tuple(recipes)


def gameplay_tags():
    """Register only in the isolated UE authoring project's local tag list."""
    return tuple(recipe[3] for recipe in load_recipes())


def declare_source():
    return (HERE / "traits_declare.py").read_text(encoding="utf-8")


def graph_source():
    return (f"rgl_trait_recipes = {load_recipes()!r}\n"
            f"rgl_trait_max_claims = {MAX_TRAIT_CLAIMS}\n"
            + (HERE / "traits_graph.py").read_text(encoding="utf-8"))
