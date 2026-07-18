# Notes for AI assistants working in this repo

This is a small, public, MIT-licensed collection of standalone Python utility scripts, extracted from a personal Stable Diffusion + Godot game-asset pipeline and published as a free reference. There's no build system, no package to install, no shared internal library — each file in `scripts/` is meant to be read and copied on its own.

## Conventions established across the existing scripts

If you're adding a new script or modifying an existing one, match these patterns unless there's a clear reason not to:

**Standalone, not a library.** Each script in `scripts/` is a single self-contained file with its own `argparse` CLI, runnable directly (`python scripts/whatever.py ...`). No shared `lib/`/`common.py` module — someone should be able to grab one script out of this repo and use it with nothing else. Only stdlib plus `requests`/`Pillow`/`rembg` are used, and only where genuinely needed (see `requirements.txt`).

**Fail fast, validate everything up front.** Scripts that process a batch (a CSV of rows, a JSON config of prompt entries) validate the *entire* input before doing any real work — network calls, image processing, whatever — and report every problem found, not just the first one. See `build_entry_plans()` in `sd_batch_generate.py` and `load_row_plans()` in `prepare_sprites.py`. A typo three-quarters of the way through a long config should never be discovered three-quarters of the way through a long run.

**Idempotent / resumable by default.** Every batch script skips work that's already done (an output file that already exists) rather than requiring a separate `--resume` flag. Re-running the exact same command after an interruption should just pick up where it left off. Progress is reported as `[i/total] name -> status` as each item is processed.

**Output-folder convention.** Where a script takes a source location and an optional output folder argument: if the output argument is omitted, default to an `output` subfolder *inside* the source location; if the output argument is given explicitly, use it as-is (do NOT join it with the source path) — this lets the caller redirect output anywhere, including outside the source tree. See `convert_to_transparent.py` and `prepare_sprites.py` for the exact implementation; keep new scripts consistent with this if they have a similar shape.

**Docstring-as-manual.** Each script's module docstring is written as the primary usage reference (shown via `--help`), not just a one-line summary — CLI usage, config/CSV format, and any non-obvious behavior all live there. The `docs/*.md` page for a script is a lightly-expanded, example-heavy version of that same docstring, not separate/independent content. If you change a script's behavior, update both.

**No hidden test suite.** There's no `tests/` folder and no CI configured. Each script was verified during development with ad hoc scratch scripts against synthetic inputs (fabricated images, temp CSVs/JSON configs) and monkeypatched external calls — `subprocess.run` for the `rembg` CLI invocation, `rembg.remove` for the Python API, `requests.get`/`requests.post` for the WebUI REST calls — so tests run without a live SD WebUI or real rembg model download. If you change one of these scripts, verify it the same way (synthetic inputs + mocked externals) before considering it done; don't assume there's an existing suite to run.

## Things NOT to assume

- There is no CI/CD here, and no plan to add one for what's meant to stay a lightweight reference repo — don't add GitHub Actions workflows unprompted.
- `scratch/` is gitignored on purpose (see `.gitignore` and `scratch/.gitkeep`) — it's example-run output space, never a place to put real repo content.
- The scripts were built and tested against a Windows dev machine running an A1111-compatible Forge WebUI fork, but nothing in them is Windows-specific; keep new scripts and docs cross-platform (forward slashes in examples, no OS-specific path assumptions) since this repo is public.
