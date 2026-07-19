"""Generate a synthetic labelled cube and convert it, to prove the pipeline and
check face orientation visually.

    python examples/make_demo.py [OUTPUT_DIR]

Writes to OUTPUT_DIR (default: current directory):
    demo_faces/            the six labelled cube faces
    demo_equirect.jpg      the stitched equirectangular panorama

In the equirectangular image FRONT sits in the middle, RIGHT/LEFT to the sides,
BACK at the edges, UP along the top and DOWN along the bottom. Each label reads
upright and un-mirrored when the geometry is correct.
"""

import os
import sys

import numpy as np
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from matterport_pano.cubemap import FACES, equirectangular_from_faces  # noqa: E402

COLORS = {
    "front": (196, 62, 62), "back": (62, 96, 196), "right": (70, 168, 84),
    "left": (206, 170, 54), "up": (150, 150, 158), "down": (74, 78, 86),
}


def _big_text(size, text, fg=(255, 255, 255)):
    """Render text large by drawing small then upscaling (no truetype needed)."""
    small = Image.new("RGB", (len(text) * 6 + 2, 11), (0, 0, 0))
    ImageDraw.Draw(small).text((1, 0), text, fill=fg)
    scale = max(1, size // 90)
    return small.resize((small.width * scale, small.height * scale), Image.NEAREST)


def make_face(name, size=512):
    img = Image.new("RGB", (size, size), COLORS[name])
    d = ImageDraw.Draw(img)
    d.rectangle([4, 4, size - 5, size - 5], outline=(255, 255, 255), width=6)
    # Up-arrow so any rotation is obvious.
    cx = size // 2
    d.polygon([(cx, 40), (cx - 26, 96), (cx + 26, 96)], fill=(255, 255, 255))
    # Corner tick (top-left) to expose mirroring.
    d.rectangle([16, 16, 60, 60], fill=(255, 255, 0))
    label = _big_text(size, name.upper())
    img.paste(label, (cx - label.width // 2, cy_center(size) - label.height // 2))
    return np.asarray(img)


def cy_center(size):
    return size // 2


def main():
    out_dir = sys.argv[1] if len(sys.argv) > 1 else "."
    faces_dir = os.path.join(out_dir, "demo_faces")
    os.makedirs(faces_dir, exist_ok=True)

    faces = {}
    for name in FACES:
        arr = make_face(name)
        faces[name] = arr
        Image.fromarray(arr).save(os.path.join(faces_dir, f"{name}.png"))

    pano = equirectangular_from_faces(faces)  # 512 faces -> 2048x1024
    out_path = os.path.join(out_dir, "demo_equirect.jpg")
    Image.fromarray(pano).save(out_path, quality=90, subsampling=0)
    print(f"faces -> {faces_dir}")
    print(f"panorama -> {out_path}  ({pano.shape[1]}x{pano.shape[0]})")


if __name__ == "__main__":
    main()
