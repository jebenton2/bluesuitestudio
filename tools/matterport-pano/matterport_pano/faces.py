"""Loading and assembling Matterport cube faces.

Faces can arrive three ways:
  1. Six ready-made square images in a folder (named by direction).
  2. Six faces each split into a grid of tiles (high-resolution delivery).
  3. Fetched from the Model Data API (see fetch.py).

This module handles (1) and (2): mapping assorted file-naming schemes onto the
canonical face names used by cubemap.py, and stitching tiled faces together.
"""

from __future__ import annotations

import os
import re

import numpy as np
from PIL import Image

from .cubemap import FACES

# Map the many face-naming schemes people encounter onto the canonical names.
# Direction words are unambiguous and are the recommended way to name files.
_ALIASES = {
    "front": "front", "f": "front", "posz": "front", "pz": "front",
    "back": "back", "b": "back", "negz": "back", "nz": "back",
    "left": "left", "l": "left", "negx": "left", "nx": "left",
    "right": "right", "r": "right", "posx": "right", "px": "right",
    "up": "up", "u": "up", "top": "up", "posy": "up", "py": "up",
    "down": "down", "d": "down", "bottom": "down", "negy": "down", "ny": "down",
}

# Fallback for numeric "skybox0..skybox5" naming. Matterport's Showcase skybox
# index order; adjust here (or pass an explicit mapping) if a particular model
# comes out rotated. Documented in the README.
_INDEX_ORDER = {
    0: "right",
    1: "left",
    2: "up",
    3: "down",
    4: "front",
    5: "back",
}

_IMG_EXTS = (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff")


def _canonical_from_name(stem: str, index_order: dict[int, str]) -> str | None:
    """Infer a canonical face name from a filename stem."""
    low = stem.lower()
    # Direction-word tokens (checked longest-first so "front" beats "f").
    tokens = re.split(r"[^a-z]+", low)
    for alias in sorted(_ALIASES, key=len, reverse=True):
        if alias in tokens:
            return _ALIASES[alias]
    # Numeric skybox index, e.g. "..._skybox3" or trailing "-3".
    m = re.search(r"(?:skybox|face|pano)?[ _-]?([0-5])(?!.*\d)", low)
    if m:
        return index_order.get(int(m.group(1)))
    return None


def load_faces_from_dir(
    path: str, index_order: dict[int, str] | None = None
) -> dict[str, np.ndarray]:
    """Load six cube faces from a directory of images.

    Filenames are matched to faces by direction word (front/back/left/right/
    up/down and common aliases) or by a trailing 0-5 skybox index.
    """
    index_order = index_order or _INDEX_ORDER
    found: dict[str, str] = {}
    for entry in sorted(os.listdir(path)):
        full = os.path.join(path, entry)
        if not os.path.isfile(full):
            continue
        stem, ext = os.path.splitext(entry)
        if ext.lower() not in _IMG_EXTS:
            continue
        name = _canonical_from_name(stem, index_order)
        if name and name not in found:
            found[name] = full

    missing = [f for f in FACES if f not in found]
    if missing:
        raise ValueError(
            f"could not find these faces in {path!r}: {', '.join(missing)}. "
            f"Name files by direction (front/back/left/right/up/down) or "
            f"skybox0..skybox5. Found: {sorted(found)}"
        )
    return {name: _load_square(found[name]) for name in FACES}


def _load_square(path: str) -> np.ndarray:
    img = Image.open(path).convert("RGB")
    if img.width != img.height:
        raise ValueError(f"face image {path!r} is not square ({img.width}x{img.height})")
    return np.asarray(img)


def assemble_tiles(tiles: dict[tuple[int, int], np.ndarray], cols: int, rows: int) -> np.ndarray:
    """Stitch a grid of tiles into one face image.

    tiles: mapping of (col, row) -> tile array, row 0 at the top, col 0 at left.
    All tiles must share the same shape.
    """
    if not tiles:
        raise ValueError("no tiles to assemble")
    any_tile = next(iter(tiles.values()))
    th, tw = any_tile.shape[:2]
    face = np.zeros((th * rows, tw * cols, any_tile.shape[2]), dtype=any_tile.dtype)
    for (cx, cy), tile in tiles.items():
        if not (0 <= cx < cols and 0 <= cy < rows):
            raise ValueError(f"tile coord {(cx, cy)} outside {cols}x{rows} grid")
        face[cy * th : (cy + 1) * th, cx * tw : (cx + 1) * tw] = tile
    return face
