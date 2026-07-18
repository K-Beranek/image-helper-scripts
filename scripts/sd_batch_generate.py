#!/usr/bin/env python3
"""
sd_batch_generate.py

Overnight batch seed-hunting tool for Stable Diffusion WebUI Forge Neo
(and anything else that speaks the A1111-compatible REST API).

You give it a JSON config listing prompts and how many random seeds to try
per prompt. It loops through them, calls the local txt2img API, and drops
every image into an output folder with a manifest.csv you can skim the next
morning to find seeds worth re-rendering at full quality.

Prompts can also reference reusable "fragments" — named lists of
interchangeable phrases defined once in the config — using [fragment-name]
placeholders. The script expands every combination of the fragments a
prompt references and generates "count" images for EACH combination. See
FRAGMENTS below.

By default, a prompt group's combinations are generated in round-robin
order (one image for every combination, then a second for every
combination, and so on) rather than exhausting one combination before
starting the next — so an interrupted overnight run still has roughly
even coverage across combinations instead of finishing a few completely
and never touching the rest. See ORDERING below.

REQUIREMENTS ON THE FORGE NEO SIDE
-----------------------------------
Forge Neo must be launched with the API enabled. Add --api to
COMMANDLINE_ARGS in webui-user.bat (Windows) or webui-user.sh, e.g.:

    set COMMANDLINE_ARGS=--api

Then start it as usual and leave it running. This script talks to it over
localhost, so both the WebUI and this script need to run on the same
machine (your Windows PC with the GPU) — it won't work pointed at a remote
box unless you've specifically exposed the API on your network.

USAGE
-----
    pip install requests
    python sd_batch_generate.py --config prompts.json --output ./batch_output

    # Quick smoke test before committing to an overnight run — generates
    # exactly 1 image per fragment combination regardless of the
    # configured count:
    python sd_batch_generate.py --config prompts.json --output ./batch_output --test

CONFIG FORMAT (see prompts.example.json)
-----------------------------------------
{
  "fragments": {
    "view": ["top-down view", "dutch angle", "three-point perspective"],
    "keyword1": ["extraterrestrial landing zone", "abandoned moon base", "asteroid base"]
  },
  "defaults": {
    "negative_prompt": "text, watermark, logo, blurry, low quality",
    "steps": 10,
    "sampler_name": "DPM++ 2M Karras",
    "cfg_scale": 7,
    "width": 1024,
    "height": 1024
  },
  "prompts": [
    {
      "name": "landing-zone-variations",
      "prompt": "[view], sci-fi RTS game background, wide shot, [keyword1]",
      "count": 4,
      "order": "sequential"
    },
    {
      "name": "nebula-contested",
      "prompt": "dense nebula clouds ...",
      "count": 20
    }
  ]
}

Any field set on a prompt entry overrides the corresponding "defaults"
value. "checkpoint" is optional — set it if you want this prompt group
rendered with a specific model (e.g. a Lightning/Hyper-SD checkpoint for
fast previews); the script only switches checkpoints when it actually
changes between consecutive prompt groups, since a model reload takes a
few seconds.

FRAGMENTS
---------
"fragments" is a top-level dict of name -> list of interchangeable phrases.
A "prompt" (or "negative_prompt") can reference a fragment anywhere in its
text with [fragment-name]. Every fragment name actually referenced by a
given prompt entry gets combined with every other referenced fragment —
the Cartesian product of their value lists — and "count" images are
generated for EACH resulting combination. So with the two fragments above
(3 values each) referenced by one prompt, "count": 4 produces 3 x 3 x 4 =
36 images total for that entry: 4 seeds for each of the 9 view/keyword1
combinations.

Prompt entries that don't reference any fragment behave exactly as before
(one combination, "count" images total) — old configs still work unchanged.

All of a prompt group's images — across every fragment combination — land
in ONE flat folder (no per-combination subfolders), so you can browse and
compare every variant side by side. The combination is baked into each
filename instead, e.g.:

    batch_output/landing-zone-variations/dutch-angle-asteroid-base-0000-seed2586195782.png
    batch_output/landing-zone-variations/dutch-angle-asteroid-base-0001-seed1432003411.png
    batch_output/landing-zone-variations/top-down-view-abandoned-moon-base-0000-seed3081314415.png
    ...

(prompt entries that don't reference any fragment keep the original
"0000_seed....png" filename, unchanged.) The manifest.csv also gets a
"combo" column (e.g. "view=dutch angle;keyword1=asteroid base") for
filtering/sorting across all combinations in a spreadsheet.

ORDERING
--------
Each prompt entry (or "defaults") can set "order" to "round-robin" (the
default) or "sequential":

  "round-robin" — generates in rounds: the 1st image of every combination,
  then the 2nd of every combination, etc. The order of combinations is
  reshuffled once at the start of each run (which combination goes first
  in each round isn't fixed/alphabetical), but every round reuses that
  same shuffled order, so coverage stays even. If you stop the script
  partway through, no combination can be more than one image ahead of any
  other. This ordering is scoped to a single prompt group — prompt groups
  themselves still run one after another as before, so a group's
  "checkpoint" setting (if any) is only loaded once per group rather than
  reloaded between every image.

  "sequential" — the original behavior: exhausts each combination's full
  "count" before moving to the next, in the combinations' natural order
  (the order "fragments" values are listed in the config). Useful when
  you want deterministic, easy-to-reason-about ordering, e.g. while
  debugging a specific combination.

Reordering doesn't affect resuming — see RESUMING below, the skip check
is keyed by each combination's own filename, not by position in a
sequence, so it works identically either way.

DISABLING VALUES AND PROMPT GROUPS
-----------------------------------
To temporarily narrow down what a run covers — without deleting or
relocating anything — prefix a fragment value or a prompt entry's "name"
with "~" (tilde):

  "fragments": {
    "view": ["~top-down view", "dutch angle", "~three-point perspective", "low-orbit view"]
  }

Only "dutch angle" and "low-orbit view" are used; the two "~"-prefixed
values are skipped when building combinations, as if they weren't in the
list at all. Similarly:

  {
    "name": "~old-idea",
    "prompt": "..."
  }

skips that entire prompt group — it's excluded before anything else runs,
including its own fragment-reference validation, so a half-finished draft
entry can sit disabled without needing to be valid yet.

Every run logs a summary of what's currently disabled (which fragment
values, which prompt groups) so it's hard to forget something is toggled
off and wonder later why it never shows up.

If disabling values leaves a fragment with zero enabled values AND an
enabled prompt group still references it, that's a config error (fails
before contacting Forge Neo) rather than a silent zero-image result —
enable at least one value, or stop referencing that fragment.

Disabling doesn't touch anything already generated on disk — it only
affects what gets generated going forward. Re-enabling a value or prompt
group later just resumes normally through the same skip-existing-file
logic described in RESUMING.

RESUMING
--------
If the script is interrupted (Ctrl+C, crash, PC sleeps), just run the same
command again. It skips any image file that already exists on disk, so it
picks up roughly where it left off instead of redoing finished work — this
works the same way per fragment combination (matched by the combination's
filename prefix + index).

Note: the manifest.csv column layout changed when fragment support was
added (a "combo" column was inserted). If you have an older manifest.csv
from before this change, the script will refuse to append to it — move or
rename the old output folder (or just the old manifest.csv) before
resuming a run there, so rows don't end up misaligned in one file.
"""

import argparse
import base64
import csv
import itertools
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import requests

DEFAULT_NEGATIVE = "text, watermark, logo, blurry, low quality"
SEED_MAX = 2**32 - 1
RETRIES_PER_IMAGE = 3
RETRY_BACKOFF_SECONDS = 5

FRAGMENT_PATTERN = re.compile(r"\[([A-Za-z0-9_-]+)\]")

ORDER_MODES = {"round-robin", "sequential"}
DEFAULT_ORDER = "round-robin"

DISABLED_PREFIX = "~"

MANIFEST_HEADER = [
    "prompt_name", "combo", "index", "seed", "filename", "status",
    "steps", "cfg_scale", "sampler_name", "width", "height",
    "checkpoint", "prompt", "negative_prompt", "timestamp",
]


def slugify(text: str, max_len: int = 40) -> str:
    text = text.strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    text = text.strip("-")
    return text[:max_len] or "prompt"


def log(log_file, message: str) -> None:
    line = f"[{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}] {message}"
    print(line)
    if log_file:
        log_file.write(line + "\n")
        log_file.flush()


def find_fragment_names(text):
    """Return fragment names referenced in text, e.g. ['view', 'keyword1']."""
    return FRAGMENT_PATTERN.findall(text or "")


def collect_referenced_fragments(*texts):
    """Ordered, de-duplicated fragment names referenced across all texts."""
    seen = []
    for text in texts:
        for name in find_fragment_names(text):
            if name not in seen:
                seen.append(name)
    return seen


def is_disabled(value) -> bool:
    return isinstance(value, str) and value.startswith(DISABLED_PREFIX)


def filter_fragments(raw_fragments, log_file):
    """Strip "~"-prefixed (disabled) values out of every fragment's list.

    Logs a one-line summary for any fragment that has at least one
    disabled value, so it's hard to forget something is toggled off. A
    fragment ending up with zero enabled values is not an error here by
    itself — only a problem if an enabled prompt group still references
    it, which validate_fragments() catches.
    """
    filtered = {}
    for name, values in raw_fragments.items():
        if not isinstance(values, list):
            filtered[name] = values  # let validate_fragments report the type error
            continue
        enabled = [v for v in values if not is_disabled(v)]
        disabled = [v for v in values if is_disabled(v)]
        if disabled:
            log(log_file, f"Fragment '{name}': {len(enabled)}/{len(values)} value(s) enabled "
                           f"(disabled: {', '.join(repr(v) for v in disabled)})")
        filtered[name] = enabled
    return filtered


def filter_prompt_entries(raw_entries, log_file):
    """Drop prompt entries whose raw "name" is "~"-prefixed (disabled), logging each one.

    Checked against the raw config "name" value BEFORE slugify() runs —
    slugify() strips non-alphanumeric characters (including "~") and
    would hide the marker otherwise. A disabled entry is dropped before
    its fragment references are even validated, so a half-finished draft
    entry can sit disabled without needing to be valid yet.
    """
    enabled = []
    for entry in raw_entries:
        raw_name = entry.get("name")
        if is_disabled(raw_name):
            log(log_file, f"Skipping prompt group '{raw_name}' (disabled)")
            continue
        enabled.append(entry)
    return enabled


def validate_fragments(referenced_names, fragments, context, log_file):
    for name in referenced_names:
        if name not in fragments:
            available = ", ".join(sorted(fragments.keys())) or "(none defined)"
            log(log_file, f"ERROR: {context} references fragment '[{name}]' which is not "
                           f"defined in the config's \"fragments\" section. "
                           f"Available fragments: {available}")
            sys.exit(1)
        values = fragments[name]
        if not isinstance(values, list) or not values:
            log(log_file, f"ERROR: fragment '{name}' has no enabled values — it must be a "
                           f"non-empty list of strings in the config's \"fragments\" section. "
                           f"If this is unexpected, check whether every value is currently "
                           f"disabled with a leading '{DISABLED_PREFIX}'.")
            sys.exit(1)
        if not all(isinstance(v, str) for v in values):
            log(log_file, f"ERROR: fragment '{name}' must contain only strings.")
            sys.exit(1)


def build_combinations(referenced_names, fragments):
    """Cartesian product of the value lists for each referenced fragment.

    Returns a list of dicts (fragment name -> chosen value). If no
    fragments are referenced, returns [{}] — a single "no substitution"
    combination, which keeps old fragment-free configs working unchanged.
    """
    if not referenced_names:
        return [{}]
    value_lists = [fragments[name] for name in referenced_names]
    return [dict(zip(referenced_names, values)) for values in itertools.product(*value_lists)]


def substitute_fragments(text, combo):
    if not text or not combo:
        return text
    result = text
    for name, value in combo.items():
        result = result.replace(f"[{name}]", value)
    return result


def combo_file_prefix(combo: dict) -> str:
    """Filename prefix identifying a combination, e.g. 'dutch-angle-asteroid-base'.

    Empty string if there's no combo (fragment-free prompt entry), so the
    filename falls back to the original "0000_seed....png" scheme.
    """
    if not combo:
        return ""
    return "-".join(slugify(value, max_len=24) for value in combo.values())


def combo_label(combo: dict) -> str:
    """Human-readable manifest label for a combination, e.g. 'view=dutch angle;keyword1=...'."""
    if not combo:
        return ""
    return ";".join(f"{frag}={val}" for frag, val in combo.items())


def build_schedule(combos, count, order_mode):
    """Build the (combo, index) generation order for one prompt group.

    "sequential": exhausts each combination's full "count" before moving
    to the next, in combos' natural order.

    "round-robin" (default): interleaves — the 1st image of every
    combination, then the 2nd of every combination, etc. — so an
    interrupted run has roughly even coverage across combinations instead
    of finishing some completely while never touching others. The order
    of combinations is shuffled once per call (i.e. once per prompt group
    per run) and that same shuffled order is reused for every round, so
    coverage stays even while which combination leads each round isn't
    fixed/alphabetical.

    Either way this returns a flat list of (combo, index) tuples; index
    is always 0..count-1 per combination, so the existing-file skip check
    (keyed by combination + index, not position) works unchanged.
    """
    if order_mode == "sequential":
        return [(combo, i) for combo in combos for i in range(count)]

    shuffled = combos[:]
    random.shuffle(shuffled)
    return [(combo, i) for i in range(count) for combo in shuffled]


def check_server(base_url: str, log_file) -> None:
    try:
        resp = requests.get(f"{base_url}/sdapi/v1/sd-models", timeout=10)
        resp.raise_for_status()
    except Exception as exc:
        log(log_file, f"ERROR: could not reach Forge Neo API at {base_url} ({exc})")
        log(log_file, "Make sure Forge Neo is running and was launched with --api "
                       "in COMMANDLINE_ARGS.")
        sys.exit(1)


def set_checkpoint(base_url: str, checkpoint: str, log_file) -> None:
    log(log_file, f"Switching checkpoint to '{checkpoint}' (this can take a while)...")
    try:
        resp = requests.post(
            f"{base_url}/sdapi/v1/options",
            json={"sd_model_checkpoint": checkpoint},
            timeout=300,
        )
        resp.raise_for_status()
        # Small buffer in case this particular build returns before the
        # reload has fully settled.
        time.sleep(2)
    except Exception as exc:
        log(log_file, f"WARNING: failed to switch checkpoint to '{checkpoint}': {exc}. "
                       f"Continuing with whatever checkpoint is currently loaded.")


def generate_one(base_url: str, payload: dict, log_file):
    """POST one txt2img request. Returns raw PNG bytes, or None on failure."""
    last_error = None
    for attempt in range(1, RETRIES_PER_IMAGE + 1):
        try:
            resp = requests.post(f"{base_url}/sdapi/v1/txt2img", json=payload, timeout=600)
            resp.raise_for_status()
            data = resp.json()
            images = data.get("images") or []
            if not images:
                raise RuntimeError("API response contained no images")
            return base64.b64decode(images[0])
        except Exception as exc:
            last_error = exc
            log(log_file, f"  attempt {attempt}/{RETRIES_PER_IMAGE} failed: {exc}")
            if attempt < RETRIES_PER_IMAGE:
                time.sleep(RETRY_BACKOFF_SECONDS)
    log(log_file, f"  giving up on this image after {RETRIES_PER_IMAGE} attempts "
                   f"({last_error})")
    return None


def build_entry_plans(prompt_entries, defaults, fragments, args, log_file):
    """Resolve every prompt entry's settings and fragment combinations up front.

    Doing this before touching the network means a bad fragment reference
    fails fast with a clear message instead of after Forge Neo has already
    started generating.
    """
    plans = []
    for entry in prompt_entries:
        name = slugify(entry.get("name") or entry.get("prompt", "prompt"))
        prompt_text = entry["prompt"]
        negative_prompt = entry.get("negative_prompt", defaults.get("negative_prompt", DEFAULT_NEGATIVE))
        steps = int(entry.get("steps", defaults.get("steps", 10)))
        sampler_name = entry.get("sampler_name", defaults.get("sampler_name", "DPM++ 2M Karras"))
        cfg_scale = float(entry.get("cfg_scale", defaults.get("cfg_scale", 7)))
        width = int(entry.get("width", defaults.get("width", 1024)))
        height = int(entry.get("height", defaults.get("height", 1024)))
        checkpoint = entry.get("checkpoint", defaults.get("checkpoint"))
        count = 1 if args.test else int(entry.get("count", 1))

        order_mode = entry.get("order", defaults.get("order", DEFAULT_ORDER))
        if order_mode not in ORDER_MODES:
            log(log_file, f"ERROR: prompt group '{name}' has invalid \"order\": "
                           f"'{order_mode}'. Must be one of: {', '.join(sorted(ORDER_MODES))}.")
            sys.exit(1)

        referenced_names = collect_referenced_fragments(prompt_text, negative_prompt)
        validate_fragments(referenced_names, fragments, f"prompt group '{name}'", log_file)
        combos = build_combinations(referenced_names, fragments)

        plans.append({
            "name": name,
            "prompt_text": prompt_text,
            "negative_prompt": negative_prompt,
            "steps": steps,
            "sampler_name": sampler_name,
            "cfg_scale": cfg_scale,
            "width": width,
            "height": height,
            "checkpoint": checkpoint,
            "count": count,
            "order_mode": order_mode,
            "referenced_names": referenced_names,
            "combos": combos,
        })
    return plans


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                      formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", required=True, help="Path to prompts JSON config")
    parser.add_argument("--output", required=True, help="Output folder for images + manifest")
    parser.add_argument("--url", default="http://127.0.0.1:7860",
                         help="Base URL of the running Forge Neo instance")
    parser.add_argument("--test", action="store_true",
                         help="Override every combination's count to 1, for a quick smoke test")
    args = parser.parse_args()

    config_path = Path(args.config)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    log_path = output_dir / "run.log"
    manifest_path = output_dir / "manifest.csv"
    manifest_is_new = not manifest_path.exists()

    if not manifest_is_new:
        expected_header = ",".join(MANIFEST_HEADER)
        with open(manifest_path, "r", encoding="utf-8") as f:
            first_line = f.readline().strip()
        if first_line and first_line != expected_header:
            print(f"ERROR: {manifest_path} uses an older column layout than this version "
                  f"of the script (fragment support added a 'combo' column).\n"
                  f"Move or rename the existing output folder (or just manifest.csv) before "
                  f"running, so old- and new-format rows don't get mixed in one file.")
            sys.exit(1)

    with open(config_path, "r", encoding="utf-8") as f:
        config = json.load(f)

    raw_fragments = config.get("fragments", {})
    defaults = config.get("defaults", {})
    raw_prompt_entries = config.get("prompts", [])
    if not raw_prompt_entries:
        print("No prompts found in config.")
        sys.exit(1)

    with open(log_path, "a", encoding="utf-8") as log_file, \
         open(manifest_path, "a", newline="", encoding="utf-8") as manifest_file:

        writer = csv.writer(manifest_file)
        if manifest_is_new:
            writer.writerow(MANIFEST_HEADER)

        fragments = filter_fragments(raw_fragments, log_file)
        prompt_entries = filter_prompt_entries(raw_prompt_entries, log_file)
        if not prompt_entries:
            log(log_file, f"ERROR: every prompt group is disabled (name starts with "
                           f"'{DISABLED_PREFIX}'). Nothing to do.")
            sys.exit(1)

        plans = build_entry_plans(prompt_entries, defaults, fragments, args, log_file)

        total_planned = sum(len(p["combos"]) * p["count"] for p in plans)
        total_combos = sum(len(p["combos"]) for p in plans)
        log(log_file, f"Starting run: {len(plans)} prompt group(s), {total_combos} fragment "
                       f"combination(s) total, {total_planned} image(s) planned, "
                       f"output -> {output_dir}")

        check_server(args.url, log_file)

        current_checkpoint = None
        done_count = 0

        for plan in plans:
            name = plan["name"]
            checkpoint = plan["checkpoint"]

            if checkpoint and checkpoint != current_checkpoint:
                set_checkpoint(args.url, checkpoint, log_file)
                current_checkpoint = checkpoint

            prompt_dir = output_dir / name
            prompt_dir.mkdir(parents=True, exist_ok=True)

            combos = plan["combos"]
            count = plan["count"]
            order_mode = plan["order_mode"]

            if len(combos) > 1:
                log(log_file, f"Prompt group '{name}': {len(combos)} fragment combination(s) "
                               f"(from {', '.join(plan['referenced_names'])}) x {count} = "
                               f"{len(combos) * count} image(s) requested, order={order_mode}, "
                               f"all in {prompt_dir}")
            else:
                log(log_file, f"Prompt group '{name}': {count} image(s) requested")

            schedule = build_schedule(combos, count, order_mode)

            for combo, i in schedule:
                resolved_prompt = substitute_fragments(plan["prompt_text"], combo)
                resolved_negative = substitute_fragments(plan["negative_prompt"], combo)
                prefix = combo_file_prefix(combo)
                label = combo_label(combo)

                # Check for an already-completed image at this index BEFORE
                # picking a seed. The seed is random per run, so it can't be
                # part of the "does this already exist" check — only the
                # combination prefix + zero-padded index identifies a slot
                # across runs, regardless of what order combinations were
                # generated in. Everything lives flat in prompt_dir (no
                # per-combination subfolders) so results can be browsed and
                # compared side by side.
                if prefix:
                    glob_pattern = f"{prefix}-{i:04d}-seed*.png"
                else:
                    glob_pattern = f"{i:04d}_seed*.png"
                existing = sorted(prompt_dir.glob(glob_pattern))
                if existing:
                    log(log_file, f"  [{label or name}] [{i+1}/{count}] "
                                   f"{existing[0].name} already exists, skipping")
                    continue

                seed = random.randint(0, SEED_MAX)
                if prefix:
                    filename = f"{prefix}-{i:04d}-seed{seed}.png"
                else:
                    filename = f"{i:04d}_seed{seed}.png"
                out_path = prompt_dir / filename

                payload = {
                    "prompt": resolved_prompt,
                    "negative_prompt": resolved_negative,
                    "seed": seed,
                    "steps": plan["steps"],
                    "cfg_scale": plan["cfg_scale"],
                    "sampler_name": plan["sampler_name"],
                    "width": plan["width"],
                    "height": plan["height"],
                    "batch_size": 1,
                    "n_iter": 1,
                }

                log(log_file, f"  [{label or name}] [{i+1}/{count}] generating seed {seed}...")
                image_bytes = generate_one(args.url, payload, log_file)

                status = "success" if image_bytes else "error"
                if image_bytes:
                    with open(out_path, "wb") as img_f:
                        img_f.write(image_bytes)

                writer.writerow([
                    name, label, i, seed, filename if image_bytes else "", status,
                    plan["steps"], plan["cfg_scale"], plan["sampler_name"],
                    plan["width"], plan["height"], checkpoint or "",
                    resolved_prompt, resolved_negative,
                    datetime.now().isoformat(timespec="seconds"),
                ])
                manifest_file.flush()

                done_count += 1

        log(log_file, f"Run complete. {done_count} image slot(s) processed. "
                       f"See {manifest_path.name} and browse {output_dir} to review.")


if __name__ == "__main__":
    main()
