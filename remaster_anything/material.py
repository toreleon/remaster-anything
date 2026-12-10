"""Author a circular ballroom inlay in texture space, shared by every view."""

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter


@dataclass
class Material:
    color: Image.Image
    normal: Image.Image
    metal_rough: Image.Image
    emission: Image.Image
    lit: Image.Image


def mix(a, b, weight):
    weight = np.asarray(weight, dtype=np.float32)[..., None]
    return a * (1.0 - weight) + b * weight


def rgb(values):
    return Image.fromarray(np.uint8(np.clip(values, 0, 255).round()))


def make_material(size, palette, reference):
    """Return sRGB color/emissive and linear tangent normals and roughness/metalness."""
    positions = (np.arange(size, dtype=np.float32) + 0.5) * (2 / size) - 1
    x, y = np.meshgrid(positions, positions)
    radius = np.hypot(x, y)
    angle = np.arctan2(x, -y)
    aa = 2 / size
    colors = {name: np.array(value, dtype=np.float32) for name, value in palette.items()}

    def band(distance, half_width):
        return np.clip(0.5 + (half_width - np.abs(distance)) / aa, 0, 1)

    def inside(distance):
        return np.clip(0.5 - distance / aa, 0, 1)

    # Two tones of enamel sit under a compass rose and a garnet perimeter.
    sector = np.cos(16 * angle)
    cloud = np.sin(13 * x + 5 * np.sin(7 * y)) * np.cos(10 * y - 4 * x)
    enamel = np.clip(0.45 + 0.24 * sector + 0.12 * cloud + 0.14 * (1 - radius), 0, 1)
    base = mix(colors["deep"], colors["enamel"], enamel)
    outer = np.clip(0.5 + (radius - 0.80) / aa, 0, 1)
    cherry = mix(colors["garnet"] * 0.6, colors["garnet"] * 1.32, 0.5 + 0.5 * np.cos(32 * angle))
    base = mix(base, cherry, outer)

    # A polar polygon gives the rose straight facets at every resolution.
    step = np.pi / 8
    spoke = (angle + 2 * np.pi) / step
    fraction = (spoke % 1) * step
    even = (np.floor(spoke).astype(int) % 2) == 0
    start = np.where(even, 0.50, 0.206)
    end = np.where(even, 0.206, 0.50)
    rose_r = start * end * np.sin(step) / (end * np.sin(step - fraction) + start * np.sin(fraction))
    rose = inside(radius - rose_r)
    facets = mix(colors["enamel"] * 0.95, colors["pearl"], np.where(even, 0.12, 0.70))
    base = mix(base, facets, rose)

    # Brass rings, marquetry fans, recessed seams and marker lights are separate materials.
    brass = band(radius - rose_r, 0.0035)
    for r, width in [(0.09, 0.008), (0.14, 0.003), (0.52, 0.004), (0.549, 0.002),
                     (0.72, 0.003), (0.783, 0.006), (0.803, 0.004), (0.952, 0.004), (0.979, 0.010)]:
        brass = np.maximum(brass, band(radius - r, width))
    fan = 0.65 + 0.060 * np.cos(16 * angle)
    brass = np.maximum(brass, 0.86 * band(radius - fan, 0.0027))
    brass = np.maximum(brass, 0.65 * band(radius - (fan - 0.018), 0.002))
    rhombus = abs(radius - 0.875) / 0.045 + abs(np.sin(16 * angle)) / 0.60
    brass = np.maximum(brass, band((rhombus - 1) * 0.038, 0.0025))
    grout = band(np.sin(16 * angle) * radius / 16, 0.0025) * inside(0.55 - radius)
    base = mix(base, colors["deep"] * 0.42, grout * 0.78)
    brass_tone = colors["brass"] * (0.91 + 0.09 * np.cos(angle * 2 - 0.7))[..., None]
    base = mix(base, brass_tone, brass)
    lamp = np.maximum(band(radius - 0.749, 0.006) * inside(0.28 - np.cos(32 * angle)),
                      band(radius - 0.122, 0.006))
    base = mix(base, colors["light"] * 0.85, lamp)

    # Borrow only local contrast in the photographed outer marquetry. Dividing
    # the blurred signal by blurred coverage avoids embossing occlusion edges.
    luma = np.asarray(reference.convert("L"), np.float32)
    visible = np.asarray(reference.getchannel("A"), np.float32) / 255
    blur = ImageFilter.GaussianBlur(size / 96)
    low = np.asarray(Image.fromarray(np.uint8(luma * visible)).filter(blur), np.float32)
    coverage = np.asarray(reference.getchannel("A").filter(blur), np.float32) / 255
    local = np.clip((luma - low / np.maximum(coverage, 0.01)) / 35, -1, 1)
    annulus = inside(0.55 - radius) * inside(radius - 0.94)
    etch = local * visible * annulus * (1 - brass) * (1 - lamp)
    base *= 1 + 0.17 * etch[..., None]
    grain = np.random.default_rng(92).normal(0, 0.75, radius.shape).astype(np.float32)
    base += grain[..., None]
    height = 0.22 * brass + 0.05 * rose - 0.16 * grout + 0.07 * lamp + 0.038 * etch
    dy, dx = np.gradient(height)
    slope = size / 100
    n = np.stack((-dx * slope, -dy * slope, np.ones_like(dx)), axis=-1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    rough = np.clip(0.34 + 0.035 * cloud + 0.16 * outer - 0.15 * brass + 0.18 * grout - 0.07 * etch, 0.12, 0.85)
    metal = np.clip(0.12 + 0.83 * brass + 0.17 * rose - 0.08 * grout, 0, 1)
    mr = np.stack((np.ones_like(rough), rough, metal), axis=-1)
    glow = lamp[..., None] * colors["light"]

    # A fixed warm key makes the review swatch readable without a 3D renderer.
    # These highlights are excluded from the base color in the exported GLB.
    broad = np.exp(-((x + 0.40 * y + 0.22) / 0.48) ** 2)
    glint = np.clip(0.82 + 0.32 * broad + 0.23 * n[..., 0] - 0.32 * n[..., 1], 0.45, 1.6)
    lit = base * glint[..., None] + (9 * broad * (1 - rough))[..., None] + 0.30 * glow
    return Material(rgb(base), rgb((n * 0.5 + 0.5) * 255), rgb(mr * 255), rgb(glow), rgb(lit))
