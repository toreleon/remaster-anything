"""Generate a portable two-camera review and a printable comparison."""

import base64
from html import escape

from PIL import Image, ImageDraw, ImageFont


def review_files(folder, recipe):
    scenes = []
    shots = recipe["shots"]
    for index, shot in enumerate(shots):
        name = shot["id"]
        def uri(filename):
            data = (folder / name / filename).read_bytes()
            return "data:image/png;base64," + base64.b64encode(data).decode()

        hidden = " hidden" if index else ""
        scenes.append(f'<div class="scene"{hidden}><img alt="Original gameplay" src="{uri("original.png")}">'
                      f'<img class="after" alt="Remixed floor" src="{uri("remix.png")}"></div>')
    options = "".join(f'<option value="{i}">{escape(s["label"])}</option>' for i, s in enumerate(shots))
    title = escape(recipe["title"] + " / " + recipe["material"])
    html = f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#14171c;color:#f5f5f3;font:16px Inter,system-ui,sans-serif}}
main{{width:min(100% - 32px,1024px);margin:24px auto}}header,footer{{display:flex;align-items:center;gap:14px;flex-wrap:wrap}}
h1{{font-size:clamp(18px,3vw,28px);font-weight:600;flex:1;margin:0}}select{{padding:6px;font:inherit}}
.scene{{position:relative;overflow:hidden}}.scene img{{display:block;width:100%;height:auto}}
.after{{position:absolute;inset:0;clip-path:inset(0 0 0 var(--split,50%))}}
.scene::after{{content:"";position:absolute;left:var(--split,50%);inset-block:0;width:1px;background:white}}
section{{margin:16px 0}}input{{flex:1;accent-color:#72dfd8;min-width:100px}}small{{color:#b8bec5}}footer{{margin-bottom:12px}}
</style><main><header><h1>{title}</h1><label>Camera <select id="camera">{options}</select></label></header>
<section>{''.join(scenes)}</section><footer><span>Original</span>
<input id="split" aria-label="Original and remix split" type="range" min="0" max="100" value="50"><span>Remix</span></footer>
<small>Offline material preview · <a style="color:inherit" href="{escape(recipe["source_page"], quote=True)}">Reference images</a></small></main>
<script>const camera=document.querySelector('#camera'), split=document.querySelector('#split');
camera.onchange=()=>document.querySelectorAll('.scene').forEach((s,i)=>s.hidden=i!==Number(camera.value));
split.oninput=()=>document.documentElement.style.setProperty('--split',split.value+'%');</script></html>"""
    (folder / "review.html").write_text(html, encoding="utf-8")

    # Crop to the floor while keeping the surrounding set and dancers for context.
    shot = shots[0]
    sheets = []
    for name in ("original.png", "remix.png"):
        with Image.open(folder / shot["id"] / name) as img:
            rect = shot.get("comparison_crop", [0, 0, img.width, img.height])
            sheets.append(img.crop(tuple(rect)).convert("RGB"))
    width, height = sheets[0].size
    board = Image.new("RGB", (2 * width + 3, height + 50), (19, 23, 29))
    draw = ImageDraw.Draw(board)
    font = ImageFont.load_default(size=23)
    for i, (img, label) in enumerate(zip(sheets, ("Original", recipe["material"]))):
        left = i * (width + 3)
        board.paste(img, (left, 50))
        draw.text((left + 15, 10), label, font=font, fill=(237, 239, 233))
    board.save(folder / "comparison.jpg", quality=92, subsampling=0)
