# vrew-script-edit — 설계 문서

> Vrew 프로젝트(.vrew)를 **블로그 글처럼** LLM이 자연스럽게 편집할 수 있게 만드는 스킬.
> raw `project.json`(~10MB, JSON 노이즈 가득)을 직접 다루는 대신,
> 사람·LLM 모두에게 친화적인 `script.md` view를 만들어 그 위에서 편집한 뒤
> 원본 구조로 patch 적용한다.

---

## 1. Problem

- `project.json`은 클립 864개 + 트랙 24,569개 + Quill Delta captions로 구성된 10MB 단일 파일.
- LLM 입장에서는 트랙 좌표·editInfo·dirty 플래그·assetIds 등이 전부 노이즈.
- Vrew GUI가 사람에게 보여주는 정보의 본질은 단순:
  - 씬 제목
  - 클립 순서
  - 클립별 자막 한 줄
  - 시간 마커
- 기존 vrew-* 스킬들은 JSON-level 기계적 패치라 *"전체 흐름을 읽으면서 글처럼 다듬는다"* 경험을 못 제공.

## 2. Architecture — 3-Layer Round-Trip

```
project.json (10MB)
      │
      │  [Phase 1] export_script.py
      ▼
script.md (~200~500KB) + script.meta.json (sidecar, 무손실 복원용)
      │
      │  [Phase 2] LLM 또는 사람이 자유 편집
      ▼
edited script.md
      │
      │  [Phase 3] apply_script.py
      ▼
patched project.json → repack → output.vrew
```

### Layer 1: Export (`export_script.py`)

**입력**: `.vrew` 또는 추출된 `project.json`
**출력**:
- `script.md` — 블로그 글 형태 view
- `script.meta.json` — script.md에 포함하지 않은 모든 메타 (트랙, words 상세, Quill Delta 등) + clip ID → 원본 인덱스 매핑

**script.md 포맷 (확정안)**:
```markdown
---
project: interview-jongphil
duration: 39:43
scenes: 7
clips: 864
source: interview-jongphil.vrew
exported_at: 2026-05-11T15:00:00+09:00
---

# Scene 1: 인터뷰 및 진행 안내
<!-- sid:lCzWu2faVN | 00:00–06:47 | 139 clips -->

[1.1 | 00:00 +3.43s | id:jFNKN6zsW9]
일단은 도와주셔서 아주 감사드릴게요.

[1.2 | 00:03 +9.73s | id:bX4qLn9pQ2]
이 설문은 공유드렸던 것처럼 대화하듯 이렇게 진행을 하려고 하고

[1.3 ⏸ 1.2s pause | id:mP8sRt]

[1.4 | 00:16 +2.09s | id:kQ2vYxN1]
질문으로 넘어갈게요.
```

**디자인 규칙**:
- 한 클립 = 헤더 1줄 + 본문 1~N줄. 단락처럼 보임.
- 헤더 anchor: `[<scene-idx>.<clip-idx> | <start_mm:ss> +<dur>s | id:<clip-id>]`
- 빈 클립/무음/breath-only: `[1.3 ⏸ 1.2s pause | id:xxx]` (본문 없이)
- 씬 헤더: `# Scene N: <name>` + HTML comment 메타
- frontmatter: 프로젝트 메타 (round-trip시 검증용)
- **clip ID는 anchor — 절대 손대지 않게** apply 단계에서 강제 검증

**script.meta.json 구조**:
```json
{
  "schema_version": 1,
  "source": "interview-jongphil.vrew",
  "project_id": "ef578efa-...",
  "vrew_version": 16,
  "files": [...],                    // 원본 그대로
  "props": {                         // 원본 그대로 (tracks, assets 등)
    "tracks": {...},
    "assets": [...],
    ...
  },
  "transcript_meta": {
    "translateInfo": {...},
    "scene_order": ["lCzWu2faVN", ...]
  },
  "clips_meta": {
    "jFNKN6zsW9": {
      "sceneId": "lCzWu2faVN",
      "captionMode": "TRANSCRIPT",
      "captions_original": [...],    // 원본 Quill Delta
      "words_original": [...],       // 원본 words 배열 전체
      "assetIds": [],
      "dirty": {...},
      "translationModified": {...}
    },
    ...
  },
  "statistics": {...},
  "comment": "..."
}
```

→ apply 시 sidecar의 모든 필드 + script.md의 변경분을 머지해 무손실 복원.

### Layer 2: Edit (LLM 또는 사람)

**허용 편집**:
- ✅ 클립 본문 텍스트 수정 (오타·STT 오인식 교정)
- ✅ 클립 줄 삭제 (= 클립 통째 cut)
- ✅ 클립 순서 변경 (드래그처럼 줄 이동)
- ✅ 씬 제목 변경 (`# Scene N: <new-name>`)
- ✅ 씬 단위 reorder (씬 블록 통째 이동)
- ✅ 씬 합치기 (씬 헤더 삭제 → 다음 씬 안으로 흡수)
- ✅ 빈 줄/주석 추가 (apply 시 무시)
- ⚠️ 새 클립 삽입: `[NEW | id:auto]` 마커로 → apply가 빈 클립 생성 (Phase 4)
- ❌ clip id 변경 — apply가 reject

**LLM이 자연어로 받을 수 있는 명령**:
- "씬 3에서 STT 잘못된 단어 다 고쳐줘"
- "비슷한 내용 연속되는 1.5~1.9 클립들 정리해줘"
- "씬 4랑 5 순서 바꿔줘"
- "전체 통독해서 50초 이내로 도입부 만들어줘"

### Layer 3: Apply (`apply_script.py`)

**입력**: edited `script.md` + 원본 `script.meta.json` (+ 원본 `.vrew`)
**출력**: patched `project.json` → repacked `.vrew`

**알고리즘**:
1. script.md 파싱 → `{scene_order, clip_order, edits[]}` 추출
2. 원본 `clips_meta`와 매칭 (clip ID 기준)
3. **삭제 감지**: meta엔 있는데 script엔 없는 clip id → 삭제 대상
   - 해당 clip + 연결된 track들 `props.tracks`에서 제거
4. **순서 변경**: script의 clip 순서 → `transcript.clips` 재배치
5. **씬 변경**:
   - 씬 이름 변경 → `transcript.sceneNames[sid]` 업데이트
   - 씬 합치기 → 흡수된 clip들의 `sceneId` 교체
   - 씬 순서 변경 → `transcript.clips`를 새 씬 순서로 재배열
6. **텍스트 변경 감지**: script의 본문 vs meta의 원본 텍스트 diff
   - 다르면:
     - `captions` 재빌드 (Quill Delta `[{insert: newText + '\n'}]`)
     - `words[].text` 재계산 (어절 분할 → 원본 words의 timing 유지하며 매핑)
     - `dirty.caption = true` 마크
7. 모든 필드 머지 → 새 `project.json` 작성
8. 원본 .vrew 복사 → `project.json` 교체 후 repack

**검증 단계**:
- 클립 수 일관성 (frontmatter 기대값 vs 실제)
- 모든 sceneId가 sceneNames에 존재
- 모든 clip의 sceneId 유효
- 트랙 mediaId가 files에 존재
- 시간 합계 (∑duration) 변화 합리적인지 리포트

## 3. 무손실 Round-Trip 검증 전략

**테스트**: `interview-jongphil.vrew` → export → 즉시 apply (변경 0) → 새 .vrew
- 원본 project.json과 새 project.json을 deep-diff
- 의미상 동일해야 함 (필드 순서 차이는 OK, 값 차이는 NOT OK)
- 차이가 0이 될 때까지 export/apply 보정

## 4. Phase Plan

| Phase | 작업 | 산출물 |
|---|---|---|
| **1** | export_script.py + jongphil 파일로 view 검증 | `scripts/export_script.py`, sample `script.md`, sample `script.meta.json` |
| 2 | apply_script.py 골격 + 무손실 round-trip 검증 | `scripts/apply_script.py`, round-trip 테스트 통과 |
| 3 | 실제 편집 시나리오 검증 (텍스트 수정, 삭제, reorder) | 케이스별 픽스처 + 검증 리포트 |
| 4 | 새 클립 삽입 (`[NEW]` 마커), 씬 합치기 등 고급 편집 | apply_script 확장 |
| 5 | SKILL.md 작성 + 다른 vrew-* 스킬과의 통합 가이드 | 배포 가능한 스킬 |

## 5. Phase 1 Detailed Tasks

### 1.1 입출력 인터페이스
```bash
python export_script.py <input.vrew | project.json> \
  --out-script <out.md> \
  --out-meta <out.meta.json>
```

### 1.2 파싱 로직
- 입력이 `.vrew`면 zip에서 `project.json` 추출 (in-memory)
- 입력이 `.json`이면 직접 로드
- `transcript.sceneNames` 순회 → 씬 목록 + 순서 추출
  - 주의: dict라서 Python 3.7+ 보장하지만 명시적으로 첫 등장 clip 기준으로 정렬 추천
- 각 clip 순회:
  - `words[]`에서 `type==0`(speech) 텍스트만 추출 → join
  - 빈 클립이면 pause 표기로 변환
  - duration = `sum(words[].duration)`
  - start time = 이전 clip들 duration 누적

### 1.3 script.md 빌드
- frontmatter
- 씬 헤더 + 메타 주석
- 클립 블록 (헤더 + 본문)
- 빈 줄로 단락 구분

### 1.4 script.meta.json 빌드
- 원본 project.json에서 `transcript.clips`를 제외한 모든 것 보존
- `clips_meta`: clip ID → {원본 메타 + 원본 words + 원본 captions}
- `transcript_meta.scene_order`: 씬 ID 등장 순서 명시

### 1.5 검증 출력
```
✓ Loaded interview-jongphil.vrew
  - 7 scenes, 864 clips, 6538 words
  - source: merged.mp3 (52.96 GB)
  - duration: 39:43

✓ Wrote script.md (412 KB, 1234 lines)
✓ Wrote script.meta.json (8.7 MB)

Compression: 10.1 MB → 412 KB script (96% reduction)
```

### 1.6 Sanity check
- jongphil 파일로 실행 → script.md 사람이 읽어서 OK인지 육안 검토
- "Scene 1 첫 5개 클립"이 GUI 본 내용과 일치하는지

## 6. Open Questions (Phase 1에서 결정)

1. **시간 표시 형식**: `00:00 +3.43s`(절대시간 + duration) vs `00:00–00:03.43`(범위)?
   → 절대 + duration 채택 (더 컴팩트, Vrew GUI와 동일)
2. **clip id 단축?** `jFNKN6zsW9` (10자) → `c001` 같은 별칭?
   → 일단 원본 id 유지. 토큰은 충분히 절약됨. 별칭은 옵션 플래그로 추후.
3. **빈 클립이 너무 많을 때 압축?**
   → 일단 그대로 표기. Phase 2 이후 옵션화.
4. **scene_order 산정**: `sceneNames` dict insertion order vs clips 등장순?
   → **clips 등장순** 우선 (실제 영상 순서). dict order는 fallback.

## 7. File Layout

작업 위치(현재): `_assets/interviews/vrew-script-edit/`
(스킬 안정화 후 `~/.openclaw/.agents/skills/vrew-script-edit/`로 이관 예정)

```
_assets/interviews/vrew-script-edit/
├── PLANNING.md              # 이 문서
├── scripts/
│   ├── export_script.py     # Phase 1 ✓
│   └── apply_script.py      # Phase 2 (진행 중)
└── out/                     # 산출물
    ├── jongphil.script.md
    └── jongphil.script.meta.json
```

향후 (Phase 5):
```
~/.openclaw/.agents/skills/vrew-script-edit/
├── SKILL.md
├── PLANNING.md
└── scripts/
    ├── export_script.py
    └── apply_script.py
```
