"""Augment the existing GAS callbacks. No damage formula or combat writes."""


def install(source):
    marker = "# SharedDamageTrace3745"
    def change(old, new):
        nonlocal source
        if source.count(old) != 1:
            raise ValueError(f"damage trace anchor count {source.count(old)}: {old!r}")
        source = source.replace(old, new)

    def mode_fields():
        base = '    row=crypt_actor_field(row,"devImmune",hallway_text("bool",get("DevProtected3745")))'
        fatal = '    row=crypt_actor_field(row,"devFatal",hallway_text("bool",get("RglDevFatal3745")))'
        if 'get("RglDevFatal3745")' in source and fatal not in source:
            change(base, base + "\n" + fatal)
        return source

    if marker in source:
        return mode_fields()

    change('    "SkillTraceNextDamage3745": L.get_basic_type_by_name("real"),',
           '    "SharedTraceHealth3745": L.get_struct_type(u.GameplayAttribute.static_struct()),')
    bound = '    bound=after(bound,call(L.generated_class(bp).get_path_name(),"AttachSkillEffects3745"))'
    change(bound, '    bound=store(bound,"SharedTraceHealth3745",attr)\n' + bound)
    start = '    g = u.BlueprintGraphEditor.get_graph_editor_by_name(bp,"ObserveSkillTraceHealth3745")'
    # Invalidate the previous candidate even on a heal or a rejected sample.
    change(start + '\n    _,source = branch(entry(),get("EndingRound3744"))',
           start + '''
    # SharedDamageTrace3745
    source = store(entry(),"SkillTraceHitSeen3745","false")
    _,source = branch(source,get("EndingRound3744"))''')
    change('''    damage,_ = branch(damage,value("KismetMathLibrary","GreaterEqual_DoubleDouble",
        A=now(),B=get("SkillTraceNextDamage3745")))
    damage = store(damage,"SkillTraceNextDamage3745",value("KismetMathLibrary","Add_DoubleDouble",A=now(),B="0.50"))
    damage = store(damage,"SkillTraceDamageCount3745",value("KismetMathLibrary","Add_IntInt",''',
           '''    damage = store(join(lethal,damage),"SkillTraceDamageCount3745",value("KismetMathLibrary","Add_IntInt",''')
    change('    damage=store(join(lethal,damage),"SkillTraceHitAt3745",now())',
           '''    row=crypt_actor_field(row,"sample",value("KismetStringLibrary","Conv_IntToString",InInt=get("SkillTraceDamageCount3745")))
    row=crypt_actor_field(row,"devImmune",hallway_text("bool",get("DevProtected3745")))
    damage=store(damage,"SkillTraceHitAt3745",now())''')
    change('    queued=after(flow,call(manager,"QueueSkillTrace3745",Row=row))',
           '''    row=crypt_actor_field(row,"sample",value("KismetStringLibrary","Conv_IntToString",InInt=get("SkillTraceDamageCount3745")))
    context=info,"ReturnValue"
    row=crypt_actor_field(row,"hasHit",hallway_text("bool",value(api,"EffectContextHasHitResult",EffectContext=context)))
    hit=call("GameplayStatics","BreakHitResult",Hit=value(api,"EffectContextGetHitResult",EffectContext=context))
    row=crypt_actor_field(row,"bone",value("KismetStringLibrary","Conv_NameToString",InName=(hit,"HitBoneName")))
    row=crypt_actor_field(row,"component",hallway_text("object",(hit,"HitComponent")))
    measured,unknown=branch(flow,value(api,"IsValid",Attribute=get("SharedTraceHealth3745")))
    fallback=after(unknown,call(manager,"QueueSkillTrace3745",Row=row))
    delta=call(api,"GetModifiedAttributeMagnitude",SpecHandle=spec,Attribute=get("SharedTraceHealth3745"))
    measured=after(measured,delta)
    row=crypt_actor_field(row,"specHealth",hallway_text("real",(delta,"ReturnValue")))
    queued=join(fallback,after(measured,call(manager,"QueueSkillTrace3745",Row=row)))''')
    return mode_fields()
