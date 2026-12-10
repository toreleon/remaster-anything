"""Build a validated material pack in a new directory and verify it after publication."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
from tempfile import NamedTemporaryFile, TemporaryDirectory
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

import numpy as np
from PIL import Image, __version__ as pillow_version

from .dds import write_diffuse
from .frames import composite, exclusion_mask, floor_mask, reference_atlas, screen_to_uv
from .gltf import write_floor
from .material import make_material
from .review import review_files
from .usd import write_material


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as inp:
        for block in iter(lambda: inp.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_recipe(path):
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if urlsplit(cfg["source_page"]).scheme != "https":
        raise ValueError("Provide an HTTPS reference page for the viewer.")
    if cfg["map_size"] not in (128, 256, 512, 1024, 2048) or not 0 < cfg["diameter_m"] <= 1000:
        raise ValueError("Choose a supported map size and a positive floor diameter in metres.")
    palette = cfg["palette"]
    for key in ("deep", "enamel", "pearl", "garnet", "brass", "light"):
        value = np.asarray(palette[key], dtype=float)
        if value.shape != (3,) or not np.all((value >= 0) & (value <= 255)):
            raise ValueError(f"Invalid RGB color for {key}.")
    shots = cfg["shots"]
    if not shots or len({s["id"] for s in shots}) != len(shots):
        raise ValueError("At least one camera is required and each ID must be unique.")
    for shot in shots:
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", shot["id"]) or shot["id"] == "maps":
            raise ValueError("Choose a camera ID containing lowercase letters, digits or hyphens. 'maps' is reserved.")
        if not re.fullmatch(r"[0-9a-f]{64}", shot["sha256"]) or urlsplit(shot["url"]).scheme != "https":
            raise ValueError("Each camera needs a pinned SHA-256 and an HTTPS source URL.")
        width, height = shot["size"]
        if not (0 < width <= 8192 and 0 < height <= 8192 and width * height <= 16_000_000):
            raise ValueError("Unsupported frame dimensions.")
        screen_to_uv(shot["rim"])
    return cfg


def source_path(shot, cache, offline):
    destination = cache / (shot["sha256"] + ".jpg")
    if destination.is_file():
        if digest(destination) != shot["sha256"]:
            raise ValueError(f"Cached reference failed its SHA-256 check: {destination}")
        return destination
    if offline:
        raise ValueError(f"Missing offline reference for {shot['id']}: {destination}")
    cache.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=cache, delete=False) as out:
        temporary = Path(out.name)
    try:
        request = Request(shot["url"], headers={"User-Agent": "RemasterAnything/0.1"})
        with urlopen(request, timeout=35) as reply, temporary.open("wb") as out:
            for chunk in iter(lambda: reply.read(128 << 10), b""):
                if out.tell() + len(chunk) > 24 << 20:
                    raise ValueError("Reference exceeded the 24 MiB download limit.")
                out.write(chunk)
        if digest(temporary) != shot["sha256"]:
            raise ValueError(f"Publisher reference changed for {shot['id']}. Recalibrate before building.")
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return destination


def verify(folder):
    report = json.loads((folder / "report.json").read_text(encoding="utf-8"))
    names = {"recipe.json", "floor.glb", "floor-material.usda", "floor-color.dds",
             "reference-atlas.png", "comparison.jpg", "review.html",
             *(f"maps/{name}.png" for name in ("base-color", "normal", "metallic-roughness", "emissive"))}
    names.update(f"{key}/{name}.png" for key in report["shots"] for name in ("original", "remix", "mask"))
    if not report["shots"] or names != set(report["artifacts"]):
        raise ValueError("The build manifest is incomplete.")
    for name, expected in report["artifacts"].items():
        file = (folder / name).resolve()
        if not file.is_relative_to(folder.resolve()) or not file.is_file() or digest(file) != expected:
            raise ValueError(f"Artifact integrity check failed: {name}")
    cfg = load_recipe(folder / "recipe.json")
    if set(report["shots"]) != {s["id"] for s in cfg["shots"]}:
        raise ValueError("Reported cameras do not match the published recipe.")
    for shot in cfg["shots"]:
        key = shot["id"]
        expected = report["shots"][key]
        with (Image.open(folder / key / "original.png") as src,
              Image.open(folder / key / "remix.png") as dst,
              Image.open(folder / key / "mask.png") as matte):
            size = tuple(shot["size"])
            if not src.size == dst.size == matte.size == size:
                raise ValueError(f"Frame dimensions differ for {key}.")
            before, after, mask = np.asarray(src.convert("RGB")), np.asarray(dst.convert("RGB")), np.asarray(matte.convert("L"))
        changed = (before != after).any(axis=2)
        protected = np.asarray(exclusion_mask(size, shot["protect"])) > 0
        if (np.any(changed & ((mask == 0) | protected)) or not changed.any()
                or int(changed.sum()) != expected["changed_pixels"] or int((mask != 0).sum()) != expected["mask_pixels"]
                or expected["unmasked_changed_pixels"] != 0 or expected["protected_changed_pixels"] != 0
                or (expected["width"], expected["height"]) != size
                or expected["reference_sha256"] != shot["sha256"] or expected["reference_url"] != shot["url"]):
            raise ValueError(f"Floor-only pixel check failed for {key}.")
    return report


def build(recipe_path, output, cache, offline=False):
    cfg = load_recipe(recipe_path)
    tools = sorted(Path(__file__).parent.glob("*.py"))
    versions = {"numpy": np.__version__, "Pillow": pillow_version}
    fingerprint = "".join(digest(p) for p in tools) + digest(recipe_path) + json.dumps(versions)
    build_key = hashlib.sha256(fingerprint.encode()).hexdigest()

    def existing():
        saved = verify(output)
        if saved["build_key"] != build_key:
            raise ValueError(f"{output} contains a different build. Select a new output directory.")
        return saved

    if output.exists():
        return existing()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=".remaster-") as temporary:
        stage = Path(temporary) / "pack"
        stage.mkdir()
        shutil.copyfile(recipe_path, stage / "recipe.json")
        maps = stage / "maps"
        maps.mkdir()
        for shot in cfg["shots"]:
            folder = stage / shot["id"]
            folder.mkdir()
            with Image.open(source_path(shot, cache, offline)) as frame:
                if list(frame.size) != shot["size"]:
                    raise ValueError(f"Reference dimensions changed for {shot['id']}.")
                source = frame.convert("RGB")
            source.save(folder / "original.png")
            floor_mask(source, shot).save(folder / "mask.png")
        atlas, coverage = reference_atlas(stage, cfg["shots"], cfg["map_size"])
        material = make_material(cfg["map_size"], cfg["palette"], atlas)
        for name, im in (("base-color", material.color), ("normal", material.normal),
                         ("metallic-roughness", material.metal_rough), ("emissive", material.emission)):
            im.save(maps / (name + ".png"))
        write_floor(stage / "floor.glb", material, cfg["diameter_m"], cfg["material"])
        write_material(stage / "floor-material.usda")
        write_diffuse(stage / "floor-color.dds", material.color)
        metrics = {}
        for shot in cfg["shots"]:
            folder = stage / shot["id"]
            with Image.open(folder / "original.png") as source, Image.open(folder / "mask.png") as mask:
                remixed, counts = composite(source, material, shot, mask)
            remixed.save(folder / "remix.png")
            metrics[shot["id"]] = dict(counts, reference_sha256=shot["sha256"], reference_url=shot["url"])
        review_files(stage, cfg)
        report = {"build_key": build_key, "title": cfg["title"], "material": cfg["material"],
                  "mode": "offline_reference_frames", "client_runtime_tested": False,
                  "map_size": cfg["map_size"], "diameter_m": cfg["diameter_m"], "shots": metrics,
                  "reference_atlas": coverage, "libraries": versions,
                  "artifacts": {p.relative_to(stage).as_posix(): digest(p) for p in sorted(stage.rglob("*")) if p.is_file()}}
        (stage / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        verify(stage)
        try:
            stage.rename(output)
        except OSError:
            if output.exists():
                return existing()
            raise
    return report
