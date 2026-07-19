# matterport-pano

Convert Matterport skybox **cube faces** into **3DVista-ready equirectangular
panoramas** at full resolution — so your virtual tours use the sharp imagery the
Pro2 actually captured, not the downsampled 8 MP version most people export.

---

## Why this exists (the resolution problem)

The Pro2 captures a very high-resolution panorama, but the "Download 360°
Snapshot" button gives you only **4096 × 2048 (8 MP)** — roughly a 16× downsample.
That is almost certainly why panoramas pulled from a finished tour look softer
than the originals. There is a ladder of resolutions available, and the button
is the bottom rung:

| How you get the panorama | Cube face | Equirectangular | Megapixels | Availability |
| --- | --- | --- | --- | --- |
| "Download 360° Snapshot" button | — | 4096 × 2048 | 8 MP | Everyone (the soft one) |
| **Skybox faces / Model Data API (standard)** | 2048² × 6 | **8192 × 4096** | **33 MP** | Starter / Pro — this is the free win |
| Advanced Imagery add-on | 4096² × 6 | 16384 × 8192 | 134 MP | Business / Enterprise, ~$99/model |
| Camera "native" (theoretical ceiling) | — | ~16384 × 8192 | ~134 MP | Reverse-engineering, not worth it |

Note the last two rows are nearly the same number: the camera's realistic native
ceiling (~16K wide) is what the Advanced Imagery add-on already sells you through
a supported path. So the quality win you're after is the **jump from 8 MP to
33 MP (free) or 134 MP ($99/model)** — not extracting raw frames from the camera.

**This tool handles the last mile:** once you have the six cube faces (from the
Model Data API, the Advanced Imagery export, or any skybox downloader), it
stitches them into one clean equirectangular JPEG, names it for 3DVista, and can
cap the tripod/nadir.

---

## Install

```bash
cd tools/matterport-pano
pip install -r requirements.txt
```

Requires Python 3.9+, Pillow and numpy. No other dependencies.

Verify the projection geometry on your machine:

```bash
python -m matterport_pano selftest
# PASS - projection geometry correct
```

---

## Usage

### 1. Convert faces you already have (the guaranteed path)

Put the six faces in a folder, named by direction:

```
living-room/
  front.jpg  back.jpg  left.jpg  right.jpg  up.jpg  down.jpg
```

```bash
python -m matterport_pano convert living-room/ -o living-room.jpg
# wrote living-room.jpg  (8192x4096)   <- from 2048 px faces
```

Output width defaults to 4× the face size, matching Matterport's own projection
(2048 px faces → 8192 × 4096; 4096 px faces → 16384 × 8192). Override with
`--width`.

Filenames are matched by direction word (`front/back/left/right/up/down` and
aliases like `f/b/l/r/u/d`, `posx/negz`, `top/bottom`) **or** by a trailing
`skybox0`…`skybox5` index. If a tour comes out rotated because of index naming,
see [Face naming](#face-naming) below.

### 2. Batch a whole shoot

Point it at a folder whose sub-folders each hold six faces:

```bash
python -m matterport_pano convert my-scan/ -o panos/ --batch --prefix room
# panos/room_001.jpg, panos/room_002.jpg, ...
```

3DVista uses the filename as the panorama title, so `room_001` etc. import
cleanly; rename to actual room names before or after import.

### 3. Cap the nadir (tripod hole)

```bash
# solid fill
python -m matterport_pano convert living-room/ -o out.jpg --nadir-degrees 25 --nadir-color 20,20,24
# or a logo stretched across the bottom band
python -m matterport_pano convert living-room/ -o out.jpg --nadir-degrees 25 --nadir-image studio-logo.png
```

### 4. Quick orientation preview

```bash
python -m matterport_pano preview living-room/ -o preview.jpg --width 2048
```

### 5. Download straight from the Model Data API (convenience, experimental)

```bash
python -m matterport_pano download \
  --model SID --key TOKEN_KEY --secret TOKEN_SECRET \
  -o panos/ --tiles 1
```

Get `TOKEN_KEY` / `TOKEN_SECRET` from **Matterport account → Settings →
Developer Tools → API Token Management**. `SID` is the `?m=` id in the Showcase
URL. `--tiles N` assembles each face from an N×N tile grid for hi-res delivery.

> The Model Data API versions its GraphQL schema. The default query targets the
> documented `SkyboxPanorama` fields (`urlTemplate` / `tileUrlTemplate` /
> `resolution`) and the response walker finds skybox nodes wherever they are
> nested, but if your account returns something different, pass your own query
> with `--query query.graphql`. The `convert` command above is the reliable
> path; treat `download` as a helper to verify against your own account.

---

## Where to get the six faces

- **Model Data API** — standard accounts return 2K faces (→ 33 MP panos). Use
  the `download` command, or the API explorer, or an open-source skybox
  downloader such as [`fdd4s/matterport-downloader`](https://github.com/fdd4s/matterport-downloader).
- **Advanced Imagery add-on** (~$99/model, Business/Enterprise) — returns 4K
  faces (→ 134 MP panos), the camera's effective native ceiling.
- **Any tool that saves skybox faces** — as long as you end up with six square
  images, this converter takes it from there.

## Face naming

`front/back/left/right/up/down` (and common aliases) are unambiguous and
recommended. Numeric `skybox0…skybox5` naming relies on an index→direction
mapping that can vary; the default is in
[`matterport_pano/faces.py`](matterport_pano/faces.py) (`_INDEX_ORDER`). If a
`skybox`-numbered tour comes out with walls/ceiling swapped, either rename the
files by direction or adjust that mapping — it is a one-line change.

## What's tested vs. best-effort

- **Tested and verified** (`python tests.py`): the cube→equirectangular geometry
  (no rotation/mirroring), tile assembly, filename matching, nadir cap, and the
  full `convert` pipeline on synthetic faces.
- **Best-effort** (can't be exercised without a live model + token): the
  `download` command's exact GraphQL path and tile-URL tokens. Built defensively
  and documented above.

Regenerate a labelled demo panorama to see the geometry yourself:

```bash
python examples/make_demo.py .
# writes demo_faces/ and demo_equirect.jpg
```

## A note on scope

This works with the **supported** Model Data API and with cube faces you export
from your own models — not the Pro2's private camera protocol. Accessing raw
on-camera data or scraping imagery may run against Matterport's Terms of Service;
you are responsible for how you use your account and your own captures.
