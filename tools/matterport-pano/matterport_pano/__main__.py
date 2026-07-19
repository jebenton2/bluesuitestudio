"""Command-line entry point.

    python -m matterport_pano convert  FACES_DIR -o OUT.jpg
    python -m matterport_pano convert  ROOT_DIR  -o OUT_DIR/   --batch
    python -m matterport_pano download --model SID --key K --secret S -o OUT_DIR/
    python -m matterport_pano preview  FACES_DIR -o preview.jpg
    python -m matterport_pano selftest
"""

from __future__ import annotations

import argparse
import sys


def _parse_color(text: str | None):
    if not text:
        return None
    parts = [int(p) for p in text.replace(",", " ").split()]
    if len(parts) != 3:
        raise argparse.ArgumentTypeError("color must be 'R,G,B' (0-255)")
    return tuple(parts)


def _add_nadir_opts(p):
    p.add_argument("--nadir-degrees", type=float, default=0.0,
                   help="cover this many degrees of latitude at the bottom (tripod area)")
    p.add_argument("--nadir-color", type=str, default=None,
                   help="solid nadir fill 'R,G,B' (needs --nadir-degrees)")
    p.add_argument("--nadir-image", type=str, default=None,
                   help="image stretched across the nadir band, e.g. a logo")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="matterport_pano",
        description="Convert Matterport skybox cube faces into 3DVista-ready "
                    "equirectangular panoramas at full resolution.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    c = sub.add_parser("convert", help="faces -> equirectangular JPEG")
    c.add_argument("faces_dir", help="folder of six faces, or (with --batch) a "
                                     "folder of such folders")
    c.add_argument("-o", "--out", required=True, help="output .jpg (single) or dir (batch)")
    c.add_argument("--batch", action="store_true", help="convert every sub-folder of faces")
    c.add_argument("--prefix", default="pano", help="batch filename prefix")
    c.add_argument("--width", type=int, default=None,
                   help="output width (default 4x face size => 2048 faces -> 8192x4096)")
    c.add_argument("--quality", type=int, default=90, help="JPEG quality 1-100")
    _add_nadir_opts(c)

    d = sub.add_parser("download", help="fetch faces from the Model Data API, then convert")
    d.add_argument("--model", required=True, help="model SID (the ?m= id in the Showcase URL)")
    d.add_argument("--key", required=True, help="API token key")
    d.add_argument("--secret", required=True, help="API token secret")
    d.add_argument("-o", "--out", required=True, help="output dir for panorama JPEGs")
    d.add_argument("--faces-dir", default=None, help="where to cache raw faces (default OUT/faces)")
    d.add_argument("--tiles", type=int, default=1, help="tile grid per face (e.g. 2 or 4 for hi-res)")
    d.add_argument("--query", default=None, help="path to a custom GraphQL query file")
    d.add_argument("--prefix", default="pano", help="output filename prefix")
    d.add_argument("--width", type=int, default=None, help="output width")
    d.add_argument("--quality", type=int, default=90, help="JPEG quality 1-100")
    _add_nadir_opts(d)

    p = sub.add_parser("preview", help="quick low-res equirectangular to check orientation")
    p.add_argument("faces_dir", help="folder of six faces")
    p.add_argument("-o", "--out", required=True, help="output preview image")
    p.add_argument("--width", type=int, default=2048, help="preview width")

    sub.add_parser("selftest", help="verify the projection geometry")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "selftest":
        from selftest import main as run_selftest
        return run_selftest()

    from . import prep

    if args.command == "preview":
        prep.preview(args.faces_dir, args.out, width=args.width)
        print(f"wrote {args.out}")
        return 0

    nadir_color = _parse_color(args.nadir_color)

    if args.command == "convert":
        if args.batch:
            written = prep.convert_tree(
                args.faces_dir, args.out, prefix=args.prefix, out_width=args.width,
                quality=args.quality, nadir_degrees=args.nadir_degrees,
                nadir_color=nadir_color, nadir_image=args.nadir_image,
            )
            print(f"done: {len(written)} panorama(s) -> {args.out}")
        else:
            w, h = prep.convert_faces_dir(
                args.faces_dir, args.out, out_width=args.width, quality=args.quality,
                nadir_degrees=args.nadir_degrees, nadir_color=nadir_color,
                nadir_image=args.nadir_image,
            )
            print(f"wrote {args.out}  ({w}x{h})")
        return 0

    if args.command == "download":
        from . import fetch

        faces_root = args.faces_dir or f"{args.out.rstrip('/')}/faces"
        query = None
        if args.query:
            with open(args.query, encoding="utf-8") as fh:
                query = fh.read()
        print(f"fetching model {args.model} ...")
        pano_dirs = fetch.fetch_model_faces(
            args.model, args.key, args.secret, faces_root,
            query=query, tile_grid=args.tiles,
        )
        print(f"downloaded {len(pano_dirs)} panorama(s) of faces -> {faces_root}")
        written = prep.convert_tree(
            faces_root, args.out, prefix=args.prefix, out_width=args.width,
            quality=args.quality, nadir_degrees=args.nadir_degrees,
            nadir_color=nadir_color, nadir_image=args.nadir_image,
        )
        print(f"done: {len(written)} panorama(s) -> {args.out}")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
