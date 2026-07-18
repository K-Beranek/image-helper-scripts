# convert_to_transparent.py — setup & usage

Batch-converts every image in a folder to a transparent-background PNG, using [`rembg`](https://github.com/danielgatis/rembg) for local/offline AI background removal. Skips files that already have a converted output, and reports progress as it goes — built so it's safe to re-run after dropping new source images into the folder.

## Files

- [`../scripts/convert_to_transparent.py`](../scripts/convert_to_transparent.py) — the script

## One-time setup

Install dependencies (see [`../requirements.txt`](../requirements.txt) at the repo root):

```
pip install -r requirements.txt
```

`rembg`'s CPU build is sufficient for this — background removal isn't performance-critical enough to be worth chasing a matching CUDA Toolkit install for GPU acceleration. If you previously installed a GPU build and hit an `onnxruntime-gpu` / CUDA error, uninstall `rembg` and `onnxruntime-gpu` first, then reinstall from `requirements.txt`.

## Running it

Point it at a folder of source images. Using this repo's gitignored `scratch/` folder as an example:

```
python scripts/convert_to_transparent.py scratch/my_images
```

With no second argument, output goes to an `output` subfolder inside the source folder — here, `scratch/my_images/output/`. Every file directly inside the source folder is converted to a transparent PNG (regardless of source extension), one at a time, with progress reported as `[i/total] filename -> ...`.

To use a specific output folder instead (used as-is, not nested inside the source folder):

```
python scripts/convert_to_transparent.py scratch/my_images scratch/my_images_transparent
```

Re-running the same command skips any file that already has a converted output:

```
[1/3] building_a.png -> already converted, skipping
[2/3] building_b.png -> converting...
[2/3] building_b.png -> done (building_b.png)
```

so it's safe to add new source images to the folder and re-run without redoing finished work.

## How it works

For each source image, the script shells out to:

```
rembg i <source_file> <output_file>
```

— the same command you'd run by hand — rather than using `rembg`'s Python API, specifically to match exactly what you'd get running it manually yourself.

## When to use this vs. prepare_sprites.py

This script does one thing: background removal, nothing else. If you also want to crop or resize images as part of the same pass (for example, shrinking large source art down to the size it'll actually be displayed at), see [`prepare_sprites.py`](prepare_sprites.md) instead, which combines background removal with optional cropping and resizing in one CSV-driven batch.
