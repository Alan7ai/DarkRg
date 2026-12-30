"""Create initial skinned previews from the two exported A-pose meshes."""
import json, math, runpy, struct
from pathlib import Path

root = Path(__file__).resolve().parents[2]
matrix = runpy.run_path(str(root / "tools/bind-deepseek-footman-glb.py"))
for character in ("claude", "gpt"):
    branch = root / f"research/{character}-model-branch"
    source, = (branch / "Input").glob("0*.glb")
    raw = source.read_bytes()
    size, = struct.unpack_from("<I", raw, 12)
    model = json.loads(raw[20:20+size])
    data = bytearray(raw[28+size:])
    bones = json.loads((branch / "native-reference-pose.json").read_text())["bones"]
    index = {b["name"].lower(): i for i,b in enumerate(bones)}
    nodes, world, binds = [], [], bytearray()
    base = len(model["nodes"])
    for i,b in enumerate(bones):
        x,y,z,w = b["rotation"]
        a,c,d = b["translationCm"]
        sx,sy,sz = b["scale"]
        node = dict(name=b["name"], rotation=[y,-z,-x,w], translation=[-c/100,d/100,a/100], scale=[sy,sz,sx])
        local = matrix["local"](node)
        if i:
            nodes[b["parent"]].setdefault("children", []).append(base+i)
            local = matrix["mul"](world[b["parent"]],local)
        world.append(local)
        inv = matrix["inverse"](local)
        binds.extend(struct.pack("<16f",*(inv[r][c] for c in range(4) for r in range(4))))
        nodes.append(node)

    def add(blob, component, shape, count, **bounds):
        data.extend(bytes(-len(data)%4))
        v = len(model["bufferViews"])
        model["bufferViews"].append(dict(buffer=0, byteOffset=len(data), byteLength=len(blob)))
        data.extend(blob)
        result = len(model["accessors"])
        model["accessors"].append(dict(bufferView=v, componentType=component,type=shape,count=count,**bounds))
        return result

    def blend(a,b,t):
        t = min(1,max(0,t))
        return [(a,1-t),(b,t)]

    def weights(x,y,z,wing):
        side = "l" if z <= 0 else "r"
        lateral = abs(z)
        if wing:
            return [("spine_03",1)]
        if y > .29:
            return blend("neck_01","head",(y-.29)/.06)
        if .015 < y < .29 and lateral > .115 + max(0,.20-y)*.18 and x > -.12:
            if y > .15:
                return blend(f"lowerarm_{side}",f"upperarm_{side}",(y-.15)/.1)
            return blend(f"hand_{side}",f"lowerarm_{side}",(y-.06)/.09)
        if y < -.38 and lateral < .12:
            return blend(f"foot_{side}",f"calf_{side}",(y+.49)/.09)
        if y < -.06:
            return blend(f"thigh_{side}","pelvis",.65)
        return blend("pelvis","spine_03",(y+.06)/.29)

    seen = 0
    for node in model["nodes"]:
        if "mesh" not in node:
            continue
        assert not set(node)&{"matrix","scale","rotation","translation"}
        node["skin"] = 0
        for primitive in model["meshes"][node["mesh"]]["primitives"]:
            attrs = primitive["attributes"]
            a = model["accessors"][attrs["POSITION"]]
            v = model["bufferViews"][a["bufferView"]]
            assert a["componentType"]==5126 and a["type"]=="VEC3"
            offset = v.get("byteOffset",0)+a.get("byteOffset",0)
            positions, joints, values = [],bytearray(),bytearray()
            for k in range(a["count"]):
                x,y,z = struct.unpack_from("<3f",data,offset+k*v.get("byteStride",12))
                positions.append((-x*1.78,(y+.5)*1.78,-z*1.78))
                w = weights(x,y,z,node["name"].startswith("Wing"))
                joints.extend([index[name] for name,_ in w]+[0]*(4-len(w)))
                values.extend(struct.pack("<4f",*([value for _,value in w]+[0]*(4-len(w)))))
            for key in ("NORMAL", "TANGENT"):
                if key not in attrs:
                    continue
                av = model["accessors"][attrs[key]]
                vv = model["bufferViews"][av["bufferView"]]
                width = 3 if key == "NORMAL" else 4
                assert av["componentType"] == 5126
                start = vv.get("byteOffset",0) + av.get("byteOffset",0)
                transformed = bytearray()
                for k in range(av["count"]):
                    vec = list(struct.unpack_from(f"<{width}f", data, start+k*vv.get("byteStride",4*width)))
                    vec[0], vec[2] = -vec[0], -vec[2]
                    transformed.extend(struct.pack(f"<{width}f", *vec))
                attrs[key] = add(transformed,5126,f"VEC{width}",av["count"])
            attrs["POSITION"]=add(b"".join(struct.pack("<3f",*p) for p in positions),5126,"VEC3",len(positions),
                                  min=[min(c) for c in zip(*positions)],max=[max(c) for c in zip(*positions)])
            attrs["JOINTS_0"]=add(joints,5121,"VEC4",len(positions))
            attrs["WEIGHTS_0"]=add(values,5126,"VEC4",len(positions))
            seen+=len(positions)
    if character == "gpt":
        for mat in model["materials"]:
            tint = mat.pop("emissiveFactor")
            texture = mat.pop("emissiveTexture", None)
            pbr = mat["pbrMetallicRoughness"]
            pbr.update(baseColorFactor=[v*.78 for v in tint]+[1], metallicFactor=0, roughnessFactor=.85)
            if texture:
                pbr["baseColorTexture"] = texture
    primitives = [p for mesh in model["meshes"] for p in mesh["primitives"]]
    model["meshes"] = [dict(name=character.title()+"GameFacing", primitives=primitives)]
    for node in model["nodes"]:
        node.pop("mesh",None)
        node.pop("skin",None)
    model["nodes"].extend(nodes)
    model["nodes"].append(dict(name=character.title()+"GameFacing", mesh=0, skin=0))
    model["scenes"][model.get("scene",0)]["nodes"] = [len(model["nodes"])-1]
    model["scenes"][model.get("scene",0)]["nodes"].append(base)
    model["skins"]=[dict(skeleton=base,joints=list(range(base,base+len(nodes))),
                         inverseBindMatrices=add(binds,5126,"MAT4",len(nodes)))]
    model["buffers"][0]["byteLength"]=len(data)
    encoded=json.dumps(model,separators=(",",":")).encode()
    encoded+=b" "*(-len(encoded)%4)
    result=struct.pack("<4s4I",b"glTF",2,28+len(encoded)+len(data),len(encoded),0x4e4f534a)
    result+=encoded+struct.pack("<II",len(data),0x004e4942)+data
    (branch/(character.title()+"GameFacing.glb")).write_bytes(result)
    print(character,len(nodes),seen)


