"""Geometry self-test for the cube -> equirectangular projection.

Builds a synthetic labelled cube (each face a distinct colour, plus a white
marker in the top-left corner of the FRONT face) and verifies that every face
lands in the expected place in the equirectangular output with no mirroring.

Run:  python selftest.py
"""

import sys

import numpy as np

from matterport_pano.cubemap import equirectangular_from_faces

COLORS = {
    "front": (220, 20, 20),    # red
    "back": (20, 20, 220),     # blue
    "right": (20, 200, 20),    # green
    "left": (220, 200, 20),    # yellow
    "up": (200, 200, 200),     # light grey
    "down": (60, 60, 60),      # dark grey
}
MARKER = (255, 255, 255)       # white, in front face top-left corner


def build_faces(size=256):
    faces = {}
    for name, color in COLORS.items():
        f = np.zeros((size, size, 3), np.uint8)
        f[:, :] = color
        faces[name] = f
    # White marker in the top-left corner of the FRONT face (image coords).
    m = size // 6
    faces["front"][:m, :m] = MARKER
    return faces


def nearest_name(pixel):
    best, best_d = None, 1e18
    for name, color in {**COLORS, "marker": MARKER}.items():
        d = sum((int(a) - int(b)) ** 2 for a, b in zip(pixel, color))
        if d < best_d:
            best, best_d = name, d
    return best


def main():
    faces = build_faces(256)
    pano = equirectangular_from_faces(faces)
    h, w, _ = pano.shape
    ok = True

    # (label, x, y, expected face) sampled well inside each region.
    checks = [
        ("center", w // 2, h // 2, "front"),
        ("theta=-90 (left)", w // 4, h // 2, "left"),
        ("theta=+90 (right)", 3 * w // 4, h // 2, "right"),
        ("theta=180 (back)", 2, h // 2, "back"),
        ("top (up)", w // 2, 3, "up"),
        ("bottom (down)", w // 2, h - 4, "down"),
    ]
    for label, x, y, expected in checks:
        got = nearest_name(pano[y, x])
        status = "OK" if got == expected else "FAIL"
        if got != expected:
            ok = False
        print(f"  [{status}] {label:20s} @({x},{y}) expected={expected:6s} got={got}")

    # Mirror check: the white marker (front face top-left) must appear UP and
    # LEFT of the exact image centre. If it lands up-and-right, the front face
    # is horizontally mirrored.
    white = np.all(np.abs(pano.astype(int) - np.array(MARKER)) < 40, axis=-1)
    ys, xs = np.where(white)
    if len(xs) == 0:
        print("  [FAIL] marker             marker not found in output")
        ok = False
    else:
        cx, cy = xs.mean(), ys.mean()
        left_of_center = cx < w / 2
        above_center = cy < h / 2
        status = "OK" if (left_of_center and above_center) else "FAIL"
        if not (left_of_center and above_center):
            ok = False
        print(
            f"  [{status}] marker centroid    @({cx:.0f},{cy:.0f}) "
            f"center=({w // 2},{h // 2}) -> left={left_of_center} above={above_center}"
        )

    print()
    if ok:
        print(f"PASS - projection geometry correct ({w}x{h} from 256 faces)")
        return 0
    print("FAIL - projection geometry is wrong; see rows above")
    return 1


if __name__ == "__main__":
    sys.exit(main())
