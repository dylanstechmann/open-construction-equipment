# SPDX-License-Identifier: Apache-2.0
"""Render the room's withdrawal snapshot using Blender's Python."""

import sys
from pathlib import Path

import bpy
from mathutils import Vector


def render(source: Path, target: Path) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source))
    scene = bpy.context.scene
    ceiling = scene.objects["ceiling"]
    ceiling.hide_render = True
    cartridge = scene.objects["water-original"]
    crawler = scene.objects["crawler"]
    assert (cartridge.location.xy - crawler.location.xy).length < .2

    camera_data = bpy.data.cameras.new("Gallery cutaway")
    camera = bpy.data.objects.new("Gallery cutaway", camera_data)
    scene.collection.objects.link(camera)
    camera_data.type = "ORTHO"
    camera_data.ortho_scale = 9.65
    camera.location = (8.45, -7.3, 8.9)
    camera.rotation_euler = (Vector((2.94, 2.04, .68)) - camera.location).to_track_quat("-Z", "Y").to_euler()
    scene.camera = camera

    scene.world = bpy.data.worlds.new("Room study")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = (.13, .19, .23, 1)
    background.inputs["Strength"].default_value = .65
    for name, location, energy, size in (
        ("Key", (1.25, -.9, 7.5), 920, 6.5),
        ("Fill", (6.0, 4.4, 5.8), 640, 5.0),
    ):
        data = bpy.data.lights.new(name, "AREA")
        data.energy = energy
        data.size = size
        light = bpy.data.objects.new(name, data)
        scene.collection.objects.link(light)
        light.location = location
        light.rotation_euler = (Vector((3.8, 2.4, .7)) - light.location).to_track_quat("-Z", "Y").to_euler()

    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 40
    scene.cycles.use_denoising = False
    scene.view_settings.view_transform = "Standard"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 860
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "JPEG"
    scene.render.image_settings.quality = 92
    scene.render.filepath = str(target)
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    cli_args = sys.argv[sys.argv.index("--") + 1:]
    render(*(Path(argument).resolve() for argument in cli_args))
