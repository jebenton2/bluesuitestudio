"""Turn cube faces into 3DVista-ready equirectangular panoramas.

3DVista (and Pannellum, and Google Street View) import a single 2:1
equirectangular JPEG per panorama and use the filename as the panorama's name.
This module writes clean, sensibly named JPEGs and can optionally cap the nadir
(the tripod hole at the bottom of every Matterport pano).
"""

from __future__ import annotations

import os

import numpy as np
from PIL import Image

from .cubemap import FACES, equirectangular_from_faces
from .faces import load_faces_from_dir


def apply_nadir_cap(
    pano: np.ndarray,
    *,
    degrees: float = 30.0,
    color: tuple[int, int, int] | None = None,
    cap_image: str | None = None,
) -> np.ndarray:
    """Cover the bottom `degrees` of latitude (the tripod/nadir area).

    Pass either a solid `color` or a `cap_image` (e.g. a studio logo) which is
    stretched across the band. Returns a new array.
    """
    if color is None and cap_image is None:
        return pano
    out = pano.copy()
    h = out.shape[0]
    band = int(round((degrees / 180.0) * h))
    band = max(1, min(band, h))
    if cap_image is not None:
        patch = Image.open(cap_image).convert("RGB").resize((out.shape[1], band))
        out[h - band :] = np.asarray(patch)
    else:
        out[h - band :] = np.array(color, dtype=np.uint8)
    return out


def has_all_faces(directory: str) -> bool:
    """True if `directory` directly contains all six face images."""
    try:
        load_faces_from_dir(directory)
        return True
    except (ValueError, OSError):
        return False


def convert_faces_dir(
    faces_dir: str,
    out_path: str,
    *,
    out_width: int | None = None,
    quality: int = 90,
    nadir_degrees: float = 0.0,
    nadir_color: tuple[int, int, int] | None = None,
    nadir_image: str | None = None,
) -> tuple[int, int]:
    """Convert one folder of six faces into a single equirectangular JPEG.

    Returns the (width, height) written.
    """
    faces = load_faces_from_dir(faces_dir)
    pano = equirectangular_from_faces(faces, out_width=out_width)
    if nadir_degrees > 0 and (nadir_color is not None or nadir_image is not None):
        pano = apply_nadir_cap(
            pano, degrees=nadir_degrees, color=nadir_color, cap_image=nadir_image
        )
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    _save(pano, out_path, quality)
    return pano.shape[1], pano.shape[0]


def convert_tree(
    root: str,
    out_dir: str,
    *,
    prefix: str = "pano",
    out_width: int | None = None,
    quality: int = 90,
    nadir_degrees: float = 0.0,
    nadir_color: tuple[int, int, int] | None = None,
    nadir_image: str | None = None,
) -> list[str]:
    """Convert every subfolder-of-six-faces under `root` into named JPEGs.

    Output files are `<prefix>_001.jpg`, `<prefix>_002.jpg`, ... in `out_dir`,
    which is the naming 3DVista turns into panorama titles (rename later to
    room names inside 3DVista or before import).
    """
    subdirs = sorted(
        os.path.join(root, d)
        for d in os.listdir(root)
        if os.path.isdir(os.path.join(root, d))
    )
    if has_all_faces(root):
        subdirs = [root]  # a single pano handed in directly
    os.makedirs(out_dir, exist_ok=True)
    written: list[str] = []
    n = 0
    for sub in subdirs:
        if not has_all_faces(sub):
            continue
        n += 1
        out_path = os.path.join(out_dir, f"{prefix}_{n:03d}.jpg")
        w, h = convert_faces_dir(
            sub,
            out_path,
            out_width=out_width,
            quality=quality,
            nadir_degrees=nadir_degrees,
            nadir_color=nadir_color,
            nadir_image=nadir_image,
        )
        print(f"  wrote {out_path}  ({w}x{h})")
        written.append(out_path)
    return written


def preview(faces_dir: str, out_path: str, width: int = 2048) -> None:
    """Write a small equirectangular image for a quick orientation check."""
    faces = load_faces_from_dir(faces_dir)
    pano = equirectangular_from_faces(faces, out_width=width)
    _save(pano, out_path, quality=85)


def _save(pano: np.ndarray, out_path: str, quality: int) -> None:
    img = Image.fromarray(pano)
    ext = os.path.splitext(out_path)[1].lower()
    if ext in (".jpg", ".jpeg"):
        img.save(out_path, quality=quality, subsampling=0, optimize=True)
    else:
        img.save(out_path)
