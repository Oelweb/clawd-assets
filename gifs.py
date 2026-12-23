"""build/<state>/*.png -> 3d/<state>.gif: transparent, one shared palette per GIF so colours don't flicker."""
import pathlib
from PIL import Image

here = pathlib.Path(__file__).parent
(here / "3d").mkdir(exist_ok=True)
for d in sorted(p for p in (here / "build").iterdir() if p.is_dir()):
    raw = [Image.open(p).convert("RGBA") for p in sorted(d.glob("*.png"))]
    # Square crop around everything that is ever visible, so Clawd is as big as possible.
    boxes = [f.getchannel("A").point(lambda a: 255 if a > 127 else 0).getbbox() for f in raw]
    x0, y0, x1, y1 = (pick(b[i] for b in boxes) for i, pick in enumerate((min, min, max, max)))
    side, cx, cy = max(x1 - x0, y1 - y0) + 8, (x0 + x1) // 2, (y0 + y1) // 2
    crop = (cx - side // 2, cy - side // 2, cx - side // 2 + side, cy - side // 2 + side)
    frames = [f.crop(crop).resize((320, 320), Image.LANCZOS) for f in raw]
    # GIF alpha is on/off, so every pixel is either fully opaque or index 255.
    masks = [f.getchannel("A").point(lambda a: 255 if a < 128 else 0) for f in frames]
    strip = Image.new("RGB", (320 * 8, 320), "#D97757")
    for i in range(8):
        k = i * len(frames) // 8
        strip.paste(frames[k].convert("RGB"), (320 * i, 0), masks[k].point(lambda a: 255 - a))
    pal = strip.quantize(255, method=Image.Quantize.MEDIANCUT)
    out = []
    for f, m in zip(frames, masks):
        q = f.convert("RGB").quantize(palette=pal, dither=Image.Dither.NONE)
        q.paste(255, mask=m)
        out.append(q)
    path = here / "3d" / f"{d.name}.gif"
    out[0].save(path, save_all=True, append_images=out[1:], duration=50, loop=0, disposal=2, transparency=255, optimize=False)
    chk = Image.open(path)
    chk.seek(chk.n_frames - 1)
    assert chk.convert("RGBA").getpixel((0, 0))[3] == 0, path
    print(path.name, chk.n_frames, path.stat().st_size // 1024, "KB")
