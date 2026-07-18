# prepare_sprites.py — setup & usage

Batch-prepares game/asset sprites from a CSV config: for each row, optionally removes the background ([`rembg`](https://github.com/danielgatis/rembg)), optionally auto-crops to the content's bounding box, then resizes — writing the result as a transparent PNG. Built for a "large source art, small on-screen size" workflow (e.g. 1024×1024 generated art displayed at a few hundred pixels in a game engine), but works on any source images.

## Files

- [`../scripts/prepare_sprites.py`](../scripts/prepare_sprites.py) — the script
- [`sprites.example.csv`](sprites.example.csv) — an example config showing each sizing mode

## One-time setup

Install dependencies (see [`../requirements.txt`](../requirements.txt) at the repo root):

```
pip install -r requirements.txt
```

## Running it

```
python scripts/prepare_sprites.py <csv_file> [output_folder]
```

Source images referenced by a row's `file_name` are resolved relative to the CSV file's own folder. With no second argument, output goes to an `output` subfolder next to the CSV. To use this repo's gitignored `scratch/` folder as an explicit output target instead (used as-is, not nested under the CSV's folder):

```
python scripts/prepare_sprites.py my_sprites.csv scratch/prepare_sprites
```

Copy [`sprites.example.csv`](sprites.example.csv) next to your own images and edit `file_name` to point at real files before running it as an example.

Rows are fully validated up front (source file exists, no conflicting size columns, valid yes/no values, etc.) before anything is processed, so a typo in the CSV fails fast with a clear message instead of halfway through a long batch. If an output file already exists, that row is skipped — safe to re-run after adding new rows.

## CSV format

One row per image. Column order doesn't matter; all except `file_name` are optional.

| Column | Meaning |
|---|---|
| `file_name` | **Required.** Source image, resolved relative to the CSV's folder. |
| `output_file_name` | Output file name (always written as `.png`). Defaults to `<file_name stem>.png`. |
| `scale` | Percent to scale the (possibly cropped) image by, e.g. `25` for 25%. Mutually exclusive with `target_width`/`target_height`. |
| `target_width`, `target_height` | Target size in pixels. Only one set → the other is computed to preserve aspect ratio. Both set → the image is **stretched** to exactly that size (aspect ratio not preserved). Neither `scale` nor either of these set → no resizing, the (possibly cropped) image is used as-is. |
| `crop` | `yes`/`no` (also accepts `true`/`false`/`1`/`0`/`y`/`n`), default `no`. If `yes`, auto-crops to the tight bounding box of non-transparent pixels **before** resizing — trims wasted transparent padding and means width-only/height-only aspect-ratio math uses the actual content's proportions rather than the padded canvas. |
| `crop_padding` | Integer pixels of margin to keep around the tight bounding box when `crop=yes` (clamped to the image's edges). Default `0`. Ignored (with a logged note) if `crop` is not `yes`. |
| `remove_background` | `yes`/`no`, default `yes`. Set to `no` if the source already has a transparent background (e.g. it's already been through [`convert_to_transparent.py`](convert_to_transparent.md)) and you just want to crop/resize it. |

## Why cropping happens before resizing

If the source art has a lot of transparent padding around the actual subject (common with square AI-generated canvases), cropping first means the aspect-ratio math for width-only/height-only sizing uses the *subject's* real proportions, not the padded canvas — and you're not spending output resolution on empty space.

## Why "both width and height" stretches rather than preserving aspect ratio

When a row sets both `target_width` and `target_height` and they don't match the source's aspect ratio, the image is stretched (non-uniform resize) to exactly that size — no padding, no cropping-to-fit. This is a deliberate choice: it always produces an exact, predictable canvas size, at the cost of visible distortion if the ratio is badly mismatched. If you need the box hit exactly without distortion, crop your source (or the `crop`/`crop_padding` columns) until its aspect ratio matches your target first.

## A note on resizing and transparency

Resizing uses Lanczos resampling. This matters specifically for images that have been through background removal: "erased" pixels get alpha=0 but often keep whatever RGB color was originally there, and a naive resize could otherwise blend that leftover color into the semi-transparent edge pixels during downscaling — a faint color fringe/halo once the sprite is alpha-blended onto a scene. Current Pillow versions premultiply alpha internally during an RGBA resize, which avoids this automatically as long as the image stays in RGBA mode going into `resize()` — so no extra workaround is needed here, just don't flatten to RGB before resizing.
