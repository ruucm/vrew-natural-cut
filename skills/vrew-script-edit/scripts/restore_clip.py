"""
Restore one or more clips from `props.originalClips` back into
`transcript.clips` (visible timeline) with proper Vrew "visible promotion":

For each word in the restored clip, a brand-new asset entry plus a fresh
pair of tracks (video + videoAudio) is registered in `props.assets` /
`props.tracks`. mediaId / sourceIn / sourceOut are copied from the
originalClips reference so the new visible track points at the SAME
source-video region as the buried original.

Why this matters: simply dropping an `originalClips` entry into
`transcript.clips` leaves its word.assetIds pointing at "hidden pool" tracks
that Vrew's preview pane never renders — the result is a clip with text
but a black preview. This script reverse-engineers what Vrew itself does
when it promotes a clip into the visible timeline.

Usage:

    # single clip
    python restore_clip.py INPUT.vrew \\
        --restore DpIGj9g_Di:l2tgaYeT0Y \\
        --out OUT.vrew

    # multiple clips in one pass
    python restore_clip.py INPUT.vrew \\
        --restore DpIGj9g_Di:l2tgaYeT0Y \\
        --restore xxx:yyy \\
        --restore foo:bar \\
        --out OUT.vrew

Each --restore takes the form `CLIP_ID:AFTER_CLIP_ID` where:
- CLIP_ID is the buried clip's id (lookup happens in props.originalClips)
- AFTER_CLIP_ID is an existing visible clip; the restored clip is
  inserted right after it (and inherits its sceneId if compatible)

If --out is omitted, the result is written next to INPUT with
`-restored.vrew` suffix.
"""
import argparse
import copy
import json
import os
import random
import string
import sys
import uuid
import zipfile

NANOID_ALPHABET = string.ascii_letters + string.digits + "-_"


def gen_track_id(existing: set) -> str:
    while True:
        t = "".join(random.choices(NANOID_ALPHABET, k=10))
        if t not in existing:
            return t


def gen_asset_id(existing: set) -> str:
    while True:
        a = str(uuid.uuid4())
        if a not in existing:
            return a


def restore_clip(project: dict, clip_id: str, after_id: str) -> dict:
    tracks = project["props"]["tracks"]
    assets = project["props"]["assets"]
    orig_clips = project["props"]["originalClips"]
    visible = project["transcript"]["clips"]

    src = next((c for c in orig_clips if c.get("id") == clip_id), None)
    if not src:
        raise SystemExit(f"clip {clip_id} not found in props.originalClips")

    new_clip = copy.deepcopy(src)

    for w in new_clip["words"]:
        old_aids = w.get("assetIds") or []
        if not old_aids:
            continue
        new_aids = []
        for old_aid in old_aids:
            old_asset = assets.get(old_aid)
            if not old_asset:
                new_aids.append(old_aid)
                continue
            new_tracks = []
            for old_tid in old_asset.get("trackIds", []):
                old_track = tracks.get(old_tid)
                if not old_track:
                    continue
                nt = gen_track_id(set(tracks))
                cloned = copy.deepcopy(old_track)
                cloned["trackId"] = nt
                tracks[nt] = cloned
                new_tracks.append(nt)
            na = gen_asset_id(set(assets))
            assets[na] = {
                "trackIds": new_tracks,
                "role": old_asset.get("role", "main"),
            }
            new_aids.append(na)
        w["assetIds"] = new_aids

    pos = next(
        (i + 1 for i, c in enumerate(visible) if c.get("id") == after_id),
        None,
    )
    if pos is None:
        raise SystemExit(f"anchor {after_id} not found in transcript.clips")

    anchor_clip = visible[pos - 1]
    if anchor_clip.get("sceneId") and new_clip.get("sceneId") != anchor_clip.get("sceneId"):
        print(
            f"  [info] sceneId mismatch — anchor's scene "
            f"{anchor_clip['sceneId']} ≠ restored {new_clip.get('sceneId')}; "
            f"using anchor's scene"
        )
        new_clip["sceneId"] = anchor_clip["sceneId"]

    visible.insert(pos, new_clip)
    return new_clip


def main():
    ap = argparse.ArgumentParser(
        description="Restore clips from props.originalClips to visible transcript.clips.",
    )
    ap.add_argument("input", help="source .vrew")
    ap.add_argument(
        "--restore",
        action="append",
        default=[],
        metavar="CLIP_ID:AFTER_CLIP_ID",
        required=True,
        help="clip to restore. CLIP_ID is the buried clip's id; AFTER_CLIP_ID is the existing visible anchor. Repeatable.",
    )
    ap.add_argument("--out", help="output .vrew path (defaults to <input>-restored.vrew)")
    ap.add_argument("--seed", type=int, default=None, help="deterministic id generation seed (for testing)")
    args = ap.parse_args()

    if args.seed is not None:
        random.seed(args.seed)

    if not args.out:
        base, ext = os.path.splitext(args.input)
        args.out = f"{base}-restored{ext}"

    with zipfile.ZipFile(args.input) as z:
        proj = json.load(z.open("project.json"))
        media = {n: z.read(n) for n in z.namelist() if n != "project.json"}

    before = (
        len(proj["transcript"]["clips"]),
        len(proj["props"]["tracks"]),
        len(proj["props"]["assets"]),
    )

    for spec in args.restore:
        if ":" not in spec:
            raise SystemExit(f"--restore expects CLIP_ID:AFTER_CLIP_ID, got: {spec}")
        clip_id, after_id = spec.split(":", 1)
        print(f"restoring {clip_id} after {after_id} …")
        restore_clip(proj, clip_id, after_id)

    after = (
        len(proj["transcript"]["clips"]),
        len(proj["props"]["tracks"]),
        len(proj["props"]["assets"]),
    )
    print(f"\nclips  : {before[0]} -> {after[0]}  (+{after[0]-before[0]})")
    print(f"tracks : {before[1]} -> {after[1]}  (+{after[1]-before[1]})")
    print(f"assets : {before[2]} -> {after[2]}  (+{after[2]-before[2]})")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.json", json.dumps(proj, ensure_ascii=False, separators=(",", ":")))
        for n, b in media.items():
            z.writestr(n, b)

    print(f"\nwrote {args.out} ({os.path.getsize(args.out)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
