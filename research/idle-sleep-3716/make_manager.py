"""Author the 3716 actor using the stock Unreal 5.8 Blueprint graph editor."""
import unreal as u

L = u.BlueprintEditorLibrary
ROOT = "/Game/DNDLocal/Performance/"
AI = "/Script/AIModule.AIController"
ENG = "/Script/Engine."
BRAIN = "/Script/AIModule.BrainComponent"
SAVE = ROOT + "BP_DNDIdleSample"
bp = L.create_blueprint_asset_with_parent(ROOT + "BP_DNDIdleSleep", u.Actor)
samples = u.EditorAssetLibrary.load_asset(SAVE) if u.EditorAssetLibrary.does_asset_exist(SAVE) else L.create_blueprint_asset_with_parent(SAVE, u.SaveGame)
integer = L.get_basic_type_by_name("int")
brtype = L.get_object_reference_type(u.BrainComponent)
for name in ["Sleeping", "Woken", "NewSleeps", "Scan"]:
    if name in [str(x) for x in L.list_member_variable_names(samples,False)]: continue
    assert L.add_member_variable(samples, name, L.get_array_type(integer))
assert L.compile_blueprint(samples)
assert u.EditorAssetLibrary.save_loaded_asset(samples)
sampleclass = L.generated_class(samples)
for name in ["Owned", "Kept", "FarPreviously", "FarNow"]:
    assert L.add_member_variable(bp, name, L.get_array_type(brtype))
for name in ["Scan", "Woken", "NewSleeps"]:
    assert L.add_member_variable(bp, name, integer)
assert L.add_member_variable(bp, "Samples", L.get_object_reference_type(sampleclass))
assert L.compile_blueprint(bp)
g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp, "EventGraph")

def event(name):
    return g.find_event_node(name) or L.add_event_override(bp, name, u.IntPoint(0,0))
def call(owner, name):
    path = (owner if owner.startswith("/") else ENG+owner) + ":" + name
    n = g.add_call_function_node(path)
    assert n, path
    return n
def pin(n, name, output=False):
    pins = L.list_output_pins(n) if output else L.list_input_pins(n)
    for p in pins:
        if str(p.get_pin_name()) == name: return p
    raise ValueError((n.get_name(),name,[str(p.get_pin_name()) for p in pins]))
def inp(n,name,value):
    p=pin(n,name)
    if isinstance(value,tuple):
        q=pin(*value,output=True)
        assert q.try_create_connection(p),(q.get_pin_name(),n.get_name(),name)
    else:
        assert p.set_pin_value(str(value)),(n.get_name(),name,value)
def result(n,k="ReturnValue"): return (n,k)
def args(n, **kw):
    for k,v in kw.items(): inp(n,k,v)
    return n
def chain(src,dest,k="execute"):
    inp(dest,k,src if isinstance(src,tuple) else result(src,"then"))
    return result(dest,"then")
def branch(src,cond):
    n=args(g.add_branch_node(),Condition=cond)
    chain(src,n)
    return result(n,"then"),result(n,"else")
def fun(owner,name,**kw): return args(call(owner,name),**kw)
def pure(owner,name,**kw): return result(fun(owner,name,**kw))
def math(name,**kw): return pure("KismetMathLibrary",name,**kw)
def valid(obj): return pure("KismetSystemLibrary","IsValid",Object=obj)
def get(name,owner="",target=None):
    n=g.add_get_member_variable_node(name,owner)
    assert n,(name,owner)
    if target: inp(n,"self",target)
    return result(n,name)
def setvar(src,name,value):
    n=g.add_set_member_variable_node(name)
    inp(n,name,value)
    return chain(src,n)
def arr(name,source,item=None):
    n=fun("KismetArrayLibrary","Array_"+name,TargetArray=source)
    if item: inp(n,"ItemToFind" if name=="Contains" else "NewItem",item)
    return n
def loop(src,items):
    n=g.add_macro_node("/Engine/EditorBlueprintResources/StandardMacros.StandardMacros:ForEachLoop")
    assert n
    inp(n,"Array",items)
    chain(src,n,"Exec")
    return result(n,"LoopBody"),result(n,"Array Element"),result(n,"Completed")
def inc(src,name):
    return setvar(src,name,math("Add_IntInt",A=get(name),B="1"))
def toggle(src,comp,on):
    return chain(src,fun("ActorComponent","SetComponentTickEnabled",self=comp,bEnabled=str(on).lower()))
def alltrue(*values):
    combined=values[0]
    for value in values[1:]: combined=math("BooleanAND",A=combined,B=value)
    return combined
def neg(value): return math("Not_PreBool",A=value)

begin=event("ReceiveBeginPlay")
start=chain(begin,fun("Actor","SetActorTickInterval",TickInterval="1"))
new=fun("GameplayStatics","CreateSaveGameObject",SaveGameClass=sampleclass.get_path_name())
setvar(chain(start,new),"Samples",result(new))
tick=event("ReceiveTick")
src=inc(tick,"Scan")
for name in ("Kept","FarNow"): src=chain(src,arr("Clear",get(name)))
player=pure("GameplayStatics","GetPlayerPawn",PlayerIndex="0")
enum=fun("GameplayStatics","GetAllActorsOfClass",ActorClass=AI)
src=chain(src,enum)
process,controller,cleanup=loop(src,result(enum,"OutActors"))
pawn=pure("Controller","K2_GetPawn",self=controller)
brain=get("BrainComponent",AI,controller)
bb=get("Blackboard",AI,controller)
process,_=branch(process,alltrue(valid(player),valid(pawn),valid(brain),valid(bb)))
dist=pure("Actor","GetDistanceTo",self=pawn,OtherActor=player)
focus=pure(AI,"GetFocusActor",self=controller)
target=lambda key: pure("/Script/AIModule.BlackboardComponent","GetValueAsObject",self=bb,KeyName=pure("KismetSystemLibrary","MakeLiteralName",Value=key))
move=pure(AI,"GetMoveStatus",self=controller)
idle=alltrue(neg(valid(target("TargetActor"))),neg(valid(target("CandidateActor"))),
             neg(valid(focus)),math("EqualEqual_ByteByte",A=move,B="0"),
             math("Less_DoubleDouble",A=math("VSizeSquared",A=pure("Actor","GetVelocity",self=pawn)),B="1"),
             neg(pure("Pawn","IsPlayerControlled",self=pawn)),
             pure(BRAIN,"IsRunning",self=brain),neg(pure(BRAIN,"IsPaused",self=brain)))
pawn_class=pure("GameplayStatics","GetObjectClass",Object=pawn)
soft=pure("KismetSystemLibrary","Conv_ClassToSoftClassReference",Class=pawn_class)
class_path=pure("KismetSystemLibrary","Conv_SoftClassReferenceToString",SoftClassReference=soft)
monster=pure("KismetStringLibrary","StartsWith",SourceString=class_path,InPrefix="/Game/DungeonCrawler/Characters/Monster/")
process,_=branch(process,monster)
process,_=branch(process,idle)
process,_=branch(process,math("Greater_IntInt",A=get("Scan"),B="60"))
owned,fresh=branch(process,result(arr("Contains",get("Owned"),brain)))
def keep(src): return chain(src,arr("Add",get("Kept"),brain))
stay,_=branch(owned,math("Greater_DoubleDouble",A=dist,B="4800"))
stay,_=branch(stay,neg(pure("ActorComponent","IsComponentTickEnabled",self=brain)))
keep(stay)
far,_=branch(fresh,alltrue(math("Greater_DoubleDouble",A=dist,B="6400"),
                            pure("ActorComponent","IsComponentTickEnabled",self=brain)))
far=chain(far,arr("Add",get("FarNow"),brain))
sleep,_=branch(far,result(arr("Contains",get("FarPreviously"),brain)))
sleep=toggle(sleep,brain,False)
sleep,_=branch(sleep,neg(pure("ActorComponent","IsComponentTickEnabled",self=brain)))
keep(inc(sleep,"NewSleeps"))

restore,old,done=loop(cleanup,get("Owned"))
wake,_=branch(restore,alltrue(valid(old),neg(result(arr("Contains",get("Kept"),old)))))
wake,_=branch(wake,neg(pure("ActorComponent","IsComponentTickEnabled",self=old)))
wake=toggle(wake,old,True)
wake,_=branch(wake,pure("ActorComponent","IsComponentTickEnabled",self=old))
inc(wake,"Woken")
done=setvar(done,"Owned",get("Kept"))
done=setvar(done,"FarPreviously",get("FarNow"))
done,_=branch(done,math("EqualEqual_IntInt",A=math("Percent_IntInt",A=get("Scan"),B="15"),B="0"))
done,_=branch(done,valid(get("Samples")))
for name in ("Sleeping","Woken","NewSleeps","Scan"):
    val=result(arr("Length",get("Owned"))) if name=="Sleeping" else get(name)
    history=get(name,sampleclass.get_path_name(),get("Samples"))
    done=chain(done,arr("Add",history,val))
save=fun("GameplayStatics","SaveGameToSlot",SaveGameObject=get("Samples"),SlotName="DNDIdleSleep3716",UserIndex="0")
done=chain(done,save)
done=setvar(done,"Woken","0")
setvar(done,"NewSleeps","0")
end=event("ReceiveEndPlay")
restore,old,_=loop(end,get("Owned"))
restore,_=branch(restore,valid(old))
toggle(restore,old,True)
assert L.compile_blueprint(bp), [n.get_name() for n in g.list_nodes_with_errors()]
assert u.EditorAssetLibrary.save_loaded_asset(bp)
u.log("DND idle manager compiled and saved: "+str(len(g.list_all_nodes()))+" nodes")



