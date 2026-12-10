# Remaster Anything

An agent skill and an offline material-authoring CLI. Its first working recipe remixes the circular dance floor in two official **Audition Online** ballroom screenshots. The new floor carries the photographed marquetry into a teal enamel compass rose, with brass inlay, a garnet border and emissive beat markers.

The deliverables are a before/after viewer, a physically based floor asset and a legacy diffuse DDS. The current recipe has two hand-calibrated cameras. It produces an offline visual study. A game installation would also need the original stage’s material binding and a compatible runtime playtest. DLSS operates in the game's renderer and would require a separate integration.

## Run the Audition recipe

Use Python 3.10 or later. Run these commands from the repository root.

```sh
python -m pip install -e .
python -m remaster_anything build recipes/audition-ballroom.json --out build/ballroom
python -m remaster_anything verify build/ballroom
```

Open **`build/ballroom/review.html`** in a browser. Choose a camera and drag the divider. The viewer embeds its images and works offline. `comparison.jpg` is a two-panel crop for sharing a review.

The downloadable demo ZIP includes this viewer, the finished assets and a studio render. Open the viewer directly after extraction. To recover the Git history, run `git clone repository.bundle remaster-source` from the extracted folder. Choose a fresh output directory when rebuilding with different dependency versions.

The first build downloads two JPEGs from the publisher’s Steam listing, verifies both SHA-256 digests and caches them in `.cache/references/`. Use `--offline` for a later build or `--cache PATH` for a different cache. The 13 GB Windows client is unnecessary for the image workflow. The client inventory and download links are in [the source notes](docs/sources.md).

## What the build produces

| File | Use |
| --- | --- |
| `floor.glb` | A 128-triangle disk with UVs, tangents and four embedded PBR images. The 9 m diameter is an authoring assumption and can be changed in the recipe. |
| `floor-material.usda`, `maps/` | A USD Preview Surface material and its relative texture dependencies. Assign it to a matching UV-mapped floor in a USD authoring project. |
| `floor-color.dds` | A standalone, opaque DXT1/BC1 diffuse map with a full mip chain. Its 1024 px default has 11 levels. The file is available for inspection or binding by an appropriate engine adapter. |
| `reference-atlas.png` | An overhead reconstruction of the visible original floor from both shots. Transparent texels have insufficient observations. This is a photographic reference. |
| `wide/`, `close/` | Lossless decoded original, remix and grayscale blending mask for each shot. Black protects original pixels. White applies the new material. |
| `recipe.json`, `report.json` | Calibration, source identities, dependency versions, artifact hashes, atlas coverage and per-camera verification. |

The material uses sRGB base color and emission. The normal map is tangent-space. The linear metallic-roughness map stores roughness in green and metallic in blue. The disk can be inspected in Blender or any glTF 2.0 viewer. Keep the `maps/` directory beside the USD layer.

With Blender 4.3 or later, render the exported GLB under studio lights on the CPU. This gives a separate view of the material's response to light.

```sh
blender -b --factory-startup --python-exit-code 1 -P scripts/render_floor.py -- build/ballroom/floor.glb build/ballroom-studio.png
```

## How the floor is remixed

1. Four landmarks on each photographed rim define a projective mapping to a unit disk. The order is back, right, front, left. The original gold edging is preserved.
2. Polygon masks exclude dancers, the pet and HUD. Local color masks preserve the red and blue player markers. Visible floor pixels from both cameras are projected into a shared atlas, weighted by their image area.
3. The material generator uses local contrast from the observed outer ornament for color, fine height and roughness variation. The compass, rings, borders and lights are authored in the same UV space. Texture mipmaps are filtered in linear light.
4. Both camera views receive the same material. The preview borrows illumination from the source frame and uses supersampling for thin inlays at steep viewing angles. It measures pixel identity outside the floor and inside the explicitly protected shapes.

To try a different circular floor, copy the recipe, set the frame URLs, hashes and native pixel dimensions, then mark a rim and occluders for every camera. Coordinates are measured from the top-left corner of the original image. `player_lights` entries are center X/Y, radius X/Y, and either `red` or `blue`. Check the mask and the reconstructed atlas before interpreting the visual result.

## Verify and extend

```sh
python -m unittest discover -s tests -v
```

The tests use a tiny local fixture. They exercise geometry registration, occlusion, the GLB/DDS layouts, concurrent builds, failed downloads and corruption detection. Builds stage outputs before publication. An identical verified output is reused. For a different recipe or implementation, choose a new destination.

The [agent skill](.agents/skills/remaster-anything/SKILL.md) provides the same workflow to a coding agent. If REA is available, `rea inspect-artifact build/ballroom/floor.glb --detail complete --json` and the equivalent command for `floor-color.dds` return independent asset inventories.

The recorded build was imported into Blender and checked with the Khronos glTF Validator, OpenUSD and REA. The receipt includes the exact dependency versions, frame measurements and browser checks. [Validation results](evidence/validation.json)

The reference photographs come from T3 Entertainment / Redbana’s Audition Online Steam listing. The photographs, Windows installers and proprietary game data are excluded from Git. Review renders and the sampled ornament incorporate third-party imagery. [Audition Online on Steam](https://store.steampowered.com/app/349720/Audition_Online/)
