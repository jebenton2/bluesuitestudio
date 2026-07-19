"""Unit + end-to-end tests for the parts that don't need a live Matterport model.

Run:  python tests.py
"""

import os
import sys
import tempfile

import numpy as np
from PIL import Image

from matterport_pano.cubemap import FACES, equirectangular_from_faces
from matterport_pano.faces import assemble_tiles, load_faces_from_dir
from matterport_pano.fetch import fill_url_template, walk_skybox_nodes
from matterport_pano import prep

FAILURES = []


def check(cond, label):
    print(f"  [{'OK' if cond else 'FAIL'}] {label}")
    if not cond:
        FAILURES.append(label)


def test_fill_url_template():
    print("fill_url_template:")
    check(fill_url_template("a/{{x}}_{{y}}.jpg", x=1, y=2) == "a/1_2.jpg", "{{token}} style")
    check(fill_url_template("a/{face}.jpg", face=4) == "a/4.jpg", "{token} style")
    check(fill_url_template("a/<x>-<y>.jpg", x=0, y=3) == "a/0-3.jpg", "<token> style")
    check(fill_url_template("a/{{x}}.jpg", y=9) == "a/{{x}}.jpg", "unknown token left intact")


def test_walk_skybox_nodes():
    print("walk_skybox_nodes:")
    data = {"data": {"model": {"locations": [
        {"pano": {"skybox": {"urlTemplate": "u0", "resolution": "2k"}}},
        {"pano": {"skybox": {"tileUrlTemplate": "t1"}}},
    ]}}}
    nodes = list(walk_skybox_nodes(data))
    check(len(nodes) == 2, "finds both skybox nodes in nested json")
    check(nodes[0]["urlTemplate"] == "u0", "preserves node contents")


def test_assemble_tiles():
    print("assemble_tiles:")
    # 2x2 grid of 4x4 solid tiles, each a different value.
    tiles = {}
    for cy in range(2):
        for cx in range(2):
            tiles[(cx, cy)] = np.full((4, 4, 3), cx * 10 + cy, np.uint8)
    face = assemble_tiles(tiles, 2, 2)
    check(face.shape == (8, 8, 3), "assembled shape 8x8")
    check(face[0, 0, 0] == 0 and face[0, 4, 0] == 10, "top row: (0,0) then (1,0)")
    check(face[4, 0, 0] == 1 and face[4, 4, 0] == 11, "bottom row: (0,1) then (1,1)")


def _write_faces(directory, colors, size=128, naming="word"):
    os.makedirs(directory, exist_ok=True)
    for i, name in enumerate(FACES):
        arr = np.zeros((size, size, 3), np.uint8)
        arr[:] = colors[name]
        fname = f"{name}.png" if naming == "word" else f"scan_skybox{i}.png"
        Image.fromarray(arr).save(os.path.join(directory, fname))


def test_load_and_convert():
    print("load_faces_from_dir + convert (end-to-end):")
    colors = {
        "front": (220, 20, 20), "back": (20, 20, 220), "right": (20, 200, 20),
        "left": (220, 200, 20), "up": (200, 200, 200), "down": (60, 60, 60),
    }
    with tempfile.TemporaryDirectory() as tmp:
        fdir = os.path.join(tmp, "faces")
        _write_faces(fdir, colors, naming="word")
        faces = load_faces_from_dir(fdir)
        check(set(faces) == set(FACES), "loaded all six by direction word")

        out = os.path.join(tmp, "pano.jpg")
        w, h = prep.convert_faces_dir(fdir, out, quality=90)
        check((w, h) == (512, 256), "512x256 from 128px faces (4x)")
        check(os.path.exists(out), "wrote output jpg")

        pano = np.asarray(Image.open(out).convert("RGB"))
        center = pano[h // 2, w // 2]
        check(abs(int(center[0]) - 220) < 30 and int(center[1]) < 60,
              "pano center is the front face colour")

        # nadir cap: bottom band becomes the requested colour.
        out2 = os.path.join(tmp, "pano_nadir.jpg")
        prep.convert_faces_dir(fdir, out2, nadir_degrees=30, nadir_color=(0, 0, 0))
        p2 = np.asarray(Image.open(out2).convert("RGB"))
        check(int(p2[h - 2, w // 2].max()) < 20, "nadir band filled black")

        # index-style naming (scan_skybox0..5) also resolves.
        idir = os.path.join(tmp, "idx")
        _write_faces(idir, colors, naming="index")
        ifaces = load_faces_from_dir(idir)
        check(set(ifaces) == set(FACES), "loaded all six by skybox index")


def main():
    print("== projection geometry ==")
    from selftest import main as run_selftest
    geom_ok = run_selftest() == 0

    print("\n== unit + e2e ==")
    test_fill_url_template()
    test_walk_skybox_nodes()
    test_assemble_tiles()
    test_load_and_convert()

    print()
    if geom_ok and not FAILURES:
        print("ALL TESTS PASSED")
        return 0
    print(f"FAILURES: {len(FAILURES) + (0 if geom_ok else 1)}")
    for f in FAILURES:
        print(f"  - {f}")
    if not geom_ok:
        print("  - projection geometry selftest")
    return 1


if __name__ == "__main__":
    sys.exit(main())
