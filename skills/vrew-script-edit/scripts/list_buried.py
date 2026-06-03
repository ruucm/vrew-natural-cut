"""
List "buried" clips in a .vrew highlight file — clips that exist in
`props.originalClips` (the preserved full-version catalog) but are NOT
currently visible in `transcript.clips`.

The output (buried.md) is designed for an LLM to scan and pick candidates
for autonomous restoration: each entry has the text, the original source
timecode, duration, original sceneId, and the most plausible visible
anchor (the visible clip immediately preceding the buried one in
original-source time).

Usage:

    python list_buried.py INPUT.vrew                     # writes <input>-workspace/buried.md
    python list_buried.py INPUT.vrew --out PATH.md
    python list_buried.py INPUT.vrew --scene oM79yAZppL  # filter to one scene
"""
import argparse
import json
import os
import zipfile


def clip_text(clip):
    """Reconstruct a clip's spoken text from its words (type=0 only)."""
    parts = []
    for w in clip.get("words", []):
        if w.get("type") == 0 and w.get("text"):
            parts.append(w["text"])
    return " ".join(parts).strip()


def clip_time_range(clip):
    """Return (start, end) source-video seconds based on word originalStartTime/duration."""
    starts = []
    ends = []
    for w in clip.get("words", []):
        st = w.get("originalStartTime")
        if st is None:
            continue
        d = w.get("originalDuration") or w.get("duration") or 0
        starts.append(st)
        ends.append(st + d)
    if not starts:
        return None, None
    return min(starts), max(ends)


def fmt_time(sec):
    if sec is None:
        return "??:??"
    m = int(sec // 60)
    s = sec - m * 60
    return f"{m:02d}:{s:05.2f}"


def main():
    ap = argparse.ArgumentParser(description="List buried clips (in originalClips but not in visible transcript.clips).")
    ap.add_argument("input", help="source .vrew")
    ap.add_argument("--out", help="output markdown path (default: <input-workspace>/buried.md)")
    ap.add_argument("--scene", help="filter to a specific original sceneId")
    ap.add_argument("--max-context-window", type=float, default=10.0,
                    help="seconds of slack when matching a buried clip to a visible anchor (default 10s)")
    args = ap.parse_args()

    with zipfile.ZipFile(args.input) as z:
        proj = json.load(z.open("project.json"))

    original = proj["props"]["originalClips"]
    visible = proj["transcript"]["clips"]
    scene_names = proj["transcript"].get("sceneNames", {})

    visible_ids = {c["id"] for c in visible}

    # Index visible clips by their source-time start to find anchors
    visible_with_time = []
    for c in visible:
        s, _ = clip_time_range(c)
        if s is not None:
            visible_with_time.append((s, c))
    visible_with_time.sort(key=lambda x: x[0])

    def find_anchor(buried_start):
        """Closest visible clip whose start <= buried_start. Returns clip or None."""
        best = None
        for s, c in visible_with_time:
            if s <= buried_start:
                best = c
            else:
                break
        return best

    buried = []
    for c in original:
        if c["id"] in visible_ids:
            continue
        if args.scene and c.get("sceneId") != args.scene:
            continue
        text = clip_text(c)
        s, e = clip_time_range(c)
        dur = (e - s) if s is not None and e is not None else 0
        anchor = find_anchor(s) if s is not None else None
        buried.append({
            "id": c["id"],
            "text": text,
            "start": s,
            "end": e,
            "duration": dur,
            "sceneId": c.get("sceneId"),
            "anchor_id": anchor["id"] if anchor else None,
            "anchor_text": clip_text(anchor)[:50] if anchor else None,
            "anchor_sceneId": anchor.get("sceneId") if anchor else None,
        })

    # Sort by source-video time
    buried.sort(key=lambda b: (b["start"] if b["start"] is not None else float("inf")))

    # Group by original sceneId for readability
    groups = {}
    for b in buried:
        sid = b["sceneId"] or "(no scene)"
        groups.setdefault(sid, []).append(b)

    # Output path
    if args.out:
        out = args.out
    else:
        stem = os.path.splitext(os.path.basename(args.input))[0]
        ws = os.path.join(os.path.dirname(args.input) or ".", f"{stem}-workspace")
        os.makedirs(ws, exist_ok=True)
        out = os.path.join(ws, "buried.md")

    lines = [
        f"# Buried clips in `{os.path.basename(args.input)}`",
        "",
        f"- total buried: **{len(buried)}**",
        f"- visible: {len(visible)} / originalClips: {len(original)}",
        "",
        "Each entry: `[clip-id] (mm:ss start +Ns) text` — anchor is the visible clip whose source-time precedes this buried clip.",
        "",
    ]
    for sid, items in groups.items():
        scene_name = scene_names.get(sid, "")
        scene_visible = sum(1 for c in visible if c.get("sceneId") == sid)
        lines.append(f"## sceneId `{sid}` — {scene_name}  *(buried: {len(items)} | visible-in-scene: {scene_visible})*")
        lines.append("")
        for b in items:
            text = b["text"] or "*(silent / pause)*"
            text_short = text if len(text) < 200 else text[:197] + "…"
            anchor_disp = f"after `{b['anchor_id']}`" if b["anchor_id"] else "(no anchor)"
            anchor_extra = f' — "{b["anchor_text"]}…"' if b["anchor_text"] else ""
            lines.append(
                f"- `[{b['id']}]` ({fmt_time(b['start'])} +{b['duration']:.2f}s)  {anchor_disp}{anchor_extra}\n"
                f"    > {text_short}"
            )
        lines.append("")

    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"buried clips: {len(buried)} (visible {len(visible)} / total {len(original)})")
    print(f"wrote {out} ({os.path.getsize(out)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
