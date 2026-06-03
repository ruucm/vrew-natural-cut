# vrew-script-edit — 사용법

> .vrew를 블로그 글 편집하듯 LLM에게 자연어로 시킬 때 어떤 식으로 말하면 되는지 카탈로그.
> 실제 동작 원리는 [SKILL.md](./SKILL.md), 설계 배경은 [PLANNING.md](./PLANNING.md).

## 1. 가장 단순한 호출

```
"interview-jongphil.vrew 글처럼 편집해줘"
"이 vrew 파일 script.md로 한번 뽑아줘"
"interview-jongphil.vrew 작업폴더 만들어"
```

→ 자동으로 `interview-jongphil-workspace/` 폴더 생성하고 `script.md` + `script.meta.json` export. 사용자가 이 시점에 script.md 한번 열어보고 추가 지시 가능.

## 2. 자연어 명령 카탈로그

### 텍스트 교정 (B 패턴)

```
"interview-jongphil 씬 1에서 STT 잘못된 단어들 자연스럽게 다듬어줘"
"이름·고유명사 영문 표기로 통일해줘"
"문장 끝마다 마침표 빠진 거 채워줘"
"3:42쯤 '비전' 잘못 인식된 곳 '버전'으로 바꿔줘"
```
→ 해당 클립 본문만 수정. words + captions 동시 업데이트되어 Vrew GUI 자막에도 반영됨.

### 클립 삭제 (C 패턴)

```
"인사말 부분 (씬 1 앞쪽 30초) 빼줘"
"중복되는 클립들 정리해줘"
"[1.5] ~ [1.9] 클립 삭제"
"AI 자격증 튜터 시연 씬에서 '음...' 같은 간투사 클립 다 빼줘"
```
→ clip 줄 삭제 + 연결된 video/videoAudio 트랙 자동 정리. 영상 길이 그만큼 줄어듦.

### 클립 순서 변경 (D 패턴)

```
"[1.10]과 [1.11] 순서 바꿔줘"
"씬 4의 마지막 클립을 첫 번째로 옮겨줘"
"이 대답 클립을 질문 클립 앞으로"
```
→ transcript.clips 배열 순서만 변경. 트랙은 그대로.

### 씬 이름 변경 (F 패턴)

```
"씬 이름 더 자연스럽게 다시 지어줘"
"씬 4를 'AI 자격증 튜터 데모'로 줄여줘"
"모든 씬 이름 영어로 바꿔줘"
```
→ `transcript.sceneNames` 업데이트.

### 씬 합치기 (E 패턴)

```
"씬 2랑 3 합쳐줘"
"AI 앱 시연 부분 (씬 4 + 씬 5) 하나로 묶어줘"
```
→ 두 번째 씬 헤더 + 메타 주석 삭제 → 클립들이 직전 씬에 흡수.

### 씬 마커용 빈 클립 삽입 (G 패턴)

```
"각 씬 앞에 빈 클립 마커 넣어줘"
"씬 3 앞에 1.5초 무음 공간 추가"
"모든 씬 시작에 ⏸ 마커 깔끔하게 정리"
```
→ `[NEW ∅ blank | id:auto]` (시간 0초) 또는 `[NEW ⏸ 1.5s pause | id:auto]` (무음 공간) 삽입. Vrew GUI에서 "빈 클립"으로 별도 표시됨.

### 챕터 타이틀 카드 / 인서트 자막 (H 패턴, Phase 5)

```
"각 씬 앞에 10초 빈 클립 + 씬 제목 자막 넣어줘"
"챕터 시작마다 챕터 타이틀 카드 만들어줘"
"씬 2 앞에 'Chapter 2. 결정의 순간' 자막 카드 5초 넣어줘"
"각 챕터 전환에 빈 영상 3초 + 자막"
```
→ NEW 클립 헤더 다음 줄에 자막 텍스트를 적으면 Vrew GUI 자막 영역에 표시됨:
```
[NEW ⏸ 10s pause | id:auto]
챕터 1. 인물 소개
```
**메커니즘**: type=3 silence(시간 차지) + type=0 text words(자막) + captions 필드 + dirty.caption=True 자동 설정. Vrew가 자막으로 인식하고 표시.

### 인터뷰어 질문 한 줄 정리 + "Q. " 접두사 (I 패턴, 인터뷰 영상 표준)

인터뷰 영상에서 화자(응답자) vs 인터뷰어 발화를 자막에서 즉시 구분하기 위한 표준 후처리 패턴.

```
"인터뷰어 질문들 한 줄 자막으로 합치고 Q. 접두사 붙여줘"
"여러 클립에 걸친 질문을 한 줄로 정리"
"Q. 접두사로 인터뷰어 질문 다 표시해줘"
```

**단일 클립 질문**: 단순 텍스트 앞에 "Q. " 접두사 추가:
```
[2.1 | 01:01 +3.59s | id:RlaQ6V76-G]
그리고 이 수업을 어떻게 알게 되셨어요?
```
→
```
[2.1 | 01:01 +3.59s | id:RlaQ6V76-G]
Q. 그리고 이 수업을 어떻게 알게 되셨어요?
```

**다중 클립으로 끊긴 질문 합치기**: 첫 클립에 전체 텍스트 + 후속 클립 자막 빈 줄:
```
[3.7 | id:zmP_C2A89w]
이런 거 좀 신기했다

[3.8 | id:HO9dWKQO10]
되게 좋았다

[3.9 | id:8IoIgcnLcn]
순간 있으셨을까요?
```
→
```
[3.7 | id:zmP_C2A89w]
Q. 이런 거 좀 신기했다, 되게 좋았다, 순간 있으셨을까요?

[3.8 | id:HO9dWKQO10]


[3.9 | id:8IoIgcnLcn]

```
(헤더 + 빈 줄 + 다음 헤더 — 본문 텍스트 줄 비움)

**메커니즘**: 빈 자막 클립이 apply 시 자동으로 **pause 클립으로 변환**됨. 음성 트랙은 보존, 자막만 첫 클립에 통합되어 한 줄로 표시.

**시청자 경험**: 첫 클립에서 한 줄 자막 + 후속 클립 동안 자막 없이 음성만 흐름. 한 줄 통합 자막 효과로 가독성·임팩트 향상.

**원칙**:
- 단일 클립 질문도 "Q. " 접두사 누락 없이 일관성 적용
- 질문 미완 발화는 자연스러운 완결형 문장으로 보강 OK (의미 변경 금지)
- 한 클립 안에 인터뷰어+화자 발화 혼합된 경우는 분리하지 말고 그대로

### 빠진 클립 복원 (J 패턴, Phase 6)

하이라이트본 .vrew에는 원본 풀버전의 모든 클립이 `props.originalClips`에 **숨겨진 채로 그대로 보존**된다. 1차 편집 후 "어 이 부분 다시 살려야겠다"가 생기면 원본 영상을 안 만져도 highlight 안에서 끝낼 수 있다.

```
"이 클립 빠졌네 살려줘 (캡쳐 보냄)"
"33:10 부근 '그래서 보람은 또 많이 생기고 있습니다' 클립 다시 추가해줘"
"원본에서 [클립 ID] 가져와서 [anchor ID] 다음에 넣어줘"
"하이라이트에서 빠진 답변 클립 다시 복원"
```

**워크플로 (LLM이 작업할 때)**:
1. 사용자가 캡쳐·텍스트·시간으로 살리고 싶은 클립 식별 → `props.originalClips`에서 grep으로 clip id 찾기
2. highlight script.md에서 어디에 넣을지 (어떤 visible 클립 다음에) anchor clip id 결정
3. `scripts/restore_clip.py` 실행:

```bash
python scripts/restore_clip.py highlight.vrew \
  --restore CLIP_ID:AFTER_CLIP_ID \
  --out highlight-restored.vrew
```

여러 클립 한 번에:
```bash
python scripts/restore_clip.py highlight.vrew \
  --restore aaa:anchor1 \
  --restore bbb:anchor2 \
  --out highlight-restored.vrew
```

**주의**: 단순히 originalClips 객체를 transcript.clips로 옮기기만 하면 **영상 안 나오고 자막만 뜬다** (트랙이 hidden pool에 있어서). restore_clip.py는 word마다 새 asset + video/videoAudio track 쌍을 발급해서 visible timeline에 정상 렌더링되게 만든다.

### 자율 buried 복원 (K 패턴, Phase 7) — 트리거 발동

> ⚠️ 이건 사용자가 명시적으로 "보강·풍부하게·살려·채워" 류 요청을 했을 때만 발동. 일반 편집 호출에서는 작동 안 함.

```
"빠진 내용 좀 보강해줘"
"이 영상 좀 더 풍부하게 만들어줘 / 길게 만들어줘"
"버려진 클립들 중에 살릴 만한 거 알아서 넣어줘"
"자신감 변화 파트 더 디테일하게"
"원본에서 가져올 만한 거 찾아서 넣어줘"
"빠진 답변들 알아서 채워줘"
```

**에이전트 동작 순서**:
1. `list_buried.py` 호출 → `<workspace>/buried.md` 생성 (모든 buried clip의 text·시간·anchor)
2. 현재 highlight script.md + buried.md 둘 다 읽고 사용자 의도 + 흐름 분석
3. 후보 선정 (보통 5~15개):
   - 시간 인접 + 같은 sceneId + 의미 연결 + 중복 회피 + 노이즈 필터
4. `restore_clip.py --restore A:a1 --restore B:b1 ...` 한 번에 batch inject
5. 추가된 클립·늘어난 길이·씬별 요약 전달 → GUI에서 검토 부탁

**원하는 톤 / 양을 같이 알려주면 더 정확**:
- "5분 영상을 7분 정도로" → 추가 길이 ~2분 목표
- "Scene 4만" → 그 씬에 집중
- "Q&A 중에 답변이 너무 짧은 부분" → 답변 클립 보강 우선

**예상 결과 형식**:
```
✅ buried 복원 결과
- inject 8개 → 04:25 → 05:48 (+1:23)
- Scene 1: +2 (자기소개 답변 디테일)
- Scene 3: +3 (첫 수업 인상 보강)
- Scene 4: +3 (자신감 변화 + 코칭 사례)
```

### 복합 명령 (한 번에 여러 작업)

```
"이 인터뷰를 5분짜리 하이라이트로 줄여줘.
 - 인사말·자기소개 부분은 빼고
 - 각 씬마다 마커용 빈 클립 추가
 - 핵심 한 마디씩만 살리기"

"씬 4랑 5 순서 바꾸고, 씬 이름들 다시 짓고, 인트로 30초 빼줘"
```
→ LLM이 script.md를 한 번 읽고 모든 편집을 한꺼번에 반영해서 apply.

## 3. 직접 script.md 편집할 때 (수동 작업)

`<stem>-workspace/script.md`를 직접 열어 편집해도 됩니다. 그 후 apply만 LLM에게 시키면 됨:

```
"script.md 직접 수정했어. 다시 .vrew로 만들어줘"
```

### 마커 문법 cheatsheet

| 패턴 | 의미 |
|---|---|
| `[1.2 \| 00:00 +3.43s \| id:o6kH5u8l8E]` | 일반 speech 클립 (anchor 헤더) |
| `[1.3 ⏸ 1.2s pause \| id:xxxx]` | 무음 클립 |
| `[1.1 ∅ blank \| id:xxxx]` | 빈 클립 (duration 0) |
| `[NEW ∅ blank \| id:auto]` | **새 빈 클립 삽입** (시간 0초) |
| `[NEW ⏸ 1.5s pause \| id:auto]` | **새 1.5초 무음 클립 삽입** |
| `[NEW ⏸ 10s pause \| id:auto]`<br>`챕터 1. 인물 소개` | **새 NEW 클립 + 자막 텍스트** (Phase 5 — 챕터 타이틀 카드) |
| 헤더 + (본문 줄 비움) + 빈 줄 + 다음 헤더 | **빈 자막 클립** → apply 시 자동 pause 변환 (I 패턴 — 인터뷰어 질문 한 줄 합치기) |
| `# Scene 2: 이름` | 씬 헤더 |
| `<!-- sid:XXX \| ... -->` | 씬 메타 주석 (sid는 절대 손대지 말 것) |

### 편집 규칙

- 클립 헤더 다음 줄이 본문. 빈 줄을 만나면 본문 끝.
- 클립 삭제: 헤더 + 본문 줄 통째로 제거.
- 클립 이동: 블록을 통째로 다른 위치로 옮김.
- 씬 합치기: 씬 헤더 + 메타 주석 + 직후 빈 줄 삭제 → 직전 씬에 자동 흡수.
- **clip id (`id:XXX`)는 anchor**. 임의로 만들거나 바꾸면 안 됨. 새 클립만 `id:auto`.

## 4. CLI 직접 호출 (참고용)

자동화나 디버깅이 필요할 때:

```bash
# 위치
SKILL=/Users/yongmin/.openclaw/workspace-harbor-rebranding/_assets/interviews/.claude/skills/vrew-script-edit

# Export — 기본 경로로 (입력.vrew 옆 <stem>-workspace/)
python "$SKILL/scripts/export_script.py" interview-jongphil.vrew

# Apply
python "$SKILL/scripts/apply_script.py" \
  interview-jongphil-workspace/script.md \
  interview-jongphil-workspace/script.meta.json \
  --original interview-jongphil.vrew \
  --out interview-jongphil-workspace/interview-jongphil-edited.vrew

# Apply + 검증 (변경 0건일 때 deep-diff 0 보장 확인)
python "$SKILL/scripts/apply_script.py" ... --verify

# Restore — 빠진 클립 복원 (Phase 6)
python "$SKILL/scripts/restore_clip.py" highlight.vrew \
  --restore CLIP_ID:AFTER_CLIP_ID \
  --out highlight-restored.vrew

# List buried — buried clip 카탈로그 생성 (Phase 7 input)
python "$SKILL/scripts/list_buried.py" highlight.vrew
#   → <workspace>/buried.md 생성. 에이전트가 자율 복원할 때 첫 단계로 호출.
```

## 5. Tips & FAQ

**Q. 큰 .vrew인데 LLM이 한 번에 다 못 읽을 것 같음**
→ 씬 단위 chunk 처리. `grep -n "^# Scene" script.md` 로 씬 시작 라인 번호 보고 Read 도구로 부분만 읽기.

**Q. 편집 결과 .vrew가 망가졌다면?**
→ 원본 `.vrew`는 절대 손상되지 않음 (apply는 *새 .vrew*만 출력). `script.meta.json`도 그대로면 언제든지 다른 출력으로 재시도 가능. 정 안 되면 `script.meta.json` 삭제 후 export부터 다시.

**Q. 편집한 .vrew를 Vrew에서 열었더니 자막이 안 보임**
→ words[].text와 captions가 동기 안 되는 케이스. apply가 이미 둘 다 업데이트하지만, 만약 직접 script.md 편집 후 문제 생기면 해당 클립 본문 다시 확인.

**Q. NEW 클립(빈 클립/pause)에 자막이 [??] 로 표시됨**
→ Phase 5에서 해결됨. NEW 클립 헤더 다음 줄에 자막 텍스트를 적으면 apply가 자동으로 type=0 text words 생성 + captions 채움 + dirty.caption=True 설정. 자막이 표시되지 않으면 NEW 클립 본문이 비어있는지 확인.

**Q. clip id를 새로 만들고 싶음**
→ `id:auto`만 허용. 사용자가 직접 10자 id 만들지 마세요 — apply가 자동 생성하고 충돌 방지.

**Q. 빠진 클립 복원했는데 영상이 안 나오고 자막만 뜸**
→ `restore_clip.py`가 word별 새 asset/track을 발급해야 정상 visible 렌더링됨. 단순히 originalClips 객체를 transcript.clips로 옮기기만 한 케이스. `restore_clip.py` CLI 다시 사용 권장.

**Q. 빠진 클립의 id를 어떻게 찾나**
→ 하이라이트 .vrew의 `props.originalClips`에 원본 풀버전 모든 클립이 보존되어 있음. `python -c "import zipfile,json; p=json.load(zipfile.ZipFile('x.vrew').open('project.json')); [print(c['id'], c.get('words',[{}])[0].get('text','')) for c in p['props']['originalClips'] if '찾는단어' in str(c)]"` 같은 식으로 검색. 또는 원본 풀버전 .vrew를 export해서 script.md에서 grep.

**Q. script.meta.json이 너무 큼 (10MB+)**
→ `.gitignore`에 `*-workspace/script.meta.json` 추가 권장. 원본 .vrew에서 언제든 재생성 가능한 캐시 sidecar.

**Q. 여러 .vrew 동시 작업?**
→ 각자 자기 workspace 폴더로 격리되어 충돌 없음. `interview-A.vrew` ↔ `interview-A-workspace/`, `interview-B.vrew` ↔ `interview-B-workspace/`.

**Q. 이 스킬과 vrew-stt-fixer, vrew-clip-editor, vrew-viral-planner의 차이?**
→ SKILL.md "다른 vrew-* 스킬과의 관계" 표 참조. 한 줄 요약: 이 스킬은 **LLM이 흐름을 읽고 자유 편집**, 다른 스킬은 **정형화된 기계적 패치**.
