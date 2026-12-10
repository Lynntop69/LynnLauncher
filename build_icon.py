from PIL import Image, ImageDraw, ImageFilter
from pathlib import Path
import math

OUT = Path("assets")
OUT.mkdir(exist_ok=True)

def make_icon(size):
    scale = size / 256
    im = Image.new("RGBA", (size, size), (3, 5, 10, 255))
    px = im.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * size)
            px[x, y] = (int(3 + 2*t), int(6 + 5*t), int(13 + 13*t), 255)

    mask = Image.new("L", (size, size), 0)
    md = ImageDraw.Draw(mask)
    md.rounded_rectangle((2*scale, 2*scale, 254*scale, 254*scale), radius=42*scale, fill=255)
    im.putalpha(mask)

    glow = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    pts = [(42,210),(75,77),(133,36),(112,104),(93,178),(210,178),(183,210)]
    pts = [(int(x*scale), int(y*scale)) for x,y in pts]
    gd.line(pts + [pts[0]], fill=(0,115,255,220), width=max(2,int(10*scale)), joint="curve")
    glow = glow.filter(ImageFilter.GaussianBlur(max(2,int(9*scale))))
    im = Image.alpha_composite(im, glow)

    d = ImageDraw.Draw(im)
    d.rounded_rectangle((3*scale,3*scale,253*scale,253*scale), radius=41*scale, outline=(0,94,220,220), width=max(1,int(2*scale)))
    poly = [(42,210),(75,77),(133,36),(112,104),(93,178),(210,178),(183,210)]
    poly = [(int(x*scale), int(y*scale)) for x,y in poly]
    d.polygon(poly, fill=(13,25,46,255), outline=(24,157,255,255))
    d.line(poly + [poly[0]], fill=(25,174,255,255), width=max(1,int(2*scale)), joint="curve")
    d.line([(int(76*scale),int(198*scale)),(int(111*scale),int(189*scale)),(int(190*scale),int(189*scale))], fill=(0,93,210,220), width=max(1,int(2*scale)))
    return im

sizes = [256, 128, 64, 48, 32, 16]
make_icon(256).save(OUT / "lynn-icon.png")
make_icon(256).save(OUT / "lynn-icon.ico", format="ICO", sizes=[(n,n) for n in sizes])
print("Created assets/lynn-icon.ico and assets/lynn-icon.png")
