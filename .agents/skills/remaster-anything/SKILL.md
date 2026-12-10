---
name: remaster-anything
description: Build a physically based replacement for a circular game dance floor and verify it against calibrated reference frames. Includes a working Audition Online ballroom recipe.
---

# Remaster a dance floor

Run commands from the repository root. The supported subject is a flat circular floor. The Audition recipe contains two calibrated publisher frames.

1. Select the recipe. For another stage, provide an HTTPS reference with a SHA-256 digest, its native dimensions, and four screen-space rim landmarks in **back, right, front, left** order. Mark overlapping avatars, effects and HUD. Calibrate each camera independently. The material is shared across cameras.
2. Run `python -m remaster_anything build recipes/audition-ballroom.json --out build/ballroom`. Add `--offline` to use the verified reference cache. Use a fresh output path for changed inputs.
3. Run `python -m remaster_anything verify build/ballroom`. Read the per-camera changed pixel counts, unmasked changes and protected changes. Inspect the atlas alpha and the silhouettes in both camera views.
4. Open `review.html` for the before/after split. Deliver the comparison, report, legacy DDS and GLB or USD material according to the requested target. The USD layer references the adjacent `maps/` directory.
5. A request for in-game installation needs the intended build's exported material slot or an authoring project and a working playtest route. A screenshot comparison supports an offline visual claim. Record runtime results separately when they have actually been measured.

See the repository README for packaging and the source inventory for the exact game build.
