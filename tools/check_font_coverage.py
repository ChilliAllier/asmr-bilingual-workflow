#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Check that the active style's zh/ja fonts cover every character in two SRT files.

Requires the optional Python package `fonttools` (import name: fontTools).

Usage:
  python tools/check_font_coverage.py \
    --style-config subtitle_style.json \
    --zh-srt final/BVxxxx.zh-CN.srt \
    --ja-srt final/BVxxxx.ja-raw.srt

font_files in the style preset are ordered [zh_font, ja_font] and relative paths
are resolved against the directory containing --style-config.
"""
import argparse
import json
import os
import sys
import unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def subtitle_text(path):
    """Return dialogue text only; ignore cue numbers/timestamps/header lines."""
    raw = open(path, "r", encoding="utf-8-sig").read()
    lines = []
    for line in raw.splitlines():
        s = line.strip()
        if not s or s.isdigit() or "-->" in line:
            continue
        if s.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        lines.append(line)
    return "".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--style-config", default=os.path.join(ROOT, "subtitle_style.json"))
    ap.add_argument("--preset", default=None, help="preset key; defaults to active")
    ap.add_argument("--zh-srt", required=True)
    ap.add_argument("--ja-srt", required=True)
    args = ap.parse_args()

    try:
        from fontTools.ttLib import TTFont
    except ImportError:
        print("ERROR: fontTools is not installed. Run: python -m pip install fonttools", file=sys.stderr)
        return 2

    cfg = json.load(open(args.style_config, "r", encoding="utf-8-sig"))
    if "presets" in cfg:
        key = args.preset or cfg.get("active")
        if key not in cfg["presets"]:
            print("ERROR: unknown style preset: %s" % key, file=sys.stderr)
            return 2
        preset = cfg["presets"][key]
        print("PRESET", key, preset.get("name", ""))
        font_files = preset.get("font_files", [])
    else:
        font_files = cfg.get("font_files", [])
        print("PRESET (legacy flat config)")

    if len(font_files) < 2:
        print("ERROR: the preset must list at least [zh_font, ja_font]", file=sys.stderr)
        return 2
    config_dir = os.path.dirname(os.path.abspath(args.style_config))
    font_files = [f if os.path.isabs(f) else os.path.join(config_dir, f) for f in font_files]

    failed = False
    for label, text_path, font_path in [
        ("zh", args.zh_srt, font_files[0]),
        ("ja", args.ja_srt, font_files[1]),
    ]:
        if not os.path.isfile(font_path):
            print("FAIL %s font missing: %s" % (label, font_path))
            failed = True
            continue
        text = subtitle_text(text_path)
        chars = sorted({c for c in text if not c.isspace()})
        font = TTFont(font_path, lazy=True)
        cmap = font.getBestCmap()
        missing = [c for c in chars if ord(c) not in cmap]
        font_label = font["name"].getDebugName(1) or os.path.basename(font_path)
        print("%s: %d unique chars, font=%s, missing=%d" %
              (label, len(chars), font_label, len(missing)))
        if missing:
            failed = True
            for c in missing:
                print("  missing U+%04X %s %s" %
                      (ord(c), c, unicodedata.name(c, "?")))
    print("FONT_COVERAGE_PASS" if not failed else "FONT_COVERAGE_FAIL")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
