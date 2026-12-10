"""Small offline regressions for registration, exports and build integrity."""

from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw

from remaster_anything.frames import screen_to_uv
from remaster_anything.pipeline import build, verify


class BallroomTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cache = self.root / "cache"
        self.cache.mkdir()
        self.output = self.root / "pack"
        self.recipe = self.root / "recipe.json"
        sample = self.root / "frame.jpg"
        frame = Image.new("RGB", (128, 100), "#888071")
        draw = ImageDraw.Draw(frame)
        draw.ellipse((10, 36, 118, 93), fill="#755f43")
        draw.rectangle((56, 42, 66, 82), fill="#f391cc")
        frame.save(sample, quality=93)
        key = hashlib.sha256(sample.read_bytes()).hexdigest()
        sample.rename(self.cache / (key + ".jpg"))
        source = Path(__file__).resolve().parents[1] / "recipes" / "audition-ballroom.json"
        cfg = json.loads(source.read_text())
        cfg.update(title="Fixture", map_size=128)
        self.camera = {"id": "sample", "label": "Sample", "url": "https://example.org/s.jpg",
                       "sha256": key, "size": [128, 100], "rim": [[64, 36], [118, 58], [64, 93], [10, 58]],
                       "protect": [[[56, 42], [66, 42], [66, 82], [56, 82]]]}
        cfg["shots"] = [self.camera]
        self.recipe.write_text(json.dumps(cfg))

    def run_build(self):
        return build(self.recipe, self.output, self.cache, offline=True)

    def test_frame_lock_and_export_layout(self):
        report = self.run_build()
        numbers = report["shots"]["sample"]
        self.assertEqual(numbers["protected_changed_pixels"], 0)
        self.assertEqual(numbers["unmasked_changed_pixels"], 0)
        self.assertGreater(numbers["changed_pixels"], 2000)
        coverage = report["reference_atlas"]
        self.assertLess(0, coverage["observed_disk_texels"])
        self.assertLess(coverage["observed_disk_texels"], coverage["disk_texels"])
        self.assertEqual(report, verify(self.output))
        dds = (self.output / "floor-color.dds").read_bytes()
        self.assertEqual(dds[84:88], b"DXT1")
        self.assertEqual(struct.unpack_from("<I", dds, 20)[0], 8 * (128 // 4)**2)
        self.assertEqual(struct.unpack_from("<I", dds, 88)[0], 0)
        self.assertEqual(struct.unpack_from("<I", dds, 28)[0], 8)
        sides = [128, 64, 32, 16, 8, 4, 2, 1]
        self.assertEqual(len(dds), 128 + sum(8 * ((side + 3) // 4)**2 for side in sides))
        glb = (self.output / "floor.glb").read_bytes()
        self.assertEqual(struct.unpack_from("<4sII", glb), (b"glTF", 2, len(glb)))
        doc = json.loads(glb[20:20 + struct.unpack_from("<I", glb, 12)[0]])
        self.assertEqual(len(doc["images"]), 4)
        self.assertEqual(doc["meshes"][0]["primitives"][0]["material"], 0)

    def test_invalid_or_missing_reference_leaves_no_pack(self):
        local = next(self.cache.iterdir())
        local.write_bytes(b"wrong frame")
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            self.run_build()
        self.assertFalse(self.output.exists())
        local.unlink()
        with self.assertRaisesRegex(ValueError, "Missing offline"):
            self.run_build()
        self.assertFalse(self.output.exists())

    def test_reuse_concurrency_and_tampering(self):
        with ThreadPoolExecutor(max_workers=2) as workers:
            reports = list(workers.map(lambda _: self.run_build(), range(2)))
        self.assertEqual(reports[0], reports[1])
        self.assertEqual(self.run_build(), reports[0])
        (self.output / "sample" / "mask.png").write_bytes(b"not a mask")
        with self.assertRaisesRegex(ValueError, "integrity"):
            verify(self.output)
        with self.assertRaisesRegex(ValueError, "integrity"):
            self.run_build()

    def test_cardinals_match_the_disk(self):
        coords = np.array(self.camera["rim"])
        homography = np.append(screen_to_uv(coords), 1).reshape(3, 3)
        points = np.c_[coords, np.ones(4)] @ homography.T
        unit = points[:, :2] / points[:, 2:3]
        np.testing.assert_allclose(unit, [[0.5, 0], [1, 0.5], [0.5, 1], [0, 0.5]], atol=1e-12)
        with self.assertRaisesRegex(ValueError, "convex"):
            screen_to_uv([[0, 0]] * 4)


if __name__ == "__main__":
    unittest.main()
