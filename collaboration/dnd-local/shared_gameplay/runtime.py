"""One build-time entry for both managers, applied after each mode's assembly."""
from . import damage, lantern, protection
from .web import monster_web, spider_web


def editor_tags():
    # Tags are registered in the independent editor only. Retail already owns them.
    buffs = ("Rupture", "CutThroat", "WeakpointAttack", "Hide", "VictoryStrike",
             "AchillesStrike", "AdrenalineRush", "PerfectBlock", "BloodExchange",
             "RecklessAttack", "WarSacrifice", "DivineProtection", "Smite",
             "ForcefulShot", "PenetratingShot", "QuickFire", "TrueShot",
             "ArcaneShield.State", "BlowofCorruption", "IntenseFocus",
             "Protection.Potion", "MagicProtection.Potion")
    return (*spider_web.TAGS, *monster_web.TAGS, "State.Interactable.Activated",
            "Id.Item.ProtectionPotion", "Id.Item.MagicProtectionPotion", "Id.Item.HealingPotion",
            "Event.Item.Consume.Start", "Event.Item.Consume.End", "State.Character.Act.Drink.Success",
            "State.Character.Act.Item.Consume",
            "Ability.Player.Act.Item.Consume", *("State.ActorStatus.Buff." + x for x in buffs))


def install_world(source, *, single_room):
    if ("def build_rgl_combat():" in source) != single_room:
        raise RuntimeError("Wrong world adapter selected")
    # Run after the single-room adapter has excluded whole-map timers. Both modes
    # bind to AttachRoundHealth, not to floor transitions or the ordinary HUD.
    if not single_room:
        from .switches import ordinary_adapter
        source = ordinary_adapter.install(source)
    for patch in (protection.install, damage.install, lantern.patch_lantern,
                  spider_web.install, monster_web.install):
        source = patch(source)
    for name in ("PrepareProtection3745", "CheckGroundLanterns3745",
                 "PollSpiderWeb3745", "PrimeSpiderWeb3745", "ObserveMonsterWeb3745"):
        if source.count('L.add_function_graph(bp,"' + name + '")') != 1:
            raise RuntimeError("Missing or duplicate common graph " + name)
    for name in ("CheckGroundLanterns3745", "PollSpiderWeb3745", "PrimeSpiderWeb3745"):
        # Lantern also stops checking if the native holder class cannot load.
        required = 4 if name == "CheckGroundLanterns3745" else 3
        if source.count('FunctionName="' + name + '"') != required:
            raise RuntimeError("Missing timer start or cleanup for " + name)
    compile(source, "shared-world.py", "exec")
    return source
