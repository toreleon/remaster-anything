"""Packed, tileable material maps for the original Prism Hall scene."""

from math import tau

import bpy
import numpy as np


def linear(hex_color):
    rgb = [int(hex_color[offset:offset + 2], 16) / 255 for offset in (0, 2, 4)]
    return tuple(value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4 for value in rgb)


def packed_image(name, values, color_space):
    height, width, _ = values.shape
    image = bpy.data.images.new(name, width, height, alpha=False)
    image.colorspace_settings.name = color_space
    rgba = np.ones((height, width, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(values, 0, 1)
    image.pixels.foreach_set(rgba.ravel())
    image.update()
    image.pack()
    return image


def material(name, color, rough=.5, metal=0, emission=0, transmission=0):
    surface = bpy.data.materials.new(name)
    surface.diffuse_color = (*linear(color), 1)
    surface.use_nodes = True
    shader = surface.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = surface.diffuse_color
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = rough
    shader.inputs["Transmission Weight"].default_value = transmission
    shader.inputs["Emission Color"].default_value = surface.diffuse_color
    shader.inputs["Emission Strength"].default_value = emission
    return surface


def texture(surface, image, inputs, normal=False):
    nodes = surface.node_tree.nodes
    links = surface.node_tree.links
    shader = nodes.get("Principled BSDF")
    sample = nodes.new("ShaderNodeTexImage")
    sample.label = image.name
    sample.image = image
    sample.location = (-590, -95 if normal else 260)
    if normal:
        decoder = nodes.new("ShaderNodeNormalMap")
        decoder.location = (-305, -85)
        links.new(sample.outputs["Color"], decoder.inputs["Color"])
        links.new(decoder.outputs["Normal"], shader.inputs["Normal"])
    for name in inputs:
        links.new(sample.outputs["Color"], shader.inputs[name])


def stone(name, color, rough, seed, size, pattern):
    surface = material(name, color, rough)
    grid = np.arange(size, dtype=np.float32) / size
    x, y = np.meshgrid(grid, grid)
    rng = np.random.default_rng(seed)
    grain = rng.normal(0, .12, x.shape)
    variation = np.zeros_like(x)
    for frequency, strength in ((1, .31), (3, .16), (7, .09), (23, .025)):
        phase = rng.uniform(0, tau, 3)
        variation += strength * np.sin(tau * frequency * x + phase[0]) * np.cos(
            tau * (frequency * y - x) + phase[1])
    seam = np.zeros_like(x)
    if pattern:
        # Four rectangular tiles with a staggered transverse joint.
        horizontal = np.abs(np.mod(y * 2 + .5, 1) - .5)
        offset = np.where(y < .5, .25, .75)
        vertical = np.abs(np.mod(x * 2 + offset, 1) - .5)
        seam = np.clip(1 - np.minimum(horizontal, vertical) / .012, 0, 1)
    base = np.asarray([int(color[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    shade = 1 + variation * .54 + grain * .36 - .58 * seam
    height = (variation * .5 + grain * .16 - seam * .6).astype(np.float32)
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) * .84
    dy = (np.roll(height, -1, 0) - np.roll(height, 1, 0)) * .84
    lengths = np.sqrt(dx * dx + dy * dy + 1)
    normals = .5 + .5 * np.stack((-dx / lengths, -dy / lengths, 1 / lengths), axis=-1)
    texture(surface, packed_image(f"{name} Base Color", base * shade[:, :, None], "sRGB"), ["Base Color"])
    texture(surface, packed_image(f"{name} Normal", normals, "Non-Color"), [], normal=True)
    return surface


def display(name, modern):
    surface = material(name, "202c40", .38, emission=1.8 if modern else .35)
    width, height = (2048, 512) if modern else (64, 16)
    x, y = np.meshgrid(np.linspace(-1, 1, width), np.linspace(-1, 1, height))
    image = np.zeros((height, width, 3))
    image[:] = [.04, .095, .135]
    image += .13 * np.clip(1 - x * x - y * y, 0, 1)[:, :, None] * [.18, .75, 1]
    for number in range(14):
        phase = number * .31
        wave = (.24 * np.sin(x * 7.2 + phase) + .11 * np.sin(x * 13 - phase * 2)) * (1 - .37 * np.abs(x))
        distance = y - wave - (number - 6.5) * .086
        highlight = np.exp(-(distance / (.009 + .003 * (number % 3))) ** 2)
        envelope = .32 + .68 * (1 - (x * x) ** 1.7)
        color = np.stack((.12 + .87 * (x > .22), .58 + .17 * (x < .22), .95 - .72 * (x > .22)), axis=-1)
        image += (highlight * envelope * (.84 - .025 * number))[:, :, None] * color
    if modern:
        raster = np.cos(x * 1170) * np.cos(y * 470)
        image *= (.89 + .08 * raster)[:, :, None]
        image += .045 * ((np.cos(x * 44) > .995) | (np.cos(y * 19) > .995))[:, :, None]
    texture(surface, packed_image(f"{name} Raster", image, "sRGB"), ["Base Color", "Emission Color"])
    return surface


def palette(modern):
    palette_values = {
        "shell": ("344254", "576578", .51, .08),
        "slate": ("1c2c39", "364857", .38, .19),
        "dark": ("172633", "354255", .36, .55),
        "bronze": ("ac7351", "8b624c", .36, .62),
        "silver": ("b0b9b7", "8a959a", .31, .64),
        "fabric": ("875b4d", "8f6e61", .86, 0),
        "ground": ("45535b", "5c6871", .56, 0),
        "dance": ("354857", "607380", .34, 0),
        "leaves": ("3b6959", "506b5e", .81, 0),
        "soil": ("201f21", "36353c", .91, 0),
    }
    surfaces = {}
    for name, (color, legacy, rough, metal) in palette_values.items():
        surfaces[name] = material(name.title(), color if modern else legacy, rough if modern else .92,
                                  metal if modern else 0)
    if modern:
        surfaces["ground"] = stone("Split-face plaza stone", "495861", .60, 56, 1024, True)
        surfaces["dance"] = stone("Polished blue basalt", "354856", .32, 12, 1024, True)
        surfaces["shell"] = stone("Cast graphite concrete", "495568", .57, 37, 1024, False)
    surfaces["aqua"] = material("Ice blue LED", "6be9fa" if modern else "60a0b2", .32, emission=5 if modern else .35)
    surfaces["warm"] = material("Amber LED", "ffb36c" if modern else "b98964", .37, emission=4 if modern else .25)
    surfaces["white"] = material("Warm white LED", "eff3e7", .31, emission=3 if modern else .35)
    surfaces["glass"] = material("Frosted cyan glazing", "bbd6dc" if modern else "4f8196", .16 if modern else .51,
                                 transmission=.92 if modern else 0)
    surfaces["display"] = display("Stage display", modern)
    return surfaces
