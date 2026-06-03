#!/usr/bin/env python3
"""
make_scenarios.py — Phase 3 검증용 시나리오 fixture 생성.

원본 script.md를 받아 각 시나리오별 편집 결과를 scenarios/ 폴더에 출력.

시나리오:
- B (text-edit)     : 한 클립 텍스트 교정
- C (clip-delete)   : 한 클립 줄 삭제
- D (clip-reorder)  : 인접 두 클립 순서 교환
- E (scene-merge)   : 씬 헤더+주석 삭제로 직전 씬에 흡수
- F (scene-rename)  : 첫 씬 이름 변경

Usage:
    python make_scenarios.py <input.script.md> <output_dir>
"""

import re
import shutil
import sys
from pathlib import Path


def split_into_blocks(text: str) -> list:
    """script.md를 블록 단위로 분해 — frontmatter / scene 헤더 / clip 블록 / 빈 줄.

    반환: [(kind, content_lines), ...]
    kind ∈ {'frontmatter', 'scene_header', 'scene_meta', 'clip', 'blank', 'other'}
    clip block 은 [헤더라인, 본문라인...] 모두 포함
    """
    lines = text.split("\n")
    blocks = []
    i = 0
    n = len(lines)

    # frontmatter
    if i < n and lines[i].strip() == "---":
        end = i + 1
        while end < n and lines[end].strip() != "---":
            end += 1
        if end < n:
            blocks.append(("frontmatter", lines[i:end + 1]))
            i = end + 1

    while i < n:
        line = lines[i].rstrip()

        if not line:
            blocks.append(("blank", [""]))
            i += 1
            continue

        if re.match(r"^# Scene \d+:", line):
            blocks.append(("scene_header", [line]))
            i += 1
            continue

        if re.match(r"^<!--\s*sid:", line):
            blocks.append(("scene_meta", [line]))
            i += 1
            continue

        # clip header
        if re.match(r"^\[.+?\s*\|\s*id:[^\]]+\]\s*$", line):
            block_lines = [line]
            j = i + 1
            while j < n:
                nxt = lines[j].rstrip()
                if not nxt:
                    break
                if re.match(r"^\[.+?\s*\|\s*id:[^\]]+\]\s*$", nxt):
                    break
                if re.match(r"^# Scene", nxt) or re.match(r"^<!--", nxt):
                    break
                block_lines.append(nxt)
                j += 1
            blocks.append(("clip", block_lines))
            i = j
            continue

        blocks.append(("other", [line]))
        i += 1

    return blocks


def serialize_blocks(blocks: list) -> str:
    lines = []
    for kind, content in blocks:
        lines.extend(content)
        # frontmatter 끝과 본문 사이 빈 줄은 frontmatter 내부에 이미 있을 수 있음
    return "\n".join(lines) + "\n"


# ----- 시나리오별 변환 -----

def scenario_B_text_edit(blocks: list) -> tuple[list, str]:
    """첫 번째 'text' 클립의 본문 살짝 변경."""
    out = [list(b) for b in blocks]
    out = [(k, list(c)) for k, c in blocks]
    changed = False
    for idx, (kind, content) in enumerate(out):
        if kind != "clip" or len(content) < 2:
            continue
        header = content[0]
        if "⏸" in header or "∅" in header:
            continue
        # 본문 첫 줄에 약간의 텍스트 변경 (편집했음을 명확히)
        body = content[1]
        new_body = body + " [수정됨]"
        out[idx] = (kind, [header, new_body] + content[2:])
        note = f"clip header: {header}\n  before: {body}\n  after : {new_body}"
        return out, note
    raise RuntimeError("no text clip found")


def scenario_C_clip_delete(blocks: list) -> tuple[list, str]:
    """첫 번째 text 클립과 그 직후 blank 라인 삭제."""
    out = list(blocks)
    for idx, (kind, content) in enumerate(out):
        if kind != "clip" or len(content) < 2:
            continue
        header = content[0]
        if "⏸" in header or "∅" in header:
            continue
        note = f"deleted clip: {header}\n  body: {content[1]}"
        # clip 블록 자체 + 직후 blank 한 번 제거
        del out[idx]
        if idx < len(out) and out[idx][0] == "blank":
            del out[idx]
        return out, note
    raise RuntimeError("no text clip found")


def scenario_D_clip_reorder(blocks: list) -> tuple[list, str]:
    """인접한 두 text 클립의 위치 교환."""
    out = list(blocks)
    # text clip만 인덱스 수집
    text_clip_indices = []
    for idx, (kind, content) in enumerate(out):
        if kind == "clip" and len(content) >= 2:
            header = content[0]
            if "⏸" not in header and "∅" not in header:
                text_clip_indices.append(idx)
        if len(text_clip_indices) >= 2:
            break
    if len(text_clip_indices) < 2:
        raise RuntimeError("not enough text clips")
    a, b = text_clip_indices[0], text_clip_indices[1]
    note = (f"swapped clips:\n"
            f"  A: {out[a][1][0]}\n"
            f"  B: {out[b][1][0]}")
    out[a], out[b] = out[b], out[a]
    return out, note


def scenario_E_scene_merge(blocks: list) -> tuple[list, str]:
    """두 번째 scene 헤더 + 직후 메타 주석 + 직후 blank를 삭제 — 직전 씬에 흡수."""
    out = list(blocks)
    scene_header_positions = [i for i, (k, _) in enumerate(out) if k == "scene_header"]
    if len(scene_header_positions) < 2:
        raise RuntimeError("not enough scenes")
    target = scene_header_positions[1]  # 두 번째 씬
    header_line = out[target][1][0]
    note = f"removed scene header (clips will merge into previous scene):\n  {header_line}"

    # 헤더 + 직후 scene_meta(있으면) + 직후 blank(있으면) 모두 제거
    to_delete = [target]
    j = target + 1
    while j < len(out) and out[j][0] in ("scene_meta", "blank"):
        to_delete.append(j)
        j += 1
        if len(to_delete) > 3:
            break
    for idx in reversed(to_delete):
        del out[idx]
    return out, note


def scenario_G_scene_markers(blocks: list) -> tuple[list, str]:
    """각 씬의 첫 클립 바로 앞에 `[NEW ∅ blank | id:auto]` 마커 삽입.

    Phase 4 검증용. 씬 헤더 + scene_meta 직후, 첫 clip 블록 직전에 삽입.
    """
    out = []
    inserted = 0
    i = 0
    while i < len(blocks):
        out.append(blocks[i])
        # scene_header 또는 scene_meta 직후 첫 clip 찾기
        if blocks[i][0] in ("scene_header", "scene_meta"):
            # 직후 blank를 건너뛰고 scene_meta가 있을 수 있음
            j = i + 1
            # scene_meta 까지는 그대로 진행
            while j < len(blocks) and blocks[j][0] in ("scene_meta", "blank"):
                out.append(blocks[j])
                j += 1
            # j는 다음 의미 있는 블록 (보통 clip). 그 직전에 마커 삽입.
            # 직전 씬이 시작되는 헤더였을 때만 삽입 (scene_meta 단독은 X)
            if blocks[i][0] == "scene_header" and j < len(blocks):
                marker_anchor = "NEW ∅ blank"
                out.append(("clip", [f"[{marker_anchor} | id:auto]"]))
                out.append(("blank", [""]))
                inserted += 1
            i = j
            continue
        i += 1

    note = f"inserted {inserted} blank marker clips (one at the start of each scene)"
    return out, note


def scenario_F_scene_rename(blocks: list) -> tuple[list, str]:
    """첫 번째 scene 이름 변경."""
    out = [list(c) if isinstance(c, list) else c for c in blocks]
    out = list(blocks)
    for idx, (kind, content) in enumerate(out):
        if kind == "scene_header":
            m = re.match(r"^(# Scene \d+: )(.+)$", content[0])
            if m:
                old = m.group(2)
                new = old + " (개편)"
                new_header = m.group(1) + new
                out[idx] = (kind, [new_header])
                return out, f"scene rename:\n  before: {old}\n  after : {new}"
    raise RuntimeError("no scene header found")


SCENARIOS = [
    ("B-text-edit", scenario_B_text_edit),
    ("C-clip-delete", scenario_C_clip_delete),
    ("D-clip-reorder", scenario_D_clip_reorder),
    ("E-scene-merge", scenario_E_scene_merge),
    ("F-scene-rename", scenario_F_scene_rename),
    ("G-scene-markers", scenario_G_scene_markers),
]


def main():
    if len(sys.argv) < 3:
        print(__doc__, file=sys.stderr)
        sys.exit(1)
    in_path = Path(sys.argv[1]).resolve()
    out_dir = Path(sys.argv[2]).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    text = in_path.read_text(encoding="utf-8")
    blocks = split_into_blocks(text)
    print(f"Loaded {in_path.name}: {len(blocks)} blocks")

    for name, fn in SCENARIOS:
        try:
            new_blocks, note = fn(blocks)
        except Exception as e:
            print(f"[{name}] SKIP: {e}")
            continue
        out_md = out_dir / f"{name}.script.md"
        out_md.write_text(serialize_blocks(new_blocks), encoding="utf-8")
        print(f"\n[{name}] -> {out_md.name}")
        for ln in note.split("\n"):
            print(f"  {ln}")


if __name__ == "__main__":
    main()
