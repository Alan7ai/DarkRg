import sys
from pathlib import Path

import unreal as u

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'framework' / 'ue'))
from dev_gas_fixture import create_fixture

actors = u.get_editor_subsystem(u.EditorActorSubsystem)
pawn, asc = create_fixture(actors)
try:
    gas = u.get_default_object(u.load_class(None, '/Script/GameplayAbilities.AbilitySystemBlueprintLibrary'))
    tag_library = u.get_default_object(u.load_class(None, '/Script/GameplayTags.BlueprintGameplayTagLibrary'))
    assert gas.call_method('GetAbilitySystemComponent', (pawn,)) == asc
    assert asc.get_owner() == pawn
    tag = u.GameplayTag()
    tag.import_text('(TagName="Ability.NPC.Interact")')
    tags = tag_library.call_method('MakeGameplayTagContainerFromTag', (tag,))
    assert asc.get_gameplay_tag_count(tag) == 0
    assert gas.call_method('AddLooseGameplayTags', (pawn, tags, False))
    assert asc.get_gameplay_tag_count(tag) == 1
    assert gas.call_method('RemoveLooseGameplayTags', (pawn, tags, False))
    assert asc.get_gameplay_tag_count(tag) == 0
    u.log('dev-fixture: registered GAS component supports native loose gameplay tags')
finally:
    actors.destroy_actor(pawn)
