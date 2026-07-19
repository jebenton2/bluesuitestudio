"""Fetch cube faces from the Matterport Model Data API.

This uses the SUPPORTED, documented Model Data API (GraphQL) rather than the
private camera protocol or the Showcase CDN. Standard accounts get 2K
(2048x2048) faces -> 8192x4096 panoramas; the Advanced Imagery add-on unlocks
4K faces -> 16384x8192.

Authentication: create an API Token (key + secret) under
  Matterport account -> Settings -> Developer Tools -> API Token Management
and pass them in. Requests use HTTP Basic auth (key as user, secret as pass).

Note: Matterport versions its GraphQL schema. The default query below targets
the documented SkyboxPanorama fields (urlTemplate / tileUrlTemplate /
resolution). If your account's schema nests panoramas differently, the response
walker still finds skybox nodes anywhere in the JSON, and you can supply your
own query with --query. Treat this fetcher as a convenience: the guaranteed
path is `convert` on faces you already have.
"""

from __future__ import annotations

import base64
import json
import os
import re
import urllib.request
from typing import Iterator

import numpy as np
from PIL import Image

from .cubemap import FACES
from .faces import assemble_tiles

DEFAULT_ENDPOINT = "https://api.matterport.com/api/models/graph"

# Best-effort default query. Fields are documented on the Model Data API schema
# pages (SkyboxPanorama). Override with --query if your schema differs.
DEFAULT_QUERY = """
query Skyboxes($id: ID!) {
  model(id: $id) {
    id
    name
    locations {
      id
      pano {
        skybox {
          resolution
          urlTemplate
          tileUrlTemplate
        }
      }
    }
  }
}
""".strip()


def fill_url_template(template: str, **tokens) -> str:
    """Fill a Matterport URL template.

    Handles the placeholder styles Matterport has used: ``{token}``,
    ``{{token}}`` and ``<token>``. Unknown placeholders are left untouched.
    Token values are stringified; e.g. fill_url_template(t, x=0, y=1, face=4).
    """
    result = template
    for key, value in tokens.items():
        if value is None:
            continue
        sval = str(value)
        for pat in (f"{{{{{key}}}}}", f"{{{key}}}", f"<{key}>"):
            result = result.replace(pat, sval)
    return result


def walk_skybox_nodes(data) -> Iterator[dict]:
    """Yield every dict in a nested JSON structure that looks like a skybox.

    A skybox node is any object carrying a ``urlTemplate`` or ``tileUrlTemplate``.
    Walking the whole tree keeps us resilient to where panoramas are nested.
    """
    if isinstance(data, dict):
        if "urlTemplate" in data or "tileUrlTemplate" in data:
            yield data
        for value in data.values():
            yield from walk_skybox_nodes(value)
    elif isinstance(data, list):
        for item in data:
            yield from walk_skybox_nodes(item)


def _http_post_json(url: str, payload: dict, auth: tuple[str, str] | None) -> dict:
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Content-Type", "application/json")
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _http_get_image(url: str, auth: tuple[str, str] | None) -> np.ndarray:
    req = urllib.request.Request(url)
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    with urllib.request.urlopen(req, timeout=60) as resp:
        from io import BytesIO

        return np.asarray(Image.open(BytesIO(resp.read())).convert("RGB"))


def _safe_name(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")
    return cleaned or fallback


def fetch_model_faces(
    model_sid: str,
    token_key: str,
    token_secret: str,
    out_dir: str,
    *,
    endpoint: str = DEFAULT_ENDPOINT,
    query: str | None = None,
    tile_grid: int = 1,
) -> list[str]:
    """Download every panorama's six faces for a model into out_dir/<pano>/.

    Returns the list of per-panorama directories written. Each contains
    front/back/left/right/up/down images ready for `convert`.

    tile_grid > 1 assembles each face from a (tile_grid x tile_grid) set of
    tiles via tileUrlTemplate; tile_grid == 1 uses urlTemplate directly.
    """
    auth = (token_key, token_secret)
    query = query or DEFAULT_QUERY
    data = _http_post_json(endpoint, {"query": query, "variables": {"id": model_sid}}, auth)
    if "errors" in data:
        raise RuntimeError(f"Model Data API returned errors: {data['errors']}")

    nodes = list(walk_skybox_nodes(data.get("data", data)))
    if not nodes:
        raise RuntimeError(
            "no skybox nodes found in the API response. Your schema may nest "
            "panoramas differently; pass a custom --query. Response keys: "
            f"{list((data.get('data') or {}).keys())}"
        )

    written: list[str] = []
    for i, node in enumerate(nodes):
        pano_dir = os.path.join(out_dir, f"pano_{i:03d}")
        os.makedirs(pano_dir, exist_ok=True)
        for face_index, face_name in enumerate(FACES):
            img = _fetch_one_face(node, face_index, face_name, auth, tile_grid)
            Image.fromarray(img).save(os.path.join(pano_dir, f"{face_name}.jpg"), quality=95)
        written.append(pano_dir)
    return written


def _fetch_one_face(node, face_index, face_name, auth, tile_grid) -> np.ndarray:
    if tile_grid > 1 and node.get("tileUrlTemplate"):
        tiles = {}
        for ty in range(tile_grid):
            for tx in range(tile_grid):
                url = fill_url_template(
                    node["tileUrlTemplate"], face=face_index, x=tx, y=ty, z=tile_grid
                )
                tiles[(tx, ty)] = _http_get_image(url, auth)
        return assemble_tiles(tiles, tile_grid, tile_grid)
    template = node.get("urlTemplate") or node.get("tileUrlTemplate")
    url = fill_url_template(template, face=face_index, x=0, y=0, z=0)
    return _http_get_image(url, auth)
