#!/usr/bin/env python3
"""
convert_to_transparent.py

Batch-converts all images in a source folder to transparent-background
PNGs, using rembg (must be installed and on PATH: `pip install "rembg[cpu,cli]"`).

For each image directly inside the source folder, this script shells out to:

    rembg i <source_file> <output_file>

which is the exact command confirmed to give good results manually. Output
files are always written as .png (transparency requires PNG).

If no output folder is given, it defaults to an "output" subfolder created
inside the source folder. If an output folder IS given, it is used as-is --
it does NOT have to live inside the source folder; it can be any path
(relative to the current directory, or absolute).

If an output file already exists for a given source image, that image is
skipped -- this makes it safe to re-run the script after adding new files
to the source folder without redoing already-converted images.

USAGE
-----
    python convert_to_transparent.py <source_folder> [output_folder]

    <source_folder>   Folder containing the images to convert.
    [output_folder]   Path to the output folder. Defaults to an "output"
                       subfolder of <source_folder>. If given, it is used
                       as-is and is NOT joined with <source_folder>.

EXAMPLE
-------
    python convert_to_transparent.py convert_to_transparent
        -> writes to convert_to_transparent\\output\\

    python convert_to_transparent.py convert_to_transparent output
        -> writes to .\\output\\ (a sibling of convert_to_transparent,
           NOT convert_to_transparent\\output\\)
"""

import argparse
import subprocess
import sys
from pathlib import Path

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".bmp", ".webp", ".tif", ".tiff"}


def find_source_images(source_dir, output_dir):
    """Return sorted list of image files directly inside source_dir,
    excluding anything inside output_dir (so re-runs don't reprocess
    already-converted output)."""
    images = []
    for entry in sorted(source_dir.iterdir()):
        if not entry.is_file():
            continue
        try:
            entry.relative_to(output_dir)
            continue  # inside the output folder, skip
        except ValueError:
            pass
        if entry.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        images.append(entry)
    return images


def convert_one(src_path, out_path):
    """Run `rembg i <src> <out>`. Returns (ok, stderr_tail)."""
    result = subprocess.run(
        ["rembg", "i", str(src_path), str(out_path)],
        capture_output=True,
        text=True,
    )
    ok = result.returncode == 0 and out_path.exists()
    stderr_tail = ""
    if not ok and result.stderr and result.stderr.strip():
        stderr_tail = result.stderr.strip().splitlines()[-1]
    return ok, stderr_tail


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("source_folder", help="Folder containing the images to convert")
    parser.add_argument(
        "output_folder",
        nargs="?",
        default=None,
        help="Path to the output folder, used as-is (not joined with "
             "source_folder). Defaults to an 'output' subfolder of "
             "source_folder.",
    )
    args = parser.parse_args()

    source_dir = Path(args.source_folder)
    if not source_dir.is_dir():
        print(f"ERROR: source folder not found: {source_dir}")
        sys.exit(1)

    if args.output_folder is None:
        output_dir = source_dir / "output"
    else:
        output_dir = Path(args.output_folder)
    output_dir.mkdir(parents=True, exist_ok=True)

    images = find_source_images(source_dir, output_dir)
    if not images:
        print(f"No image files found directly inside {source_dir}")
        sys.exit(0)

    total = len(images)
    converted = 0
    skipped = 0
    failed = 0

    for i, src_path in enumerate(images, start=1):
        out_path = output_dir / (src_path.stem + ".png")

        if out_path.exists():
            print(f"[{i}/{total}] {src_path.name} -> already converted, skipping")
            skipped += 1
            continue

        print(f"[{i}/{total}] {src_path.name} -> converting...")
        ok, stderr_tail = convert_one(src_path, out_path)

        if not ok:
            print(f"[{i}/{total}] {src_path.name} -> FAILED")
            if stderr_tail:
                print(f"    {stderr_tail}")
            failed += 1
            continue

        print(f"[{i}/{total}] {src_path.name} -> done ({out_path.name})")
        converted += 1

    print()
    print(
        f"Done. {converted} converted, {skipped} already existed, {failed} failed. "
        f"Output in {output_dir}"
    )


if __name__ == "__main__":
    main()
