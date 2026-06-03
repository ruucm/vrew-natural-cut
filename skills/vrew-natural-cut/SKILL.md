---
name: vrew-natural-cut
description: Edit a Vrew (.vrew) video into a seamless, "script-like" YouTube cut that reads straight through with no breaks. Do cuts, cold-open (hook) reordering, trim-to-N-minutes, highlight-teaser duplication, and scene/chapter re-structuring — but every version, regenerate the reading script programmatically to prove fidelity 1.0000, and read through from clip 1 to the end to catch breaks (dangling clauses). A verification layer on top of the vrew-script-edit round-trip engine. Korean-language videos. Triggers on requests like "vrew 유튜브 편집", "끊김 없이 컷", "콜드오픈 만들어", "15분으로 줄여", "씬 다시 나눠", "대본처럼 편집", "edit this vrew for youtube". For plain text correction use vrew-stt-fixer; for the low-level round-trip only use vrew-script-edit.
---

# vrew-natural-cut — seamless, "script-like" YouTube editing

Vrew's automatic editing leaves the flow choppy. This skill turns a `.vrew` into a video that
**reads straight through with no breaks**. The whole thing in one sentence:

> **Prove the transcript is 1:1 with the video, then edit the *flow* — never the *words*.**

It sits **on top of** `vrew-script-edit` (the export/apply engine) and adds a verification layer
(natural script + fidelity + complete read-through) plus a scene strategy.

## 🚨 CLOSED LOOP — finish verification BEFORE returning to the user
For an upload-ready / highlight request, do NOT report a result, and do NOT ask the user "did I read it through / should I fix X", until this loop has run to completion **on the final version**:
1. `build_natural.py` → confirm fidelity 1.0000.
2. **Run the complete read-through with the forcing function** (per-paragraph quote+verdict; for long scripts fan out parallel read-through agents — see ②). This is MANDATORY, not optional — a written "read it through" without the forcing function regresses to diff-mode every time.
3. **Auto-fix the high-confidence issues** found: product-name STT (cross-checked against correct spellings elsewhere in the same transcript — e.g. ChatGPT/Gemini/Notion/Anthropic/Claude mangles), obvious dead-air filler clips, clear stutters. Token-count-safe caption edits only (see STT section).
4. Re-verify (back to 1) until the read-through is clean of mechanical/STT issues.
5. THEN present, including the read-through findings, and flag only the *judgment* calls (which cuts, name spelling like 룸/루움) for the user.

The user should get a clean result in ONE turn. If they ever doubt, "통독 결과 보여줘" must show the per-paragraph / agent findings — that is their verification.

## When to use / not use
- ✅ Editing a `.vrew` into a natural YouTube cut: cuts, cold-open (hook) reorder, trim to N minutes, highlight teasers, scene/chapter re-structuring.
- ✅ Requests like "no breaks, like a script", "read through and verify", "ready to upload as-is".
- ❌ Bulk STT word correction → `vrew-stt-fixer`. Low-level round-trip only → `vrew-script-edit`.

---

## "Breaks" come in three kinds (each prevented differently)

| Break | Cause | Prevention |
|---|---|---|
| **① Mechanical** (video/subtitle desync) | Editing caption text re-distributes word timing → Vrew auto-splits the clip | **Never touch captions; whole-clip ops only** (delete/reorder/duplicate) |
| **② Narrative** (dangling clauses, jumps) | Cutting strands the noun/result of an adnominal/conditional clause cut elsewhere | **Natural script + fidelity + complete read-through** |
| **③ Structural** (arbitrary scene cuts) | Vrew's auto-scenes land mid-sentence | **Flatten → Edit → Re-chapter** |

---

## The three principles

### ① Whole-clip only — captions are sacred
- Never change a single character of an existing clip's caption. Operate on **whole clips only**: delete / reorder / duplicate.
- A clip = an atomic unit binding audio + video + timing. Moving/deleting whole clips never breaks sync. (This is the vrew-script-edit absolute rule.)
- Need something punchier? *Duplicate* an existing clip or insert a NEW clip. Never rewrite an existing caption.
- STT correction is allowed **only when the user explicitly asks**, in the token-count-*reducing* direction, and only on short clips (see STT section).

### ② Natural script + fidelity + complete read-through — *prove* the flow
Every edited version:
1. Run `build_natural.py` to generate the reading script **programmatically** from the manifest and **prove fidelity 1.0000 / diff 0** (objectively: no word changed).
2. **Complete read-through with a FORCING FUNCTION** (reading "clip 1 to end" without one regresses to diff-mode every time — proven failure). Read `<stem>-natural-script.md` and produce a *verifiable artifact*: **for EVERY paragraph, output (i) a quoted snippet proving you read it + (ii) a verdict — `clean` OR every issue found.** A paragraph with no output = not read. Enumerate ALL of: flow breaks / dangling clauses (관형형·조건절 whose noun/result was cut elsewhere); **token-level STT mis-transcriptions, especially product names** (e.g. ChatGPT mangled as 채찍피티/채찍PT, Gemini→재미나이, Notion→로션, Anthropic→엔트로픽, Claude/Clara→클라나); repetitions/stutters; dead-air filler; name inconsistencies. Gist-scanning for "flow" misses STT errors — proofread token by token.
   - **Long scripts (≳20 paragraphs): fan out parallel independent agents**, each OWNING a paragraph range with the sole job of enumerating every issue (it can't skim-to-seams; no "already read" bias; coverage provable; independent eyes catch what you'd rationalize away). Aggregate their findings.
3. Found a break → fix only that seam → **re-read the WHOLE new version again** (a new version is never "the old one minus a few clips" — re-run step 2 fully). **Never claim "zero breaks"** — report remaining flags (original STT/speech) honestly.

> If fidelity is below 1.0, the generator drifted — do NOT touch captions; debug `build_natural.py` instead.

### ③ Flatten → Edit → Re-chapter — *you* author the scenes
Vrew's auto-scenes are silence/length heuristics, so they fall mid-sentence (a break source).
1. **STRIP**: remove every scene header → one continuous scene (vrew-script-edit "merge scenes"). Now only clip-to-clip flow matters.
2. **EDIT FLAT**: cut/reorder/duplicate freely, without fighting arbitrary boundaries.
3. **RE-CHAPTER**: once the content is final, read the flow and re-insert scenes **only at intentional chapter points** (`# Scene N:` + a new `<!-- sid:NEWID -->` → apply). Every boundary now coincides with a natural topic shift = clean YouTube chapter timestamps.
> Scene ops never touch clips/captions (header removal = merge, sid reassignment = re-chapter) → this step has zero break risk.

---

## Pipeline (paths are examples)

```bash
ENGINE=../vrew-script-edit/scripts      # vrew-script-edit (engine)
NC=./scripts                            # this skill

# 0) export
python $ENGINE/export_script.py work.vrew     # → work-workspace/script.md + meta.json

# 1) STRIP: in script.md remove all "# Scene" headers (+ their sid comments), keeping Scene 1 to merge into

# 2) EDIT FLAT: in script.md, whole clips only — cut (delete header+body lines), reorder (move blocks)
python $ENGINE/apply_script.py script.md meta.json --original work.vrew --out v1.vrew

# 2b) teaser / cold-open by duplication (duplicate, do not move)
python $NC/dup_clip.py v1.vrew --dup HOOKID1 --dup HOOKID2 --at front --out v2.vrew --seed 1

# 3) RE-CHAPTER: re-export → insert "# Scene" headers (new sids) at intentional points → apply

# 4) VERIFY (every version): natural script + fidelity + complete read-through
python $NC/build_natural.py v2.vrew            # → v2-natural-script.md + fidelity.txt + fullread.txt
#   → confirm fidelity identical=True / similarity 1.0000
#   → read v2-natural-script.md from clip 1 to the end; fix any break and repeat
```

## Recipes
- **Cold open (hook) to front**: *reorder* the grabbing block to the front in script.md — but verify the seam left behind via read-through. To keep the climax intact, *duplicate* instead (`dup_clip.py --at front`).
- **Highlight teaser**: `dup_clip.py` a high-impact demo clip to the front (original demo stays). The copy gets fresh video+videoAudio tracks so it renders.
- **Trim to N minutes**: read the time-annotated manifest and plan cuts. Priority = disfluencies, repetitions, dead-air (long silent clips), **abandoned threads (cut intro AND payoff *together*)**, verbose tangents. Keep the build/demo climax. After cutting, **always complete read-through** to check every seam for dangling clauses.
- **Re-chapter**: principle ③ above.

## STT correction (only when the user explicitly asks)
1. Fix only what's **certain** (domains/proper nouns, cross-checked against other clips). For **ambiguous words, do not guess — ask the speaker** (only they know exactly).
2. Replace the script.md body line by clip id → apply. **Reducing** token count (multi-word phrase → single token) is safe; equal count is risk-free.
3. After apply, verify **clip count unchanged (no split), captions correct, old artifacts gone**. Fidelity auto-stays 1.0 but does NOT prove "matches the audio" → confirm ambiguous ones with the speaker.

## Reporting after verification
- Length / scenes / clip count, fidelity 1.0000, read-through result (breaks / remaining flags), chapter timestamps.
- Recommend opening in **Vrew GUI** once (especially duplicated-clip rendering and jump-cut transitions).

## Scripts
- `scripts/build_natural.py <vrew> [out_dir]` — natural script + manifest + fidelity + fullread.
- `scripts/dup_clip.py <vrew> --dup ID... [--at front|--after ID] --out OUT` — duplicate a visible clip.
- Engine: `../vrew-script-edit/scripts/{export_script,apply_script,restore_clip}.py`.

## Relationship
- **vrew-script-edit** = the safe editing engine (round-trip + absolute rule + restore). This skill *orchestrates* it and adds verification.
- **vrew-stt-fixer / vrew-clip-editor / vrew-whisperx-aligner** = structured bulk passes (complementary).
