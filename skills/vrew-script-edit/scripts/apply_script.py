#!/usr/bin/env python3
"""
apply_script.py — 편집된 script.md + meta sidecar → patched .vrew.

Phase 2 우선 목표: 무손실 round-trip (변경 0일 때 원본과 의미상 동일).

Usage:
    python apply_script.py <script.md> <script.meta.json> \
        --original <input.vrew> \
        --out <output.vrew> \
        [--verify]

PLANNING.md §2 Layer 3 참조.
"""

import argparse
import json
import random
import re
import string
import sys
import zipfile
from pathlib import Path


# clip/word ID 생성기 — 원본 패턴 모방 (10자 영숫자 + - + _)
_ID_CHARS = string.ascii_letters + string.digits + "-_"


def gen_id(length: int = 10) -> str:
    return "".join(random.choices(_ID_CHARS, k=length))


# ===== script.md 파서 =====

SCENE_HEADER_RE = re.compile(r"^# Scene (\d+): (.+)$")
SCENE_META_RE = re.compile(r"^<!--\s*sid:(\S+?)(?:\s|$).*-->$")
CLIP_HEADER_RE = re.compile(r"^\[(.+?)\s*\|\s*id:([^\]]+)\]\s*$")


def parse_script(text: str) -> dict:
    """script.md 문자열 → {frontmatter, scenes:[{idx,name,sid,clips:[...]}]}."""
    lines = text.split("\n")

    # frontmatter 추출
    frontmatter = {}
    if lines and lines[0].strip() == "---":
        try:
            close_idx = lines.index("---", 1)
            fm_lines = lines[1:close_idx]
            for fl in fm_lines:
                if ":" in fl:
                    k, _, v = fl.partition(":")
                    frontmatter[k.strip()] = v.strip()
            lines = lines[close_idx + 1:]
        except ValueError:
            pass

    scenes = []
    current_scene = None
    current_clip = None
    body_lines = []

    def flush_clip():
        nonlocal current_clip, body_lines
        if current_clip is not None:
            current_clip["text"] = " ".join(body_lines).strip()
            body_lines = []
            current_scene["clips"].append(current_clip)
            current_clip = None

    for raw in lines:
        line = raw.rstrip()

        # Scene 헤더
        sm = SCENE_HEADER_RE.match(line)
        if sm:
            flush_clip()
            current_scene = {
                "idx": int(sm.group(1)),
                "name": sm.group(2).strip(),
                "sid": None,
                "clips": [],
            }
            scenes.append(current_scene)
            continue

        # Scene 메타 주석 (씬 헤더 바로 뒤)
        meta_m = SCENE_META_RE.match(line)
        if meta_m and current_scene and not current_scene["clips"] and current_clip is None:
            current_scene["sid"] = meta_m.group(1)
            continue

        # Clip 헤더
        clip_m = CLIP_HEADER_RE.match(line)
        if clip_m:
            flush_clip()
            anchor = clip_m.group(1).strip()
            cid = clip_m.group(2).strip()
            if "⏸" in anchor:
                kind = "pause"
            elif "∅" in anchor:
                kind = "blank"
            else:
                kind = "text"

            # pause duration 추출 (e.g. "1.23 ⏸ 1.5s pause" or "NEW ⏸ 1.5s pause")
            dur = 0.0
            dm = re.search(r"(\d+(?:\.\d+)?)\s*s", anchor)
            if dm and kind == "pause":
                dur = float(dm.group(1))

            # NEW 마커 — 신규 클립 (Phase 4)
            is_new = anchor.upper().startswith("NEW")

            current_clip = {
                "id": cid,
                "anchor": anchor,
                "marker_kind": kind,
                "text": "",
                "duration": dur,
                "is_new": is_new,
            }
            continue

        # 빈 줄 → 클립 본문 종료
        if not line:
            flush_clip()
            continue

        # 본문
        if current_clip is not None:
            body_lines.append(line)

    flush_clip()
    return {"frontmatter": frontmatter, "scenes": scenes}


# ===== project.json 빌더 =====

def extract_clip_text(words: list) -> str:
    """words 배열에서 type==0 speech 텍스트 추출 (export와 동일 규칙)."""
    parts = []
    for w in words:
        if w.get("type") == 0:
            t = w.get("text", "").strip()
            if t:
                parts.append(t)
    return " ".join(parts)


def update_words_text(orig_words: list, new_text: str) -> list:
    """원본 words의 타이밍/구조 보존하면서 type==0 words에 새 텍스트 재분배.

    전략:
    - 새 텍스트를 공백 토큰으로 분할
    - 원본 type==0 word 인덱스 수집 (speech)
    - 토큰 수 == speech word 수: 1:1 매핑
    - 토큰 > word: 앞 word 1:1, 마지막 word에 나머지 모두 join
    - 토큰 < word: 앞 word부터 채우고 나머지는 빈 문자열
    """
    new_words = [dict(w) for w in orig_words]
    speech_idx = [i for i, w in enumerate(new_words) if w.get("type") == 0]
    tokens = new_text.split() if new_text else []

    if not speech_idx:
        return new_words  # speech word 없는 클립에 텍스트 넣는 케이스는 Phase 4

    n_w = len(speech_idx)
    n_t = len(tokens)

    if n_t == 0:
        for i in speech_idx:
            new_words[i]["text"] = ""
    elif n_t == n_w:
        for i, tok in zip(speech_idx, tokens):
            new_words[i]["text"] = tok
    elif n_t > n_w:
        for i, tok in zip(speech_idx[:-1], tokens[: n_w - 1]):
            new_words[i]["text"] = tok
        new_words[speech_idx[-1]]["text"] = " ".join(tokens[n_w - 1:])
    else:  # n_t < n_w
        for i, tok in zip(speech_idx, tokens):
            new_words[i]["text"] = tok
        for i in speech_idx[n_t:]:
            new_words[i]["text"] = ""

    return new_words


def update_captions(orig_captions: list, new_text: str) -> list:
    """원본 captions 길이/구조 유지하면서 첫 항목에만 새 텍스트.

    Vrew captions = Quill Delta 배열. 보통 `[{text:[{insert:"\\n"}]}, {text:[{insert:"\\n"}]}]`
    형태. 첫 번째에 본문 넣고 나머지는 원본 보존.
    """
    if not orig_captions:
        return [{"text": [{"insert": new_text + "\n"}]}]
    new_caps = [{"text": [{"insert": new_text + "\n"}]}]
    new_caps.extend(orig_captions[1:])
    return new_caps


def build_new_blank_clip(scene_id: str, kind: str, duration: float) -> dict:
    """새 빈 클립 생성 (Phase 4 — `[NEW ∅ blank | id:auto]` 또는 `[NEW ⏸ Ns pause | id:auto]`).

    트랙·미디어 없이 시간만 차지하거나 마커로만 동작하는 클립을 만든다.
    원본 1.1 blank의 word 패턴(type=1 시작 + type=2 끝)을 따른다.
    pause의 경우 type=3 word 하나 + type=2 끝 sentinel.
    """
    if kind == "pause" and duration > 0:
        # pause: type=3 (silence with duration) + type=2 (sentinel)
        words = [
            {
                "id": gen_id(),
                "text": "",
                "playbackRate": 1,
                "duration": duration,
                "aligned": True,
                "type": 3,
                "originalDuration": duration,
                "originalStartTime": 0,
                "truncatedWords": [],
                "assetIds": [],
            },
            {
                "id": gen_id(),
                "text": "",
                "playbackRate": 1,
                "duration": 0,
                "aligned": False,
                "type": 2,
                "originalDuration": 0,
                "originalStartTime": 0,
                "truncatedWords": [],
                "assetIds": [],
            },
        ]
    else:
        # blank: type=1 + type=2 sentinel, duration 0
        words = [
            {
                "id": gen_id(),
                "text": "",
                "playbackRate": 1,
                "duration": 0,
                "aligned": True,
                "type": 1,
                "originalDuration": 0,
                "originalStartTime": 0,
                "truncatedWords": [],
                "assetIds": [],
            },
            {
                "id": gen_id(),
                "text": "",
                "playbackRate": 1,
                "duration": 0,
                "aligned": False,
                "type": 2,
                "originalDuration": 0,
                "originalStartTime": 0,
                "truncatedWords": [],
                "assetIds": [],
            },
        ]

    return {
        "sceneId": scene_id,
        "words": words,
        "captionMode": "TRANSCRIPT",
        "captions": [
            {"text": [{"insert": "\n"}]},
            {"text": [{"insert": "\n"}]},
        ],
        "assetIds": [],
        "dirty": {"blankDeleted": True, "caption": False, "video": False},
        "translationModified": {"result": False, "source": False},
        "id": gen_id(),
    }


def collect_word_asset_ids(word: dict) -> set:
    """word + 재귀 truncatedWords에서 assetIds 모두 수집."""
    ids = set(word.get("assetIds", []))
    for tw in word.get("truncatedWords", []) or []:
        ids |= collect_word_asset_ids(tw)
    return ids


def collect_clip_asset_ids(clip_meta: dict) -> set:
    """clip_meta entry → 참조하는 모든 assetId 집합."""
    ids = set()
    for w in clip_meta.get("words", []) or []:
        ids |= collect_word_asset_ids(w)
    return ids


def build_project_json(parsed: dict, meta: dict, verbose: bool = False) -> tuple[dict, dict]:
    """Parsed script + meta → new project.json dict + edit summary."""
    clips_meta = meta["clips_meta"]
    transcript_meta = meta["transcript_meta"]

    new_clips = []
    new_scene_names = {}
    used_clip_ids = set()
    text_changes = []
    sid_changes = []
    new_clip_count = 0

    for scene in parsed["scenes"]:
        sid = scene["sid"]
        if not sid:
            raise ValueError(
                f"Scene without sid: '{scene['name']}'. "
                f"Use HTML comment '<!-- sid:XXX | ... -->' immediately after scene header."
            )

        # 씬 이름 등록 (Phase 2에선 원본 이름과 비교만)
        orig_name = transcript_meta["sceneNames"].get(sid)
        new_scene_names[sid] = scene["name"]
        if orig_name != scene["name"] and verbose:
            print(f"  SCENE-RENAME: {sid}: '{orig_name}' -> '{scene['name']}'")

        for cdata in scene["clips"]:
            cid = cdata["id"]

            # NEW 마커 — 신규 빈 클립 생성 (Phase 4)
            if cdata.get("is_new") or cid == "auto":
                new_clip = build_new_blank_clip(
                    scene_id=sid,
                    kind=cdata["marker_kind"],
                    duration=cdata.get("duration", 0),
                )
                # NEW 클립에도 본문(자막) 텍스트 적용 — Phase 4 확장
                # Vrew TRANSCRIPT 모드는 words 내 type=0 (speech) word의 text를 자막으로 표시
                # → silence word + text-only word들(단어 단위 분할) + sentinel 구조로 자막 활성화
                if cdata.get("text"):
                    tokens = cdata["text"].split()
                    if tokens:
                        # sentinel(type=2) 분리
                        sentinel = new_clip["words"][-1]
                        head = new_clip["words"][:-1]  # silence(type=3) 또는 blank(type=1)
                        duration = cdata.get("duration", 0)
                        # 단어 단위 type=0 word 생성 (음성 없이 자막용)
                        text_words = []
                        for tok in tokens:
                            text_words.append({
                                "id": gen_id(),
                                "text": tok,
                                "playbackRate": 1,
                                "duration": 0,
                                "aligned": True,
                                "type": 0,
                                "originalDuration": 0,
                                "originalStartTime": duration,
                                "truncatedWords": [],
                                "assetIds": [],
                            })
                        new_clip["words"] = head + text_words + [sentinel]
                    new_clip["captions"] = update_captions(new_clip["captions"], cdata["text"])
                    new_clip["dirty"]["caption"] = True
                new_clips.append(new_clip)
                new_clip_count += 1
                continue

            if cid not in clips_meta:
                raise ValueError(
                    f"Unknown clip id: {cid} (scene '{scene['name']}'). "
                    f"clip id는 anchor라 임의로 만들거나 바꾸면 안 됩니다. "
                    f"새 클립을 만들려면 `id:auto`를 쓰세요."
                )

            orig = clips_meta[cid]

            # sceneId 변경 감지 (씬 합치기/이동)
            if orig["sceneId"] != sid:
                sid_changes.append((cid, orig["sceneId"], sid))

            # 텍스트 변경 감지
            orig_words = orig["words"]
            orig_text = extract_clip_text(orig_words)
            new_text = cdata["text"]

            new_words = orig_words
            new_captions = orig["captions"]

            if cdata["marker_kind"] == "text" and orig_text != new_text:
                text_changes.append((cid, orig_text, new_text))
                new_words = update_words_text(orig_words, new_text)
                new_captions = update_captions(orig["captions"], new_text)

            new_clips.append({
                "sceneId": sid,
                "words": new_words,
                "captionMode": orig["captionMode"],
                "captions": new_captions,
                "assetIds": orig["assetIds"],
                "dirty": orig["dirty"],
                "translationModified": orig["translationModified"],
                "id": cid,
            })
            used_clip_ids.add(cid)

    deleted_clip_ids = set(clips_meta.keys()) - used_clip_ids

    # ----- props 처리 (삭제된 클립의 자산/트랙 정리) -----
    props = dict(meta["props"])  # shallow copy
    orphaned_assets = set()
    orphaned_tracks = set()

    if deleted_clip_ids:
        # 1. 삭제 대상 클립들이 참조하는 모든 asset 수집
        assets_in_deleted = set()
        for cid in deleted_clip_ids:
            assets_in_deleted |= collect_clip_asset_ids(clips_meta[cid])

        # 2. 살아있는 클립들이 참조하는 asset 수집 (공유될 수 있으므로)
        assets_in_used = set()
        for cid in used_clip_ids:
            assets_in_used |= collect_clip_asset_ids(clips_meta[cid])

        # 3. 정말로 고아인 asset만 제거 대상
        orphaned_assets = assets_in_deleted - assets_in_used

        if orphaned_assets:
            orig_assets = props.get("assets", {})
            new_assets = {
                aid: a for aid, a in orig_assets.items() if aid not in orphaned_assets
            }
            # 해당 asset이 묶고 있던 trackId들 → orphan track
            for aid in orphaned_assets:
                asset = orig_assets.get(aid, {})
                for tid in asset.get("trackIds", []) or []:
                    orphaned_tracks.add(tid)

            orig_tracks = props.get("tracks", {})
            new_tracks = {
                tid: t for tid, t in orig_tracks.items() if tid not in orphaned_tracks
            }
            props["assets"] = new_assets
            props["tracks"] = new_tracks

    # project.json 빌드 (meta의 모든 필드 + 새 transcript + 정리된 props)
    project = {
        "version": meta["vrew_version"],
        "files": meta["files"],
        "transcript": {
            "clips": new_clips,
            "sceneNames": new_scene_names,
            "translateInfo": transcript_meta.get("translateInfo", {}),
        },
        "props": props,
        "comment": meta.get("comment"),
        "projectId": meta.get("project_id"),
        "statistics": meta.get("statistics", {}),
    }

    summary = {
        "total_clips": len(new_clips),
        "new_clips": new_clip_count,
        "deleted_clips": sorted(deleted_clip_ids),
        "orphaned_assets": len(orphaned_assets),
        "orphaned_tracks": len(orphaned_tracks),
        "text_changes": text_changes,
        "sid_changes": sid_changes,
        "scene_renames": [
            (sid, transcript_meta["sceneNames"].get(sid), new_scene_names[sid])
            for sid in new_scene_names
            if transcript_meta["sceneNames"].get(sid) != new_scene_names[sid]
        ],
    }

    return project, summary


# ===== .vrew repack =====

def repack_vrew(original_vrew: Path, project_json: dict, output_vrew: Path) -> None:
    """원본 .vrew에서 project.json만 교체해서 출력."""
    new_bytes = json.dumps(project_json, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    output_vrew.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(original_vrew, "r") as src:
        with zipfile.ZipFile(output_vrew, "w", zipfile.ZIP_DEFLATED) as dst:
            for item in src.infolist():
                if item.filename == "project.json":
                    dst.writestr("project.json", new_bytes)
                else:
                    dst.writestr(item, src.read(item.filename))


# ===== verification (round-trip diff) =====

def load_project_from_vrew(path: Path) -> dict:
    with zipfile.ZipFile(path, "r") as z:
        with z.open("project.json") as f:
            return json.load(f)


def deep_diff(a, b, path: str = "") -> list:
    """의미상 deep-diff. dict 키 순서 무시, list 순서 sensitive."""
    diffs = []
    if type(a) is not type(b):
        diffs.append((path, f"type {type(a).__name__} vs {type(b).__name__}"))
        return diffs
    if isinstance(a, dict):
        keys = set(a.keys()) | set(b.keys())
        for k in sorted(keys):
            if k not in a:
                diffs.append((f"{path}.{k}", "MISSING in original"))
            elif k not in b:
                diffs.append((f"{path}.{k}", "MISSING in new"))
            else:
                diffs.extend(deep_diff(a[k], b[k], f"{path}.{k}"))
    elif isinstance(a, list):
        if len(a) != len(b):
            diffs.append((path, f"list length {len(a)} vs {len(b)}"))
            return diffs
        for i, (x, y) in enumerate(zip(a, b)):
            diffs.extend(deep_diff(x, y, f"{path}[{i}]"))
    else:
        if a != b:
            ra = repr(a)
            rb = repr(b)
            if len(ra) > 80: ra = ra[:80] + "..."
            if len(rb) > 80: rb = rb[:80] + "..."
            diffs.append((path, f"{ra} != {rb}"))
    return diffs


# ===== main =====

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("script_md")
    ap.add_argument("meta_json")
    ap.add_argument("--original", required=True, help="원본 .vrew (미디어 보존용)")
    ap.add_argument("--out", required=True, help="출력 .vrew")
    ap.add_argument("--verify", action="store_true", help="원본과 round-trip diff 검증")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    script_path = Path(args.script_md).resolve()
    meta_path = Path(args.meta_json).resolve()
    original_path = Path(args.original).resolve()
    out_path = Path(args.out).resolve()

    for p in (script_path, meta_path, original_path):
        if not p.exists():
            print(f"ERROR: not found: {p}", file=sys.stderr)
            sys.exit(1)

    print(f"Loading script: {script_path.name}")
    text = script_path.read_text(encoding="utf-8")
    parsed = parse_script(text)

    n_scenes = len(parsed["scenes"])
    n_clips = sum(len(s["clips"]) for s in parsed["scenes"])
    print(f"OK  Parsed: {n_scenes} scenes, {n_clips} clips")

    print(f"Loading meta: {meta_path.name}")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    print(f"OK  Meta loaded ({len(meta['clips_meta'])} clip metadata records)")

    print("Building project.json...")
    project, summary = build_project_json(parsed, meta, verbose=args.verbose)
    print(f"OK  Built: {summary['total_clips']} clips")
    if summary["new_clips"]:
        print(f"    - NEW CLIPS inserted: {summary['new_clips']}")
    if summary["deleted_clips"]:
        print(f"    - DELETED: {len(summary['deleted_clips'])} clips: "
              f"{summary['deleted_clips'][:5]}{'...' if len(summary['deleted_clips']) > 5 else ''}")
        print(f"    - orphan assets removed: {summary['orphaned_assets']}, "
              f"orphan tracks removed: {summary['orphaned_tracks']}")
    if summary["text_changes"]:
        print(f"    - TEXT CHANGED: {len(summary['text_changes'])} clips")
        for cid, old, new in summary["text_changes"][:3]:
            print(f"        {cid}: '{old[:40]}' -> '{new[:40]}'")
    if summary["sid_changes"]:
        print(f"    - SCENE-MOVED: {len(summary['sid_changes'])} clips")
    if summary["scene_renames"]:
        print(f"    - SCENE-RENAMED: {len(summary['scene_renames'])} scenes")

    print(f"Repacking -> {out_path.name}")
    repack_vrew(original_path, project, out_path)
    out_size = out_path.stat().st_size
    print(f"OK  Wrote {out_path} ({out_size / 1024 / 1024:.2f} MB)")

    if args.verify:
        print()
        print("=== Round-trip verification ===")
        orig_proj = load_project_from_vrew(original_path)
        new_proj = load_project_from_vrew(out_path)
        diffs = deep_diff(orig_proj, new_proj)
        if not diffs:
            print("✅ NO DIFF — lossless round-trip OK")
        else:
            print(f"⚠️  {len(diffs)} differences found:")
            for path, desc in diffs[:30]:
                print(f"   {path}: {desc}")
            if len(diffs) > 30:
                print(f"   ... and {len(diffs) - 30} more")
            sys.exit(2)


if __name__ == "__main__":
    main()
