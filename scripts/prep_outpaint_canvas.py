#!/usr/bin/env python3
"""
prep_outpaint_canvas.py

Prepares the two images Forge Neo's img2img "Inpaint upload" tab needs to
outpaint an image onto a larger canvas:

  - a BASE image: the original pasted centered onto the new, larger canvas
  - a MASK image: white where the canvas should be regenerated (the new
    border), black where the original must be protected

Your Forge Neo build ("Neo" branch) doesn't ship the "Outpainting mk2"
script, so this replaces the two prep steps that script would otherwise
do for you. The actual generation still happens manually in the Forge
Neo UI, using the Inpaint upload tab.

USAGE
-----
Two-pass workflow for 1024x1024 -> 1920x1080 (see accompanying instructions):

    # Pass 1: widen left/right, 1024x1024 -> 1920x1024
    python prep_outpaint_canvas.py source.png 1920 1024 --out-prefix pass1

    # Pass 2: after generating pass 1 in the UI, save its result, then
    # close the last 56px of height, 1920x1024 -> 1920x1080
    python prep_outpaint_canvas.py pass1_result.png 1920 1080 --out-prefix pass2

Each run writes <prefix>_base.png and <prefix>_mask.png. In the Inpaint
upload tab: upload _base.png as "Image to inpaint", _mask.png as "Mask".
Set Width/Height to match the target size exactly (e.g. 1920 x 1024 for
pass 1) and Resize mode to "Just resize" — no actual resizing happens
since the uploaded images are already exactly that size. Recommended:
set "Masked content" to "latent noise" so the placeholder fill color in
the base image (outside the pasted original) doesn't influence generation
at all — only the mask shape matters.
"""

import argparse

from PIL import Image, ImageDraw


def build_canvas(input_path, target_w, target_h, out_prefix, fill_color=(0, 0, 0)):
    src = Image.open(input_path).convert("RGB")
    sw, sh = src.size
    if sw > target_w or sh > target_h:
        raise SystemExit(
            f"ERROR: source is {sw}x{sh}, which is larger than the target "
            f"{target_w}x{target_h} in at least one dimension. This script "
            f"only handles expanding a canvas, not shrinking it."
        )

    offset_x = (target_w - sw) // 2
    offset_y = (target_h - sh) // 2

    base = Image.new("RGB", (target_w, target_h), fill_color)
    base.paste(src, (offset_x, offset_y))

    mask = Image.new("L", (target_w, target_h), 255)  # white = regenerate
    draw = ImageDraw.Draw(mask)
    draw.rectangle(
        [offset_x, offset_y, offset_x + sw - 1, offset_y + sh - 1],
        fill=0,  # black = protect (the original image)
    )

    base_path = f"{out_prefix}_base.png"
    mask_path = f"{out_prefix}_mask.png"
    base.save(base_path)
    mask.save(mask_path)

    pad_x = target_w - sw
    pad_y = target_h - sh
    print(f"Source: {sw}x{sh}  ->  Target: {target_w}x{target_h}")
    print(f"Original placed at offset ({offset_x}, {offset_y})")
    print(f"New border: {pad_x}px total width ({pad_x // 2}px each side), "
          f"{pad_y}px total height ({pad_y // 2}px each side)")
    print(f"Wrote {base_path}")
    print(f"Wrote {mask_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("input", help="Path to the source image")
    parser.add_argument("width", type=int, help="Target canvas width")
    parser.add_argument("height", type=int, help="Target canvas height")
    parser.add_argument("--out-prefix", default="outpaint", help="Prefix for output files")
    args = parser.parse_args()
    build_canvas(args.input, args.width, args.height, args.out_prefix)