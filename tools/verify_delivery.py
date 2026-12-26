#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify one final delivery directory using ffmpeg/ffprobe and stats.json.

This is the last QA gate.  It checks files, default subtitle order, 3 subtitle
tracks with expected cue counts, MKV font attachments and the audio policy:
  * MP4: H.264 + AAC, three mov_text tracks
  * MKV: H.264 + FLAC (preferred) or AAC, ASS + 2 SRT tracks, embedded fonts

Usage (ffmpeg/ffprobe must be on PATH, or pass --ffmpeg-dir):
  python tools/verify_delivery.py --final-dir output/BV.../final --basename BV...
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
    r = subprocess.run(
        [ffprobe, "-v", "error", "-show_format", "-show_streams", "-of", "json", path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("ffprobe failed for %s: %s" % (path, r.stderr.strip()[:500]))
    return json.loads(r.stdout)


def count_cues(ffmpeg, path, index):
    r = subprocess.run(
        [ffmpeg, "-v", "error", "-i", path, "-map", "0:s:%d" % index, "-f", "srt", "-"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        return None
    return r.stdout.count("-->")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--final-dir", required=True)
    ap.add_argument("--basename", required=True)
    ap.add_argument("--ffmpeg-dir", default=None)
    ap.add_argument("--strict", action="store_true",
                    help="treat missing report.md / ass_preview.png as failures")
    args = ap.parse_args()

    fd = os.path.abspath(args.final_dir)
    b = args.basename
    ffmpeg = find_tool(os.path.join(args.ffmpeg_dir, "ffmpeg.exe") if args.ffmpeg_dir else None, "ffmpeg")
    ffprobe = find_tool(os.path.join(args.ffmpeg_dir, "ffprobe.exe") if args.ffmpeg_dir else None, "ffprobe")
    fails, warns, passed = [], [], [0]

    def ok(cond, msg, warn=False):
        if cond:
            print("[OK] " + msg)
            passed[0] += 1
        else:
            (warns if warn else fails).append(msg)
            print(("[WARN] " if warn else "[FAIL] ") + msg)
        return bool(cond)

    core = ["%s.softsub.mkv" % b, "%s.softsub.mp4" % b, "%s.softsub.probe.json" % b,
            "%s.zh-CN.srt" % b, "%s.zh-CN.vtt" % b, "%s.bilingual.srt" % b,
            "%s.bilingual.vtt" % b, "%s.bilingual.ass" % b, "%s.ja-raw.srt" % b,
            "%s.ja-raw.vtt" % b, "stats.json"]
    optional = ["report.md", "ass_preview.png"]
    for f in core:
        p = os.path.join(fd, f)
        ok(os.path.isfile(p) and os.path.getsize(p) > 0, "exists: %s" % f)
    for f in optional:
        ok(os.path.isfile(os.path.join(fd, f)), "exists: %s" % f, warn=not args.strict)
    if fails:
        print("VERIFY_FAIL (missing core files)")
        return 1

    stats = json.load(open(os.path.join(fd, "stats.json"), "r", encoding="utf-8-sig"))
    exp_bi = int(stats.get("bilingual_cues", 0))
    exp_zh = int(stats.get("zh_cues", 0))
    exp_ja = int(stats.get("asr_segments", 0))
    print("STATS preset=%s zh=%s bilingual=%s asr=%s" %
          (stats.get("style_preset"), exp_zh, exp_bi, exp_ja))
    ok(exp_bi > 0 and exp_zh > 0 and exp_ja > 0 and exp_bi == exp_ja,
       "stats counts sane (bilingual == ASR segments)")

    for ext, audio_required in (("mp4", "aac"), ("mkv", None)):
        path = os.path.join(fd, "%s.softsub.%s" % (b, ext))
        try:
            info = probe(ffprobe, path)
        except Exception as exc:
            ok(False, "%s probe failed: %s" % (ext, exc))
            continue
        streams = info.get("streams", [])
        v = [s for s in streams if s.get("codec_type") == "video"]
        a = [s for s in streams if s.get("codec_type") == "audio"]
        subs = [s for s in streams if s.get("codec_type") == "subtitle"]
        att = [s for s in streams if s.get("codec_type") == "attachment"]
        ok(len(v) == 1 and v[0].get("codec_name") in ("h264", "hevc"),
           "%s video is H.264/HEVC codec=%s (%sx%s)" %
           (ext, v[0].get("codec_name"), v[0].get("width"), v[0].get("height"))
           if v else "%s has video" % ext)
        ok(len(a) >= 1, "%s has audio" % ext)
        if a:
            ac = a[0].get("codec_name")
            ok(ac in (("aac",) if audio_required else ("aac", "flac")),
               "%s audio codec = %s" % (ext, ac))
            print("     audio: %s %s Hz %s ch" % (ac, a[0].get("sample_rate"), a[0].get("channels")))
        ok(len(subs) == 3, "%s has 3 subtitle tracks (got %d)" % (ext, len(subs)))
        if subs:
            want_codec = "mov_text" if ext == "mp4" else "ass"
            ok(subs[0].get("codec_name") == want_codec,
               "%s default subtitle codec = %s" % (ext, subs[0].get("codec_name")))
            ok(int(subs[0].get("disposition", {}).get("default", 0)) == 1,
               "%s first subtitle track is default" % ext)
            if ext == "mkv":
                ok(all(s.get("codec_name") == "subrip" for s in subs[1:]),
                   "MKV secondary subtitle tracks are subrip")
        if subs:
            got = [count_cues(ffmpeg, path, i) for i in range(min(3, len(subs)))]
            exp = [exp_bi, exp_zh, exp_ja]
            ok(got == exp, "%s cue counts = %s (expected %s)" % (ext, got, exp))
            titles = [s.get("tags", {}).get("title") for s in subs[:3]]
            print("     subtitle titles:", titles)
        if ext == "mkv":
            ok(len(att) >= 2 and all(s.get("codec_name") == "ttf" for s in att[:2]),
               "MKV has >= 2 embedded TTF fonts (got %d)" % len(att))
            print("     attachments:", [s.get("tags", {}).get("filename") for s in att])
            ok(a and a[0].get("codec_name") in ("flac", "aac"),
               "MKV uses FLAC where available, otherwise AAC")
        print("     size=%s duration=%s" % (info.get("format", {}).get("size"),
                                            info.get("format", {}).get("duration")))

    # Compare raw cue count in the plain files as well.
    for rel, expected in (("%s.zh-CN.srt" % b, exp_zh), ("%s.ja-raw.srt" % b, exp_ja),
                          ("%s.bilingual.srt" % b, exp_bi)):
        n = open(os.path.join(fd, rel), "r", encoding="utf-8-sig").read().count("-->")
        ok(n == expected, "plain SRT %s has %d cues (expected %d)" % (rel, n, expected))

    print("SUMMARY: %d passed, %d failed, %d warnings" %
          (passed[0], len(fails), len(warns)))
    print("VERIFY_PASS" if not fails else "VERIFY_FAIL")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
