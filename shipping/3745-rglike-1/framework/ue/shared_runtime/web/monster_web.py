"""Observe native spider AOEs in existing scan passes. No hit or activation replay."""
BASE = "/Game/DungeonCrawler/Aoe/AoeDefine/"
WEB_TYPES = (
    BASE+"GiantSpider/BP_GiantSpider_CobWeb.BP_GiantSpider_CobWeb_C",
    BASE+"GiantSpider/BP_GiantSpider_CobWeb_Nightmare.BP_GiantSpider_CobWeb_Nightmare_C",
    BASE+"IceGiantSpider/BP_IceGiantSpider_SpiderWeb.BP_IceGiantSpider_SpiderWeb_C",
)
TAGS = ("State.ActorStatus.Debuff.MoveSpeed", "State.ActorStatus.Debuff.Monster.GiantSpider.CobWebSlow",
        "State.Immune.Debuff.MoveSpeed")
MARKER = 'L.add_function_graph(bp,"ObserveMonsterWeb3745")'
COMPILE = 'assert L.compile_blueprint(bp), [str(L.get_node_title(n)) for n in g.list_nodes_with_errors()]'


def install(source):
    if MARKER in source:
        if source.count(MARKER) != 1 or AREA_ROUTE not in source or any(path not in source for path in WEB_TYPES):
            raise ValueError("Incomplete monster web observer")
        return source

    def replace(anchor, replacement):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError("Expected single monster web anchor " + anchor)
        source = source.replace(anchor, replacement)

    field = '    "IdentityPawnClass3744": L.get_class_reference_type(u.Actor),'
    replace(field, '    "MonsterWebSeen3745": L.get_array_type(L.get_basic_type_by_name("string")),\n'+field)
    graph = 'L.add_function_graph(bp, "ObserveActorIdentity3744")'
    replace(graph, MARKER+'''
mw_editor=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveMonsterWeb3745")
mw_editor.add_graph_input_parameter("Subject",L.get_object_reference_type(u.Actor))
''' + graph)
    rogue = "def build_rgl_combat():" in source
    # Both old equipment and combat selectors enumerate Character only. The
    # capsule snapshot includes the AOE actor itself and is already bounded
    # to contacts with this player. Never touch the combat goal counter.
    replace(MARKER, AREA_ROUTE + "\n" + MARKER)
    body = BODY.replace("@TYPES@", repr(WEB_TYPES)).replace("@ROGUE@", repr(rogue))
    replace(COMPILE, body+"\n"+COMPILE)
    return source


AREA_ROUTE = '''
def web_observe_area(edge,subject):
    path=crypt_soft_class_name(crypt_actor_class(subject))
    area,_=branch(edge,value("KismetStringLibrary","StartsWith",SourceString=path,
                             InPrefix="/Game/DungeonCrawler/Aoe/AoeDefine/"))
    after(area,call(manager_class,"ObserveMonsterWeb3745",Subject=subject))
'''

BODY = '''
g=u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveMonsterWeb3745")
mw_actor=entry()[0],"Subject"
mw_pawn=get("RoundPawn3744")
mw_edge,_=branch(entry(),valid(mw_actor))
mw_edge,_=branch(mw_edge,valid(mw_pawn))
_,mw_edge=branch(mw_edge,get("EndingRound3744"))
mw_edge,_=branch(mw_edge,equal(mw_pawn,value("GameplayStatics","GetPlayerPawn",PlayerIndex="0")))
mw_edge,_=branch(mw_edge,crypt_bool("Less_IntInt",A=length(get("MonsterWebSeen3745")),B="48"))
mw_path=crypt_soft_class_name(crypt_actor_class(mw_actor))
mw_types=@TYPES@
mw_regular,mw_other=branch(mw_edge,value("KismetStringLibrary","EqualEqual_StrStr",A=mw_path,B=mw_types[0]))
mw_night,mw_other=branch(mw_other,value("KismetStringLibrary","EqualEqual_StrStr",A=mw_path,B=mw_types[1]))
mw_ice,_=branch(mw_other,value("KismetStringLibrary","EqualEqual_StrStr",A=mw_path,B=mw_types[2]))
for mw_edge,mw_shape in ((join(mw_regular,mw_night),"Box"),(mw_ice,"Sphere")):
    mw_volume=value("Actor","GetComponentByClass",self=mw_actor,ComponentClass="/Script/Engine."+mw_shape+"Component")
    mw_capsule=value("Actor","GetComponentByClass",self=mw_pawn,ComponentClass="/Script/Engine.CapsuleComponent")
    mw_player_asc=value(boss_gas,"GetAbilitySystemComponent",Actor=mw_pawn)
    for mw_object in (mw_volume,mw_capsule,mw_player_asc):
        mw_edge,_=branch(mw_edge,valid(mw_object))
    mw_profile=value("PrimitiveComponent","GetCollisionProfileName",self=mw_volume)
    mw_row=crypt_actor_field("MonsterWeb3745","actor",hallway_text("object",mw_actor))
    mw_row=crypt_actor_field(mw_row,"class",mw_path)
    mw_row=crypt_actor_field(mw_row,"profile",value("KismetStringLibrary","Conv_NameToString",InName=mw_profile))
    for mw_label,mw_flag in (
        ("collision",value("Actor","GetActorEnableCollision",self=mw_actor)),
        ("query",value("PrimitiveComponent","K2_IsQueryCollisionEnabled",self=mw_volume)),
        ("touch",value("PrimitiveComponent","IsOverlappingComponent",self=mw_volume,OtherComp=mw_capsule)),
        ("asc",valid(value(boss_gas,"GetAbilitySystemComponent",Actor=mw_actor))),
        ("move",boss_tag(mw_player_asc,"State.ActorStatus.Debuff.MoveSpeed")),
        ("giant",boss_tag(mw_player_asc,"State.ActorStatus.Debuff.Monster.GiantSpider.CobWebSlow")),
        ("immune",boss_tag(mw_player_asc,"State.Immune.Debuff.MoveSpeed"))):
        mw_row=crypt_actor_field(mw_row,mw_label,hallway_text("bool",mw_flag))
    _,mw_edge=branch(mw_edge,crypt_actor_contains("MonsterWebSeen3745",mw_row))
    if @ROGUE@:
        mw_edge=append(mw_edge,"MonsterWebSeen3745",mw_row)
        after(mw_edge,call(manager_class,"QueueSkillTrace3745",Row=crypt_actor_field(
            mw_row,"worldSeconds",hallway_text("real",now()))))
    else:
        mw_edge,_=branch(mw_edge,valid(get("IdentityRecord3744")))
        mw_edge,_=branch(mw_edge,plan_eq("IdentityMatch3744",get("PlanMatch")))
        mw_edge=append(mw_edge,"MonsterWebSeen3745",mw_row)
        identity_record(mw_edge,mw_row,identity_common())
'''
