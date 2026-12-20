"""Draws the Apex app icon (blue tile, white database) as PNG + multi-size ICO."""
import sys
from PIL import Image, ImageDraw

def draw(size):
    S = size * 4  # supersample
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    # vertical blue gradient tile
    grad = Image.new("RGBA", (S, S))
    gd = ImageDraw.Draw(grad)
    top, bot = (59, 130, 246), (29, 78, 216)
    for y in range(S):
        t = y / S
        gd.line([(0, y), (S, y)], fill=tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,))
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(S * 0.22), fill=255)
    im.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(im)
    w = max(2, int(S * 0.06))
    x0, x1 = S * 0.24, S * 0.76
    ry = S * 0.09
    ys = [S * 0.27, S * 0.50, S * 0.73]
    for y in ys[1:]:
        d.arc([x0, y - ry, x1, y + ry], 0, 180, fill="white", width=w)
    d.ellipse([x0, ys[0] - ry, x1, ys[0] + ry], outline="white", width=w)
    d.line([x0 + w / 2, ys[0], x0 + w / 2, ys[2]], fill="white", width=w)
    d.line([x1 - w / 2, ys[0], x1 - w / 2, ys[2]], fill="white", width=w)
    return im.resize((size, size), Image.LANCZOS)

out = sys.argv[1]
big = draw(256)
big.save(f"{out}/apex.png")
big.save(f"{out}/apex.ico", sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("icons written")
