# sd_batch_generate.py — setup & usage

A batch runner for unattended overnight generation against Stable Diffusion WebUI Forge (or anything else that speaks the A1111-compatible REST API): give it a JSON config listing prompts and how many random seeds to try per prompt, and it fills a folder with images plus a `manifest.csv` you can skim afterwards to find seeds worth re-rendering at full quality.

It also supports reusable prompt **fragments** (e.g. swap in every combination of a `view` and a `keyword1` list automatically), a fairness-preserving **round-robin** generation order for interrupted runs, and a `~`-prefix convention for temporarily **disabling** individual fragment values or whole prompt groups without deleting them.

Runs alongside your WebUI instance — it calls the API over `127.0.0.1` by default, so the script and the WebUI need to be on the same machine unless you've specifically exposed the API on your network.

## Files

- [`../scripts/sd_batch_generate.py`](../scripts/sd_batch_generate.py) — the script
- [`prompts.example.json`](prompts.example.json) — an example config, including a fragment-based prompt group, ready to run as-is or copy and edit

## One-time setup

1. **Enable the API.** Open your WebUI's `webui-user.bat` (Windows) or `webui-user.sh` (Linux/Mac) and add `--api` to the command line args, e.g.:
   ```
   set COMMANDLINE_ARGS=--api
   ```
   If you already have other args there (like `--xformers`), just add `--api` alongside them, space-separated.

2. **Install dependencies** (see [`../requirements.txt`](../requirements.txt) at the repo root):
   ```
   pip install -r requirements.txt
   ```

3. **Start the WebUI as normal** and leave it running. It listens on `http://127.0.0.1:7860` by default (check the console output when it starts — it prints the actual URL).

## Running it

From the repo root:

```
python scripts/sd_batch_generate.py --config docs/prompts.example.json --output scratch/sd_batch_generate --test
```

The `--test` flag forces exactly 1 image per fragment combination regardless of the configured count — always run this first to confirm the API connection and settings work before committing to a big overnight batch. Check `scratch/sd_batch_generate/run.log` and the images it produced. (`scratch/` is gitignored — see the repo root README — so it's a safe place to point example output.)

Once that looks right, run the real batch (drop `--test`):

```
python scripts/sd_batch_generate.py --config docs/prompts.example.json --output scratch/sd_batch_generate
```

To let it run for a long time without keeping the terminal window in focus on Windows, either just leave the terminal window open and minimized, or use:

```
start /min cmd /c "python scripts\sd_batch_generate.py --config docs\prompts.example.json --output scratch\sd_batch_generate > scratch\sd_batch_generate\console.log 2>&1"
```

which runs it minimized and redirects console output to a log file too.

## Reviewing results

- Browse `scratch/sd_batch_generate/<prompt-name>/` — every image for that prompt group lands flat in this one folder, including every fragment combination, so you can compare all the variants side by side without switching folders. Filenames are `0001_seed12345.png` for fragment-free prompts, or `<combo>-0001-seed12345.png` for fragment-based ones (see "Fragments" below).
- `scratch/sd_batch_generate/manifest.csv` has one row per image (prompt name, **combo**, seed, settings, status) — open it in a spreadsheet and sort/filter by the `combo` column to shortlist candidates across combinations.
- Every PNG also has the full generation parameters (seed, prompt, steps, sampler) embedded in its metadata by the WebUI itself, viewable via a "PNG Info" tab in the WebUI if you ever separate an image from its manifest row.

## Resuming after an interruption

If the run gets interrupted (PC sleeps, you Ctrl+C it, a crash), just run the exact same command again — it skips any output file that already exists (matched by combination + index), so it picks up roughly where it left off instead of redoing finished work.

**One-time note:** fragment support added a `combo` column to `manifest.csv`. If you have an older `manifest.csv` from before that change sitting in an output folder you plan to reuse, the script will refuse to append to it (to avoid misaligned columns) — move or rename that old output folder, or just the old `manifest.csv`, before rerunning there.

## Config format notes

- `defaults` applies to every prompt entry unless a prompt overrides a field.
- Each entry in `prompts` needs at least `prompt` and `count`; everything else is optional and falls back to `defaults`.
- Optional `"checkpoint": "some-model-name"` on an entry switches to that checkpoint before generating that group — useful if you want to render fast previews on a distilled/turbo checkpoint and your normal art on your regular one. It only triggers a reload when the checkpoint actually changes between consecutive groups, since reloading takes a few seconds. Use the exact model filename as it appears in the WebUI's checkpoint dropdown.
- `sampler_name` defaults to `"DPM++ 2M Karras"`.

## Fragments — varying prompts

Instead of writing out every variant of a prompt by hand, define reusable **fragments** once at the top of the config and reference them from any `prompt` (or `negative_prompt`) with `[fragment-name]`:

```json
{
  "fragments": {
    "view": ["top-down view", "dutch angle", "three-point perspective"],
    "keyword1": ["extraterrestrial landing zone", "abandoned moon base", "asteroid base"]
  },
  "prompts": [
    {
      "name": "landing-zone-variations",
      "prompt": "[view], sci-fi RTS game background, wide shot, [keyword1]",
      "count": 4
    }
  ]
}
```

The tool looks at which fragment names a prompt actually references, then builds every combination (the Cartesian product) of those fragments' values — 3 `view` values × 3 `keyword1` values = 9 combinations here — and generates `count` images for **each** combination. So `"count": 4` above produces 9 × 4 = 36 images total, not 4.

All 36 land flat in `scratch/sd_batch_generate/landing-zone-variations/` — no per-combination subfolders — with the combination baked into the filename instead, e.g.:

```
landing-zone-variations/dutch-angle-asteroid-base-0000-seed2586195782.png
landing-zone-variations/dutch-angle-asteroid-base-0001-seed1432003411.png
landing-zone-variations/top-down-view-abandoned-moon-base-0000-seed3081314415.png
...
```

That way every variant for a prompt group is right there in one folder to flip through and compare, rather than tucked into separate subfolders per combination.

A few other things worth knowing:

- A prompt entry that doesn't reference any fragment behaves exactly as before — it still generates `0000_seed....png`-style filenames.
- `count` means "per combination," not "for this prompt group." Watch this when raising `count` on a prompt with several fragments referenced — the total scales multiplicatively (2 fragments × 3 values each × `count: 10` = 90 images, not 10).
- Referencing a fragment name that isn't defined in `fragments` is a config error the script catches immediately, before it even contacts the API, and tells you which names are available.
- `negative_prompt` can reference fragments too, if you ever want the exclusion list itself to vary by combination.
- Always run `--test` first on a new fragment-based prompt to see the combination count logged (`Prompt group 'X': N fragment combination(s) ... x count = total`) before committing to a long run — it's easy to undercount how fast combinations multiply.

## Ordering — round-robin vs. sequential

By default, a fragment-based prompt group generates in **round-robin** order: one image for every combination first, then a second for every combination, and so on — rather than finishing one combination's full `count` before starting the next. This matters for long unattended runs: if the machine sleeps, you stop the script, or you check back partway through, round-robin guarantees no combination is ever more than one image ahead of any other.

Which combination leads each round is reshuffled once at the start of every run, but that shuffled order is then reused consistently for every round within that run, which is what keeps coverage even.

Set `"order": "sequential"` on a prompt entry (or in `defaults`, to apply to every entry) to get the old exhaust-one-combination-at-a-time behavior back — useful if you want fully predictable, easy-to-reason-about ordering, e.g. while comparing a single combination's seeds during debugging:

```json
{
  "name": "landing-zone-variations",
  "prompt": "[view], sci-fi RTS game background, wide shot, [keyword1]",
  "count": 4,
  "order": "sequential"
}
```

Round-robin only reorders combinations *within* a prompt group — separate prompt groups in your config still run one after another as before, so a group's `checkpoint` (if set) is still only loaded once per group rather than reloaded before every image.

Reordering doesn't affect resuming: the already-exists check is keyed by each combination's own filename, not by its position in a sequence, so interrupting and rerunning skips exactly the right images no matter which order they were generated in — even though the round-robin shuffle itself is different on every run.

## Disabling values and prompt groups without deleting them

To temporarily narrow down what a run covers, prefix a fragment value or a prompt entry's `"name"` with `~` (tilde) instead of cutting it out to another file:

```json
{
  "fragments": {
    "view": ["~top-down view", "dutch angle", "~three-point perspective", "low-orbit view"]
  }
}
```

Only `"dutch angle"` and `"low-orbit view"` get used — the two `~`-prefixed values are skipped when building combinations, as if they weren't in the list. Same idea for a whole prompt group:

```json
{
  "name": "~old-idea",
  "prompt": "..."
}
```

skips that entry entirely — it's dropped before anything else runs, including validating its own fragment references, so you can park a half-written experimental prompt behind a `~` without it needing to be valid yet, or breaking the rest of the run.

Every run logs what's currently disabled, so it's hard to forget something is toggled off and wonder later why it never shows up:

```
Fragment 'view': 2/4 value(s) enabled (disabled: '~top-down view', '~three-point perspective')
Skipping prompt group '~old-idea' (disabled)
```

If disabling values leaves a fragment with zero enabled values *and* an active prompt group still references it, that's a config error caught before the script contacts the API — enable at least one value or stop referencing that fragment. A fragment that ends up fully disabled but isn't referenced by anything active is fine; no error.

Disabling doesn't touch anything already generated on disk — it only affects what gets generated going forward. Toggle a value back on later and it resumes normally through the same skip-existing-file logic as any other interrupted run.

## When you're ready to commit to a seed

Note a seed you like from the manifest, then set that exact seed, full step count, and your normal checkpoint in the WebUI (or extend this script) to re-render it properly. Expect a family resemblance rather than a pixel-identical result if you changed resolution, step count, or checkpoint between the preview and the final render.
