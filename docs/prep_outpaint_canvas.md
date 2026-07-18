# prep_outpaint_canvas.py — setup & usage

Prepares the two images an A1111/Forge-family WebUI's img2img **Inpaint upload** tab needs to outpaint an image onto a larger canvas: a **base** image (the original pasted centered onto the new, larger canvas) and a **mask** image (white where the canvas should be regenerated, black where the original must be protected).

Written for a WebUI build that doesn't ship the "Outpainting mk2" script — this replaces the two prep steps that script would otherwise handle for you. The actual generation still happens manually in the WebUI, using the Inpaint upload tab; this script only prepares the two input images.

## Files

- [`../scripts/prep_outpaint_canvas.py`](../scripts/prep_outpaint_canvas.py) — the script

## One-time setup

Install dependencies (see [`../requirements.txt`](../requirements.txt) at the repo root):

```
pip install -r requirements.txt
```

## Running it

```
python scripts/prep_outpaint_canvas.py <input> <width> <height> --out-prefix <prefix>
```

`--out-prefix` can include a path, so pointing it at this repo's gitignored `scratch/` folder keeps example runs out of version control:

Two-pass example, widening a 1024×1024 image to 1920×1080 (a single pass can distort the aspect-ratio change too much in one go, so this splits it into a wide pass then a height pass):

```
# Pass 1: widen left/right, 1024x1024 -> 1920x1024
python scripts/prep_outpaint_canvas.py source.png 1920 1024 --out-prefix scratch/pass1

# Pass 2: after generating pass 1 in the WebUI, save its result, then
# close the last 56px of height, 1920x1024 -> 1920x1080
python scripts/prep_outpaint_canvas.py scratch/pass1_result.png 1920 1080 --out-prefix scratch/pass2
```

Each run writes `<prefix>_base.png` and `<prefix>_mask.png`.

## Using the output in the WebUI

In the Inpaint upload tab: upload `_base.png` as "Image to inpaint", `_mask.png` as "Mask". Set Width/Height to match the target size exactly (e.g. 1920 × 1024 for pass 1) and Resize mode to "Just resize" — no actual resizing happens since the uploaded images are already exactly that size. Recommended: set "Masked content" to "latent noise" so the placeholder fill color in the base image (outside the pasted original) doesn't influence generation at all — only the mask shape matters.

A generation that comes out as high-contrast noise rather than a coherent extension usually means too few sampling steps for a full latent-noise fill — 20-30 steps is a reasonable starting point for a non-distilled checkpoint; a sparse, generic prompt (e.g. just "space background, stars") can also make it worse since there's little for the model to converge toward, so a richer, more descriptive prompt for the extended area helps too.
