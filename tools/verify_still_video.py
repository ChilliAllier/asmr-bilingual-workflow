#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""QA for a hard-burned still-image + subtitle video produced by render_still_video.py.

Checks H.264 video at 1920x1080 (by default), one audio stream (AAC or FLAC), zero
soft subtitle streams, and optional duration match against the source audio.
The actual burned text is validated visually by extracting a frame at a known cue
and checking the preview; this machine check covers container/stream sanity.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys


def find_tool(explicit, name):
    if explicit:
        return explicit
    found = shutil.which(name)
    if found:
        return found
    for d in (
        r"C:\xlxz\ffmpeg-8.1.2-essentials_build\bin",
        os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "ffmpeg", "bin"),
    ):
        p = os.path.join(d, name + ".exe" if os.name == "nt" else name)
        if os.path.exists(p):
            return p
    raise SystemExit("cannot find %s; add it to PATH or pass --ffmpeg-dir" % name)


def probe(ffprobe, path):
    r = subprocess.run([ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("ffprobe failed: %s" % r.stderr.strip()[:500])
    return json.loads(r.stdout)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--video", required=True)
    ap.add_argument("--audio", default=None, help="optional source audio to compare duration")
    ap.add_argument("--ffmpeg-dir", default=None)
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    args = ap.parse_args()
    ffprobe = find_tool(os.path.join(args.ffmpeg_dir, "ffprobe.exe") if args.ffmpeg_dir else None, "ffprobe")
    if not os.path.isfile(args.video):
        print("STILL_VERIFY_FAIL missing video")
        return 1
    info = probe(ffprobe, args.video)
    streams = info.get("streams", [])
    v = [s for s in streams if s.get("codec_type") == "video"]
    a = [s for s in streams if s.get("codec_type") == "audio"]
    s = [s for s in streams if s.get("codec_type") == "subtitle"]
    fails = []

    def check(cond, msg):
        print(("[OK] " if cond else "[FAIL] ") + msg)
        if not cond:
            fails.append(msg)

    check(len(v) == 1 and v[0].get("codec_name") == "h264", "one H.264 video stream")
    if v:
        check(v[0].get("width") == args.width and v[0].get("height") == args.height,
              "dimensions %sx%s" % (v[0].get("width"), v[0].get("height")))
        print("     fps=%s pix_fmt=%s" % (v[0].get("avg_frame_rate"), v[0].get("pix_fmt")))
    check(len(a) == 1 and a[0].get("codec_name") in ("aac", "flac", "opus", "vorbis", "mp3"),
          "one common audio stream (AAC/FLAC/Opus/Vorbis/MP3): %s"
          % (a[0].get("codec_name") if a else None))
    check(len(s) == 0, "zero soft-subtitle streams (subtitles are burned in)")
    duration = float(info.get("format", {}).get("duration") or 0)
    check(duration > 0, "duration > 0 (%.3fs)" % duration)
    if args.audio:
        ai = probe(ffprobe, args.audio)
        ad = float(ai.get("format", {}).get("duration") or 0)
        check(abs(duration - ad) <= 2.0, "container duration %.3fs vs audio %.3fs" % (duration, ad))
    print("STILL_VERIFY_PASS" if not fails else "STILL_VERIFY_FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
