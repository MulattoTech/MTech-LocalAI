"""Fixed trusted Blender worker for Satelligence's synthetic creative broker.

Run only with the reviewed executable, factory startup and autoexec disabled.
The arguments are host-controlled mode and newly owned staging directory.
No generated Python, file imports, existing project edits or arbitrary paths.
"""
from pathlib import Path
import hashlib
import json
import math
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from satelligence_creative import validate_spec, _read, _root, _write, _canonical

import bpy
from mathutils import Vector


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def material(name, rgb):
    m = bpy.data.materials.new(name)
    color = tuple(c / 255 for c in rgb) + (1.0,)
    m.diffuse_color = color
    m.use_nodes = True
    shader = m.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = 0.45
    return m


def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def object_position(obj):
    return (obj["xy"][0] / 100, obj["xy"][1] / 100, obj["size"] / 200)


def build(out, spec):
    require(not (out / "scene.blend").exists() and not (out / "preview.png").exists(),
            "fresh output required")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.filepaths.save_version = 0
    scene = bpy.context.scene
    for item in spec["objects"]:
        size = item["size"] / 100
        location = object_position(item)
        if item["primitive"] == "cube":
            bpy.ops.mesh.primitive_cube_add(size=size, location=location)
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16,
                                                radius=size/2, location=location)
        obj = bpy.context.object
        obj.name = "Object-" + item["id"]
        obj.data.name = "Mesh-" + item["id"]
        obj.data.materials.append(material("Material-" + item["id"], item["rgb"]))
        if item["primitive"] == "sphere":
            for polygon in obj.data.polygons:
                polygon.use_smooth = True
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0,0,-0.02))
    floor = bpy.context.object
    floor.name = "Studio floor"
    floor.data.materials.append(material("Studio floor material", [46,54,66]))
    bpy.ops.object.camera_add(location=(6,-8,6))
    camera = bpy.context.object
    camera.name = "Studio camera"
    aim(camera, (0,0,0.55))
    camera.data.lens = 38
    scene.camera = camera
    for name, location, power, size in (
        ("Studio key",(0,-4,6),1000,4),
        ("Studio fill",(5,1,4),650,3),
        ("Studio rim",(-4,3,5),800,3),
    ):
        bpy.ops.object.light_add(type="AREA",location=location)
        lamp=bpy.context.object
        lamp.name=name
        lamp.data.energy=power
        lamp.data.shape="DISK"
        lamp.data.size=size
        aim(lamp,(0,0,0.5))
    scene.world=bpy.data.worlds.new("Studio world")
    scene.world.use_nodes=True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value=(0.17,0.17,0.17,1)
    scene.render.engine="CYCLES"
    scene.cycles.device="CPU"
    scene.cycles.samples=8
    scene.render.resolution_x=spec["width"]
    scene.render.resolution_y=spec["height"]
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format="PNG"
    scene.render.image_settings.color_mode="RGBA"
    scene.render.threads_mode="FIXED"
    scene.render.threads=4
    scene.render.filepath="//preview.png"
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"scene.blend"))
    # Resolve output explicitly after saving a portable relative render path.
    scene.render.filepath=str(out/"preview.png")
    bpy.ops.render.render(write_still=True)


def near_vector(actual, expected, tolerance=0.002):
    return len(actual)==len(expected) and all(abs(a-b)<=tolerance for a,b in zip(actual,expected))


def verify(out, spec, raw):
    require(not (out/"verification.json").exists(),"fresh verification required")
    bpy.ops.wm.open_mainfile(filepath=str(out/"scene.blend"),load_ui=False,use_scripts=False)
    scene=bpy.context.scene
    meshes={o.name:o for o in scene.objects if o.type=="MESH"}
    require(set(meshes)=={"Studio floor", *("Object-"+x["id"] for x in spec["objects"])},
            "editable mesh identity mismatch")
    expected_materials={"Studio floor material", *("Material-"+x["id"] for x in spec["objects"])}
    require({m.name for m in bpy.data.materials}==expected_materials,"material identity mismatch")
    for item in spec["objects"]:
        obj=meshes["Object-"+item["id"]]
        size=item["size"]/100
        require(obj.data.name=="Mesh-"+item["id"] and obj.library is None and obj.data.library is None
                and near_vector(obj.location,object_position(item))
                and near_vector(obj.dimensions,(size,size,size),.015)
                and len(obj.modifiers)==0 and len(obj.data.materials)==1,
                "editable object geometry mismatch")
        require(len(obj.data.vertices)==8 if item["primitive"]=="cube" else
                len(obj.data.vertices)>=100,"unexpected primitive topology")
        mat=obj.data.materials[0]
        color=tuple(c/255 for c in item["rgb"])+(1.0,)
        require(mat.name=="Material-"+item["id"] and near_vector(mat.diffuse_color,color)
                and near_vector(mat.node_tree.nodes.get("Principled BSDF").inputs["Base Color"].default_value,color),
                "editable material mismatch")
    require(len(meshes["Studio floor"].data.vertices)==4,"floor topology mismatch")
    require({o.name for o in scene.objects if o.type=="LIGHT"}==
            {"Studio key","Studio fill","Studio rim"} and scene.camera is not None
            and scene.camera.name=="Studio camera" and
            len(scene.objects)==len(meshes)+4,"studio object mismatch")
    require(scene.render.engine=="CYCLES" and scene.cycles.device=="CPU" and
            scene.cycles.samples==8 and scene.render.threads==4 and
            scene.render.threads_mode=="FIXED" and
            (scene.render.resolution_x,scene.render.resolution_y)==(spec["width"],spec["height"])
            and scene.render.resolution_percentage==100 and scene.render.filepath=="//preview.png",
            "render bounds mismatch")
    require(not bpy.data.libraries and not bpy.data.texts and
            not any(im.source=="FILE" for im in bpy.data.images),"unexpected external asset or script")
    report={"mesh_objects":len(meshes),"materials":len(bpy.data.materials),
            "size":[spec["width"],spec["height"]],"blender_version":bpy.app.version_string,
            "render_device":"CPU","scene_verified":True,
            "spec_sha256":hashlib.sha256(raw).hexdigest()}
    _write(out/"verification.json",_canonical(report))


def main():
    require(tuple(bpy.app.version)==(5,3,0),"unqualified Blender version")
    require("--" in sys.argv,"missing fixed worker arguments")
    args=sys.argv[sys.argv.index("--")+1:]
    require(len(args)==2 and args[0] in ("build","verify"),"unsupported worker mode")
    out=_root(Path(args[1]))
    require(out.name.startswith(".pending-") and Path.cwd().resolve()==out,"owned staging directory required")
    raw=_read(out/"spec.json",16384)
    require(validate_spec(raw)==raw,"noncanonical approved specification")
    spec=json.loads(raw)
    require(spec["kind"]=="scene","scene operation required")
    if args[0]=="build":
        build(out,spec)
    else:
        verify(out,spec,raw)


if __name__=="__main__":
    main()
