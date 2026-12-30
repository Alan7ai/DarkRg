"""Reconcile late connector actors at authored, already opened Crypt boundaries."""
from pathlib import Path

from crypt_layout_seams import accepted_doorways


def patch_crypt_seam_source(source):
    def edit(anchor, new):
        nonlocal source
        if source.count(anchor) != 1:
            raise ValueError(f"Unexpected Crypt seam author anchor: {anchor!r}")
        source = source.replace(anchor, new)

    doorways = accepted_doorways()
    seam_literal = next(line for line in source.splitlines() if line.startswith("crypt_seams = "))
    edit(seam_literal, f"crypt_seams = {doorways!r}")
    edit('    "CryptOpenDoorways":', '''    "CryptDoorKeepers": L.get_array_type(L.get_object_reference_type(u.Actor)),
    "CryptDoorLevels": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptDoorPeers": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptDoorProbeHistory": L.get_array_type(L.get_basic_type_by_name("string")),
    "CryptOpenDoorways":''')
    resize = 'source = after(source, call("KismetArrayLibrary", "Array_Resize", TargetArray=get("CryptOpenDoorways"), Size='
    line = next(line for line in source.splitlines() if line.startswith(resize))
    edit(line, "\n".join(line.replace("CryptOpenDoorways", field)
                         for field in ("CryptOpenDoorways", "CryptDoorKeepers", "CryptDoorLevels", "CryptDoorPeers")))
    edit('for name in ("CryptOpenDoorways", "CryptDoorPathStatus",',
         'for name in ("CryptOpenDoorways", "CryptDoorKeepers", "CryptDoorLevels", "CryptDoorPeers", "CryptDoorProbeHistory", "CryptDoorPathStatus",')
    edit('_, pending = branch(entry(), read_item("CryptOpenDoorways", idx))', 'pending = entry()')
    anchor = 'pending, second_level = crypt_stream_ready(pending, second)'
    edit(anchor, anchor + "\n" + Path(__file__).with_name("crypt_seam_repair_graph.py").read_text(encoding="utf-8"))
    anchor = 'crypt_set_item(join(double, single), "CryptOpenDoorways", idx, "true")'
    edit(anchor, '''paired = crypt_set_item(join(double, single), "CryptDoorKeepers", idx, first_actor)
paired = crypt_set_item(paired, "CryptDoorLevels", idx, first_package)
paired = crypt_set_item(paired, "CryptDoorPeers", idx, second_package)
paired = crypt_set_item(paired, "CryptOpenDoorways", idx, "true")
crypt_note_seam(paired, "CryptDoorPaired", idx)''')
    edit('''    if not ({layout["spawnModule"], "FourWayConnect"} & set(doorway["modules"])):
        continue
''', '')
    anchor = 'probe, _ = branch(entry(), crypt_near(position(get("Traveler")), where, 1700))'
    edit(anchor, '''near, far = branch(entry(), crypt_near(position(get("Traveler")), where, 900))
near, no_record = branch(near, valid(get("Record")))
near, full = branch(near, crypt_bool("Less_IntInt", A=floor1_count("CryptDoorProbeHistory"), B=str(3 * len(crypt_seams))))
after_audit = [far, no_record, full]
height = "(X=0,Y=0,Z=55)"
trace = call("KismetSystemLibrary", "LineTraceSingle",
             Start=crypt_bool("Add_VectorVector", A=a, B=height),
             End=crypt_bool("Add_VectorVector", A=b, B=height),
             TraceChannel="TraceTypeQuery1", bTraceComplex="false", DrawDebugType="None", bIgnoreSelf="true")
hit, clear = branch(after(near, trace), (trace, "ReturnValue"))
parts = call("GameplayStatics", "BreakHitResult", Hit=(trace, "OutHit"))
actor = parts, "HitActor"
hit_player, hit = branch(hit, equal(actor, get("Traveler")))
after_audit.append(hit_player)
for edge, detail in ((hit, value("KismetStringLibrary", "Concat_StrStr",
        A=value("KismetSystemLibrary", "GetPathName", Object=actor),
        B=value("KismetSystemLibrary", "GetObjectName", Object=(parts, "HitComponent")))), (clear, "clear")):
    line = value("KismetStringLibrary", "Concat_StrStr", A=value("KismetStringLibrary", "Conv_IntToString", InInt=idx),
                 B=value("KismetStringLibrary", "Concat_StrStr", A=" | ", B=detail))
    seen, first = branch(edge, value("KismetArrayLibrary", "Array_Contains", TargetArray=get("CryptDoorProbeHistory"),
                                ItemToFind=line))
    saved, failed = floor1_save(floor1_record(append(first, "CryptDoorProbeHistory", line), "CryptDoorCrossing", line))
    after_audit.extend((seen, saved, failed))
probe, _ = branch(join(*after_audit), crypt_near(position(get("Traveler")), where, 1700))''')
    return source
