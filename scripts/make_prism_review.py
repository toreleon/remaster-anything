"""Package the paired Prism Hall renders into a portable comparison."""

import argparse
import base64
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def jpeg_uri(image):
    buffer = BytesIO()
    image.save(buffer, "JPEG", quality=93, subsampling=0)
    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def build_review(folder):
    html = Path(__file__).with_name("prism_review.html").read_text(encoding="utf-8")
    thumbnails = []
    for view in ("floor", "exterior"):
        size = None
        for variant in ("legacy", "remaster"):
            with Image.open(folder / "renders" / variant / f"{view}.png") as source:
                image = source.convert("RGB")
            if size is not None and image.size != size:
                raise ValueError(f"Mismatched camera renders for {view}")
            size = image.size
            html = html.replace(f"__{view.upper()}_{variant.upper()}__", jpeg_uri(image))
            if view == "floor":
                image.thumbnail((1000, 563), Image.Resampling.LANCZOS)
                thumbnails.append(image)
    (folder / "review.html").write_text(html, encoding="utf-8")
    width, height = thumbnails[0].size
    comparison = Image.new("RGB", (2 * width + 34, height + 72), "#101721")
    draw = ImageDraw.Draw(comparison)
    font = ImageFont.load_default(size=24)
    for index, (image, title) in enumerate(zip(thumbnails, ("Low-detail", "Remastered"))):
        left = 12 + index * (width + 10)
        draw.text((left, 16), title, fill="#f4f7f9", font=font)
        comparison.paste(image, (left, 58))
    comparison.save(folder / "comparison.jpg", quality=93, subsampling=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="Output directory from build_prism_hall.py")
    build_review(parser.parse_args().folder)
