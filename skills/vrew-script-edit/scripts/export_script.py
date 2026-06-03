#!/usr/bin/env python3
"""
export_script.py — Vrew 프로젝트를 LLM-friendly script.md + meta sidecar로 변환.

Usage:
    python export_script.py <input.vrew | project.json> \
        --out-script <out.md> \
        --out-meta <out.meta.json>

PLANNING.md §1.x 참조.
"""

import argparse
import io
import json
import os
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path


# ---------- I/O ----------

def load_project(path: Path) -> dict:
    """입력 파일에서 project.json을 dict로 로드."""
    if path.suffix.lower() == ".vrew":
        with zipfile.ZipFile(path, "r") as z:
            with z.open("project.json") as f:
                return json.load(f)
    elif path.suffix.lower() == ".json":
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    else:
        raise ValueError(f"Unsupported input: {path} (expected .vrew or .json)")


# ---------- Scene ordering ----------

def scene_order_from_clips(clips: list) -> list:
    """clips 등장순으로 sceneId 순서 결정 (PLANNING §6 #4).

    sceneNames dict의 insertion order 대신 실제 영상에서 씬이 등장하는 순서를 사용.
    """
    seen = []
    seen_set = set()
    for c in clips:
        sid = c.get("sceneId")
        if sid and sid not in seen_set:
            seen.append(sid)
            seen_set.add(sid)
    return seen


# ---------- Clip rendering ----------

def extract_clip_text(words: list) -> str:
    """words 배열에서 type==0 (speech)만 골라 공백 join."""
    parts = []
    for w in words:
        if w.get("type") == 0:
            t = w.get("text", "").strip()
            if t:
                parts.append(t)
    return " ".join(parts)


def clip_duration(words: list) -> float:
    """클립 총 duration = words의 duration 합."""
    return sum(w.get("duration", 0) or 0 for w in words)


def fmt_time(seconds: float) -> str:
    """초 → mm:ss (or hh:mm:ss if >= 1h)."""
    seconds = max(0, int(seconds))
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h:d}:{m:02d}:{s:02d}"
    return f"{m:02d}:{s:02d}"


# ---------- script.md builder ----------

def build_script_md(project: dict, source_name: str) -> str:
    """project dict → script.md 문자열."""
    transcript = project["transcript"]
    clips = transcript["clips"]
    scene_names = transcript.get("sceneNames", {})
    scene_order = scene_order_from_clips(clips)

    # 통계
    total_clips = len(clips)
    total_words = sum(len(c.get("words", [])) for c in clips)
    total_duration = sum(clip_duration(c.get("words", [])) for c in clips)

    lines = []

    # --- frontmatter ---
    lines.append("---")
    lines.append(f"project: {Path(source_name).stem}")
    lines.append(f"source: {source_name}")
    lines.append(f"duration: {fmt_time(total_duration)}")
    lines.append(f"scenes: {len(scene_order)}")
    lines.append(f"clips: {total_clips}")
    lines.append(f"words: {total_words}")
    lines.append(f"exported_at: {datetime.now(timezone.utc).isoformat(timespec='seconds')}")
    lines.append(f"vrew_version: {project.get('version')}")
    lines.append(f"project_id: {project.get('projectId', '')}")
    lines.append("---")
    lines.append("")

    # --- 씬별로 클립 그룹화 (등장순) ---
    clips_by_scene = {sid: [] for sid in scene_order}
    for c in clips:
        sid = c["sceneId"]
        if sid in clips_by_scene:
            clips_by_scene[sid].append(c)

    # 글로벌 누적 시간
    cursor_seconds = 0.0

    for scene_idx, sid in enumerate(scene_order, start=1):
        scene_clips = clips_by_scene[sid]
        scene_name = scene_names.get(sid, "(이름 없음)")
        scene_start = cursor_seconds
        scene_duration = sum(clip_duration(c.get("words", [])) for c in scene_clips)
        scene_end = scene_start + scene_duration

        # 씬 헤더
        lines.append(f"# Scene {scene_idx}: {scene_name}")
        lines.append(
            f"<!-- sid:{sid} | {fmt_time(scene_start)}–{fmt_time(scene_end)} "
            f"| {len(scene_clips)} clips -->"
        )
        lines.append("")

        for clip_idx, c in enumerate(scene_clips, start=1):
            words = c.get("words", [])
            dur = clip_duration(words)
            text = extract_clip_text(words)
            clip_id = c["id"]
            anchor = f"{scene_idx}.{clip_idx}"

            if not text:
                # 빈 클립 (pause/blank)
                if dur > 0.1:
                    lines.append(
                        f"[{anchor} ⏸ {dur:.1f}s pause | id:{clip_id}]"
                    )
                else:
                    lines.append(f"[{anchor} ∅ blank | id:{clip_id}]")
                lines.append("")
            else:
                lines.append(
                    f"[{anchor} | {fmt_time(cursor_seconds)} +{dur:.2f}s | id:{clip_id}]"
                )
                lines.append(text)
                lines.append("")

            cursor_seconds += dur

        # 씬 사이 공백 줄 한 번 더
        lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ---------- meta sidecar builder ----------

def build_meta(project: dict, source_name: str) -> dict:
    """script.md에 들어가지 않은 모든 데이터 보존용 sidecar."""
    transcript = project["transcript"]
    clips = transcript["clips"]

    # clip별 원본 보존
    clips_meta = {}
    for c in clips:
        cid = c["id"]
        clips_meta[cid] = {
            "sceneId": c.get("sceneId"),
            "captionMode": c.get("captionMode"),
            "captions": c.get("captions"),
            "assetIds": c.get("assetIds", []),
            "dirty": c.get("dirty", {}),
            "translationModified": c.get("translationModified", {}),
            "words": c.get("words", []),
        }

    return {
        "schema_version": 1,
        "source": source_name,
        "exported_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "vrew_version": project.get("version"),
        "project_id": project.get("projectId"),
        "comment": project.get("comment"),
        "files": project.get("files", []),
        "props": project.get("props", {}),
        "statistics": project.get("statistics", {}),
        "transcript_meta": {
            "sceneNames": transcript.get("sceneNames", {}),
            "translateInfo": transcript.get("translateInfo", {}),
            "scene_order": scene_order_from_clips(clips),
            "clip_order": [c["id"] for c in clips],
        },
        "clips_meta": clips_meta,
    }


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", help=".vrew 또는 project.json 경로")
    ap.add_argument(
        "--out-script",
        default=None,
        help="출력 script.md 경로 (기본: <input의 stem>-workspace/script.md)",
    )
    ap.add_argument(
        "--out-meta",
        default=None,
        help="출력 meta.json 경로 (기본: <input의 stem>-workspace/script.meta.json)",
    )
    args = ap.parse_args()

    in_path = Path(args.input).resolve()
    if not in_path.exists():
        print(f"ERROR: not found: {in_path}", file=sys.stderr)
        sys.exit(1)

    # 새 규칙: 원본 .vrew와 같은 stem을 가진 영상 파일(.mov/.mp4/...)도
    # 함께 workspace 폴더 안으로 옮긴다.
    # - 이미 <stem>-workspace/ 안에 있으면 그대로 사용
    # - 아니라면 workspace 폴더 생성 후 .vrew + sibling video를 안으로 이동
    VIDEO_EXTS = {".mov", ".mp4", ".mkv", ".webm", ".avi", ".m4v", ".mpg", ".mpeg"}
    workspace_name = f"{in_path.stem}-workspace"
    if in_path.parent.name == workspace_name:
        workspace = in_path.parent
    else:
        workspace = in_path.parent / workspace_name
        workspace.mkdir(parents=True, exist_ok=True)

        # 함께 옮길 후보: .vrew + 같은 stem의 영상 파일
        movable = [in_path]
        src_parent = in_path.parent
        for sibling in src_parent.iterdir():
            if (
                sibling.is_file()
                and sibling.stem == in_path.stem
                and sibling.suffix.lower() in VIDEO_EXTS
            ):
                movable.append(sibling)

        # 충돌 검사 먼저 (한 파일이라도 충돌하면 전체 abort)
        for src in movable:
            dest = workspace / src.name
            if dest.exists() and dest.resolve() != src.resolve():
                print(
                    f"ERROR: target already exists: {dest}\n"
                    f"       Remove or rename it first, or move the source manually.",
                    file=sys.stderr,
                )
                sys.exit(1)

        # 실제 이동
        for src in movable:
            dest = workspace / src.name
            if dest.resolve() == src.resolve():
                continue
            print(f"MOVE  {src.name} -> {workspace_name}/{src.name}")
            src.rename(dest)
            if src == in_path:
                in_path = dest

    out_script = Path(args.out_script).resolve() if args.out_script else workspace / "script.md"
    out_meta = Path(args.out_meta).resolve() if args.out_meta else workspace / "script.meta.json"

    print(f"Loading {in_path.name}...")
    project = load_project(in_path)

    clips = project["transcript"]["clips"]
    scenes = project["transcript"].get("sceneNames", {})
    total_words = sum(len(c.get("words", [])) for c in clips)
    total_dur = sum(clip_duration(c.get("words", [])) for c in clips)

    in_size = in_path.stat().st_size

    print(f"OK  Loaded {in_path.name}")
    print(f"    - {len(scenes)} scenes, {len(clips)} clips, {total_words} words")
    print(f"    - duration: {fmt_time(total_dur)}")
    print(f"    - input size: {in_size / 1024 / 1024:.2f} MB")
    print()

    print("Building script.md...")
    script_md = build_script_md(project, in_path.name)
    out_script.parent.mkdir(parents=True, exist_ok=True)
    out_script.write_text(script_md, encoding="utf-8")
    script_size = out_script.stat().st_size
    script_lines = script_md.count("\n")
    print(f"OK  Wrote {out_script}")
    print(f"    - {script_size / 1024:.1f} KB, {script_lines} lines")
    print()

    print("Building meta.json...")
    meta = build_meta(project, in_path.name)
    out_meta.parent.mkdir(parents=True, exist_ok=True)
    with open(out_meta, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, separators=(",", ":"))
    meta_size = out_meta.stat().st_size
    print(f"OK  Wrote {out_meta}")
    print(f"    - {meta_size / 1024 / 1024:.2f} MB")
    print()

    reduction = (1 - script_size / in_size) * 100
    print(f"Compression: {in_size / 1024 / 1024:.2f} MB -> {script_size / 1024:.1f} KB "
          f"script ({reduction:.1f}% reduction for editor view)")


if __name__ == "__main__":
    main()
