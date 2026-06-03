# vrew-natural-cut

**Seamless, "script-like" YouTube editing of Vrew (`.vrew`) videos** — a Claude Code plugin.

Vrew's automatic editing leaves the flow choppy. This plugin turns a `.vrew` into a video that
**reads straight through with no breaks** when you do a full read-through. One sentence captures it:

> **Prove the transcript is 1:1 with the video, then edit the *flow* — never the *words*.**

It sits **on top of** `vrew-script-edit` (the export/apply round-trip engine) and adds a verification
layer (natural-script + fidelity proof + complete read-through) plus a scene strategy.

## "Breaks" come in three kinds — each prevented differently

| Break | Cause | Prevention |
|---|---|---|
| **① Mechanical** (video/subtitle desync) | Editing caption text re-distributes word timing → Vrew auto-splits the clip | **Never touch captions; whole-clip ops only** (delete / reorder / duplicate) |
| **② Narrative** (dangling clauses, jumps) | Cutting a clip strands the noun/result of an adnominal/conditional clause cut elsewhere | **Programmatic natural script + fidelity 1.0000 + complete read-through** |
| **③ Structural** (arbitrary scene cuts) | Vrew's auto-scenes land mid-sentence | **Flatten → Edit → Re-chapter** |

## What it does
- Cut / cold-open (hook) reorder / trim-to-N-minutes / highlight-teaser **duplication** (keeps the climax intact) / scene & chapter re-structuring.
- **Every version**: `build_natural.py` regenerates the reading script and **proves fidelity 1.0000 / diff 0** — so "if the script reads smoothly, the video plays smoothly."
- A **complete read-through** from clip 1 to the end catches any break.

> ⚠️ Korean-language videos only — the script generator relies on Korean sentence-ending heuristics.

## Install

```
/plugin marketplace add ruucm/vrew-natural-cut
/plugin install vrew-natural-cut@vrew-natural-cut
```

Installing adds two skills:
- **`vrew-natural-cut`** — this workflow (3 principles + pipeline + verification).
- **`vrew-script-edit`** — the low-level round-trip engine (export/apply/restore, with the "never rewrite captions" rule). Bundled.

## Usage
Just ask in natural language and the `vrew-natural-cut` skill activates:
- "edit this vrew for YouTube with no breaks"
- "make an attention-grabbing cold open at the front"
- "trim it to 15 minutes and split into 4–5 scenes"
- "duplicate the highlight as a teaser at the front"

## Requirements
- `python3` (standard library only); `uv` (optional, auto-installs script deps)
- A `.vrew` file (a Vrew project)

## Scripts
- `skills/vrew-natural-cut/scripts/build_natural.py <vrew> [out_dir]` — natural script + manifest + fidelity + fullread.
- `skills/vrew-natural-cut/scripts/dup_clip.py <vrew> --dup ID... [--at front | --after ID] --out OUT` — duplicate a visible clip (teaser).
- `skills/vrew-script-edit/scripts/{export_script,apply_script,restore_clip}.py` — the round-trip engine.

## Verified
On a 1:30:59 / 1077-clip Korean tutorial `.vrew`: after cuts, re-chaptering, and a teaser duplication,
**fidelity stayed 1.0000** and the read-through showed zero breaks.

## License
MIT
