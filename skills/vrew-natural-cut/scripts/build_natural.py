#!/usr/bin/env python3
"""
build_natural.py — generate a natural reading script *programmatically* from a .vrew and prove fidelity 1.0000.

Core idea (vrew-natural-cut principle ②): keep every word verbatim (type==0 words). No hand-editing,
no summarizing. Add only readability punctuation / paragraph breaks at clip boundaries. Then compare
the script narration against the verbatim manifest after normalization (strip whitespace + punctuation)
=> similarity 1.0000 / diff 0. This objectively guarantees "if the script reads smoothly, the video plays smoothly."

Usage:
    build_natural.py <input.vrew> [out_dir]
      out_dir defaults to next to the input .vrew.

Outputs (<stem> = input filename):
    <stem>-manifest.tsv       clip order / timing / verbatim text (ground truth)
    <stem>-natural-script.md  pure narration script (upload-ready / for read-through)
    <stem>-fullread.txt       clip-anchored full sequence for read-through (1..N)
    <stem>-fidelity.txt       fidelity proof (identical / similarity / diff)
"""
import zipfile, json, re, sys, difflib
from pathlib import Path

if len(sys.argv) < 2:
    print("usage: build_natural.py <input.vrew> [out_dir]", file=sys.stderr)
    sys.exit(1)
VREW = Path(sys.argv[1]).resolve()
if not VREW.exists():
    print(f"ERROR: not found: {VREW}", file=sys.stderr); sys.exit(1)
OUTDIR = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else VREW.parent
OUTDIR.mkdir(parents=True, exist_ok=True)
STEM = VREW.stem

def load_clips(vrew):
    z = zipfile.ZipFile(vrew)
    n = [x for x in z.namelist() if x.endswith("project.json")][0]
    return json.loads(z.read(n))["transcript"]["clips"]

def clip_text(words):
    return " ".join(w.get("text","").strip()
                    for w in words if w.get("type")==0 and w.get("text","").strip())

def clip_dur(words):
    return sum((w.get("duration",0) or 0) for w in words)

# ---------- Korean ending classifier (longest-suffix-match wins) ----------
# Default is 'continue' (keep the flow) — break only on a clear sentence-final ending (seamless-first).
SUFFIX_TABLE = [
    ("으니까","continue"),("니까","continue"),("는데도","continue"),("는데","continue"),
    ("은데","continue"),("ㄴ데","continue"),("면서","continue"),("으면서","continue"),
    ("어서","continue"),("아서","continue"),("여서","continue"),("라서","continue"),
    ("지만","continue"),("거나","continue"),("든지","continue"),("든가","continue"),
    ("다가","continue"),("도록","continue"),("으려고","continue"),("려고","continue"),
    ("려면","continue"),("자마자","continue"),("는다면","continue"),("다면","continue"),
    ("고요","continue"),("구요","continue"),("하고","continue"),("이고","continue"),
    ("라고","continue"),("다고","continue"),("냐고","continue"),("자고","continue"),
    ("으면","continue"),("는다","continue"),
    ("ㄹ까요","q"),("을까요","q"),("을까","q"),("ㄹ까","q"),("일까","q"),("할까","q"),
    ("뭘까","q"),("나요","q"),("은가요","q"),("ㄴ가요","q"),("는가요","q"),("을래요","q"),("ㄹ래요","q"),
    ("습니다","decl"),("ㅂ니다","decl"),("입니다","decl"),("됩니다","decl"),("합니다","decl"),
    ("드립니다","decl"),("겠습니다","decl"),("았습니다","decl"),("었습니다","decl"),("겁니다","decl"),
    ("답니다","decl"),("거든요","decl"),("더라고요","decl"),("더라구요","decl"),("잖아요","decl"),
    ("네요","decl"),("군요","decl"),("는데요","decl"),("은데요","decl"),("ㄴ데요","decl"),
    ("는거죠","decl"),("ㄴ거죠","decl"),("은거죠","decl"),("거죠","decl"),("는걸요","decl"),
    ("래요","decl"),("을게요","decl"),("ㄹ게요","decl"),("게요","decl"),("세요","decl"),
    ("이에요","decl"),("예요","decl"),("에요","decl"),("였어요","decl"),("했어요","decl"),
    ("왔어요","decl"),("갔어요","decl"),("나와요","decl"),("줄게요","decl"),
    ("어요","decl"),("아요","decl"),("여요","decl"),("해요","decl"),("봐요","decl"),("와요","decl"),("줘요","decl"),
    ("거든","decl"),("더라고","decl"),("더라구","decl"),("더라","decl"),("드라","decl"),
    ("구나","decl"),("대요","decl"),
    ("죠","decl"),("조","decl"),("요","decl"),("다","decl"),("네","decl"),("군","decl"),
]
SUFFIX_TABLE.sort(key=lambda x: -len(x[0]))
STRONG_CONNECTIVE = ("는데","은데","ㄴ데","지만","니까","으니까","어서","아서","여서","라서","면서","는데도")
TERMINAL = ".!?…"

def classify(text):
    t = text.strip()
    if not t: return "continue"
    if t.endswith("?"): return "q"
    if t.endswith((".", "!", "…")): return "decl"
    if t.endswith(","): return "continue"
    for suf, cls in SUFFIX_TABLE:
        if t.endswith(suf): return cls
    return "continue"

def ends_strong_connective(text):
    t = text.strip()
    return any(t.endswith(c) for c in STRONG_CONNECTIVE)

def stt_flags(text):
    flags = []
    if re.search(r"(.)\1{3,}", text): flags.append("반복음절")
    return flags

def norm(s):
    return "".join(ch for ch in s if ch.isalnum())

def main():
    clips = load_clips(VREW)
    PARA_PAUSE = 0.8
    manifest = []
    cursor = 0.0
    for c in clips:
        words = c.get("words", [])
        txt = clip_text(words); dur = clip_dur(words)
        kind = "speech" if txt else ("pause" if dur > 0.1 else "blank")
        manifest.append((len(manifest)+1, c["id"], cursor, dur, kind, txt))
        cursor += dur

    with open(OUTDIR/f"{STEM}-manifest.tsv","w",encoding="utf-8") as f:
        f.write("idx\tclip_id\tt_start\tdur\tkind\ttext\n")
        for idx,cid,ts,dur,kind,txt in manifest:
            f.write(f"{idx}\t{cid}\t{ts:.2f}\t{dur:.2f}\t{kind}\t{txt}\n")

    paras = []; cur_para = []; cur_sent = []; sent_count_in_para = 0
    def flush_sentence(end_mark):
        nonlocal cur_sent, sent_count_in_para
        if not cur_sent: return
        s = ""
        for i,(t,strong) in enumerate(cur_sent):
            if i == 0: s = t
            else:
                prev = cur_sent[i-1][0].rstrip()
                sep = " " if (prev and prev[-1] in ",.!?…") else (", " if cur_sent[i-1][1] else " ")
                s += sep + t
        s = s.strip()
        if s and s[-1] not in TERMINAL: s += end_mark
        cur_para.append(s); cur_sent = []; sent_count_in_para += 1
    def flush_para():
        nonlocal cur_para, sent_count_in_para
        if cur_para: paras.append(cur_para); cur_para = []; sent_count_in_para = 0

    n = len(manifest)
    for idx,cid,ts,dur,kind,txt in manifest:
        if kind == "speech":
            cls = classify(txt)
            cur_sent.append((txt, ends_strong_connective(txt)))
            if cls == "decl": flush_sentence(".")
            elif cls == "q": flush_sentence("?")
        elif kind == "pause":
            if not cur_sent and cur_para and dur >= PARA_PAUSE: flush_para()
        if sent_count_in_para >= 5 and not cur_sent: flush_para()
    if cur_sent: flush_sentence(".")
    flush_para()

    narration = "\n\n".join(" ".join(p) for p in paras) + "\n"
    (OUTDIR/f"{STEM}-natural-script.md").write_text(narration, encoding="utf-8")

    with open(OUTDIR/f"{STEM}-fullread.txt","w",encoding="utf-8") as f:
        f.write(f"# FULLREAD  {STEM}  clips={n}  dur={cursor/60:.1f}min\n")
        f.write("# Full read-through, clip 1 to the end.\n\n")
        for idx,cid,ts,dur,kind,txt in manifest:
            mm,ss = divmod(int(ts),60)
            if kind=="speech":
                fl = stt_flags(txt); tag = ("  ⚑"+",".join(fl)) if fl else ""
                f.write(f"[{idx:>4} {mm:02d}:{ss:02d} {dur:4.1f}s {cid}] {txt}{tag}\n")
            elif kind=="pause": f.write(f"[{idx:>4} {mm:02d}:{ss:02d} ⏸{dur:.1f}s]\n")
            else: f.write(f"[{idx:>4} {mm:02d}:{ss:02d} ∅blank]\n")

    manifest_concat = "".join(norm(txt) for *_,kind,txt in manifest if kind=="speech")
    narration_concat = norm(narration)
    same = manifest_concat == narration_concat
    sim = difflib.SequenceMatcher(None, manifest_concat, narration_concat).ratio()
    firstdiff = ""
    if not same:
        sm = difflib.SequenceMatcher(None, manifest_concat, narration_concat)
        for tag,a1,a2,b1,b2 in sm.get_opcodes():
            if tag!="equal":
                firstdiff = (f"\n  first diff @manifest[{a1}:{a2}]='{manifest_concat[a1:a2][:40]}' "
                             f"vs narration[{b1}:{b2}]='{narration_concat[b1:b2][:40]}'"); break
    with open(OUTDIR/f"{STEM}-fidelity.txt","w",encoding="utf-8") as f:
        f.write("FIDELITY REPORT — narration vs verbatim manifest\n"+"="*56+"\n")
        f.write(f"speech clips : {sum(1 for *_,k,t in manifest if k=='speech')}\n")
        f.write(f"manifest chars(norm) : {len(manifest_concat)}\n")
        f.write(f"narration chars(norm): {len(narration_concat)}\n")
        f.write(f"identical    : {same}\n")
        f.write(f"similarity   : {sim:.4f}\n")
        f.write(f"diff count   : {0 if same else 'NONZERO'}{firstdiff}\n")
        f.write(f"paragraphs   : {len(paras)}\nsentences    : {sum(len(p) for p in paras)}\n")

    print(f"[{STEM}] clips={n} speech={sum(1 for *_,k,t in manifest if k=='speech')} "
          f"paras={len(paras)} sents={sum(len(p) for p in paras)} dur={cursor/60:.2f}min")
    print(f"FIDELITY identical={same} similarity={sim:.4f}" + ("" if same else "  !!! NOT 1.0 — generator drifted"+firstdiff))
    print(f"→ {OUTDIR}/{STEM}-natural-script.md (+ manifest/fullread/fidelity)")

main()
