"""Write an opaque, legacy DXT1 diffuse texture with a full linear-light mip chain."""

from io import BytesIO
import struct

import numpy as np
from PIL import Image


def write_diffuse(path, base):
    levels = base.width.bit_length()
    srgb = np.asarray(base.convert("RGB"), dtype=np.float32) / 255
    linear = np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)
    with path.open("wb") as out:
        for level in range(levels):
            if level == 0:
                image = base
            else:
                side = linear.shape[0] // 2
                linear = linear.reshape(side, 2, side, 2, 3).mean(axis=(1, 3))
                srgb = np.where(linear <= 0.0031308, 12.92 * linear, 1.055 * linear ** (1 / 2.4) - 0.055)
                image = Image.fromarray(np.uint8(np.clip(srgb * 255, 0, 255).round()))
            buffer = BytesIO()
            image.save(buffer, "DDS", pixel_format="DXT1")
            encoded = buffer.getvalue()
            expected = 8 * ((image.width + 3) // 4) * ((image.height + 3) // 4)
            if encoded[84:88] != b"DXT1" or len(encoded) != 128 + expected:
                raise ValueError("Unexpected BC1 encoder layout.")
            if level == 0:
                header = bytearray(encoded[:128])
                # DDSD_LINEARSIZE describes the entire top-level block payload.
                struct.pack_into("<I", header, 8, 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000)
                struct.pack_into("<I", header, 20, expected)
                struct.pack_into("<I", header, 28, levels)
                struct.pack_into("<I", header, 88, 0)  # FourCC formats omit dwRGBBitCount.
                struct.pack_into("<I", header, 108, 0x1000 | 0x8 | 0x400000)
                out.write(header)
            out.write(encoded[128:])
