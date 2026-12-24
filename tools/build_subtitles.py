#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build plain and styled bilingual subtitles from ASR segments + translation TSV.

All paths are passed explicitly by the workflow (see --help).  The defaults at
the top of this file are kept only for backward compatibility with the original
workspace video; other agents should always pass --video-id/--segments/
--translations/--raw-srt/--raw-vtt/--out-dir.
"""
import argparse
import json
import math
import os
import re
import shutil
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "output", "BV1eEy5BkEhU")
FINAL_DIR = os.path.join(OUT_DIR, "final")
SEGMENTS = os.path.join(OUT_DIR, "p1_segments_bf16.json")
TRANSLATIONS = os.path.join(OUT_DIR, "p1_zh_translations.tsv")
RAW_BF16_SRT = os.path.join(ROOT, "output", "BV1eEy5BkEhU_bf16", "BV1eEy5BkEhU_p1.srt")
RAW_BF16_VTT = os.path.join(ROOT, "output", "BV1eEy5BkEhU_bf16", "BV1eEy5BkEhU_p1.vtt")

MAX_CUE_CHARS = 34
MAX_LINE_CHARS = 19
STYLE_PATH = os.path.join(ROOT, "subtitle_style.json")
DEFAULT_STYLE = {
    "font_zh": "Microsoft YaHei",
    "font_ja": "Microsoft YaHei",
    "zh_size": 62,
    "ja_size": 40,
    "zh_color": "FFFFFF",
    "ja_color": "FFE9A8",
    "outline_color": "000000",
    "shadow_color": "000000",
    "outline_zh": 3,
    "outline_ja": 2,
    "shadow": 1,
    "margin_v": 46,
    "margin_lr": 70,
    "zh_bold": False,
    "ja_bold": False,
    "play_res_x": 1920,
    "play_res_y": 1080,
}


def load_segments(path=None):
    data = json.load(open(path or SEGMENTS, "r", encoding="utf-8"))
    return [
        {"idx": int(x["idx"]), "start": float(x["start"]), "end": float(x["end"]), "text": x["text"]}
        for x in data
    ]


def load_translations(path=None):
    tr = {}
    with open(path or TRANSLATIONS, "r", encoding="utf-8-sig") as fh:
        for raw in fh:
            raw = raw.rstrip("\r\n")
            if not raw:
                continue
            idx, text = raw.split("\t", 1)
            tr[int(idx)] = text.strip()
    return tr


def srt_time(t):
    t = max(0.0, float(t))
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def vtt_time(t):
    return srt_time(t).replace(",", ".")


def hard_chunk(text, limit):
    out = []
    while len(text) > limit:
        cut = limit
        # Prefer punctuation or a sentence-final particle as the break point.
        for j in range(min(len(text), limit), max(2, limit - 8), -1):
            if text[j - 1] in "。！？!?，,、；;：:…～ 的了吗呢吧啊呀":
                cut = j
                break
        # Never start the following chunk with closing punctuation.
        while cut < len(text) and text[cut] in "。！？!?，,、；;：:…～":
            cut += 1
        out.append(text[:cut].strip())
        text = text[cut:].strip()
    if text.strip():
        out.append(text.strip())
    return out


def split_into_cues(text, limit=MAX_CUE_CHARS, hard_limit=None):
    """Return a list of chunks each <= roughly `limit` characters."""
    if hard_limit is None:
        hard_limit = limit
    # Punctuation-delimited clauses, keeping every character (including a
    # leading ellipsis such as "……真舒服啊").
    break_chars = set("。！？!?，,、；;：:…")
    clauses = []
    i = 0
    while i < len(text):
        j = i
        while j < len(text) and text[j] not in break_chars:
            j += 1
        while j < len(text) and text[j] in break_chars:
            j += 1
        piece = text[i:j].strip()
        if piece:
            clauses.append(piece)
        i = j
    pieces = []
    for c in clauses:
        if len(c) > hard_limit:
            pieces.extend(hard_chunk(c, hard_limit))
        else:
            pieces.append(c)
    cues = []
    cur = ""
    for p in pieces:
        if cur and len(cur) + len(p) > limit:
            cues.append(cur.strip())
            cur = p
        else:
            cur += p
    if cur.strip():
        cues.append(cur.strip())
    # Very short orphan tail: merge with previous if it fits reasonably.
    if len(cues) >= 2 and len(cues[-1]) <= 3 and len(cues[-2]) + len(cues[-1]) <= limit + 4:
        cues[-2] += cues[-1]
        cues.pop()
    return cues or [text.strip()]


def wrap_lines(text, width=MAX_LINE_CHARS):
    text = text.strip()
    if len(text) <= width:
        return [text]
    lines = []
    remaining = text
    while len(remaining) > width:
        if len(remaining) <= 2 * width:
            # The cut must leave both lines within `width`. Prefer punctuation
            # closest to the middle.
            lo = max(1, len(remaining) - width)
            hi = min(width, len(remaining) - 1)
            mid = (len(remaining) + 1) / 2.0
            punct = [j for j in range(lo, hi + 1)
                     if remaining[j - 1] in "。！？!?，,、；;：:…～ "
                     and not (remaining[j - 1] == "…" and j < len(remaining) and remaining[j] == "…")]
            if punct:
                cut = min(punct, key=lambda j: abs(j - mid))
            else:
                cut = int(round(mid))
        else:
            cut = width
            for j in range(width, max(1, width - 8), -1):
                if (remaining[j - 1] in "。！？!?，,、；;：:…～ "
                        and not (remaining[j - 1] == "…" and j < len(remaining) and remaining[j] == "…")):
                    cut = j
                    break
        line = remaining[:cut].strip()
        if line:
            lines.append(line)
        remaining = remaining[cut:].strip()
    if remaining:
        lines.append(remaining)
    # Avoid accidental more than 2 lines by joining if tiny.
    return lines


def weight_of(text):
    return max(1, len(re.sub(r"[\s。！？!?，,、；;：:…～]", "", text)))


def split_for_unit(text, duration):
    """Text split bounded by both character count and approximate screen time."""
    if duration <= 9.5:
        return split_into_cues(text, MAX_CUE_CHARS)
    n_target = max(1, int(math.ceil(duration / 9.0)))
    target_limit = max(8, int(math.ceil(len(text) / float(n_target))))
    target_limit = min(MAX_CUE_CHARS, target_limit)
    return split_into_cues(text, target_limit, MAX_CUE_CHARS)


def build_refined(segments, translations):
    cues = []
    for seg in segments:
        zh = translations[seg["idx"]]
        duration = max(0.0, seg["end"] - seg["start"])
        parts = split_for_unit(zh, duration)
        weights = [weight_of(p) for p in parts]
        total_w = sum(weights)
        start = seg["start"]
        accum = 0
        for k, (p, w) in enumerate(zip(parts, weights)):
            if k == len(parts) - 1:
                end = seg["end"]
            else:
                accum += w
                end = seg["start"] + duration * (accum / total_w)
            end = max(end, start + 0.01)
            cues.append({"start": start, "end": end, "text": p, "src_idx": seg["idx"]})
            start = end
    # Round times to milliseconds and enforce monotonic non-overlap.
    last_end = 0.0
    for c in cues:
        c["start"] = round(max(c["start"], last_end), 3)
        c["end"] = round(max(c["end"], c["start"] + 0.05), 3)
        last_end = c["end"]
    return cues


def write_srt(path, cues, lang=None, bilingual=False):
    lines = []
    for n, c in enumerate(cues, 1):
        lines.append(str(n))
        lines.append("%s --> %s" % (srt_time(c["start"]), srt_time(c["end"])))
        lines.extend(c.get("lines") or wrap_lines(c["text"]))
        lines.append("")
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines))


def write_vtt(path, cues):
    lines = ["WEBVTT", ""]
    for c in cues:
        lines.append("%s --> %s" % (vtt_time(c["start"]), vtt_time(c["end"])))
        lines.extend(c.get("lines") or wrap_lines(c["text"]))
        lines.append("")
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines))


def load_style(preset=None):
    style = dict(DEFAULT_STYLE)
    if os.path.isfile(STYLE_PATH):
        with open(STYLE_PATH, "r", encoding="utf-8-sig") as fh:
            data = json.load(fh)
        if "presets" in data:
            key = preset or os.environ.get("ASMR_STYLE_PRESET") or data.get("active")
            if key not in data["presets"]:
                raise SystemExit("Unknown style preset: %r" % (key,))
            style.update(data["presets"][key])
            style["_preset"] = key
        else:
            # Legacy flat subtitle_style.json
            style.update(data)
    return style


def ass_time(t):
    cs = int(round(max(0.0, float(t)) * 100))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return "%d:%02d:%02d.%02d" % (h, m, s, cs)


def ass_color(rgb_hex, opaque=True):
    h = rgb_hex.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError("color must be RRGGBB: %r" % rgb_hex)
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    alpha = "00" if opaque else "80"
    return "&H%s%02X%02X%02X" % (alpha, b, g, r)


def ass_escape(text):
    return text.replace("{", "\\{").replace("}", "\\}")


def write_bilingual_ass(path, segments, translations, style, title="BV1eEy5BkEhU P1 中日双语"):
    """Write styled bilingual ASS: Chinese (larger/white) then Japanese (smaller/pale gold)."""
    zh_font = style["font_zh"]
    ja_font = style["font_ja"]
    zh_col = ass_color(style["zh_color"])
    ja_col = ass_color(style["ja_color"])
    outline = ass_color(style["outline_color"])
    shadow = ass_color(style["shadow_color"], opaque=False)
    bold_zh = -1 if style.get("zh_bold") else 0
    bold_ja = -1 if style.get("ja_bold") else 0
    lines = [
        "[Script Info]",
        "Title: " + title,
        "ScriptType: v4.00+",
        "PlayResX: %d" % style["play_res_x"],
        "PlayResY: %d" % style["play_res_y"],
        "WrapStyle: 2",
        "ScaledBorderAndShadow: yes",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: ZH,%s,%d,%s,%s,%s,%s,%d,0,0,0,100,100,0,0,1,%s,%s,2,%d,%d,%d,1" % (
            zh_font, style["zh_size"], zh_col, zh_col, outline, shadow, bold_zh,
            style["outline_zh"], style["shadow"], style["margin_lr"], style["margin_lr"],
            style["margin_v"]),
        "Style: JA,%s,%d,%s,%s,%s,%s,%d,0,0,0,100,100,0,0,1,%s,%s,2,%d,%d,%d,1" % (
            ja_font, style["ja_size"], ja_col, ja_col, outline, shadow, bold_ja,
            style["outline_ja"], style["shadow"], style["margin_lr"], style["margin_lr"],
            style["margin_v"]),
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for seg in segments:
        idx = seg["idx"]
        zh_lines = wrap_lines(translations[idx], 24)
        ja_lines = wrap_lines(seg["text"], 30)
        zh_text = "\\N".join(ass_escape(x) for x in zh_lines)
        ja_text = "\\N".join(ass_escape(x) for x in ja_lines)
        text = "{\\rZH}" + zh_text + "\\N{\\rJA}" + ja_text
        lines.append("Dialogue: 0,%s,%s,ZH,,0,0,0,,%s" % (
            ass_time(seg["start"]), ass_time(seg["end"]), text))
    with open(path, "w", encoding="utf-8-sig", newline="\r\n") as fh:
        fh.write("\n".join(lines))


def validate(cues, translations, segments):
    errs = []
    last_end = -1.0
    for n, c in enumerate(cues, 1):
        if c["start"] < last_end - 1e-6:
            errs.append("overlap at cue %d" % n)
        if c["end"] <= c["start"]:
            errs.append("non-positive duration at cue %d" % n)
        if c["text"] and c["text"][0] in "。！？!?，,、；;：:～":
            errs.append("cue %d starts with punctuation: %r" % (n, c["text"][:12]))
        last_end = c["end"]
        lines = c.get("lines") or wrap_lines(c["text"])
        if len(lines) > 2:
            errs.append("cue %d has %d lines" % (n, len(lines)))
        for line in lines:
            if len(line) > MAX_LINE_CHARS + 1:
                errs.append("cue %d line too long: %d chars" % (n, len(line)))
    # All translation characters must survive into the refined cue list (ignoring
    # any stripping whitespace).
    src_concat = "".join(translations[s["idx"]] for s in segments)
    out_concat = "".join(c["text"] for c in cues)
    strip_chars = lambda x: re.sub(r"\s", "", x)
    if strip_chars(src_concat) != strip_chars(out_concat):
        errs.append("translation text changed during refinement")
    return errs


def main():
    ap = argparse.ArgumentParser(description="Build zh-CN, bilingual SRT/VTT and styled bilingual ASS.")
    ap.add_argument("--video-id", default="BV1eEy5BkEhU_p1", help="output filename prefix")
    ap.add_argument("--segments", default=SEGMENTS)
    ap.add_argument("--translations", default=TRANSLATIONS)
    ap.add_argument("--raw-srt", default=RAW_BF16_SRT)
    ap.add_argument("--raw-vtt", default=RAW_BF16_VTT)
    ap.add_argument("--out-dir", default=FINAL_DIR)
    ap.add_argument("--title", default="BV1eEy5BkEhU P1 中日双语")
    ap.add_argument("--preset", default=None, help="style preset key (defaults to subtitle_style.json active)")
    args = ap.parse_args()

    out_dir = args.out_dir
    os.makedirs(out_dir, exist_ok=True)
    segments = load_segments(args.segments)
    translations = load_translations(args.translations)
    missing = [s["idx"] for s in segments if s["idx"] not in translations]
    if missing:
        raise SystemExit("missing translations for idx: %s" % missing[:30])

    refined = build_refined(segments, translations)
    errs = validate(refined, translations, segments)
    if errs:
        print("VALIDATION ERRORS:")
        for e in errs[:30]:
            print("  ", e)
        return 1

    # Attach wrapped display lines (not part of the text itself).
    for c in refined:
        c["lines"] = wrap_lines(c["text"])

    prefix = args.video_id
    zh_srt = os.path.join(out_dir, prefix + ".zh-CN.srt")
    zh_vtt = os.path.join(out_dir, prefix + ".zh-CN.vtt")
    write_srt(zh_srt, refined)
    write_vtt(zh_vtt, refined)

    # Copy raw Japanese ASR artifacts.
    shutil.copyfile(args.raw_srt, os.path.join(out_dir, prefix + ".ja-raw.srt"))
    shutil.copyfile(args.raw_vtt, os.path.join(out_dir, prefix + ".ja-raw.vtt"))

    # Default bilingual subtitle: Simplified Chinese on top, Japanese ASR below.
    # Cue boundaries follow the original ASR sentence units because each
    # translation was made per such unit; the refined zh-CN track remains the
    # shorter, single-language reading-subtitle version.
    details = []
    for seg in segments:
        lines = wrap_lines(translations[seg["idx"]], 24) + wrap_lines(seg["text"], 30)
        details.append({"start": seg["start"], "end": seg["end"], "lines": lines})
    write_srt(os.path.join(out_dir, prefix + ".bilingual.srt"), details)
    write_vtt(os.path.join(out_dir, prefix + ".bilingual.vtt"), details)
    style = load_style(args.preset)
    print("STYLE_PRESET", style.get("_preset", "(legacy flat file)"))
    write_bilingual_ass(os.path.join(out_dir, prefix + ".bilingual.ass"),
                        segments, translations, style, title=args.title)

    # Stats
    durations = [c["end"] - c["start"] for c in refined]
    line_counts = [len(c["lines"]) for c in refined]
    line_lengths = [len(line) for c in refined for line in c["lines"]]
    stats = {
        "asr_segments": len(segments),
        "style_preset": style.get("_preset"),
        "style_name": style.get("name"),
        "zh_cues": len(refined),
        "bilingual_cues": len(details),
        "zh_chars": len("".join(c["text"] for c in refined)),
        "min_duration_s": round(min(durations), 2),
        "median_duration_s": round(sorted(durations)[len(durations) // 2], 2),
        "max_duration_s": round(max(durations), 2),
        "two_line_cues": sum(1 for n in line_counts if n == 2),
        "max_line_chars": max(line_lengths),
        "max_cue_chars": max(len(c["text"]) for c in refined),
        "first_cue_start_s": refined[0]["start"],
        "last_cue_end_s": refined[-1]["end"],
    }
    with open(os.path.join(out_dir, "stats.json"), "w", encoding="utf-8") as fh:
        json.dump(stats, fh, ensure_ascii=False, indent=2)
    print(json.dumps(stats, ensure_ascii=False, indent=2))
    print("WROTE", out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
