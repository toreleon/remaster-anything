---
name: remaster-anything
description: Extract the original Audition VTC 6.26 main lobby as an editable 3D scene, or author and verify a physically based circular floor from calibrated Audition Online reference frames.
---

# Work with Audition stage art

Run commands from the repository root.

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
