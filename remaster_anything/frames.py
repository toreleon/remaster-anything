"""Register one material to a photographed floor plane and retain occluding pixels."""

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def screen_to_uv(cardinals):
    """Fit the screen-to-plane homography from back, right, front and left rim points."""
    uv = ((0.5, 0), (1, 0.5), (0.5, 1), (0, 0.5))
    xy = np.asarray(cardinals, dtype=float)
    if xy.shape != (4, 2) or not np.isfinite(xy).all():
        raise ValueError("The rim needs four finite screen points in back/right/front/left order.")
    edges = np.roll(xy, -1, axis=0) - xy
    cross = edges[:, 0] * np.roll(edges[:, 1], -1) - edges[:, 1] * np.roll(edges[:, 0], -1)
    if not np.all(cross > 0):
        raise ValueError("The four rim points must form a clockwise convex quadrilateral.")
    rows, values = [], []
    for (x, y), (u, v) in zip(xy, uv):
        rows.extend(((x, y, 1, 0, 0, 0, -u*x, -u*y), (0, 0, 0, x, y, 1, -v*x, -v*y)))
        values.extend((u, v))
    return np.linalg.solve(rows, values)


def exclusion_mask(size, polygons):
    solid = Image.new("L", size, 0)
    draw = ImageDraw.Draw(solid)
    for polygon in polygons:
        points = np.asarray(polygon, dtype=float)
        if points.ndim != 2 or points.shape[0] < 3 or points.shape[1] != 2 or not np.isfinite(points).all():
            raise ValueError("Every occluder needs a polygon of at least three finite screen points.")
        draw.polygon([tuple(point) for point in points], fill=255)
    return solid


def floor_mask(source, shot):
    width, height = source.size
    a, b, c, d, e, f, g, h = screen_to_uv(shot["rim"])
    py, px = np.ogrid[:height, :width]
    px, py = px + 0.5, py + 0.5
    divisor = g * px + h * py + 1
    good = abs(divisor) > 1e-8
    divisor = np.where(good, divisor, 1)
    u, v = (a * px + b * py + c) / divisor, (d * px + e * py + f) / divisor
    radius = 2 * np.hypot(u - 0.5, v - 0.5)
    # Leave the original gold edging and feather the material just inside it.
    alpha = np.clip((0.987 - radius) / 0.015, 0, 1) * good
    solid = exclusion_mask(source.size, shot["protect"])
    padded = solid.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    alpha *= 1 - np.maximum(np.asarray(solid), np.asarray(padded)).astype(float) / 255

    original = np.asarray(source, dtype=np.float32)
    for cx, cy, rx, ry, channel in shot.get("player_lights", []):
        # Retain the game's colored foot markers where their chroma is visible.
        which = {"red": 0, "blue": 2}[channel]
        other = 2 - which
        chroma = original[..., which] - (0.6 * original[..., 1] + 0.4 * original[..., other])
        ellipse = ((px - cx) / rx) ** 2 + ((py - cy) / ry) ** 2
        alpha *= 1 - np.clip((1.12 - ellipse) / 0.25, 0, 1) * np.clip((chroma - 5) / 42, 0, 1)
    return Image.fromarray(np.uint8((alpha * 255).round()))


def composite(source, material, shot, mask):
    width, height = source.size
    a, b, c, d, e, f, g, h = screen_to_uv(shot["rim"])
    texture_size = material.lit.width
    # Integrate several samples per screen pixel at glancing angles, where gold
    # inlays can project to a fraction of a pixel. Cap the intermediate canvas.
    samples = max(1, min(4, int((13_000_000 / (width * height)) ** 0.5)))
    coeff = [value * texture_size for value in (a/samples, b/samples, c, d/samples, e/samples, f)]
    coeff += [g/samples, h/samples]
    projected = material.lit.transform((width * samples, height * samples),
                                       Image.Transform.PERSPECTIVE, coeff, resample=Image.Resampling.BICUBIC)
    projected = projected.resize(source.size, Image.Resampling.LANCZOS)
    # Carry over low-frequency illumination and a trace of the historic marquetry.
    luma = np.asarray(source.convert("L"), dtype=np.float32)
    broad = np.asarray(source.convert("L").filter(ImageFilter.GaussianBlur(10)), dtype=np.float32)
    shade = np.clip(0.72 + broad / 290 + (luma - broad) / 270, 0.46, 1.32)
    color = np.asarray(projected) * shade[..., None]
    replacement = Image.fromarray(np.uint8(np.clip(color, 0, 255).round()))
    result = Image.composite(replacement, source, mask)
    changed = (np.asarray(result) != np.asarray(source)).any(axis=-1)
    zero = np.asarray(mask) == 0
    protected = np.asarray(exclusion_mask(source.size, shot["protect"])) == 255
    counts = {"width": width, "height": height, "changed_pixels": int(changed.sum()),
              "mask_pixels": int((~zero).sum()), "unmasked_changed_pixels": int(changed[zero].sum()),
              "protected_changed_pixels": int(changed[protected].sum())}
    if not counts["changed_pixels"] or counts["unmasked_changed_pixels"] or counts["protected_changed_pixels"]:
        raise ValueError("The composite failed its floor mask or occlusion check.")
    return result, counts


def reference_atlas(stage, shots, size):
    """Rectify visible source-floor pixels. Leave missing observations transparent."""
    weighted_rgb = np.zeros((size, size, 3), np.float32)
    total_weight = np.zeros((size, size), np.float32)
    row, col = np.ogrid[:size, :size]
    for shot in shots:
        matrix = np.append(screen_to_uv(shot["rim"]), 1).reshape(3, 3)
        inv = np.linalg.inv(matrix) @ np.diag([1 / size, 1 / size, 1])
        inv /= inv[2, 2]
        transform = inv.ravel()[:8]
        folder = stage / shot["id"]
        with Image.open(folder / "original.png") as original, Image.open(folder / "mask.png") as mask:
            warped = original.transform((size, size), Image.Transform.PERSPECTIVE, transform,
                                        resample=Image.Resampling.BILINEAR)
            observed = mask.transform((size, size), Image.Transform.PERSPECTIVE, transform,
                                      resample=Image.Resampling.BILINEAR)
        # Weight by projected area in this camera. Reject fades, actors and HUD.
        divisor = inv[2, 0] * (col + 0.5) + inv[2, 1] * (row + 0.5) + 1
        weight = (np.asarray(observed) >= 253) * abs(np.linalg.det(inv)) / np.maximum(abs(divisor), 1e-4)**3
        weighted_rgb += np.asarray(warped) * weight[..., None]
        total_weight += weight
    visible = total_weight > 0
    pixels = weighted_rgb / np.where(visible, total_weight, 1)[..., None]
    atlas = Image.fromarray(np.uint8(np.clip(pixels, 0, 255).round()))
    atlas.putalpha(Image.fromarray(np.uint8(visible) * 255))
    atlas.save(stage / "reference-atlas.png")
    disk = ((col + 0.5 - size / 2)**2 + (row + 0.5 - size / 2)**2) <= (size / 2)**2
    return atlas, {"observed_disk_texels": int((visible & disk).sum()), "disk_texels": int(disk.sum())}
