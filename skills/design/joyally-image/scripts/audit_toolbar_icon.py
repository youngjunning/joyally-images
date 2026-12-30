"""Read-only optical-size diagnostics for final toolbar PNGs."""
import argparse
import json
from PIL import Image, ImageChops, ImageColor


def measure(mask):
    bounds = mask.getbbox()
    if not bounds:
        return None
    x, y, right, bottom = bounds
    return dict(span=[right - x, bottom - y],
                margins_ltrb=[x, y, mask.width - right, mask.height - bottom],
                coverage_pct=round(100 * mask.histogram()[255] / (mask.width * mask.height), 1))


def audit(image, tile=None, delta=64):
    if image.width != image.height:
        raise ValueError("Expected a square toolbar asset")
    rgba = image.convert("RGBA")
    solid = rgba.getchannel("A").point(lambda a: 255 if a >= 128 else 0)
    outer = measure(solid)
    if not outer:
        raise ValueError("No substantial silhouette at alpha >= 128")
    result = dict(size=image.width, outer=outer)
    if tile is not None:
        base = Image.new("RGB", image.size, tile)
        channels = ImageChops.difference(rgba.convert("RGB"), base).split()
        distance = ImageChops.lighter(ImageChops.lighter(*channels[:2]), channels[2])
        contrast = distance.point(lambda d: 255 if d >= delta else 0)
        result["mark_estimate"] = measure(ImageChops.multiply(solid, contrast))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    parser.add_argument("--tile", help="Known flat tile color, e.g. '#005566'")
    parser.add_argument("--delta", type=int, default=64, help="Minimum channel difference")
    args = parser.parse_args()
    if not 1 <= args.delta <= 255:
        parser.error("delta must be in 1..255")
    try:
        color = ImageColor.getcolor(args.tile, "RGB") if args.tile else None
        for path in args.files:
            with Image.open(path) as image:
                print(json.dumps(dict(file=path, **audit(image, color, args.delta))))
    except (OSError, ValueError) as error:
        parser.error(str(error))
