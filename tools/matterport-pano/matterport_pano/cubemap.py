"""Cube-face (skybox) to equirectangular projection.

Matterport serves each panorama as six square cube faces (a "skybox"):
front, back, left, right, up, down. Panorama viewers such as 3DVista, Pannellum,
and Google Street View expect a single 2:1 equirectangular image. This module
reprojects the six faces into one equirectangular panorama at full face
resolution, with bilinear sampling to keep edges clean.

Resolution math (matches Matterport's own projection):
    2048 px faces -> 8192 x 4096 equirectangular (~33 MP)
    4096 px faces -> 16384 x 8192 equirectangular (~134 MP)

The geometry is validated by selftest.py, which builds a synthetic labelled
cube and checks that each face lands where it should with no mirroring.
"""

from __future__ import annotations

import numpy as np

# Canonical face set and axis convention used internally.
#   +X = right, -X = left, +Y = up, -Y = down, +Z = front, -Z = back
# For each face we store an orthonormal (normal, right, down) triple, where
# "right" and "down" are the directions of increasing column / row in the
# stored face image. A ray D that belongs to a face hits it at P = D / (D . n);
# the in-image coordinates are then u = P . right, v = P . down, both in [-1, 1].
FACES = ("front", "back", "left", "right", "up", "down")

_BASIS = {
    #          normal          right           down
    "front": ((0, 0, 1), (1, 0, 0), (0, -1, 0)),
    "back": ((0, 0, -1), (-1, 0, 0), (0, -1, 0)),
    "right": ((1, 0, 0), (0, 0, -1), (0, -1, 0)),
    "left": ((-1, 0, 0), (0, 0, 1), (0, -1, 0)),
    "up": ((0, 1, 0), (1, 0, 0), (0, 0, 1)),
    "down": ((0, -1, 0), (1, 0, 0), (0, 0, -1)),
}


def _bilinear_sample(face: np.ndarray, s: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Sample face (S,S,3 float) at continuous texture coords s,t in [0,1].

    s increases with image column (right), t increases with image row (down).
    """
    size = face.shape[0]
    fx = np.clip(s * size - 0.5, 0, size - 1)
    fy = np.clip(t * size - 0.5, 0, size - 1)
    x0 = np.floor(fx).astype(np.intp)
    y0 = np.floor(fy).astype(np.intp)
    x1 = np.minimum(x0 + 1, size - 1)
    y1 = np.minimum(y0 + 1, size - 1)
    wx = (fx - x0)[..., None]
    wy = (fy - y0)[..., None]
    top = face[y0, x0] * (1 - wx) + face[y0, x1] * wx
    bot = face[y1, x0] * (1 - wx) + face[y1, x1] * wx
    return top * (1 - wy) + bot * wy


def equirectangular_from_faces(
    faces: dict[str, np.ndarray], out_width: int | None = None
) -> np.ndarray:
    """Reproject six cube faces into one equirectangular image.

    faces: mapping of face name -> HxWx3 uint8 array. All faces must be square
           and the same size.
    out_width: width of the output. Defaults to 4x the face size, which yields
               the same pixel count Matterport uses (faces=2048 -> 8192x4096).
    Returns an (H, W, 3) uint8 array with H = out_width // 2.
    """
    missing = [f for f in FACES if f not in faces]
    if missing:
        raise ValueError(f"missing cube faces: {', '.join(missing)}")

    size = faces["front"].shape[0]
    for name, img in faces.items():
        if img.shape[0] != img.shape[1]:
            raise ValueError(f"face '{name}' is not square: {img.shape}")
        if img.shape[0] != size:
            raise ValueError(
                f"face '{name}' size {img.shape[0]} != front size {size}"
            )

    width = out_width if out_width is not None else 4 * size
    height = width // 2

    # Direction vector for every output pixel.
    #   longitude theta in [-pi, pi) left->right, 0 = front (+Z)
    #   latitude  phi   in ( pi/2, -pi/2) top->bottom
    theta = ((np.arange(width) + 0.5) / width) * (2 * np.pi) - np.pi
    phi = (np.pi / 2) - ((np.arange(height) + 0.5) / height) * np.pi
    cos_phi = np.cos(phi)[:, None]
    sin_phi = np.sin(phi)[:, None]
    dx = cos_phi * np.sin(theta)[None, :]
    dy = np.broadcast_to(sin_phi, (height, width))
    dz = cos_phi * np.cos(theta)[None, :]
    dirs = np.stack((dx, dy, dz), axis=-1)  # (H, W, 3)

    out = np.zeros((height, width, 3), dtype=np.float64)
    abs_dirs = np.abs(dirs)
    dominant = np.argmax(abs_dirs, axis=-1)  # 0=x, 1=y, 2=z

    for name in FACES:
        normal, right, down = (np.asarray(v, dtype=np.float64) for v in _BASIS[name])
        axis = int(np.argmax(np.abs(normal)))
        sign = normal[axis]
        mask = (dominant == axis) & (np.sign(dirs[..., axis]) == sign)
        if not mask.any():
            continue
        d = dirs[mask]  # (N, 3)
        denom = d @ normal  # positive on this face
        u = (d @ right) / denom
        v = (d @ down) / denom
        s = (u + 1.0) * 0.5
        t = (v + 1.0) * 0.5
        out[mask] = _bilinear_sample(faces[name].astype(np.float64), s, t)

    return np.clip(out + 0.5, 0, 255).astype(np.uint8)
