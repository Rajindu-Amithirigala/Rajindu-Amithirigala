#!/usr/bin/env python3
"""Cuts tools/scroll/source.png into the background slices build.py draws on.

    pip install pillow && python tools/cut_scroll.py

Only needed after changing SLICES in build.py or swapping the scroll picture.
"""
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from build import HEIGHT, SLICES, TOOLS

SRC = Image.open(TOOLS / "scroll" / "source.png").convert("RGB")
EDGE, PAPER = 34, 54  # where the woven border and the paper start, from each side


def motif(box, scale):
    """A bamboo drawing on its own, white where there is only paper."""
    grey = SRC.crop(box).convert("L")
    for y in range(grey.height):  # even out the shadow under the top roller
        row = grey.crop((0, y, grey.width, y + 1))
        lightest = max(1, sorted(row.tobytes())[int(grey.width * .9)])
        grey.paste(row.point(lambda v: min(255, v * 240 // lightest)), (0, y))
    grey = grey.point(lambda v: 255 if v > 222 else min(255, int(v * 255 / 222)))
    return grey.resize((round(grey.width * scale), round(grey.height * scale)), Image.LANCZOS)


def stamp(canvas, picture, x, y):
    layer = Image.new("L", canvas.size, 255)
    layer.paste(picture, (x, y))
    return ImageChops.multiply(canvas, Image.merge("RGB", [layer] * 3))


def border(box):
    """The woven edge, repeated down the page with soft joins."""
    tile = SRC.crop(box).resize((PAPER - EDGE, 450), Image.LANCZOS)
    fade = Image.linear_gradient("L").resize((tile.width, 50))
    mask = Image.new("L", tile.size, 255)
    mask.paste(fade, (0, 0))
    strip = Image.new("RGB", (tile.width, HEIGHT))
    strip.paste(tile, (0, 0))
    for y in range(400, HEIGHT, 400):
        strip.paste(tile, (0, y), mask)
    return strip


def roller():
    w, h = 1000, 108
    img, big = Image.new("RGBA", (w, h)), 4
    for src, dst, r in [((18, 24, 56, 84), (2, 18, 40, 88), 8), ((850, 24, 888, 84), (960, 18, 998, 88), 8),
                        ((62, 17, 844, 94), (26, 6, 974, 102), 10)]:
        size = (dst[2] - dst[0], dst[3] - dst[1])
        mask = Image.new("L", (size[0] * big, size[1] * big))
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] * big - 1, size[1] * big - 1), r * big, fill=255)
        img.paste(SRC.crop(src).resize(size, Image.LANCZOS), dst[:2], mask.resize(size, Image.LANCZOS))
    return img


paper = SRC.crop((92, 450, 808, 900)).resize((1000 - 2 * PAPER, HEIGHT), Image.BICUBIC)
page = Image.new("RGB", (1000, HEIGHT), "#f8f6ee")
page.paste(paper, (PAPER, 0))
page = stamp(page, motif((88, 100, 300, 445), .85).transpose(Image.FLIP_LEFT_RIGHT), 1000 - PAPER - 180, 100)
page = stamp(page, motif((540, 925, 811, 1380), .74), 1000 - PAPER - 200, HEIGHT - 100 - 336)
page.paste(border((68, 450, 87, 900)), (EDGE, 0))
page.paste(border((814, 450, 833, 900)), (1000 - PAPER, 0))

shade = Image.new("L", page.size, 255)
pen = ImageDraw.Draw(shade)
pen.rectangle((0, 0, 1000, 104), fill=130)
pen.rectangle((0, HEIGHT - 104, 1000, HEIGHT), fill=170)
shade = shade.filter(ImageFilter.GaussianBlur(12))
page = ImageChops.multiply(page, Image.merge("RGB", [shade] * 3)).convert("RGBA")

alpha = Image.new("L", page.size)
ImageDraw.Draw(alpha).rectangle((EDGE, 50, 1000 - EDGE - 1, HEIGHT - 50), fill=255)
page.putalpha(alpha)
page.alpha_composite(roller(), (0, 0))
page.alpha_composite(roller(), (0, HEIGHT - 108))

for name, (x, y, w, h) in SLICES.items():
    page.crop((x, y, x + w, y + h)).save(TOOLS / "scroll" / f"{name}.webp", quality=84, method=6)
