"""Build and render the original Prism Hall dance venue in Blender 4.3 or later."""

import argparse
from math import cos, pi, sin, tau
from pathlib import Path
import random
import sys

import _cycles
import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prism_surfaces import linear, palette


CAMERAS = {
    "floor": ((7.35, -10.1, 4.42), (0, 5.3, 2.7), 22),
    "exterior": ((23, -40.5, 9.6), (-.1, -5.20, 3.12), 33),
}


class Hall:
    def __init__(self, modern):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        self.scene = bpy.context.scene
        self.modern = modern
        self.surfaces = palette(modern)

    def collection(self, name):
        self.group = bpy.data.collections.new(name)
        self.scene.collection.children.link(self.group)

    def object(self, name, data):
        obj = bpy.data.objects.new(name, data)
        self.group.objects.link(obj)
        return obj

    def mesh(self, name, vertices, faces, surface, uv_axes=None, tile=3):
        data = bpy.data.meshes.new(name)
        data.from_pydata(vertices, [], faces)
        data.update()
        if surface:
            data.materials.append(self.surfaces[surface])
        if uv_axes and self.modern and surface in ("ground", "shell", "dance"):
            layer = data.uv_layers.new()
            for polygon, (u_axis, v_axis) in zip(data.polygons, uv_axes):
                for index in polygon.loop_indices:
                    vertex = data.vertices[data.loops[index].vertex_index].co
                    layer.data[index].uv = (vertex[u_axis] / tile, vertex[v_axis] / tile)
        return self.object(name, data)

    def block(self, name, position, size, surface, edge=0, angle=0):
        x, y, z = (length / 2 for length in size)
        vertices = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z),
                    (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
        faces = [(0, 3, 2, 1), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)]
        obj = self.mesh(name, vertices, faces, surface, [(0, 1), (0, 2), (1, 2), (0, 2), (1, 2), (0, 1)])
        obj.location = position
        obj.rotation_euler.z = angle
        if self.modern and edge:
            bevel = obj.modifiers.new("Rounded exposed edges", "BEVEL")
            bevel.width = edge
            bevel.segments = 3
            bevel.harden_normals = True
        return obj

    def plate(self, name, points, bottom, top, surface):
        count = len(points)
        vertices = [(x, y, z) for z in (bottom, top) for x, y in points]
        faces = [tuple(reversed(range(count))), tuple(range(count, count * 2))]
        for start in range(count):
            end = (start + 1) % count
            faces.append((start, end, end + count, start + count))
        uv_axes = [(0, 1), (0, 1)]
        for start, end in zip(points, points[1:] + points[:1]):
            u_axis = 0 if abs(end[0] - start[0]) > abs(end[1] - start[1]) else 1
            uv_axes.append((u_axis, 2))
        return self.mesh(name, vertices, faces, surface, uv_axes)

    def bar(self, name, start, end, width, height, surface, edge=0):
        delta = Vector(end) - Vector(start)
        obj = self.block(name, (Vector(start) + Vector(end)) / 2, (delta.length, width, height), surface, edge)
        obj.rotation_euler = delta.to_track_quat("X", "Z").to_euler()
        return obj

    def ring(self, name, radius, width, center, elevation, surface, start=0, sweep=tau):
        slices = max(2, round((96 if self.modern else 32) * sweep / tau))
        vertices = [
            (center[0] + radius_at_edge * cos(angle), center[1] + radius_at_edge * sin(angle), elevation)
            for step in range(slices + 1) for angle in [start + sweep * step / slices]
            for radius_at_edge in (radius - width / 2, radius + width / 2)
        ]
        faces = [(2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2) for i in range(slices)]
        return self.mesh(name, vertices, faces, surface, [(0, 1)] * len(faces))

    def sign(self, name, text, position, size, surface):
        data = bpy.data.curves.new(name, type="FONT")
        font_path = Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")
        if font_path.is_file():
            data.font = bpy.data.fonts.get("DejaVu Sans Bold") or bpy.data.fonts.load(str(font_path))
        data.body = text
        data.align_x = "CENTER"
        data.align_y = "CENTER"
        data.size = size
        data.space_character = 1.45
        data.extrude = .015
        data.bevel_depth = .004 if self.modern else 0
        data.materials.append(self.surfaces[surface])
        obj = self.object(name, data)
        obj.location = position
        obj.rotation_euler.x = pi / 2
        # A mesh keeps the in-world lettering portable across glTF editors.
        dependency_graph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(dependency_graph))
        transform = obj.matrix_world.copy()
        bpy.data.objects.remove(obj, do_unlink=True)
        replacement = self.object(name, mesh)
        replacement.matrix_world = transform

    def lamp(self, name, kind, position, color, energy, target, size):
        light = bpy.data.lights.new(name, kind)
        light.color = linear(color)
        light.energy = energy
        if kind == "AREA":
            light.size = size
        elif kind == "SPOT":
            light.spot_size = size
            light.spot_blend = .64
            light.shadow_soft_size = .19
        obj = self.object(name, light)
        obj.location = position
        obj.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()

    def structure(self):
        self.block("Pavilion foundation", (0, 2.5, -.18), (29, 29, .36), "shell", .10)
        self.block("Hall terrazzo", (0, 2.55, .006), (27.6, 27.6, .025), "ground")
        self.block("Rear acoustic wall", (0, 16.32, 3.7), (28.2, .45, 7.4), "shell", .10)
        self.block("West concrete wall", (-14.04, 2.56, 3.7), (.48, 27.7, 7.4), "shell", .10)
        self.block("East sill", (14.02, 2.57, .43), (.5, 27.65, .85), "shell", .08)
        self.block("East upper fascia", (14.03, 2.57, 6.65), (.52, 27.65, 1.7), "shell", .07)
        self.plate("Folded roof canopy", [(-14.7, -13.1), (-8.1, -16.8), (8.7, -16.8), (14.65, -12.15),
                                         (14.65, 16.75), (-14.7, 16.75)], 7.15, 7.55, "slate")
        self.plate("Canopy standing seam deck", [(-14.55, -12.88), (-8.02, -16.57), (8.61, -16.57),
                                                  (14.5, -12.05), (14.5, 16.58), (-14.55, 16.58)],
                   7.55, 7.63, "dark")
        if self.modern:
            canopy_lip = [(-14.67, -13.11, 7.26), (-8.10, -16.82, 7.26),
                          (8.70, -16.82, 7.26), (14.65, -12.15, 7.26)]
            for start, end in zip(canopy_lip, canopy_lip[1:]):
                self.bar("Canopy edge light", start, end, .07, .043, "warm", .009)
        for y in (-8.0, -2.8, 2.4, 7.6, 12.8):
            self.block("Crossbeam", (0, y, 6.9), (27.9, .29, .48), "dark", .055)
            self.block("Crossbeam underside", (0, y, 6.65), (27.7, .18, .04), "bronze", .02)
            for x in (-13.35, 13.35):
                self.block("Portal frame column", (x, y, 3.45), (.37, .42, 6.9), "dark", .05)
        for x in (-13, -9, -6, -3, 0, 3, 6, 9, 13):
            self.block("Roof seam", (x, 2.3, 7.65), (.075, 27.9, .045), "slate", .015)
        for y in (-8.52, -4.04, .44, 4.92, 9.4, 13.88):
            self.block("East glass bay", (14.0, y, 3.3), (.085, 4.29, 4.96), "glass", .01)
            self.block("East mullion", (13.98, y - 2.19, 3.30), (.33, .19, 5.2), "bronze", .02)
            self.block("Exterior shade fin", (14.58, y - 1.12, 3.6), (.82, .11, 5.53), "bronze", .017)
        for z in (.85, 2.13, 5.76):
            self.block("East window rail", (14.01, 2.58, z), (.27, 27.58, .11), "dark", .02)

        self.collection("Entrance")
        for side in (-1, 1):
            for center in (6.8, 11.7):
                x = center * side
                self.block("Front glass", (x, -11.45, 2.55), (4.55, .09, 4.9), "glass", .01)
                self.block("Bronze entry pier", (x + 2.36 * side, -11.53, 2.6), (.29, .45, 5.2), "bronze", .04)
            x = 3.98 * side
            self.block("Portal upright", (x, -11.71, 2.87), (.77, 1.1, 5.74), "bronze", .08, .06 * side)
            self.block("Portal light jamb", (3.54 * side, -12.285, 2.47), (.075, .045, 4.88), "aqua", .016)
        self.block("Front upper fascia", (0, -11.44, 6.51), (28.17, .59, 1.48), "shell", .12)
        self.block("Brushed header", (0, -11.75, 5.64), (8.85, 1.14, 1.12), "dark", .14)
        self.block("Portal header LED", (0, -12.32, 4.91), (7.15, .05, .067), "aqua", .018)
        self.sign("Prism Hall exterior lettering", "PRISM HALL", (0, -12.34, 5.57), 1.14, "white")
        self.block("Entry transom", (0, -12.15, 2.98), (7.1, .15, .12), "dark", .03)
        for x in (-2.32, 2.32):
            self.block("Recessed side of entry", (x, -11.96, 1.49), (2.4, .08, 2.87), "glass", .025)
            self.block("Door stile", (x / 2.04, -12.04, 1.5), (.11, .18, 2.91), "dark", .015)
        for x in (-10, -7.3, -4.6, 4.6, 7.3, 10):
            self.block("Canopy soffit rib", (x, -13.09, 7.01), (.13, 3.22, .11), "bronze", .025)
            if self.modern:
                self.block("Canopy luminous rib", (x - .2, -13.09, 6.94), (.044, 3.04, .028), "warm", .009)

    def dance_floor(self):
        self.collection("Dance floor")
        cx, cy = 0, .75
        steps = 96 if self.modern else 16
        points = [(cx + 6.55 * cos(tau * i / steps), cy + 6.55 * sin(tau * i / steps)) for i in range(steps)]
        self.plate("Raised dance deck", points, .024, .192, "dark")
        face = [(cx + 6.21 * cos(tau * i / steps), cy + 6.21 * sin(tau * i / steps)) for i in range(steps)]
        dance = self.plate("Basalt dance surface", face, .19, .213, "dance")
        dance.modifiers.new("Triangulate circular deck for tangent space", "TRIANGULATE")
        self.ring("Wide bronze inlay", 6.36, .27, (cx, cy), .215, "bronze")
        self.ring("Ice blue perimeter channel", 6.15, .054, (cx, cy), .219, "aqua")
        self.ring("Brass hairline", 5.69, .021, (cx, cy), .218, "silver")
        for side in range(12):
            start = side * tau / 12
            self.ring("Amber segment", 5.91, .065, (cx, cy), .219, "warm", start + .075, .32)
            if self.modern:
                self.ring("Outer engraved register", 6.30, .025, (cx, cy), .217, "dark", start + .096, .31)
        crest = [(0, 3.4), (2.95, -1.9), (0, -.84), (-2.95, -1.9)]
        crest_z = .224
        for start, end in zip(crest, crest[1:] + crest[:1]):
            self.bar("Prism floor crest", (*start, crest_z), (*end, crest_z), .083, .012, "silver", .005)
        for end, color in [((2.95, -1.9), "warm"), ((-2.95, -1.9), "aqua")]:
            self.bar("Backlit crest facet", (0, 3.4, crest_z), (*end, crest_z), .045, .016, color, .005)
        if self.modern:
            for shift in (-.24, .24):
                self.bar("Engraved crest facet", (shift, 2.92, crest_z), (2.25 + shift, -1.19, crest_z),
                         .018, .007, "bronze")
            for index in range(24):
                theta = index * tau / 24
                self.ring("Tiny deck marker", 5.38, .026, (cx, cy), .219, "silver", theta, .051)

    def theater(self):
        self.collection("Stage and display")
        outline = [(-8.25, 8.11), (8.25, 8.11), (9.32, 9.55), (9.32, 15.79), (-9.32, 15.79), (-9.32, 9.55)]
        self.plate("Main stage platform", outline, .03, .77, "slate")
        self.block("Stage front step", (0, 7.74, .16), (15.7, .75, .32), "dark", .08)
        self.block("Amber stage kick light", (0, 8.08, .53), (16.1, .042, .067), "warm", .012)
        self.block("Stage timber surround", (0, 15.52, 4.10), (14.08, .46, 4.02), "bronze", .075)
        self.block("Display border", (0, 15.28, 4.1), (13.46, .07, 3.57), "dark", .055)
        vertices = [(-6.50, 15.22, 2.48), (6.50, 15.22, 2.48), (6.50, 15.22, 5.72), (-6.50, 15.22, 5.72)]
        screen = self.mesh("Prismatic waveform display", vertices, [(0, 1, 2, 3)], "display")
        layer = screen.data.uv_layers.new()
        for loop, uv in zip(layer.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
            loop.uv = uv
        self.block("DJ island", (0, 12.42, 1.31), (5.74, 1.42, 1.06), "dark", .12)
        self.block("DJ island front panel", (0, 11.685, 1.29), (4.9, .06, .61), "slate", .05)
        self.block("DJ header light", (0, 11.65, 1.61), (4.92, .05, .044), "aqua", .011)
        self.sign("Booth lettering", "P R I S M", (0, 11.60, 1.27), .28, "white")
        for side in (-1, 1):
            self.block("Console deck", (1.32 * side, 12.43, 1.87), (1.63, .92, .08), "bronze", .026)
            for x in (8.03, 9.14):
                self.block("Stage wing tower", (x * side, 14.93, 3.8), (.73, .75, 5.95), "dark", .08)
                self.block("Vertical light stack", (x * side, 14.526, 3.8), (.077, .064, 5.23),
                           "warm" if x > 9 else "aqua", .015)
            for speaker_z in (1.36, 2.34, 3.28):
                self.block("PA speaker cabinet", (7.6 * side, 12.4, speaker_z), (1.43, .86, .89), "dark", .09)
                self.block("Speaker grille", (7.6 * side, 11.96, speaker_z), (1.24, .05, .72), "slate", .04)
                if self.modern:
                    for height in (-.21, 0, .21):
                        self.block("Grille inset", (7.6 * side, 11.922, speaker_z + height),
                                   (1.08, .023, .027), "silver", .007)

    def interior(self):
        self.collection("Lounge and wall panels")
        for y in (-7.4, -3.25, .9, 5.05, 9.2, 13.35):
            self.block("Acoustic bay", (-13.76, y, 3.59), (.22, 3.93, 5.81), "slate", .06)
            self.block("Vertical recess light", (-13.596, y + 1.75, 3.64), (.036, .082, 5.4), "warm", .01)
            if self.modern:
                for shift in (-1.45, -1.12, -.79, -.46):
                    self.block("Acoustic wall fin", (-13.57, y + shift, 3.62), (.23, .078, 4.96),
                               "bronze", .018)
        for y in (-5.25, -.75, 3.75):
            self.block("Lounge bench frame", (-12.41, y, .42), (1.91, 3.62, .79), "dark", .08)
            self.block("Upholstered seat", (-12.11, y, .81), (1.39, 3.49, .22), "fabric", .10)
            self.block("Upholstered back", (-12.94, y, 1.05), (.38, 3.53, .80), "fabric", .105)
            self.block("Lounge table plinth", (-10.18, y, .40), (.56, 1.21, .78), "bronze", .065)
            self.block("Lounge table top", (-10.18, y, .79), (1.1, 1.72, .11), "slate", .065)
            self.block("Bench underlighting", (-11.42, y, .23), (.052, 3.10, .04), "warm", .012)
        for y in (-7.4, -2.0, 3.4, 8.8):
            self.block("Window bench base", (12.49, y, .37), (1.21, 3.73, .7), "slate", .08)
            self.block("Window bench pad", (12.49, y, .75), (1.09, 3.58, .18), "fabric", .085)
        for x in (-8.8, 8.8):
            self.block("Aisle guide lamp", (x, 1.8, .040), (.060, 16.9, .024), "warm", .01)
        self.collection("Suspended light rig")
        for number in range(8):
            theta = tau * number / 8
            x, y = 4.85 * cos(theta), .75 + 4.85 * sin(theta)
            self.bar("Rig suspension", (x, y, 6.91), (x, y, 5.58), .042, .042, "silver", .007)
        for radius, height, tone in ((5.48, 5.69, "aqua"), (4.76, 5.63, "warm")):
            if self.modern:
                for step in range(24):
                    theta = tau * step / 24
                    start = (radius * cos(theta), .75 + radius * sin(theta), height)
                    end = (radius * cos(theta + tau / 24), .75 + radius * sin(theta + tau / 24), height)
                    self.bar("Suspended anodized rail section", start, end, .21, .125, "dark", .019)
            else:
                self.ring("Suspended anodized rail", radius, .25, (0, .75), height, "dark")
            # Hang the lens below the casing so it reads from both cameras.
            self.ring("Underslung LED channel", radius, .075, (0, .75), height - .073, tone)
        if self.modern:
            for number in range(16):
                theta = number * tau / 16
                self.block("Rig moving-light head", (4.9 * cos(theta), .75 + 4.9 * sin(theta), 5.61),
                           (.39, .43, .37), "dark", .065, theta)

    def plaza(self):
        self.collection("Forecourt and landscaping")
        self.block("Forecourt pavement", (0, -3.9, -.61), (63, 68, .45), "ground")
        for size, location, top in [(24.2, -14.43, -.235), (22.1, -13.69, -.10), (20.3, -13.0, .023)]:
            self.block("Pavilion landing step", (0, location, top - .12), (size, 4.8, .24), "shell", .048)
            if self.modern:
                self.block("Landing guide light", (0, location - 2.385, top - .060), (size - .5, .034, .046),
                           "warm", .009)
        for x in (-7.9, 7.9):
            self.block("Walkway light slot", (x, -20.1, -.375), (.044, 6.0, .022), "aqua", .009)
        for x, y in ((-9.22, -20.03), (10.02, -19.15), (18.13, -9.29), (18.13, -2.0), (18.13, 6.1)):
            self.block("Planter stone rim", (x, y, -.09), (3.78, 1.67, .56), "shell", .078)
            self.block("Recessed topsoil", (x, y, .184), (3.54, 1.43, .026), "soil", .014)
            if self.modern:
                self.grass(x, y)
        for x, y in ((-5.7, -22), (5.7, -22), (-5.7, -18.1), (5.7, -18.1), (16.3, -14.7), (18.9, 10)):
            self.block("Plaza bollard", (x, y, -.01), (.25, .25, .76), "dark", .041)
            self.block("Bollard diffuser", (x, y, .317), (.26, .26, .07), "white", .012)

    def grass(self, x, y):
        rng = random.Random(round(x * 140 + y * 100))
        vertices, faces = [], []
        for _ in range(103):
            px, py = x + rng.uniform(-1.68, 1.68), y + rng.uniform(-.64, .64)
            length = rng.uniform(.22, .83)
            dx, dy = rng.uniform(-.38, .38), rng.uniform(-.38, .38)
            angle = rng.uniform(0, tau)
            width = rng.uniform(.024, .058)
            ax, ay = width * cos(angle), width * sin(angle)
            start = len(vertices)
            vertices.extend([(px - ax, py - ay, .19), (px + ax, py + ay, .19),
                             (px + dx * .3 - ax * .64, py + dy * .3 - ay * .64, .19 + length * .73),
                             (px + dx * .3 + ax * .64, py + dy * .3 + ay * .64, .19 + length * .73),
                             (px + dx, py + dy, .19 + length)])
            faces.extend([(start, start + 1, start + 3, start + 2), (start + 2, start + 3, start + 4)])
        self.mesh("Ornamental sedge", vertices, faces, "leaves")

    def backdrop(self):
        self.collection("Render context")
        blocks = [(-27, 25, 11, 7), (-20, 31, 9, 11), (-10, 35, 7, 6), (0, 39, 8, 9),
                  (27, 25, 5, 12), (33, 30, 11, 8), (-29, -.5, 8, 5.5)]
        for x, y, width, top in blocks:
            self.block("Distant building", (x, y, top / 2 - .4), (width, 7.5, top), "slate", .06)
            if self.modern:
                for index in range(3):
                    for z in range(2, int(top) - 1, 2):
                        if (index + z + width) % 4 != 1:
                            self.block("Distant window", (x + (index - 1) * width / 4, y - 3.77, z),
                                       (.43, .045, .23), "warm" if index == 2 else "white")

    def lighting(self):
        self.collection("Lighting")
        if self.modern:
            self.lamp("Cool daylight outside", "AREA", (8, -21, 19), "cbdfff", 3700, (0, -8, 0), 14)
            self.lamp("Warm facade wash", "AREA", (-11, -22, 10), "ffba82", 2800, (0, -10, 4), 10)
            self.lamp("Side garden fill", "AREA", (23, -4, 8), "9ebeff", 1550, (12, 1, 2), 11)
            self.lamp("Ceiling wash", "AREA", (2.5, -.8, 6.58), "aacdff", 1350, (0, 4, 0), 7)
            self.lamp("Entry fill", "AREA", (5, -9.6, 5.60), "ffc093", 960, (-1, -.5, -.02), 7)
            self.lamp("Lounge wash", "AREA", (-11.8, 1.8, 5.6), "ffb384", 570, (-11, 3, 1), 8)
            self.lamp("Stage overhead", "AREA", (0, 11.7, 6.83), "cbd9fc", 1100, (0, 10.2, .75), 8)
            self.lamp("Glazing side fill", "AREA", (11.9, 3.8, 5.7), "78bffe", 640, (4, 1, .3), 7)
            for index, (x, y, tx, ty) in enumerate([(-4, 10.2, 1.8, 1.), (4, 10.4, -1.5, 2.),
                                                   (-4, -1.4, -2.7, 3.), (3.6, -.3, 3, 3.5)]):
                color = "88c4ff" if index != 1 else "ff9b7b"
                self.lamp("Stage spotlight", "SPOT", (x, y, 6.44), color, 1100, (tx, ty, .2), .33)
        else:
            self.lamp("Exterior ambient", "AREA", (1, -19, 14), "e3edf6", 4300, (0, -11, 0), 16)
            self.lamp("Hall ambient", "AREA", (0, -1, 6.67), "e2e6ee", 1900, (0, .75, .2), 9)
            self.lamp("Stage ambient", "AREA", (0, 13, 6.8), "e2e6ee", 1070, (0, 12, .1), 10)
        world = bpy.data.worlds.new("Blue hour sky")
        world.use_nodes = True
        self.scene.world = world
        nodes = world.node_tree.nodes
        links = world.node_tree.links
        coordinates = nodes.new("ShaderNodeTexCoord")
        height = nodes.new("ShaderNodeSeparateXYZ")
        links.new(coordinates.outputs["Normal"], height.inputs[0])
        ramp = nodes.new("ShaderNodeValToRGB")
        links.new(height.outputs["Z"], ramp.inputs[0])
        ramp.color_ramp.elements.remove(ramp.color_ramp.elements[1])
        for position, color in ((.26, "223d63"), (.58, "112643"), (1.0, "091529")):
            ramp.color_ramp.elements.new(position).color = (*linear(color), 1)
        ramp.color_ramp.elements[0].color = (*linear("647b91" if self.modern else "657789"), 1)
        background = nodes.get("Background")
        links.new(ramp.outputs[0], background.inputs["Color"])
        background.inputs["Strength"].default_value = .48 if self.modern else .66

    def atmosphere(self):
        self.collection("Atmosphere")
        mist = self.block("Thin stage haze volume", (0, 3.2, 3.57), (26.2, 23.4, 7.04), None)
        material = bpy.data.materials.new("Stage haze")
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.remove(nodes.get("Principled BSDF"))
        scatter = nodes.new("ShaderNodeVolumeScatter")
        scatter.inputs["Color"].default_value = (.73, .83, .94, 1)
        scatter.inputs["Density"].default_value = .009
        scatter.inputs["Anisotropy"].default_value = .26
        material.node_tree.links.new(scatter.outputs[0], nodes.get("Material Output").inputs["Volume"])
        mist.data.materials.append(material)

    def cameras(self):
        self.collection("Review cameras")
        for name, (position, target, lens) in CAMERAS.items():
            data = bpy.data.cameras.new(name)
            data.lens = lens
            obj = self.object(name, data)
            obj.location = position
            obj.rotation_euler = (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
        self.scene.camera = bpy.data.objects["floor"]

    def build(self, width, samples):
        self.scene.name = "Prism Hall / Remaster" if self.modern else "Prism Hall / Low-detail study"
        self.scene.unit_settings.system = "METRIC"
        self.collection("Structure")
        self.structure()
        self.dance_floor()
        self.theater()
        self.interior()
        self.plaza()
        self.backdrop()
        self.lighting()
        if self.modern:
            self.atmosphere()
        self.cameras()
        self.scene.render.engine = "CYCLES"
        self.scene.cycles.samples = samples
        self.scene.cycles.use_denoising = _cycles.with_openimagedenoise
        self.scene.cycles.adaptive_threshold = .025
        self.scene.cycles.max_bounces = 7
        self.scene.cycles.volume_bounces = 1
        self.scene.cycles.transmission_bounces = 5
        self.scene.render.resolution_x = width
        self.scene.render.resolution_y = round(width * 9 / 16)
        self.scene.render.resolution_percentage = 100
        self.scene.render.image_settings.file_format = "PNG"
        self.scene.render.image_settings.color_mode = "RGB"
        self.scene.view_settings.view_transform = "AgX"
        self.scene.view_settings.look = "AgX - Medium High Contrast" if self.modern else "AgX - Medium Low Contrast"
        if self.modern:
            self.scene.use_nodes = True
            nodes = self.scene.node_tree.nodes
            glare = nodes.new("CompositorNodeGlare")
            glare.glare_type = "FOG_GLOW"
            glare.quality = "HIGH"
            glare.threshold = 1.18
            glare.size = 8
            glare.mix = -.44
            link = self.scene.node_tree.links.new
            link(nodes.get("Render Layers").outputs["Image"], glare.inputs["Image"])
            link(glare.outputs["Image"], nodes.get("Composite").inputs["Image"])

    def export(self, destination):
        for obj in self.scene.objects:
            obj.select_set(obj.type == "MESH" and obj.users_collection[0].name not in ("Atmosphere", "Render context"))
        bpy.ops.export_scene.gltf(filepath=str(destination), export_format="GLB", use_selection=True,
                                  export_apply=True, export_animations=False, export_tangents=True)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.preferences.filepaths.save_version = 0
        self.scene.render.filepath = "//renders/remaster/floor.png"
        mist = bpy.data.objects.get("Thin stage haze volume")
        mist.display_type = "WIRE"
        for screen in bpy.data.screens:
            for area in screen.areas:
                if area.type == "VIEW_3D":
                    area.spaces.active.region_3d.view_perspective = "CAMERA"
                    area.spaces.active.shading.color_type = "MATERIAL"
        bpy.ops.wm.save_as_mainfile(filepath=str(destination.with_suffix(".blend")), compress=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--width", type=int, default=1440)
    parser.add_argument("--samples", type=int, default=56)
    parser.add_argument("--variant", choices=("legacy", "remaster", "both"), default="both")
    parser.add_argument("--views", choices=CAMERAS, nargs="+", default=list(CAMERAS))
    parser.add_argument("--render-only", action="store_true", help="Skip writing Blender and glTF assets.")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    if args.width < 320 or args.samples < 1:
        parser.error("The render requires at least 320 pixels and one sample.")
    destination = args.out.resolve()
    for variant in ("legacy", "remaster") if args.variant == "both" else (args.variant,):
        modern = variant == "remaster"
        hall = Hall(modern)
        hall.build(args.width, args.samples if modern else min(args.samples, 20))
        renders = destination / "renders" / variant
        renders.mkdir(parents=True, exist_ok=True)
        if modern and not args.render_only:
            hall.export(destination / "prism-hall.glb")
        for name in args.views:
            hall.scene.camera = bpy.data.objects[name]
            hall.scene.render.filepath = str(renders / (name + ".png"))
            bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
