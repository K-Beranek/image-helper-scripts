# image-helper-scripts

A small collection of standalone Python command-line tools for a Stable Diffusion + game-asset pipeline: batch-generating images against an A1111-compatible WebUI API, removing backgrounds, and cropping/resizing sprites for use in a game engine. Built for a personal project, published here as a free, reusable reference.

Each script is self-contained (no shared internal library) and can be copied out and used on its own if you don't want the whole repo.

## Scripts

| Script | What it does | Docs |
|---|---|---|
| [`sd_batch_generate.py`](scripts/sd_batch_generate.py) | Unattended batch image generation from a JSON config of prompts and seed counts, against a running WebUI's REST API. Supports reusable prompt "fragments" (auto-combining variant lists), fairness-preserving round-robin generation order, and a toggle convention for disabling fragment values or whole prompt groups without deleting them. | [docs/sd_batch_generate.md](docs/sd_batch_generate.md) |
| [`convert_to_transparent.py`](scripts/convert_to_transparent.py) | Batch background removal for a folder of images, via [`rembg`](https://github.com/danielgatis/rembg). Skips images that already have a converted output; reports progress as it runs. | [docs/convert_to_transparent.md](docs/convert_to_transparent.md) |
| [`prepare_sprites.py`](scripts/prepare_sprites.py) | CSV-driven batch pipeline combining background removal, optional auto-crop to content, and resizing (by percent, or to an explicit width/height) — for shrinking large source art down to the size it's actually displayed at. | [docs/prepare_sprites.md](docs/prepare_sprites.md) |
| [`prep_outpaint_canvas.py`](scripts/prep_outpaint_canvas.py) | Prepares the base + mask image pair needed to manually outpaint an image onto a larger canvas via a WebUI's "Inpaint upload" tab, for WebUI builds/forks that don't ship an automated outpainting script. | [docs/prep_outpaint_canvas.md](docs/prep_outpaint_canvas.md) |

## Getting started

```
git clone <this repo>
cd image-helper-scripts
pip install -r requirements.txt
```

Each script's doc page has full usage and a runnable example. Example commands throughout the docs write their output into `scratch/`, a gitignored folder meant for trying things out — safe to fill with junk, never committed.

## Repository layout

```
scripts/   the tools themselves — each one is a standalone script
docs/      one doc page per script, plus example config files
scratch/   gitignored scratch space for example runs (see .gitignore)
```

## License

[MIT](LICENSE.md) — use, modify, and redistribute freely; just keep the copyright notice.
