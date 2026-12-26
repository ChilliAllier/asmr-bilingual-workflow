#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify a subtitle-only delivery: subtitles are present and NO media files exist.

Use when the requested deliverable is subtitles only (--subtitle-only / --mode subtitles-only).
The final directory may contain SRT/VTT/ASS, stats.json, report.md and optional QA PNG only.
Any audio/video file in final/ is a failure: subtitle-only must not deliver media.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

VIDEO_EXTS = {".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".wmv", ".flv",
              ".ts", ".m2ts", ".mpg", ".mpeg", ".3gp"}
AUDIO_EXTS = {".mp3", ".m4a", ".aac", ".flac", ".wav", ".opus", ".ogg", ".wma", ".mka"}
MEDIA_EXTS = VIDEO_EXTS | AUDIO_EXTS


def read_count(path, suffix):
    txt = Path(path).read_text(encoding="utf-8-sig")
    if suffix == ".ass":
        return sum(1 for line in txt.splitlines() if line.startswith("Dialogue:"))
    return txt.count("-->")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--final-dir", required=True)
    ap.add_argument("--basename", required=True)
    args = ap.parse_args()
    fd = Path(args.final_dir)
    b = args.basename
    fails, warns, passed = [], [], []

    def ok(cond, msg):
        if cond:
            passed.append(msg)
            print("[OK] " + msg)
        else:
            fails.append(msg)
            print("[FAIL] " + msg)

    stats_path = fd / "stats.json"
    ok(fd.is_dir(), "final dir exists: %s" % fd)
    if not fd.is_dir():
        print("SUBTITLE_ONLY_VERIFY_FAIL")
        return 1
    stats = {}
    if stats_path.is_file():
        try:
            stats = json.loads(stats_path.read_text(encoding="utf-8-sig"))
        except Exception as exc:
            fails.append("stats.json parse: %s" % exc)
            print("[FAIL] stats.json parse: %s" % exc)
    else:
        ok(False, "stats.json exists")
    zh = int(stats.get("zh_cues", 0) or 0)
    bi = int(stats.get("bilingual_cues", 0) or 0)
    ja = int(stats.get("asr_segments", 0) or 0)
    ok(zh > 0 and bi > 0 and bi == ja, "stats counts sane (bilingual == ASR segments)")

    wanted = [
        (b + ".bilingual.srt", ".srt", bi), (b + ".bilingual.vtt", ".vtt", bi),
        (b + ".bilingual.ass", ".ass", bi),
        (b + ".zh-CN.srt", ".srt", zh), (b + ".zh-CN.vtt", ".vtt", zh),
        (b + ".ja-raw.srt", ".srt", ja), (b + ".ja-raw.vtt", ".vtt", ja),
    ]
    for name, suffix, exp in wanted:
        p = fd / name
        if not p.is_file():
            ok(False, "%s exists" % name)
            continue
        got = read_count(p, suffix)
        ok(got == exp, "%s cue count = %d (expected %d)" % (name, got, exp))

    media = []
    for p in fd.rglob("*"):
        if p.is_file() and p.suffix.lower() in MEDIA_EXTS:
            media.append(p.relative_to(fd).as_posix())
    ok(not media, "no audio/video media files in final (found %s)" % (media or "none"))

    report = fd / "report.md"
    if report.is_file():
        ok(True, "report.md exists")
    else:
        warns.append("report.md missing")
        print("[WARN] report.md missing")
    prev = fd / "ass_preview.png"
    if prev.is_file():
        print("[OK] optional QA preview exists: ass_preview.png")
    else:
        print("[INFO] optional QA preview not present")
    print("SUMMARY: %d passed, %d failed, %d warnings" % (len(passed), len(fails), len(warns)))
    print("SUBTITLE_ONLY_VERIFY_PASS" if not fails else "SUBTITLE_ONLY_VERIFY_FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
