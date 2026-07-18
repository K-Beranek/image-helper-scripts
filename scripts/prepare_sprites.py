#!/usr/bin/env python3
"""
prepare_sprites.py

Batch-prepares game sprites from a CSV config: for each row, optionally
removes the background (rembg), optionally auto-crops to the content's
bounding box, then resizes -- writing the result as a transparent PNG.

Built for the SD-background-and-buildings workflow, but works on any
source images.

WHY THIS EXISTS
----------------
Godot is scaling 1024x1024 source art down to ~150-300px on screen at
runtime, which wastes disk/VRAM on full-resolution files. This script lets
you pre-shrink the files (and, optionally, trim the wasted transparent
padding SD often leaves around a building) so the shipped assets are much
smaller, without having to do it by hand in GIMP per file.

Resizing uses Lanczos resampling, which Pillow applies via an internal
alpha-premultiplication step for RGBA images. That matters specifically
because these images have gone through background removal: "erased"
pixels get alpha=0 but often keep whatever RGB color was originally
there, and a naive resize could otherwise blend that leftover color into
the semi-transparent edge pixels during downscaling -- a faint color
fringe/halo once Godot alpha-blends the sprite onto the scene. Pillow
handles this correctly on its own as long as the image stays in RGBA
mode going into resize() (confirmed against this Pillow install), so
there's no extra premultiply step needed here -- just don't flatten to
RGB before resizing.

CSV FORMAT
----------
One row per image. Columns (header row required, order doesn't matter):

  file_name         Required. Source image file name, resolved relative
                     to the folder the CSV file lives in.

  output_file_name  Optional. Output file name (always written as .png,
                     regardless of the source extension). Defaults to
                     "<file_name stem>.png" if left blank.

  scale             Optional. Percent to scale the (possibly cropped)
                     image by, e.g. "25" for 25%. Mutually exclusive with
                     target_width / target_height -- a row may not set
                     both scale and a target size.

  target_width      Optional. Target width in pixels.
  target_height     Optional. Target height in pixels.
                     - Only target_width set -> height is computed to
                       preserve the (possibly cropped) image's aspect ratio.
                     - Only target_height set -> width is computed to
                       preserve aspect ratio.
                     - Both set -> the image is stretched to exactly that
                       width x height (aspect ratio is NOT preserved in
                       this case -- if the source ratio doesn't match,
                       the result will look stretched/squashed).
                     - None of scale/target_width/target_height set ->
                       no resizing; the (possibly cropped) image is used
                       as-is.

  crop              Optional. yes/no (also accepts true/false/1/0/y/n),
                     default no. If yes, the image is auto-cropped to the
                     tight bounding box of its non-transparent pixels
                     BEFORE resizing -- this trims wasted padding around
                     a building and means width-only/height-only aspect
                     ratio math uses the building's real proportions
                     rather than the padded canvas. Off by default: opt
                     in per row by setting this column to yes.

  crop_padding      Optional. Integer pixels of margin to keep around the
                     tight bounding box when crop=yes (clamped to the
                     image's actual edges). Default 0. Ignored (with a
                     logged note) if crop is not yes.

  remove_background Optional. yes/no, default yes. Set to no if the
                     source image already has a transparent background
                     (e.g. it's already been run through
                     convert_to_transparent.py) and you just want to
                     crop/resize it.

See sprites.example.csv alongside this script for a working example.

Rows are fully validated up front (file exists, no conflicting size
columns, etc.) before anything is processed, so a typo fails fast with a
clear message instead of halfway through a long batch.

If an output file already exists, that row is skipped -- safe to re-run
after adding new rows to the CSV.

USAGE
-----
    python prepare_sprites.py <csv_file> [output_folder]

    <csv_file>        Path to the CSV config. Source images are resolved
                       relative to this file's folder.
    [output_folder]   Path to the output folder, used as-is (NOT joined
                       with the CSV's folder). Defaults to an "output"
                       subfolder next to the CSV file.

REQUIREMENTS
------------
    pip install "rembg[cpu,cli]" pillow
"""

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from PIL import Image

try:
    from rembg import remove as rembg_remove
except ImportError:  # pragma: no cover - exercised only when rembg is missing
    rembg_remove = None

TRUE_VALUES = {"yes", "y", "true", "1"}
FALSE_VALUES = {"no", "n", "false", "0", ""}


class RowError(ValueError):
    """Raised for a row that fails validation; message includes context."""


@dataclass
class RowPlan:
    row_num: int
    file_name: str
    output_file_name: str
    scale: Optional[float]
    target_width: Optional[int]
    target_height: Optional[int]
    crop: bool
    crop_padding: int
    remove_background: bool


def parse_bool(value, default, field_name, row_num):
    text = (value or "").strip().lower()
    if text in TRUE_VALUES:
        return True
    if text in FALSE_VALUES:
        return default if text == "" else False
    raise RowError(
        f"row {row_num}: invalid value {value!r} for '{field_name}' "
        f"(expected yes/no)"
    )


def parse_positive_float(value, field_name, row_num):
    text = (value or "").strip()
    if text == "":
        return None
    try:
        num = float(text)
    except ValueError:
        raise RowError(f"row {row_num}: '{field_name}' must be a number, got {value!r}")
    if num <= 0:
        raise RowError(f"row {row_num}: '{field_name}' must be > 0, got {value!r}")
    return num


def parse_positive_int(value, field_name, row_num):
    text = (value or "").strip()
    if text == "":
        return None
    try:
        num = int(text)
    except ValueError:
        raise RowError(f"row {row_num}: '{field_name}' must be a whole number, got {value!r}")
    if num <= 0:
        raise RowError(f"row {row_num}: '{field_name}' must be > 0, got {value!r}")
    return num


def parse_nonnegative_int(value, field_name, row_num, default=0):
    text = (value or "").strip()
    if text == "":
        return default
    try:
        num = int(text)
    except ValueError:
        raise RowError(f"row {row_num}: '{field_name}' must be a whole number, got {value!r}")
    if num < 0:
        raise RowError(f"row {row_num}: '{field_name}' must be >= 0, got {value!r}")
    return num


def build_row_plan(row, row_num, source_dir):
    file_name = (row.get("file_name") or "").strip()
    if not file_name:
        raise RowError(f"row {row_num}: 'file_name' is required")

    if not (source_dir / file_name).is_file():
        raise RowError(f"row {row_num}: source file not found: {source_dir / file_name}")

    output_file_name = (row.get("output_file_name") or "").strip()
    if not output_file_name:
        output_file_name = Path(file_name).stem + ".png"
    elif not output_file_name.lower().endswith(".png"):
        output_file_name = Path(output_file_name).stem + ".png"

    scale = parse_positive_float(row.get("scale"), "scale", row_num)
    target_width = parse_positive_int(row.get("target_width"), "target_width", row_num)
    target_height = parse_positive_int(row.get("target_height"), "target_height", row_num)

    if scale is not None and (target_width is not None or target_height is not None):
        raise RowError(
            f"row {row_num}: cannot specify both 'scale' and "
            f"'target_width'/'target_height' -- pick one sizing method"
        )

    crop = parse_bool(row.get("crop"), default=False, field_name="crop", row_num=row_num)
    crop_padding = parse_nonnegative_int(
        row.get("crop_padding"), "crop_padding", row_num, default=0
    )
    if not crop and crop_padding:
        print(f"  note: row {row_num}: 'crop_padding' ignored because crop is not yes")

    remove_background = parse_bool(
        row.get("remove_background"), default=True, field_name="remove_background", row_num=row_num
    )

    return RowPlan(
        row_num=row_num,
        file_name=file_name,
        output_file_name=output_file_name,
        scale=scale,
        target_width=target_width,
        target_height=target_height,
        crop=crop,
        crop_padding=crop_padding,
        remove_background=remove_background,
    )


def load_row_plans(csv_path, source_dir):
    with open(csv_path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None or "file_name" not in reader.fieldnames:
            raise RowError(f"CSV is missing a required 'file_name' column: {csv_path}")

        plans = []
        errors = []
        for row_num, row in enumerate(reader, start=2):  # header is row 1
            try:
                plans.append(build_row_plan(row, row_num, source_dir))
            except RowError as exc:
                errors.append(str(exc))

    return plans, errors


def remove_background(img):
    if rembg_remove is None:
        raise RuntimeError(
            "rembg is not installed. Install it with: pip install \"rembg[cpu,cli]\""
        )
    result = rembg_remove(img)
    if result.mode != "RGBA":
        result = result.convert("RGBA")
    return result


def crop_to_content(img, padding):
    """Crop to the tight bounding box of non-transparent pixels, expanded
    by `padding` pixels and clamped to the image bounds. Returns the
    cropped image, or the original image unchanged (with a note) if there
    is no non-transparent content at all."""
    alpha = img.split()[-1]
    bbox = alpha.getbbox()
    if bbox is None:
        return img, False

    left, top, right, bottom = bbox
    left = max(0, left - padding)
    top = max(0, top - padding)
    right = min(img.width, right + padding)
    bottom = min(img.height, bottom + padding)
    return img.crop((left, top, right, bottom)), True


def compute_target_size(width, height, plan):
    if plan.scale is not None:
        new_w = max(1, round(width * plan.scale / 100.0))
        new_h = max(1, round(height * plan.scale / 100.0))
        return new_w, new_h

    if plan.target_width is not None and plan.target_height is not None:
        return plan.target_width, plan.target_height

    if plan.target_width is not None:
        new_h = max(1, round(height * (plan.target_width / width)))
        return plan.target_width, new_h

    if plan.target_height is not None:
        new_w = max(1, round(width * (plan.target_height / height)))
        return new_w, plan.target_height

    return None  # no resize requested


def resize_rgba(img, target_size):
    """Resize an RGBA image. Pillow premultiplies alpha internally for
    RGBA resizes, so this is a thin wrapper -- kept as a named step so the
    "why LANCZOS, why RGBA" reasoning lives in one place (see module
    docstring) rather than being an unexplained inline call."""
    img = img.convert("RGBA")
    return img.resize(target_size, Image.LANCZOS)


def process_row(plan, source_dir, output_dir):
    img = Image.open(source_dir / plan.file_name).convert("RGBA")

    if plan.remove_background:
        img = remove_background(img)

    if plan.crop:
        img, cropped = crop_to_content(img, plan.crop_padding)
        if not cropped:
            print(f"    note: row {plan.row_num}: no non-transparent content found, skipped crop")

    target_size = compute_target_size(img.width, img.height, plan)
    if target_size is not None:
        img = resize_rgba(img, target_size)

    out_path = output_dir / plan.output_file_name
    img.save(out_path)
    return out_path


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("csv_file", help="Path to the CSV config file")
    parser.add_argument(
        "output_folder",
        nargs="?",
        default=None,
        help="Path to the output folder, used as-is (not joined with the "
             "CSV's folder). Defaults to an 'output' subfolder next to the "
             "CSV file.",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv_file)
    if not csv_path.is_file():
        print(f"ERROR: CSV file not found: {csv_path}")
        sys.exit(1)

    source_dir = csv_path.parent

    try:
        plans, errors = load_row_plans(csv_path, source_dir)
    except RowError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)

    if errors:
        print(f"Found {len(errors)} problem(s) in {csv_path}, fix these and re-run:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)

    if not plans:
        print(f"No data rows found in {csv_path}")
        sys.exit(0)

    if args.output_folder is None:
        output_dir = source_dir / "output"
    else:
        output_dir = Path(args.output_folder)
    output_dir.mkdir(parents=True, exist_ok=True)

    total = len(plans)
    converted = 0
    skipped = 0
    failed = 0

    for i, plan in enumerate(plans, start=1):
        out_path = output_dir / plan.output_file_name

        if out_path.exists():
            print(f"[{i}/{total}] {plan.file_name} -> already converted, skipping")
            skipped += 1
            continue

        print(f"[{i}/{total}] {plan.file_name} -> processing...")
        try:
            process_row(plan, source_dir, output_dir)
        except Exception as exc:
            print(f"[{i}/{total}] {plan.file_name} -> FAILED ({exc})")
            failed += 1
            continue

        print(f"[{i}/{total}] {plan.file_name} -> done ({plan.output_file_name})")
        converted += 1

    print()
    print(
        f"Done. {converted} converted, {skipped} already existed, {failed} failed. "
        f"Output in {output_dir}"
    )


if __name__ == "__main__":
    main()
