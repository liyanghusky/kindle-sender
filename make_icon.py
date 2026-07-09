# -*- coding: utf-8 -*-
"""Draw the app icon for kindle-sender: an ink enso with a tiny ferry line
crossing it — text ferried to the far shore. Writes app.ico."""
from PIL import Image, ImageDraw

SIZES = [16, 24, 32, 48, 64, 128, 256]
WASHI = (243, 239, 230, 255)
SUMI = (35, 33, 28, 255)
CLAY = (156, 107, 79, 255)


def draw(size):
    s = size * 4  # supersample
    img = Image.new("RGBA", (s, s), WASHI)
    d = ImageDraw.Draw(img)
    w = max(2, s // 14)                     # stroke width
    pad = s // 8
    # enso: open circle (gap at the right, like the UI mark)
    d.arc([pad, pad, s - pad, s - pad], start=300, end=210, fill=SUMI, width=w)
    # water line + ferry dot crossing the middle
    y = int(s * 0.56)
    d.line([int(s * 0.30), y, int(s * 0.70), y], fill=CLAY, width=max(2, w // 2))
    r = max(2, s // 16)
    cx, cy = int(s * 0.62), y - r
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=CLAY)
    return img.resize((size, size), Image.LANCZOS)


def main():
    imgs = [draw(z) for z in SIZES]
    imgs[-1].save("app.ico", format="ICO",
                  sizes=[(z, z) for z in SIZES], append_images=imgs[:-1])
    print("app.ico written")


if __name__ == "__main__":
    main()
