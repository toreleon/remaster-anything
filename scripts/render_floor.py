"""Render the exported GLB under studio lights with Blender's CPU renderer."""

import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector


def aim_at_floor(obj):
    obj.rotation_euler = (-obj.location).to_track_quat("-Z", "Y").to_euler()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    if not bpy.app.background:
        parser.error("Run this script in a new background Blender process.")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.model.resolve()))
    floor = next(obj for obj in bpy.context.selected_objects if obj.type == "MESH")
    radius = max(floor.dimensions) / 2
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("Studio ambient light")
    scene.world.color = (0.28, 0.30, 0.34)

    bpy.ops.mesh.primitive_plane_add(size=radius * 100, location=(0, 0, -radius * 0.012))
    ground = bpy.data.materials.new("Slate backdrop")
    ground.diffuse_color = (0.028, 0.036, 0.046, 1)
    bpy.context.object.data.materials.append(ground)

    for name, position, color, size, power in (
        ("Softbox", (-0.6, -1.0, 1.9), (1.0, 0.92, 0.82), 1.3, 55),
        ("Edge light", (0.6, 1.4, 1.0), (0.75, 0.87, 1.0), 0.85, 80),
        ("Fill light", (1.4, -0.15, 0.8), (0.86, 0.96, 1.0), 1.0, 32),
    ):
        bpy.ops.object.light_add(type="AREA", location=Vector(position) * radius)
        lamp = bpy.context.object
        lamp.name = name
        lamp.data.color = color
        lamp.data.size = size * radius
        lamp.data.energy = power * radius**2
        aim_at_floor(lamp)

    bpy.ops.object.camera_add(location=Vector((0.7, -1.6, 1.45)) * radius)
    scene.camera = bpy.context.object
    scene.camera.data.type = "ORTHO"
    scene.camera.data.ortho_scale = radius * 2.32
    scene.camera.data.clip_end = radius * 100
    aim_at_floor(scene.camera)

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 48
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 960
    scene.render.resolution_y = 640
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(args.output.resolve())
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
