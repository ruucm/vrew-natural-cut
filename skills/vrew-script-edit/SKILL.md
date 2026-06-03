---
name: vrew-script-edit
description: Vrew 프로젝트(.vrew)를 블로그 글처럼 자연스럽게 편집한다. raw project.json(10MB+)을 직접 다루는 대신 LLM·사람 친화적인 script.md view로 export → 자유 편집 → patch back to .vrew. 텍스트 교정, 클립 삭제, 클립 재배치, 씬 합치기, 씬 이름 변경, 씬 마커용 빈 클립 삽입까지 round-trip 보장. "vrew 글처럼 편집", "vrew 자연어 편집", "vrew 텍스트 정리", "vrew 클립 삭제", "씬 마커 추가", "vrew script edit" 등의 요청에 사용. vrew-stt-fixer(정규식 텍스트 교정)·vrew-clip-editor(점프컷)와 달리 LLM이 전체 흐름을 읽으면서 글처럼 다듬는 use case에 특화.
---

# Vrew Script Edit — .vrew를 블로그 글처럼 편집

## 언제 이 스킬을 쓰나

- 사용자가 .vrew 파일에 대해 **자연어로 편집 요청**을 보낼 때:
  - "이 인터뷰에서 인사말 부분 빼줘"
  - "씬 4랑 5 순서 바꿔줘"
  - "각 씬 앞에 빈 클립 마커 넣어줘"
  - "STT 잘못된 단어들 정리해줘"
  - "씬 이름들 더 자연스럽게 다시 지어줘"
- LLM이 **전체 대본 흐름을 읽고** 판단해서 편집해야 할 때
- 기존 vrew-* 스킬(정규식 기반 패치)로는 부족하고 LLM의 맥락 이해가 필요한 작업

**쓰지 말아야 할 때**:
- 정규식·일괄 치환으로 충분한 텍스트 교정 → `vrew-stt-fixer`
- 정형화된 간투사 제거·노이즈 정리 → `vrew-clip-editor`
- 대규모 바이럴 컷 계획 → `vrew-viral-planner` + `vrew-editorial-cut`

## 3-Layer 워크플로우

```
┌─────────────────────────────────────────────────────────────┐
│  [1] EXPORT                                                 │
│  .vrew (10MB+)  →  script.md (~수백 KB) + script.meta.json  │
│  scripts/export_script.py                                   │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  [2] EDIT (← LLM이 일하는 layer)                            │
│  script.md를 일반 마크다운처럼 편집                         │
│  - 텍스트 수정, 줄 삭제, 줄 이동, 씬 헤더 변경              │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  [3] APPLY                                                  │
│  edited script.md + meta.json → patched .vrew               │
│  scripts/apply_script.py                                    │
└─────────────────────────────────────────────────────────────┘
```

## 파일 배치 규칙

각 `.vrew` 프로젝트마다 **`<stem>-workspace/` 폴더 하나에 모든 산출물을 모은다 — 원본 .vrew와 같은 stem의 영상 파일(.mov/.mp4/...)도 자동으로 안으로 옮긴다.**

```
some/path/
└── interview-jongphil-workspace/      ← 프로젝트 루트 (export가 자동 생성/이동)
    ├── interview-jongphil.vrew        ← 원본 .vrew (export 시 자동 이동)
    ├── interview-jongphil.mov         ← 원본 녹화 (같은 stem이면 자동 이동)
    ├── interview-jongphil.mp4         ← Vrew GUI 렌더 영상 (같은 stem이면 자동 이동)
    ├── script.md                      ← LLM·사람 편집용 view
    ├── script.meta.json               ← 무손실 sidecar (수 MB, .gitignore 권장)
    └── interview-jongphil-edited.vrew ← apply 결과 (LLM이 명명)
```

**자동 이동 동작**: `export_script.py`가 .vrew를 받으면, 부모 폴더가 이미 `<stem>-workspace`면 그 자리에 산출물을 만든다. 아니라면 `<stem>-workspace/`를 만들고 **.vrew + 같은 stem의 영상 파일**(.mov/.mp4/.mkv/.webm/.avi/.m4v/.mpg/.mpeg)을 모두 그 안으로 옮긴 뒤 export. 같은 이름의 파일이 이미 workspace 안에 있으면 안전을 위해 에러로 멈춘다.

## CLI

### Export

기본 호출 — `<stem>-workspace/` 자동 생성 + .vrew·영상 자동 이동:
```bash
python scripts/export_script.py /path/to/interview-jongphil.vrew
# MOVE  interview-jongphil.vrew -> interview-jongphil-workspace/interview-jongphil.vrew
# MOVE  interview-jongphil.mov  -> interview-jongphil-workspace/interview-jongphil.mov
# MOVE  interview-jongphil.mp4  -> interview-jongphil-workspace/interview-jongphil.mp4
# → /path/to/interview-jongphil-workspace/script.md
# → /path/to/interview-jongphil-workspace/script.meta.json
```

이미 workspace 안에 있는 경로를 줘도 됨 (재export 용도):
```bash
python scripts/export_script.py /path/to/interview-jongphil-workspace/interview-jongphil.vrew
# → 같은 워크스페이스에 script.md / script.meta.json 갱신
```

명시적 경로:
```bash
python scripts/export_script.py <input.vrew> \
  --out-script <out.script.md> \
  --out-meta <out.script.meta.json>
```

### Apply

```bash
python scripts/apply_script.py \
  /path/to/interview-jongphil-workspace/script.md \
  /path/to/interview-jongphil-workspace/script.meta.json \
  --original /path/to/interview-jongphil-workspace/interview-jongphil.vrew \
  --out /path/to/interview-jongphil-workspace/interview-jongphil-edited.vrew \
  [--verify]   # 원본과 deep-diff 검증 (no-op 변경일 때 사용)
```

## script.md 문법 cheatsheet

### 클립 헤더 (anchor)
```
[1.2 | 00:00 +3.43s | id:o6kH5u8l8E]      ← 일반 speech 클립
일단은 도와주셔서 아주 감사드릴게요.       ← 본문 (다음 빈 줄까지)

[1.3 ⏸ 1.2s pause | id:5pbDOn-TWy]        ← 무음 1.2초
[1.1 ∅ blank | id:jFNKN6zsW9]              ← 빈 클립 (duration 0)
```

### 씬 헤더
```
# Scene 2: 부트캠프 선택 계기와 오프라인 선호 이유
<!-- sid:sOf_QO9H_H | 06:47–10:13 | 72 clips -->
```

### 신규 클립 마커 (Phase 4)
```
[NEW ∅ blank | id:auto]                    ← 새 빈 클립 (Vrew GUI "빈 클립"으로 표시)
[NEW ⏸ 1.5s pause | id:auto]              ← 새 1.5초 무음 클립
```

### 신규 클립에 자막 텍스트 (Phase 5 — 챕터 카드 / 타이틀 카드)

NEW 클립 헤더 다음 줄에 본문 텍스트를 적으면 **Vrew GUI에 자막으로 표시**된다. 챕터 타이틀 카드, 섹션 구분, 인서트 텍스트 등에 사용.

```
[NEW ⏸ 10s pause | id:auto]
챕터 1. 인물 소개                          ← 이 텍스트가 자막으로 표시됨

[NEW ⏸ 5s pause | id:auto]
다음 챕터로 이어집니다
```

**동작 메커니즘** (apply 단계 자동 처리):
- `type=3` silence word (시간 차지) + `type=0` text words (단어 단위 분할, 자막용) + `type=2` sentinel
- `captions` 필드에 텍스트 + `dirty.caption=True` 설정 → Vrew가 자막 영역에 표시

**Vrew GUI에서**:
- "빈 클립 X.XX초"로 표시되고 자막 영역에 입력한 텍스트가 그대로 노출
- 자막 스타일(폰트·크기·색상)은 Vrew GUI에서 추가 조정 가능

## 🚨 절대 규칙 — 기존 클립의 자막 텍스트는 절대 다듬지 말 것

**LLM이 사용자 요청 없이 "자연스럽게" 또는 "쇼츠용 임팩트로" 기존 자막을 재작성하면 영상 싱크가 깨진다.**

### 왜 깨지는가

각 클립의 `words[]` 배열은 원본 오디오에 **물리적으로 묶인 word 타이밍**을 가진다 (type=0 speech, type=3 silence, ...). `apply_script.py`가 텍스트 변경을 감지하면 `update_words_text()`가 **새 토큰을 기존 type=0 word 자리에 재분배**하는데:

- 새 토큰 수 ≠ 원본 type=0 word 수 → 토큰이 빈 슬롯이나 늦은 슬롯에 배치되어 시간 틀어짐
- 특히 **긴 클립**(silence가 섞인 데모·인서트)은 type=0 word가 클립 앞·중·끝에 흩어져 있어서, 자막을 더 길게 쓰면 토큰이 클립 끝쪽까지 흩뿌려짐
- Vrew GUI가 이 비정상 구조를 감지해 클립을 자동 분할 → 자막이 영상과 어긋남

### 실제 사고 사례 (2026-05-21)

48초짜리 데모 클립(speech 5초 + silence 43초)의 자막을 9 토큰 → 16 토큰으로 재작성했더니, 토큰이 0~2초·5초·47초 부근까지 흩어졌고, Vrew GUI가 클립을 3개로 분할해서 자막·영상이 완전히 어긋났음.

### 안전 규칙

1. ✅ **기존 클립 자막은 한 글자도 다듬지 말 것.** 사용자가 명시적으로 "이 클립 자막 고쳐줘"라고 지목한 경우에만 수정.
2. ✅ 사용자가 "쇼츠로 편집"·"임팩트 있게"·"한국어로 번역" 같은 요청을 해도, **자막 재작성은 묻지 말고 클립 삭제·재배치만 사용**.
3. ✅ 더 punchy한 자막이 필요하면 → **NEW 클립**(`[NEW ⏸ Xs pause | id:auto]`)을 삽입하고 거기에 새 자막 텍스트 작성. 기존 클립은 건드리지 않음.
4. ⚠️ 기존 자막을 굳이 수정해야 한다면: **원본 type=0 word 수 이하로만**, 그리고 짧은 클립(5초 이내, silence 없음)에 한해.

## 편집 가능한 작업

| 작업 | 방법 | 안전도 |
|---|---|---|
| 클립 삭제 | 헤더+본문 줄 통째로 제거 (연결된 video/audio 트랙 자동 정리) | ✅ 안전 |
| 클립 reorder | 블록 위치 swap | ✅ 안전 |
| 씬 이름 변경 | `# Scene N:` 다음 텍스트 수정 | ✅ 안전 |
| 씬 합치기 | 씬 헤더+메타 주석 삭제 → 직전 씬에 자동 흡수 | ✅ 안전 |
| 새 빈 클립 삽입 | `[NEW ∅ blank \| id:auto]` 줄 추가 | ✅ 안전 |
| 새 pause 클립 삽입 | `[NEW ⏸ N.Ns pause \| id:auto]` 줄 추가 | ✅ 안전 |
| 새 클립에 자막 추가 (Phase 5) | NEW 클립 헤더 다음 줄에 자막 텍스트 입력 | ✅ 안전 |
| 챕터 타이틀 카드 | `[NEW ⏸ 10s pause \| id:auto]` + 자막 텍스트 (예: "Chapter 1") | ✅ 안전 |
| **기존 클립 자막 수정** | 클립 본문 줄 수정 | 🚨 **위험 — 위 절대 규칙 참조** |
| 인터뷰어 질문 한 줄 합치기 (I 패턴) | 첫 클립에 통합 텍스트 + "Q. " 접두사, 후속 클립 본문 줄 비움 → 자동 pause 변환 | ⚠️ 짧은 클립에 한해 |
| **빠진 클립 복원 (Phase 6)** | `scripts/restore_clip.py` — `props.originalClips`에 보존된 buried 클립을 visible timeline에 다시 끌어올림 | ✅ 안전 |

## 빠진 클립 복원 (Phase 6)

하이라이트본 .vrew의 `props.originalClips`에는 원본 풀버전의 모든 클립이 **boilerplate로 그대로 보존**되어 있다 (Vrew GUI에서 "이 클립 빼"를 해도 데이터는 안 지워지고 transcript.clips에서만 제거). 그래서 빠진 클립을 다시 살리고 싶을 때 원본 .vrew를 안 만져도 되고 highlight 안에서 끝낼 수 있다.

단, 단순히 originalClips 클립 객체를 transcript.clips로 옮기기만 하면 **영상이 안 나오고 자막만 표시**된다. word.assetIds가 가리키는 트랙이 "hidden pool"에 있어서 visible 타임라인에 렌더링이 안 되기 때문. 그래서 visible로 promote할 때 Vrew가 내부적으로 하는 작업을 모방해야 한다:

1. 클립 객체를 originalClips → transcript.clips로 deepcopy 이동
2. **word마다 새 asset entry + 새 video/videoAudio track 쌍**을 발급 (mediaId·sourceIn·sourceOut은 원본 트랙에서 복사)
3. word.assetIds를 새 assetId로 교체
4. anchor clip과 sceneId 정합성 확인 후 insert

### CLI

```bash
# 단일 클립 복원
python scripts/restore_clip.py INPUT.vrew \
  --restore CLIP_ID:AFTER_CLIP_ID \
  --out OUT.vrew

# 여러 클립 한 번에 (순차 inject)
python scripts/restore_clip.py INPUT.vrew \
  --restore aaa:anchor1 \
  --restore bbb:anchor2 \
  --restore ccc:anchor3 \
  --out OUT.vrew
```

각 `--restore`는 `CLIP_ID:AFTER_CLIP_ID`:
- `CLIP_ID` — 살리려는 buried 클립의 id (props.originalClips에서 검색)
- `AFTER_CLIP_ID` — 어떤 visible 클립 다음에 inject할지 (anchor)

`--out` 미지정 시 `<input>-restored.vrew` 로 출력.

### 빠진 클립 찾는 법

```bash
# 1) highlight .vrew와 원본 풀버전 .vrew를 둘 다 export
python scripts/export_script.py highlight.vrew      # → script.md
python scripts/export_script.py original-full.vrew  # → 원본 script.md

# 2) 사용자가 원본 script.md 안에서 살리고 싶은 클립 텍스트 찾기 → clip id 메모
# 3) highlight script.md에서 어디에 넣을지 anchor clip id 결정
# 4) restore_clip.py로 inject
```

또는 사용자가 Vrew GUI 캡쳐로 "이 클립 살려줘"라고 보여주면, highlight의 `props.originalClips`에서 그 텍스트 검색 → clip id 추출.

## 자율 buried 복원 (Phase 7) — 트리거 패턴 기반

**🚨 중요: 일반적인 vrew-script-edit 호출에서는 이 동작을 발동하지 말 것.** 아래 트리거 자연어 패턴이 매칭될 때만 자율 복원 모드로 진입한다. 평상시에는 사용자가 명시한 편집만 수행 (Phase 1~5).

### 트리거 자연어 패턴

다음 류의 요청을 받았을 때만 자율 복원 모드:

- "빠진 내용 보강해줘", "빠진 부분 살려줘"
- "이 영상 좀 더 풍부하게 / 길게 만들어줘"
- "내용이 좀 부족해, 더 채워줘"
- "버려진 클립들 중에 살릴 만한 거 알아서 넣어줘"
- "원본에서 가져올 만한 거 찾아서 넣어줘"
- "[특정 씬·주제]에 답변 더 보강해줘" (씬 단위 자율 복원)
- "자신감 변화 파트 더 디테일하게" (의미 단위)

매칭이 애매하면 사용자에게 한 줄 확인: "buried 클립 자율 복원 모드로 가도 될까요?"

### 워크플로

```
1. buried catalog 생성
   python scripts/list_buried.py INPUT.vrew
   → <input>-workspace/buried.md  (모든 buried clip의 text·시간·anchor·sceneId)

2. LLM이 두 view 같이 읽고 판단
   - 현재 highlight script.md (전체 흐름 + 클립 ID)
   - buried.md (살릴 수 있는 후보 풀)
   - 사용자 의도 (전체 보강 vs 특정 씬 vs 특정 주제)

3. 후보 선정 원칙
   - 시간 인접성: anchor와 같은 sceneId, 시간상 인접한 buried 우선
   - 의미 연결: anchor 클립의 끝 ↔ buried 클립의 시작이 자연스러운지
   - 중복 회피: 이미 visible에 비슷한 표현이 있으면 skip
   - 노이즈 필터: 짧은 filler ("네", "아", "음" 만 있는 클립) 회피
   - 길이 균형: 한 anchor 뒤에 buried를 줄줄이 넣지 말 것 (1~2개)
   - 같은 anchor를 가리키는 buried 시퀀스(예: 35:20~36:00 같은 잘라낸 구간)는
     문맥 살펴서 연속 inject 가능. 단 너무 길게 늘이지 말 것.

4. batch inject
   python scripts/restore_clip.py INPUT.vrew \
     --restore aaa:anchor1 \
     --restore bbb:anchor2 \
     ... \
     --out OUT.vrew

5. 사용자에게 변경 요약 전달
   - 추가된 클립 개수 / 늘어난 길이
   - 어느 씬에 어떤 내용 추가했는지 짧게
   - GUI에서 검토 부탁
```

### 자율 모드 안전 가이드

- **원본 .vrew는 절대 덮어쓰지 않는다.** 항상 새 파일명 (`<input>-restored.vrew` 같은).
- **한 번에 너무 많이 inject하지 않는다.** 5~15개 정도가 GUI 검토하기 좋음. 사용자가 "더 많이"라고 하면 batch 또 돌리기.
- **buried catalog의 anchor 추천은 시간 기반**이라, 의미상 더 좋은 위치가 있으면 anchor를 다른 visible clip ID로 바꿔도 됨 (anchor 필드는 hint일 뿐).
- **inject 전 사용자에게 후보 리스트만 먼저 보여줄지** 사용자 의도 보고 판단 — "알아서 넣어줘"면 바로 실행, "후보 보여줘"면 dry-run.

## 금지 / 주의

- **🚨 기존 클립 자막 재작성 금지** — "쇼츠 임팩트", "더 자연스럽게", "한국어 번역" 같은 이유로 LLM이 자발적으로 자막을 다듬으면 word 타이밍 재분배로 영상 싱크가 깨진다. 위 "절대 규칙" 섹션 참조.
- **clip id (`id:XXX`)는 anchor**. 절대 임의로 바꾸거나 새로 만들지 마세요. 새 클립은 `id:auto`만 허용.
- `script.meta.json`은 직접 수정 금지 — apply가 무손실 round-trip을 위해 참조하는 sidecar.
- 씬 헤더 바로 다음 줄의 `<!-- sid:XXX ... -->` 주석은 보존 (씬 매칭에 사용).
- 클립 본문에 빈 줄을 두면 클립 끝으로 인식됨 (단락 break 용도로 빈 줄 사용 금지).

## LLM 작업 가이드 (이 스킬 호출 시)

### 1. 사용자에게 확인할 정보
- 입력 .vrew 파일 경로
- 출력 .vrew 파일명 (기본: `<input>-edited.vrew`)
- 편집 의도 (어떤 종류의 변경인지)

### 1.5 ⚠️ 절대 규칙 재확인
**기존 클립 자막을 다듬지 말 것.** 사용자가 "쇼츠로 편집해줘"·"임팩트 있게"라고 해도 자막 텍스트는 그대로 두고 **클립 삭제·재배치만** 사용. 자막 변경이 필요하면 NEW 클립 삽입. (위 "절대 규칙" 섹션 참조)

### 2. 작업 순서

```bash
# 첫 호출: 원본 .vrew가 부모 폴더에 있는 상태
INPUT=/path/to/interview-jongphil.vrew
WS=/path/to/interview-jongphil-workspace

# 1) export — workspace 폴더 생성 + .vrew·영상 자동 이동 + script.md / meta.json 생성
python scripts/export_script.py "$INPUT"
# 이 시점부터 원본 .vrew와 같은 stem의 .mov/.mp4도 $WS 안으로 옮겨졌음
INPUT="$WS/interview-jongphil.vrew"

# 2) LLM이 $WS/script.md 를 읽고 편집 (Edit tool 사용)
#    - 사용자 요청에 따라 클립 텍스트 수정 / 줄 삭제 / 순서 변경 / 씬 이름 변경 등

# 3) apply — 결과 .vrew도 같은 workspace 안에
python scripts/apply_script.py \
  "$WS/script.md" "$WS/script.meta.json" \
  --original "$INPUT" \
  --out "$WS/interview-jongphil-edited.vrew"

# 4) 사용자에게 검증 요청 (Vrew GUI에서 열어서 확인)
#    이후 렌더한 .mp4를 추가로 만들면 같은 stem이라 export 재호출 시 자동 이동됨
```

### 3. 큰 파일 다루기 팁
- script.md가 수백 KB 넘어가면 한 번에 다 보지 말고 씬별로 chunk 처리
- `grep -n "^# Scene"` 으로 씬 시작 라인 번호 파악 → Read 도구로 부분만 읽기
- 사용자의 편집 의도가 특정 씬에 한정되면 그 씬 부분만 편집

### 4. 편집 후 확인 사항
- apply 출력에서 `TEXT CHANGED`, `DELETED`, `NEW CLIPS`, `SCENE-MOVED`, `SCENE-RENAMED` 카운트가 의도와 일치하는지
- 의도와 다르면 script.md 다시 점검 후 apply

## 검증된 동작 (Phase 1~5)

| 시나리오 | round-trip | GUI 검증 |
|---|---|---|
| No-op (변경 없음) | ✅ byte-identical project.json | ✅ |
| 텍스트 교정 | ✅ words + captions 동시 업데이트 | ✅ |
| 클립 삭제 | ✅ orphan asset/track 자동 정리 | ✅ |
| 클립 reorder | ✅ | ✅ |
| 씬 합치기 | ✅ 헤더 제거 → 직전 씬 흡수 | ✅ |
| 씬 이름 변경 | ✅ | ✅ |
| 빈 클립 삽입 | ✅ Vrew가 "빈 클립" 카테고리로 인식 | ✅ |
| **NEW 클립에 자막 추가** (Phase 5) | ✅ type=0 text words + captions 동시 처리 | ✅ Vrew 자막 영역에 표시 |
| **챕터 타이틀 카드** (Phase 5) | ✅ 10s pause + 자막 텍스트로 챕터 구분 가능 | ✅ |
| **빠진 클립 복원** (Phase 6) | ✅ originalClips→transcript.clips promote, word별 새 asset+track 발급 | ✅ 영상·자막·오디오 정상 재생 |
| **자율 buried 복원** (Phase 7) | ✅ list_buried.py가 791개 buried를 anchor·sceneId·text로 카탈로그화 | (LLM 판단 품질은 사용 중 calibrate) |

## 다른 vrew-* 스킬과의 관계

| 스킬 | 동작 레이어 | 주된 use case |
|---|---|---|
| `vrew-stt-fixer` | words[].text 정규식 패치 | 기술용어 영문화, 씬 병합 같은 일괄 처리 |
| `vrew-clip-editor` | words 엔트리 삭제 | 간투사·노이즈 정형 제거 (점프컷) |
| `vrew-whisperx-aligner` | word timing 재정렬 | STT 타임스탬프 정밀 보정 |
| `vrew-viral-planner` + `editorial-cut` | plan.json 생성 + 적용 | 대규모 바이럴 컷 전략 |
| `vrew-script-eval` | 통독 + 평가 | 편집 결과 검증 |
| **`vrew-script-edit` (이 스킬)** | **블로그 글 view round-trip** | **LLM이 흐름 읽고 자연어로 자유 편집** |

이 스킬은 위 스킬들의 *대체*가 아니라 **보완**: LLM의 맥락 이해가 필요한 부드러운 편집 작업에 쓰고, 정형화된 일괄 처리는 기존 스킬에 위임.

## 참고

- **사용자가 어떻게 부탁하면 되는지 자연어 명령 카탈로그**: [USAGE.md](./USAGE.md)
- 설계 배경: [PLANNING.md](./PLANNING.md)
- 검증 진행 기록: [PROGRESS.md](./PROGRESS.md)
- 검증 시나리오 생성 스크립트: [scripts/make_scenarios.py](./scripts/make_scenarios.py) — 새 .vrew에서 동작 검증할 때 활용
