#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Render a video from one given image + audio + hard-burned ASS subtitles.

The whole point of this mode is that no original video footage is needed.  The
image is looped, scaled/cropped to the ASS PlayRes (default 1920x1080), the ASS
subtitles are burned in with libass, and audio is attached.  Default output is
MP4 (H.264 + AAC).  For a lossless-audio MKV, use --audio-codec copy with an
mkv output path when the source audio is already lossless (e.g. Bilibili FLAC).

Example:
  python tools/render_still_video.py \
    --image assets/my_cover.png \
    --audio work/BVxxxx.flac.m4a \
    --ass work/final/BVxxxx.bilingual.ass \
    --out work/final/BVxxxx.still.mp4 \
    --title "ASMR 中日双语"
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
        raise RuntimeError("ffprobe failed for %s: %s" % (path, r.stderr.strip()[:500]))
    return json.loads(r.stdout)


def load_font_files(style_config, preset_key):
    with open(style_config, "r", encoding="utf-8-sig") as fh:
        cfg = json.load(fh)
    if "presets" in cfg:
        key = preset_key or cfg.get("active")
        if key not in cfg["presets"]:
            raise SystemExit("unknown preset: %s" % key)
        files = cfg["presets"][key].get("font_files", [])
    else:
        key = "(legacy)"
        files = cfg.get("font_files", [])
    base = os.path.dirname(os.path.abspath(style_config))
    out = [f if os.path.isabs(f) else os.path.join(base, f) for f in files]
    for f in out:
        if not os.path.isfile(f):
            raise SystemExit("font file missing: %s" % f)
    return key, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", required=True, help="given background image (PNG/JPG/WebP/...)")
    ap.add_argument("--audio", required=True, help="audio file (FLAC/AAC/WAV/etc.)")
    ap.add_argument("--ass", required=True, help="styled bilingual ASS to burn in")
    ap.add_argument("--out", required=True, help="output .mp4 or .mkv")
    ap.add_argument("--style-config", default=os.path.join(ROOT, "subtitle_style.json"))
    ap.add_argument("--preset", default=None)
    ap.add_argument("--fonts-dir", default=None,
                    help="if set, use all .ttf/.otf in this dir (overrides style-config fonts)")
    ap.add_argument("--ffmpeg-dir", default=None)
    ap.add_argument("--size", default="1920x1080")
    ap.add_argument("--fps", type=int, default=15)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--x264-preset", default="medium")
    ap.add_argument("--audio-codec", choices=("aac", "copy"), default="aac")
    ap.add_argument("--audio-bitrate", default="192k")
    ap.add_argument("--fit", choices=("cover", "contain"), default="cover")
    ap.add_argument("--title", default=None)
    args = ap.parse_args()

    m = re.fullmatch(r"(\d+)x(\d+)", args.size)
    if not m:
        raise SystemExit("--size must be WIDTHxHEIGHT, e.g. 1920x1080")
    width, height = int(m.group(1)), int(m.group(2))
    for name, p in (("image", args.image), ("audio", args.audio), ("ass", args.ass)):
        if not os.path.isfile(p):
            raise SystemExit("missing %s: %s" % (name, p))
    out_path = os.path.abspath(args.out)
    out_dir = os.path.dirname(out_path)
    os.makedirs(out_dir, exist_ok=True)
    ext = os.path.splitext(out_path)[1].lower()
    if ext not in (".mp4", ".mkv"):
        raise SystemExit("--out must end in .mp4 or .mkv")

    ffmpeg = find_tool(os.path.join(args.ffmpeg_dir, "ffmpeg.exe") if args.ffmpeg_dir else None, "ffmpeg")
    ffprobe = find_tool(os.path.join(args.ffmpeg_dir, "ffprobe.exe") if args.ffmpeg_dir else None, "ffprobe")

    audio_info = probe(ffprobe, args.audio)
    audio_streams = [s for s in audio_info.get("streams", []) if s.get("codec_type") == "audio"]
    if not audio_streams:
        raise SystemExit("no audio stream in %s" % args.audio)
    duration = float(audio_info.get("format", {}).get("duration") or 0)
    if duration <= 0:
        raise SystemExit("cannot read audio duration")
    src_codec = audio_streams[0].get("codec_name")
    if args.audio_codec == "copy" and ext == ".mp4" and src_codec != "aac":
        raise SystemExit("MP4 copy needs AAC source; use --audio-codec aac or output .mkv for FLAC copy")
    if args.audio_codec == "aac" and ext == ".mp4":
        pass

    if args.fonts_dir:
        font_files = [os.path.join(args.fonts_dir, f) for f in sorted(os.listdir(args.fonts_dir))
                      if f.lower().endswith((".ttf", ".otf"))]
        key = "(custom --fonts-dir)"
        for f in font_files:
            if not os.path.isfile(f):
                raise SystemExit("font file missing: %s" % f)
    else:
        key, font_files = load_font_files(args.style_config, args.preset)
    if not font_files:
        raise SystemExit("no font files to load for libass")

    tmp = tempfile.mkdtemp(prefix="_still_render_")
    try:
        # libass filter paths are safest as simple relative names from the cwd.
        shutil.copyfile(args.ass, os.path.join(tmp, "sub.ass"))
        fdir = os.path.join(tmp, "fonts")
        os.makedirs(fdir)
        for f in font_files:
            shutil.copyfile(f, os.path.join(fdir, os.path.basename(f)))

        if args.fit == "cover":
            geometry = ("scale=%d:%d:force_original_aspect_ratio=increase,crop=%d:%d"
                        % (width, height, width, height))
        else:
            geometry = ("scale=%d:%d:force_original_aspect_ratio=decrease,"
                        "pad=%d:%d:(ow-iw)/2:(oh-ih)/2:color=black"
                        % (width, height, width, height))
        vf = geometry + ",setsar=1,ass=sub.ass:fontsdir=fonts"

        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
               "-loop", "1", "-framerate", str(args.fps), "-i", os.path.abspath(args.image),
               "-i", os.path.abspath(args.audio),
               "-vf", vf, "-map", "0:v:0", "-map", "1:a:0",
               "-t", ("%.3f" % duration),
               "-c:v", "libx264", "-preset", args.x264_preset, "-tune", "stillimage",
               "-crf", str(args.crf), "-pix_fmt", "yuv420p", "-r", str(args.fps)]
        if args.audio_codec == "aac":
            cmd += ["-c:a", "aac", "-b:a", args.audio_bitrate]
        else:
            cmd += ["-c:a", "copy"]
        cmd += ["-metadata:s:a:0", "language=jpn"]
        if args.title:
            cmd += ["-metadata", "title=" + args.title]
        if ext == ".mp4":
            cmd += ["-movflags", "+faststart"]
        cmd += [out_path]

        print("PRESET", key, "| fonts:", ", ".join(os.path.basename(x) for x in font_files), flush=True)
        print("Rendering %.1fs at %dfps %dx%d -> %s" % (duration, args.fps, width, height, out_path), flush=True)
        r = subprocess.run(cmd, cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print(r.stderr[-3000:], file=sys.stderr)
            raise SystemExit("ffmpeg failed (exit %d)" % r.returncode)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    info = probe(ffprobe, out_path)
    v = [s for s in info.get("streams", []) if s.get("codec_type") == "video"]
    a = [s for s in info.get("streams", []) if s.get("codec_type") == "audio"]
    s = [s for s in info.get("streams", []) if s.get("codec_type") == "subtitle"]
    if not v or v[0].get("codec_name") != "h264" or not a:
        raise SystemExit("output verification failed: missing H.264 video or audio")
    if s:
        raise SystemExit("unexpected extra soft subtitle streams in still render")
    print("STILL_VIDEO_OK %s | %sx%s %s | video=%s audio=%s | container_duration=%s" %
          (out_path, v[0].get("width"), v[0].get("height"), v[0].get("avg_frame_rate"),
           v[0].get("codec_name"), a[0].get("codec_name"), info.get("format", {}).get("duration")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
