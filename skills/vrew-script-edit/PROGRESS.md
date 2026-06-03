# vrew-script-edit — 진행 현황

> 이 문서는 작업이 진행되면서 계속 업데이트됩니다.
> 설계 문서는 [PLANNING.md](./PLANNING.md), 산출물은 [out/](./out/) 참조.

**최종 업데이트**: 2026-05-14

---

## 한눈에 보기

| Phase | 작업 | 상태 |
|---|---|---|
| 1 | `export_script.py` — project.json → script.md + meta | ✅ 완료 |
| 2 | `apply_script.py` — script.md → patched .vrew (no-op round-trip) | ✅ 완료 |
| 3 | 실제 편집 시나리오 5종 GUI 검증 통과 | ✅ 완료 |
| 4 | 새 빈 클립 삽입 (`[NEW]` 마커) | ✅ 완료 |
| 5 | **NEW 클립에 자막 텍스트 추가 (챕터 타이틀 카드)** | ✅ 완료 |

---

## Phase 1: Export ✅ (완료)

**기간**: 2026-05-11 14:50–15:10 (KST)
**산출물**: [`scripts/export_script.py`](./scripts/export_script.py), [`out/jongphil.script.md`](./out/jongphil.script.md), [`out/jongphil.script.meta.json`](./out/jongphil.script.meta.json)

### 한 일
- `.vrew` 또는 `project.json` 입력 → `script.md`(LLM/사람용 view) + `script.meta.json`(무손실 sidecar)으로 변환.
- 클립을 씬별로 그룹핑, frontmatter에 프로젝트 메타 기록, 클립 헤더 anchor 형식 확정.
- 빈 클립 처리: `⏸ Ns pause` / `∅ blank` 두 가지 마커.

### 검증 결과 (interview-jongphil.vrew)
| 항목 | 값 |
|---|---|
| 입력 크기 | 10.13 MB (`.vrew` 압축 / `project.json` 동일) |
| script.md 크기 | **66.7 KB** (2,602 lines) |
| meta.json 크기 | 10.13 MB |
| 압축률 (editor view) | **99.4%** |
| 씬 수 | 7 |
| 클립 수 | 864 |
| word 엔트리 | 6,538 |
| duration | 39:43 |

### GUI 화면 ↔ script.md 매칭 확인
- `[1.1 ∅ blank]` ↔ GUI 클립 1 빈 `[]` ✓
- `[1.2 | 00:00 +3.43s] 일단은 도와주셔서 아주 감사드릴게요.` ↔ GUI 클립 2 ✓
- `[1.3 | 00:03 +9.73s]` ↔ GUI 클립 3 ✓
- `[1.4 | 00:13 +3.68s]` ↔ GUI 클립 4 ✓
- `[1.5 | 00:16 +2.09s]` ↔ GUI 클립 5 ✓
- Scene 2 시작 `06:47–10:13` ↔ GUI 썸네일 "06:47 + 3분 25초" ✓

### 결정 사항 (PLANNING §6에 반영)
- 시간 표시: `00:00 +3.43s` (절대 + duration) 채택
- clip ID: 원본 그대로 유지 (단축 없음)
- scene order: clips 등장순 우선

### 발견 / 메모
- 트랙 수 24,569개는 clips 864 × 평균 ~28 트랙. video + videoAudio 페어로 들어가는 듯.
- captions 필드는 대부분 `[{insert:"\n"}]` raw 상태 → STT 전 텍스트는 `words[].text`에만 있음. apply 시 captions 재빌드 필요.

---

## Phase 2: Apply ✅ (완료)

**기간**: 2026-05-11 15:10–15:30 (KST)
**산출물**: [`scripts/apply_script.py`](./scripts/apply_script.py), [`out/jongphil.roundtrip.vrew`](./out/jongphil.roundtrip.vrew)

### 한 일
- `script.md` 파서 (state-machine 방식): frontmatter / scene 헤더 / scene 메타 주석 / clip 블록 인식.
- clip id 기반 매칭: meta sidecar의 `clips_meta`에서 원본 정보 가져와 머지.
- 텍스트 변경 감지: 본문 텍스트가 원본과 다르면 `captions` 재빌드 (`words`는 timing 유지 위해 원본 보존, Phase 3에서 정밀 처리).
- sceneId 변경 / 씬 이름 변경 / 클립 삭제 모두 감지해 summary 출력.
- 원본 `.vrew`에서 미디어 그대로 복사, `project.json`만 새 걸로 교체해서 repack.
- `--verify` 플래그로 deep-diff 검증기 내장.

### 무손실 Round-trip 검증 결과 (No-op)

```
✓ Parsed: 7 scenes, 864 clips
✓ Built: 864 clips
✓ Wrote jongphil.roundtrip.vrew (1.64 MB)

=== Round-trip verification ===
✅ NO DIFF — lossless round-trip OK
```

**byte-identical project.json 확인**:
| | 크기 |
|---|---|
| 원본 `project.json` (unzipped) | **10,613,153 bytes** |
| 새 `project.json` (unzipped) | **10,613,153 bytes** ← 동일 |

(`.vrew` 파일 크기는 ZIP 압축 레벨 차이로 다름 — 10.13 MB vs 1.64 MB — 의미상 동일.)

### 검증 시나리오 진행

| | 시나리오 | 상태 |
|---|---|---|
| A | No-op round-trip | ✅ 통과 |
| B | 텍스트 1개 교정 | ⬜ Phase 3 |
| C | 클립 삭제 (line drop) | ⬜ Phase 3 |
| D | 클립 reorder | ⬜ Phase 3 |
| E | 씬 합치기 | ⬜ Phase 3 |
| F | 씬 이름 변경 | ⬜ Phase 3 |

### 발견 / 메모
- script.md 파서가 매우 단순한 state machine으로도 충분 (정규식 + flush 패턴).
- captions 재빌드 시 Quill Delta format은 `[{"text": [{"insert": new_text + "\n"}]}]` 한 줄이면 됨 (현 프로젝트는 스타일 없음).
- Vrew GUI에서 실제 열어보는 smoke test는 사용자 검증 필요.

---

---

## Phase 3: 편집 시나리오 검증 🟡 (GUI 검증 대기)

**기간**: 2026-05-11 15:30–15:50 (KST)
**산출물**: [`scripts/make_scenarios.py`](./scripts/make_scenarios.py), [`out/scenarios/*.vrew`](./out/scenarios/)

### 핵심 발견: clip ↔ track 매핑 구조

```
word.assetIds → props.assets[asset_id].trackIds → props.tracks[track_id]
                (asset 당 보통 [video_tid, videoAudio_tid] 한 쌍)
```

| 객체 | 카운트 | 비고 |
|---|---|---|
| `props.assets` | 12,284 | 트랙 쌍 lookup table |
| `props.tracks` | 24,569 | video 12,284 + videoAudio 12,284 + watermark 1 |
| asset 당 트랙 | 2 (video + videoAudio) | sourceIn/sourceOut으로 시간 구간 표시 |

→ 클립 삭제 시 `word.assetIds`(재귀 truncatedWords 포함) 수집 → 다른 살아있는 클립이 같은 asset 참조 안 하면 → `props.assets` + 해당 `props.tracks` 정리.

### apply_script.py 확장
- `collect_word_asset_ids` (재귀) / `collect_clip_asset_ids` 추가
- 삭제된 클립의 orphan asset/track 자동 정리 (다른 클립에서 참조되면 보존)

### 5개 시나리오 fixture (out/scenarios/)

| 시나리오 | 변경 | apply 결과 | .vrew 크기 |
|---|---|---|---|
| **B** text-edit | `[1.2]` 본문에 ` [수정됨]` 추가 | TEXT CHANGED: 1 clip | 1.64 MB |
| **C** clip-delete | `[1.2]` 클립 통째 삭제 | 864→863 clips, orphan **10 assets / 20 tracks** 정리 | 1.63 MB |
| **D** clip-reorder | `[1.2] ↔ [1.3]` 위치 swap | 864 clips 유지, 순서만 변경 | 1.64 MB |
| **E** scene-merge | Scene 2 헤더+주석 삭제 | 7→6 scenes, **72 clips가 Scene 1로 SCENE-MOVED** | 1.64 MB |
| **F** scene-rename | Scene 1 이름에 ` (개편)` 추가 | SCENE-RENAMED: 1 scene | 1.64 MB |

**C 시나리오 매핑 검증**: `[1.2]` 클립의 9 words → 10 unique asset 참조 → 20 트랙 정리 (정확히 ×2 쌍). ✓

### 검증 시나리오 진행

| | 시나리오 | apply 통과 | GUI 검증 결과 |
|---|---|---|---|
| A | No-op round-trip | ✅ | ✅ 동일 |
| B | 텍스트 1개 교정 | ✅ | ✅ 자막 변경 보임 (`[수정됨]`) |
| C | 클립 삭제 (line drop) | ✅ | ✅ 클립 사라지고 시간 -3.43초 정확 shift |
| D | 클립 reorder | ✅ | ✅ 1.2↔1.3 순서 교환 정상 |
| E | 씬 합치기 (헤더 제거 → 직전 씬 흡수) | ✅ | ✅ 씬 7→6, 길이 6:47→10:13 흡수 정확 |
| F | 씬 이름 변경 | ✅ | ✅ "인터뷰 및 진행 안내 (개편)" 표시 |

### Open Issue
- `props.originalClips` (849개) 는 클립 삭제 시 정리 안 함 — undo/원본보존 용도로 추정.
  C 시나리오 GUI 검증에서 문제 없으면 그대로 두는 정책으로 확정.

### 🐛 발견된 버그 → 수정 (2026-05-11 15:55)

**증상**: B-text-edit.vrew를 Vrew에서 열어도 자막에 `[수정됨]`이 안 보임.

**원인**: Vrew GUI 자막은 **`captions`가 아니라 `words[].text`를 join**해서 표시. 원본 captions는 거의 비어있는 placeholder(`\n`만). 우리는 captions만 업데이트하고 words는 안 건드려서 GUI에서 변화 없음.

**수정**:
- `update_words_text()` 추가 — type==0 speech word들에 새 토큰 재분배
  - 토큰 수 == word 수: 1:1 매핑
  - 토큰 > word: 마지막 word에 남는 토큰들 join
  - 토큰 < word: 앞 word부터 채우고 나머지는 빈 문자열
- `update_captions()` 추가 — 원본 captions 길이/구조 유지하면서 첫 항목에만 새 텍스트
- `build_project_json`에서 텍스트 변경 시 두 함수 모두 호출

**재검증**: B-text-edit.vrew 재생성. 마지막 word에 `[수정됨]` 추가됨, captions 길이 2 유지. No-op round-trip 여전히 통과.

---

---

## Phase 4: 새 빈 클립 삽입 ✅ (완료)

**기간**: 2026-05-11 16:10–16:30 (KST)
**산출물**: `apply_script.py` 확장, [`out/scenarios/G-scene-markers.vrew`](./out/scenarios/G-scene-markers.vrew)

### Vrew의 word type semantics (원본 분석에서 확정)
| type | 의미 | 사용처 |
|---|---|---|
| 0 | speech (text 있음) | 발화 어절 |
| 1 | silence boundary | duration 0, blank clip 시작 |
| 2 | end-of-clip sentinel | 항상 마지막, assetIds=[] |
| 3 | pause with duration | duration > 0, 무음 구간 |

### `[NEW]` 마커 문법
```markdown
[NEW ∅ blank | id:auto]            ← duration 0, 시간 안 차지하는 마커
[NEW ⏸ 1.5s pause | id:auto]       ← duration 1.5초, 무음 공간
```

### apply 확장
- `id:auto`거나 anchor가 `NEW`로 시작 → `build_new_blank_clip()` 호출
- blank: words = `[{type:1, dur:0}, {type:2, dur:0, sentinel}]`
- pause: words = `[{type:3, dur:N}, {type:2, dur:0, sentinel}]`
- 새 clip/word id는 10자 랜덤 영숫자(_-) (원본 패턴)
- captions: 원본 blank와 동일한 placeholder 2개
- `dirty.blankDeleted = True` (1.1 blank 패턴 따름)
- 트랙·asset 신규 생성 안 함 (마커용은 미디어 불필요)

### 시나리오 G — 씬마다 마커 삽입
- 7개 씬 각 첫 클립 앞에 `[NEW ∅ blank | id:auto]` 삽입
- 결과: 864 → **871 clips** (+7)
- 새 clip 데이터 구조 검증: 깨끗한 sceneId/words/captions/dirty 매핑

### GUI 검증 결과 ✅
- ✅ 7개 씬 각 첫 클립이 "**빈 클립**" 라벨로 표시 (Vrew가 별도 카테고리로 인식)
- ✅ 영상 총 길이 39:43 유지 — 마커 클립이 시간 차지 안 함
- ✅ 트랙 없이 만든 빈 클립이 GUI 에러 없이 자연스럽게 렌더링
- ✅ 새 마커 클립과 원본 blank가 공존 (Scene 1: 빈 클립 → 영상편집 빈 → "일단은...")

### 결정 사항 / 발견
- 트랙·asset 없이 만든 빈 클립을 Vrew GUI가 **"빈 클립"이라는 별도 클립 타입**으로 자연스럽게 표시.
- "영상편집" 클립과 시각적으로 구분되어 씬 마커 용도에 이상적.
- `dirty.blankDeleted = True` + words `type=1/2` 패턴이 Vrew의 빈 클립 인식 시그널.

---

## 다음 액션 — Phase 5 (스킬화)

모든 핵심 편집 기능이 검증되었으므로 글로벌 스킬로 이관 가능:

1. `~/.openclaw/.agents/skills/vrew-script-edit/`로 코드 + 문서 이동
2. `SKILL.md` 작성:
   - frontmatter (name, description with trigger keywords)
   - 워크플로우: export → edit → apply
   - 마커 문법 cheatsheet (`[NEW ∅ blank]`, `⏸ Ns pause`, `id:auto`)
   - 다른 vrew-* 스킬과의 관계 (이 스킬 = 자연스러운 글 편집, 기존 스킬 = 기계적 패치)
3. 트리거 키워드: "vrew 글처럼 편집", "vrew script edit", "vrew round-trip", "씬 마커 추가" 등

---

## 작업 폴더 구조

```
_assets/interviews/vrew-script-edit/
├── PLANNING.md          # 설계
├── PROGRESS.md          # 이 문서
├── scripts/
│   ├── export_script.py
│   └── apply_script.py  # ← Phase 2
└── out/
    ├── jongphil.script.md
    └── jongphil.script.meta.json
```

---

## Phase 5: NEW 클립에 자막 텍스트 ✅ (완료)

**기간**: 2026-05-14
**산출물**: `apply_script.py` 패치 (라인 328~358 부근), SKILL.md, USAGE.md 업데이트

### 한 일

챕터 타이틀 카드 / 인서트 자막 요구로 NEW 클립 (빈/pause)에 자막 텍스트를 넣을 수 있게 확장.

**Syntax**:
```
[NEW ⏸ 10s pause | id:auto]
챕터 1. 인물 소개          ← 자막 텍스트 (이전엔 무시됨)
```

### 발견한 메커니즘

Vrew의 자막 표시 로직 (TRANSCRIPT 모드):
1. `words` 배열의 type=0 (speech) word들의 `text`를 기본 자막으로 사용
2. `captions` 필드가 따로 채워지고 `dirty.caption=True`면 captions 사용

**문제**: 기존 NEW 클립은 type=3 (silence) word만 있어서 type=0 텍스트 없음 → Vrew GUI에 [??]로 표시.

### 해결책 (apply_script.py)

NEW 클립이 본문 텍스트를 가지면:
1. `type=3` silence (시간 차지) 유지
2. **본문 텍스트를 공백 단위로 분할**해서 `type=0` text-only words 생성 (각 duration=0, assetIds=[])
3. sentinel(type=2) 앞에 삽입
4. `captions` 필드도 채움
5. `dirty.caption=True` 설정

```python
if cdata.get("text"):
    tokens = cdata["text"].split()
    if tokens:
        sentinel = new_clip["words"][-1]
        head = new_clip["words"][:-1]
        text_words = [
            {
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
            } for tok in tokens
        ]
        new_clip["words"] = head + text_words + [sentinel]
    new_clip["captions"] = update_captions(new_clip["captions"], cdata["text"])
    new_clip["dirty"]["caption"] = True
```

### 검증 결과 (interview-chigab-highlight.vrew)

| 시나리오 | 결과 |
|---|---|
| 5개 챕터에 10초 pause + 한글 자막 | ✅ Vrew GUI 자막 영역 정상 표시 |
| type=3 silence + type=0 text words 공존 | ✅ Vrew가 정상 처리 |
| 한글 자막 단어 단위 분할 ("Hook + 인물 소개" → ["Hook", "+", "인물", "소개"]) | ✅ |

### Use cases

- 챕터 타이틀 카드 (5분 영상에 챕터 구분)
- 섹션 인서트 자막
- 마커 + 자막 (편집자용 메모성)
- 인터뷰 영상의 "Q: ..." 같은 텍스트 카드



## Phase 6 — 빠진 클립 복원 (originalClips → visible promotion)

### 발견된 사실

하이라이트본 .vrew의 `props.originalClips`에 **원본 풀버전의 모든 클립(이 예시에서는 849개)**이 그대로 보존되어 있다. Vrew GUI에서 "이 클립 빼"를 해도 transcript.clips에서만 제거될 뿐, props.originalClips에는 그대로 남아있다.

→ 1차 편집 후 "빠진 클립 다시 살리고 싶다" 가 생기면 원본 풀버전 .vrew를 안 만져도 highlight 안에서 끝낼 수 있다.

### 함정: 단순 inject는 영상이 안 나옴

처음 시도: originalClips 객체를 그대로 transcript.clips에 deepcopy + insert.
결과: **클립은 생기지만 영상은 black, 자막·텍스트만 표시.**

원인: word.assetIds가 가리키는 asset/track이 "hidden pool"에 있는 트랙임. Vrew GUI는 visible timeline의 word.assetIds에 등록된 트랙만 렌더링하는데, 그 트랙들은 invisible track으로 분류된 상태.

### 역추적: 동일 clip(`l2tgaYeT0Y`)의 originalClips버전 vs transcript.clips버전 비교

```
originalClips[703] (buried)         transcript.clips[..] (visible)
─────────────────────────────────  ─────────────────────────────────
word[0].assetIds                    word[0].assetIds
  = [a4e8c984-...]                    = [3298a430-...]   ← 다른 UUID
  
assets[a4e8c984-...]                assets[3298a430-...]
  trackIds: [Q0OtzBkYic,              trackIds: [YFX8M_1qG3,
             zDPTaqwFu4]                          jcOn3F_lxM]   ← 다른 track id

tracks[Q0OtzBkYic]                  tracks[YFX8M_1qG3]
  type=video                          type=video
  mediaId=0d063282...                 mediaId=0d063282...      ← 동일 mediaId
  sourceIn=2339.32                    sourceIn=2339.32         ← 동일 sourceIn
  sourceOut=2339.76                   sourceOut=2339.76        ← 동일 sourceOut
```

즉 Vrew는 visible promotion 시:
1. 각 word마다 **새 assetId UUID 발급**
2. 각 asset마다 **새 trackId 쌍(video + videoAudio) 발급**
3. 새 track은 원본 track의 mediaId/sourceIn/sourceOut를 **그대로 복사** (같은 영상 같은 구간 가리킴)
4. word.assetIds를 새 assetId로 교체
5. clip.assetIds는 빈 배열 `[]`로 유지

### 구현: scripts/restore_clip.py

위 로직을 그대로 코드로:
```python
for w in new_clip["words"]:
    for old_aid in w.get("assetIds", []):
        old_asset = assets[old_aid]
        new_track_ids = []
        for old_tid in old_asset["trackIds"]:
            new_tid = gen_track_id()           # 10자 nanoid
            tracks[new_tid] = deepcopy(tracks[old_tid])
            tracks[new_tid]["trackId"] = new_tid
            new_track_ids.append(new_tid)
        new_aid = str(uuid.uuid4())
        assets[new_aid] = {"trackIds": new_track_ids, "role": "main"}
        w["assetIds"] = [new_aid]  # replace
visible_clips.insert(pos_after_anchor, new_clip)
```

### 검증 (interview-jongphil-highlight-with-titles.vrew)

| 측정 | before | after | delta |
|---|---|---|---|
| transcript.clips | 75 | 76 | +1 |
| props.tracks | 12501 | 12517 | +16 (8 words × 2 tracks) |
| props.assets | 6250 | 6258 | +8 (8 words × 1 asset) |

GUI 검증: ✅ 사용자가 Vrew에서 열어서 영상·자막·오디오 모두 정상 재생 확인.

### CLI

```bash
# 단일 클립
python scripts/restore_clip.py INPUT.vrew --restore CLIP_ID:AFTER_CLIP_ID --out OUT.vrew

# 다중 클립 (순차 inject)
python scripts/restore_clip.py INPUT.vrew \
  --restore aaa:anchor1 \
  --restore bbb:anchor2 \
  --out OUT.vrew
```

### 향후 가능한 확장

- script.md 문법 통합: `[RESTORE id:DpIGj9g_Di after:l2tgaYeT0Y]` 같은 마커를 export/apply 사이클에 통합하면 자연어 편집 안에서 복원 가능.
- buried 클립 검색 헬퍼: `scripts/find_buried.py CLIP.vrew --grep "찾는단어"` — originalClips 안에서 텍스트 검색.
- 다중 inject 시 anchor가 같은 위치를 가리킬 때 순서 보장: 현재 구현은 순차 insert이므로 의도된 순서대로 인자 전달 필요.


## Phase 7 — 자율 buried 복원 (트리거 발동)

### 동기

Phase 6에서 단일 클립 명시적 복원은 검증됐지만, 사용자가 "이 영상 좀 더 풍부하게" 류 요청을 했을 때 에이전트가 직접 buried catalog를 훑고 적절한 후보·위치를 정해 batch inject할 수 있어야 함.

### 디자인 결정

- **일반 vrew-script-edit 호출에서는 발동 안 함.** 명시적 트리거 패턴 매칭 시에만 동작 (사용자가 의도하지 않은 부수효과 방지).
- 트리거 자연어 패턴은 SKILL.md에 명문화 — 예: "보강", "풍부", "살려", "채워", "더 길게".
- inject 후 GUI 검토 가능하도록 한 번에 5~15개만.
- 원본 .vrew 절대 덮어쓰지 않음.

### 도구: scripts/list_buried.py

`originalClips`에서 `transcript.clips`에 없는 클립들을 추출해 LLM-friendly catalog로:

```
## sceneId `oM79yAZppL` — 6주, 자신감이 터지기까지  (buried: 112 | visible-in-scene: 26)

- `[TIPrQs59mw]` (35:20.51 +3.58s)  after `iKmixEbl09` — "돌아서 보면 지금 현재 에이전트 시대가 온 것 같거든요…"
    > 수업 그리고 이제 수강수는 마지막 세금인데
- `[cJ66Q0-vE7]` (35:24.09 +3.11s)  after `iKmixEbl09` — "돌아서 보면 지금 현재 에이전트 시대가 온 것 같거든요…"
    > 수업 후생님은 전체적으로 어떠세요?
...
```

각 항목:
- buried clip id
- 원본 영상 시간 범위 (mm:ss start + duration)
- 시간상 인접한 visible anchor clip id + 짧은 텍스트 미리보기
- buried 본문 (최대 200자)
- 씬별 그룹핑 + visible-in-scene 카운트로 LLM이 "이 씬은 너무 짧다" 같은 판단 가능

### 자율 복원 워크플로 (LLM 작업)

1. `list_buried.py` 호출 → buried.md
2. highlight script.md + buried.md 같이 읽기
3. 사용자 의도에 따라 후보 선정 원칙 적용:
   - 시간 인접성 (anchor와 같은 sceneId, 시간상 인접)
   - 의미 연결 (anchor 끝 ↔ buried 시작이 자연스러움)
   - 중복 회피 (이미 visible에 비슷한 표현 있으면 skip)
   - 노이즈 필터 (filler-only 클립 회피)
   - 길이 균형 (한 anchor 뒤에 너무 많이 X)
4. `restore_clip.py` batch 호출
5. 변경 요약 전달

### 검증: interview-jongphil-highlight-with-titles.vrew

| 측정 | 값 |
|---|---|
| visible clips | 75 |
| originalClips | 849 |
| buried clips | 791 |
| 씬별 buried | scene1=124, scene2=68, scene3=141, scene4=112, scene5=73 + ghost scenes 273 |
| buried.md 크기 | 135.2 KB |

흥미로운 패턴: 한 anchor (`iKmixEbl09`) 뒤에 35:20~36:00 구간의 buried 11개가 줄지어 있음 — 사용자가 highlight 만들 때 통째로 잘라낸 구간. 이런 구간은 "Scene 4의 자신감 변화 파트 더 풍부하게" 같은 요청에 좋은 후보 풀.

### 향후 가능한 확장

- 가중치 기반 자동 후보 선정 (`scripts/auto_restore.py`): 사용자 의도(원하는 추가 길이, 씬 한정 등) 받아 LLM 없이도 1차 후보 풀 추출.
- 같은 anchor 뒤 buried 시퀀스를 cluster로 표시 (LLM이 "이 cluster는 통째로 살릴지 일부만 살릴지" 판단하기 쉽게).
- 노이즈 필터링: word count, duration, filler-ratio 기반 자동 점수.
