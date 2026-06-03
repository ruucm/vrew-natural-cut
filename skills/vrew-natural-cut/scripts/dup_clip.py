#!/usr/bin/env python3
"""
dup_clip.py — *duplicate* a visible clip and insert it elsewhere (for a cold-open teaser / insert).

Uses the same asset/track-issuing mechanism as vrew-script-edit's restore_clip.py (restoring buried
clips), but since the source is in transcript.clips (the visible timeline), it assigns a **new clip id**
so the copy never collides with the original (the original stays as-is). For each word it issues a fresh
asset + video/videoAudio track pair (copying mediaId/sourceIn/sourceOut), so the copy renders properly.

→ Implements principle ① (whole-clip only) and "duplicate, don't move": leave the demo/climax original
   untouched and only add a teaser of the same scene at the front (or a chosen spot).

Usage:
    dup_clip.py INPUT.vrew --dup SRCID [--dup SRCID2 ...] --out OUT.vrew
        [--at front | --after ANCHOR_CLIPID]   # default: front
        [--scene SCENE_ID]                      # sceneId for the copies (default: scene of the insertion point)
        [--seed N]
"""
import argparse, copy, json, os, random, string, uuid, zipfile

NANOID = string.ascii_letters + string.digits + "-_"

def gen_tid(existing):
    while True:
        t = "".join(random.choices(NANOID, k=10))
        if t not in existing: return t

def gen_cid(existing):
    while True:
        c = "".join(random.choices(NANOID, k=10))
        if c not in existing: return c

def dup_clip(proj, src_id, all_ids, scene):
    clips = proj["transcript"]["clips"]
    tracks = proj["props"]["tracks"]; assets = proj["props"]["assets"]
    src = next((c for c in clips if c.get("id") == src_id), None)
    if not src: raise SystemExit(f"source clip {src_id} not found in transcript.clips")
    nc = copy.deepcopy(src)
    nc["id"] = gen_cid(all_ids); all_ids.add(nc["id"])
    if scene: nc["sceneId"] = scene
    for w in nc["words"]:
        old = w.get("assetIds") or []
        if not old: continue
        na_list = []
        for oa in old:
            a = assets.get(oa)
            if not a: na_list.append(oa); continue
            nts = []
            for ot in a.get("trackIds", []):
                t = tracks.get(ot)
                if not t: continue
                nt = gen_tid(set(tracks)); ct = copy.deepcopy(t); ct["trackId"] = nt
                tracks[nt] = ct; nts.append(nt)
            naid = str(uuid.uuid4())
            assets[naid] = {"trackIds": nts, "role": a.get("role", "main")}
            na_list.append(naid)
        w["assetIds"] = na_list
    return nc

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input")
    ap.add_argument("--dup", action="append", required=True, metavar="CLIP_ID",
                    help="visible clip id to duplicate (in order, repeatable)")
    ap.add_argument("--at", choices=["front"], default=None, help="insert at the front (default)")
    ap.add_argument("--after", metavar="ANCHOR_CLIP_ID", default=None, help="insert right after this clip")
    ap.add_argument("--scene", default=None, help="sceneId for the copies")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    if args.seed is not None: random.seed(args.seed)

    with zipfile.ZipFile(args.input) as z:
        proj = json.load(z.open("project.json"))
        media = {n: z.read(n) for n in z.namelist() if n != "project.json"}
    clips = proj["transcript"]["clips"]
    all_ids = set(c.get("id") for c in clips) | set(
        c.get("id") for c in proj.get("props", {}).get("originalClips", []))

    # determine insertion position + default sceneId
    if args.after:
        pos = next((i+1 for i,c in enumerate(clips) if c.get("id")==args.after), None)
        if pos is None: raise SystemExit(f"anchor {args.after} not found")
        default_scene = clips[pos-1].get("sceneId")
    else:
        pos = 0
        default_scene = clips[0].get("sceneId") if clips else None
    scene = args.scene or default_scene

    before = (len(clips), len(proj["props"]["tracks"]), len(proj["props"]["assets"]))
    copies = [dup_clip(proj, sid, all_ids, scene) for sid in args.dup]
    for k, c in enumerate(copies):
        clips.insert(pos + k, c)
        print(f"  dup {args.dup[k]} -> {c['id']}  scene={scene}  @pos {pos+k}")
    after = (len(clips), len(proj["props"]["tracks"]), len(proj["props"]["assets"]))
    print(f"clips {before[0]}->{after[0]}(+{after[0]-before[0]})  "
          f"tracks +{after[1]-before[1]}  assets +{after[2]-before[2]}")

    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    with zipfile.ZipFile(args.out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("project.json", json.dumps(proj, ensure_ascii=False, separators=(",", ":")))
        for n, b in media.items(): z.writestr(n, b)
    print(f"wrote {args.out} ({os.path.getsize(args.out)/1024:.1f} KB)")

main()
