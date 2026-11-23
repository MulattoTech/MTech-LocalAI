"""Opt-in synthetic Blender qualification; no model-generated Python execution.

Run with a trusted Blender executable, --factory-startup and --disable-autoexec.
Creates a new editable scene and small CPU-rendered preview under ignored .state.
This is a creative integration probe, not an unrestricted scene-authoring tool.
"""
from pathlib import Path
import json
import math
import time
import uuid

import bpy
from mathutils import Vector

def material(name, color, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = 0.32
    return mat

def aim(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()

def main():
    start = time.perf_counter()
    root = Path(__file__).resolve().parents[1] / ".state"
    root.mkdir(exist_ok=True)
    out = root / ("blender-probe-" + uuid.uuid4().hex)
    out.mkdir(exist_ok=False)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    bpy.ops.mesh.primitive_cube_add(size=1.6, location=(-1, 0, 0.8))
    cube = bpy.context.object
    cube.name = "Editable blue cube"
    cube.rotation_euler.z = math.radians(22)
    cube.data.materials.append(material("Cobalt", (0.025, 0.22, 0.65), 0.35))
    bevel = cube.modifiers.new("Editable rounded edges", "BEVEL")
    bevel.width = 0.09
    bevel.segments = 4
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.8, location=(1, 0.15, 0.8))
    sphere = bpy.context.object
    sphere.name = "Editable amber sphere"
    sphere.data.materials.append(material("Amber", (0.85, 0.29, 0.04), 0.25))
    for poly in sphere.data.polygons:
        poly.use_smooth = True
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, -0.025))
    floor = bpy.context.object
    floor.name = "Editable studio floor"
    floor.data.materials.append(material("Slate", (0.12, 0.14, 0.18)))
    bpy.ops.object.camera_add(location=(4.8, -7, 3.7))
    camera = bpy.context.object
    aim(camera, (0, 0, 0.7))
    camera.data.lens = 48
    scene.camera = camera
    for name, location, power, size in (
        ("Key", (0, -3.5, 5), 850, 4),
        ("Fill", (4, 1, 3), 450, 3),
        ("Rim", (-3, 2, 4), 600, 2),
    ):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = name
        light.data.energy = power
        light.data.shape = "DISK"
        light.data.size = size
        aim(light, (0, 0, 0.7))
    scene.world = bpy.data.worlds.new("Synthetic studio world")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes.get("Background").inputs[0].default_value = (0.16,0.16,0.16,1)
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.render.resolution_x = 320
    scene.render.resolution_y = 240
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(out / "preview.png")
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 4
    blend = out / "synthetic-studio.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    bpy.ops.render.render(write_still=True)
    # Verify the editable artifact independently by reopening it without scripts.
    bpy.ops.wm.open_mainfile(filepath=str(blend), load_ui=False, use_scripts=False)
    objects = bpy.context.scene.objects
    if sum(obj.type == "MESH" for obj in objects) != 3 or len(bpy.data.materials) < 3:
        raise RuntimeError("editable artifact verification failed")
    preview = out / "preview.png"
    with preview.open("rb") as f:
        header = f.read(24)
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR" or tuple(int.from_bytes(header[i:i+4],"big") for i in (16,20)) != (320,240):
        raise RuntimeError("preview verification failed")
    print("SATELLIGENCE_BLENDER_PROBE " + json.dumps({
        "blender_version": bpy.app.version_string, "blend": str(blend),
        "preview": str(preview), "blend_bytes": blend.stat().st_size,
        "preview_bytes": preview.stat().st_size, "meshes": 3,
        "materials": len(bpy.data.materials), "render_device": "CPU",
        "elapsed_seconds": round(time.perf_counter()-start,3)
    }), flush=True)

if __name__ == "__main__":
    main()
