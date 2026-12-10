---
name: remaster-anything
description: Build and compare an original 3D venue remaster in Blender. Includes the Prism Hall example, the VTC main lobby archive reader, and a floor material study.
---

# Remaster a dance venue

Run commands from the repository root.

## Build the original Prism Hall example

1. Run `blender -b --factory-startup --python-exit-code 1 -P scripts/build_prism_hall.py -- --out build/prism-hall`. This builds the low-detail study and the remaster from a shared layout with both camera positions fixed. Use `--width 768 --samples 12` for a quick pass.
2. Run `python scripts/make_prism_review.py build/prism-hall`. Use the divider to review the same camera in both versions. Review the dance deck, stage, entrance and exterior spacing.
3. Verify the editable Blender file and import its GLB into a second viewer. Check the original design's materials, diffuse and normal maps, and lighting in their intended deliverable. See [Prism Hall](../../../docs/prism-hall.md) for the available files.

## Extract the VTC main lobby

1. Use the Vietnamese 6.26 client’s `data/220.acv` and the pinned upstream reader listed in the README. Run `python scripts/extract_vtc_lobby.py /path/to/220.acv --reader /path/to/ayodance-texture-tools --out build/vtc-native`.
2. Run `python -m remaster_anything export-lobby build/vtc-native --out build/main-lobby.glb`. For the exterior and sign, add `--scene dancinghall` and use `--out build/dancinghall.glb`. The default export reads all lobby models in their original positions.
3. Check the reported scene and triangle counts, review unresolved diffuse bindings, and open the result in a glTF viewer. Keep the native RGM, DDS and their source manifest with the working files. The Dancing Hall in this archive is the plaza building. Confirm the geometry visually before identifying any other requested stage.

## Remix a circular dance floor

The Audition ballroom recipe contains two calibrated publisher frames.

1. Select the recipe. For another stage, provide an HTTPS reference with a SHA-256 digest, its native dimensions, and four screen-space rim landmarks in **back, right, front, left** order. Mark overlapping avatars, effects and HUD. Calibrate each camera independently. The material is shared across cameras.
2. Run `python -m remaster_anything build recipes/audition-ballroom.json --out build/ballroom`. Add `--offline` to use the verified reference cache. Use a fresh output path for changed inputs.
3. Run `python -m remaster_anything verify build/ballroom`. Read the per-camera changed pixel counts, unmasked changes and protected changes. Inspect the atlas alpha and the silhouettes in both camera views.
4. Open `review.html` for the before/after split. Deliver the comparison, report, legacy DDS and GLB or USD material according to the requested target. The USD layer references the adjacent `maps/` directory.
5. A request for in-game installation needs the intended build's exported material slot or an authoring project and a working playtest route. A screenshot comparison supports an offline visual claim. Record runtime results separately when they have actually been measured.

See the repository README for packaging and the source inventory for the exact game build.
