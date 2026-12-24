#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse a ChickenRice SRT into idx/start/end/text JSON used by build_subtitles.py."""
import argparse
import json
import re
import sys


def to_seconds(stamp):
    h, m, rest = stamp.replace(".", ",").split(":")
    sec, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000.0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--srt", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    raw = open(args.srt, "r", encoding="utf-8-sig").read().replace("\r\n", "\n")
    blocks = re.split(r"\n\s*\n", raw.strip())
    items = []
    for b in blocks:
        lines = b.split("\n")
        if len(lines) < 3:
            continue
        m = re.match(r"\s*(\d+:\d+:\d+[,.]\d+)\s*-->\s*(\d+:\d+:\d+[,.]\d+)", lines[1])
        if not m:
            continue
        idx = int(lines[0].strip())
        text = "\n".join(lines[2:]).strip()
        items.append({"idx": idx, "start": to_seconds(m.group(1)),
                      "end": to_seconds(m.group(2)), "text": text})
    with open(args.out, "w", encoding="utf-8") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=1)
    print("parsed %d segments -> %s" % (len(items), args.out))


if __name__ == "__main__":
    sys.exit(main())
