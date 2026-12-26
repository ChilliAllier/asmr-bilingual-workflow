#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mux local/DASH video + existing audio + subtitles into soft-sub files.

No video/audio re-encoding: the H.264/HEVC video and selected audio source are copied bit-for-bit.
Two containers are produced:
  <basename>.softsub.mp4  -- H.264 or HEVC / AAC + mov_text subtitles
  <basename>.softsub.mkv  -- H.264 or HEVC / AAC or FLAC + soft subtitles

The downloaded Bilibili default remains the highest compatible H.264 track. HEVC is accepted
here for local source passthrough: the codec is copied, never transcoded.

When the best Bilibili audio format is FLAC (30251), pass it as --audio (used by MKV,
bit-for-bit lossless) and pass the platform AAC version (30280) as --audio-mp4 so the
MP4 compatibility copy remains AAC without any re-encoding.

Default bilingual flow (recommended):
  * MP4: bilingual SRT as the default mov_text track, followed by zh-only / ja-only tracks.
  * MKV: styled bilingual ASS as the default track, followed by zh-only / ja-only SRT tracks;
         font files passed with --font-file are embedded as attachments so players such as
         VLC/libass can render Chinese even when the device's default subtitle font lacks
         Simplified Chinese glyphs (the usual cause of tofu/□ boxes).

Backward-compatible simple flow: pass only --zh-srt and --ja-srt; old zh/ja separate tracks
are produced as before.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_STYLE_CONFIG = os.path.join(ROOT, "subtitle_style.json")

TRACK_META = {
    "ass": {"lang_mp4": "zho", "lang_mkv": "chi", "title": "中日双语"},
    "bilingual": {"lang_mp4": "zho", "lang_mkv": "chi", "title": "中日双语"},
    "zh": {"lang_mp4": "zho", "lang_mkv": "chi", "title": "简体中文"},
    "ja": {"lang_mp4": "jpn", "lang_mkv": "jpn", "title": "日本語（ASR原文）"},
}


def find_tool(name):
    found = shutil.which(name)
    if found:
        return found
    candidates = [
        os.path.join(r"C:\xlxz\ffmpeg-8.1.2-essentials_build\bin", name + ".exe"),
        r"C:\Program Files\ffmpeg\bin" + "\\" + name + ".exe",
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    raise FileNotFoundError("Could not find %s; pass --ffmpeg-dir or add it to PATH" % name)


def run(cmd):
    print("\n$", " ".join('"%s"' % x if " " in x else x for x in cmd), flush=True)
    p = subprocess.run(cmd)
    if p.returncode != 0:
        raise SystemExit("Command failed with exit code %d" % p.returncode)


def probe(ffprobe, path):
    cmd = [ffprobe, "-v", "error", "-print_format", "json",
           "-show_format", "-show_streams", path]
    p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if p.returncode != 0:
        raise SystemExit("ffprobe failed for %s: %s" % (path, p.stderr[-1000:]))
    return json.loads(p.stdout)


def stream_summary(info):
    out = {"format": {k: info.get("format", {}).get(k) for k in
                      ("format_name", "duration", "size", "bit_rate")}, "streams": []}
    for s in info.get("streams", []):
        if s.get("codec_type") in ("video", "audio", "subtitle", "attachment"):
            tags = s.get("tags") or {}
            out["streams"].append({
                "index": s.get("index"),
                "type": s.get("codec_type"),
                "codec": s.get("codec_name"),
                "profile": s.get("profile"),
                "width": s.get("width"),
                "height": s.get("height"),
                "fps": s.get("avg_frame_rate") or s.get("r_frame_rate"),
                "sample_rate": s.get("sample_rate"),
                "channels": s.get("channels"),
                "duration": s.get("duration"),
                "tags": {k: v for k, v in tags.items() if k in ("language", "title", "handler_name", "filename", "mimetype")},
                "disposition": s.get("disposition"),
            })
    return out


def add_track_options(cmd, tracks, idx_to_input, lang_field, codec_kind):
    """Append -metadata:s:s:i and -disposition:s:i for tracks in output order."""
    for out_i, key in enumerate(tracks):
        meta = TRACK_META[key]
        lang = meta["lang_mp4"] if codec_kind == "mp4" else meta["lang_mkv"]
        cmd += ["-metadata:s:s:%d" % out_i, "language=" + lang,
                "-metadata:s:s:%d" % out_i, "title=" + meta["title"],
                "-disposition:s:%d" % out_i, "default" if out_i == 0 else "0"]
    return cmd


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--audio", required=True)
    ap.add_argument("--audio-mp4", default=None,
                    help="optional alternative audio for MP4 only (e.g. AAC when --audio is FLAC)")
    ap.add_argument("--zh-srt", default=None, help="Simplified Chinese track")
    ap.add_argument("--ja-srt", default=None, help="raw Japanese ASR track")
    ap.add_argument("--bilingual-srt", default=None,
                    help="bilingual SRT; becomes the default MP4 subtitle track")
    ap.add_argument("--bilingual-ass", default=None,
                    help="styled bilingual ASS; becomes the default MKV subtitle track")
    ap.add_argument("--font-file", action="append", default=[],
                    help="font file to embed in MKV as attachment (repeatable)")
    ap.add_argument("--style-config", default=DEFAULT_STYLE_CONFIG,
                    help="active style preset with font_files (used when --font-file is omitted)")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--basename", required=True)
    ap.add_argument("--title", default=None, help="optional container title")
    ap.add_argument("--ffmpeg-dir", default=None)
    args = ap.parse_args()

    # If no explicit font is passed, embed the font files of the active preset.
    if not args.font_file and os.path.isfile(args.style_config):
        with open(args.style_config, "r", encoding="utf-8-sig") as fh:
            cfg = json.load(fh)
        if "presets" in cfg:
            active = cfg.get("active")
            preset = cfg["presets"].get(active, {})
            print("ACTIVE_STYLE", active, preset.get("name", ""))
        else:
            preset = cfg
        fonts = list(preset.get("font_files") or
                     ([preset["font_file"]] if preset.get("font_file") else []))
        config_dir = os.path.dirname(os.path.abspath(args.style_config))
        args.font_file = [f if os.path.isabs(f) else os.path.normpath(os.path.join(config_dir, f))
                          for f in fonts]
        if args.font_file:
            print("AUTO_EMBED_FONTS", " | ".join(os.path.basename(x) for x in args.font_file))

    if not any([args.zh_srt, args.ja_srt, args.bilingual_srt, args.bilingual_ass]):
        raise SystemExit("at least one subtitle input is required")
    for name, path in [("video", args.video), ("audio", args.audio)]:
        if not os.path.isfile(path):
            raise SystemExit("missing %s: %s" % (name, path))
    if args.audio_mp4 and not os.path.isfile(args.audio_mp4):
        raise SystemExit("missing audio-mp4: %s" % args.audio_mp4)
    for name, path in [("zh-srt", args.zh_srt), ("ja-srt", args.ja_srt),
                       ("bilingual-srt", args.bilingual_srt), ("bilingual-ass", args.bilingual_ass),
                       *[("font-file", f) for f in args.font_file]]:
        if path and not os.path.isfile(path):
            raise SystemExit("missing %s: %s" % (name, path))

    ffmpeg = find_tool("ffmpeg")
    ffprobe = find_tool("ffprobe")
    if args.ffmpeg_dir:
        ffmpeg = os.path.join(args.ffmpeg_dir, "ffmpeg.exe")
        ffprobe = os.path.join(args.ffmpeg_dir, "ffprobe.exe")

    os.makedirs(args.out_dir, exist_ok=True)
    mp4 = os.path.join(args.out_dir, args.basename + ".softsub.mp4")
    mkv = os.path.join(args.out_dir, args.basename + ".softsub.mkv")

    # Build the input order: video, audio, then each provided subtitle file.
    # MKV uses --audio (prefer FLAC); MP4 may use --audio-mp4 (AAC for compatibility).
    mp4_audio = args.audio_mp4 or args.audio
    sub_input_args = []
    sub_inputs = {}
    next_idx = 2
    for key, path in [("ass", args.bilingual_ass), ("bilingual", args.bilingual_srt),
                      ("zh", args.zh_srt), ("ja", args.ja_srt)]:
        if path:
            sub_input_args += ["-i", path]
            sub_inputs[key] = next_idx
            next_idx += 1
    inputs_mp4 = ["-i", args.video, "-i", mp4_audio] + sub_input_args
    inputs_mkv = ["-i", args.video, "-i", args.audio] + sub_input_args

    container_meta = []
    if args.title:
        container_meta += ["-metadata", "title=" + args.title]
    container_meta += ["-metadata:s:a:0", "language=jpn", "-metadata:s:a:0", "title=日本語"]

    # ---------------- MP4: mov_text tracks ----------------
    # Primary preference: bilingual SRT -> zh SRT -> ja SRT -> ASS (converted, last resort).
    if args.bilingual_srt:
        mp4_tracks = ["bilingual"]
    elif args.zh_srt:
        mp4_tracks = ["zh"]
    elif args.ja_srt:
        mp4_tracks = ["ja"]
    else:
        mp4_tracks = ["ass"]
    for k in ("zh", "ja"):
        if k in sub_inputs and k not in mp4_tracks:
            mp4_tracks.append(k)

    cmd_mp4 = [ffmpeg, "-hide_banner", "-y"] + inputs_mp4 + ["-map", "0:v:0", "-map", "1:a:0"]
    for k in mp4_tracks:
        cmd_mp4 += ["-map", "%d:0" % sub_inputs[k]]
    cmd_mp4 += ["-c:v", "copy", "-c:a", "copy", "-c:s", "mov_text"]
    add_track_options(cmd_mp4, mp4_tracks, sub_inputs, "zho", "mp4")
    cmd_mp4 += container_meta + ["-movflags", "+faststart", mp4]
    run(cmd_mp4)

    # ---------------- MKV: ASS styled primary + plain optional tracks ----------------
    # Primary preference: ASS -> bilingual SRT -> zh SRT -> ja SRT.
    if args.bilingual_ass:
        mkv_tracks = ["ass"]
    elif args.bilingual_srt:
        mkv_tracks = ["bilingual"]
    elif args.zh_srt:
        mkv_tracks = ["zh"]
    else:
        mkv_tracks = ["ja"]
    for k in ("zh", "ja"):
        if k in sub_inputs and k not in mkv_tracks:
            mkv_tracks.append(k)

    cmd_mkv = [ffmpeg, "-hide_banner", "-y"] + inputs_mkv + ["-map", "0:v:0", "-map", "1:a:0"]
    for k in mkv_tracks:
        cmd_mkv += ["-map", "%d:0" % sub_inputs[k]]
    # All subtitle inputs are already ASS or SRT; stream-copy them into Matroska.
    cmd_mkv += ["-c:v", "copy", "-c:a", "copy", "-c:s", "copy"]
    add_track_options(cmd_mkv, mkv_tracks, sub_inputs, "chi", "mkv")
    cmd_mkv += container_meta
    for n, font in enumerate(args.font_file):
        mimetype = "application/x-truetype-font" if font.lower().endswith(".ttf") else "application/x-truetype-font"
        cmd_mkv += ["-attach", font,
                    "-metadata:s:t:%d" % n, "mimetype=" + mimetype,
                    "-metadata:s:t:%d" % n, "filename=" + os.path.basename(font)]
    cmd_mkv += [mkv]
    run(cmd_mkv)

    # ---------------- Verify both outputs ----------------
    all_summaries = {}
    for label, path in [("mp4", mp4), ("mkv", mkv)]:
        info = probe(ffprobe, path)
        all_summaries[label] = stream_summary(info)
        print("\n=== %s ===" % path)
        print(json.dumps(all_summaries[label], ensure_ascii=False, indent=2))
        v = [s for s in info["streams"] if s["codec_type"] == "video"]
        a = [s for s in info["streams"] if s["codec_type"] == "audio"]
        s = [s for s in info["streams"] if s["codec_type"] == "subtitle"]
        if not v or v[0].get("codec_name") not in ("h264", "hevc"):
            raise SystemExit("unexpected video stream in %s" % path)
        print("video codec:", v[0].get("codec_name"))
        if not a or a[0].get("codec_name") not in ("aac", "flac"):
            raise SystemExit("unexpected audio stream in %s" % path)
        print("audio codec:", a[0].get("codec_name"))
        if len(s) < 1:
            raise SystemExit("no subtitle stream in %s" % path)
        print("subtitle codecs:", [x.get("codec_name") for x in s])

    summary_path = os.path.join(args.out_dir, args.basename + ".softsub.probe.json")
    with open(summary_path, "w", encoding="utf-8") as fh:
        json.dump(all_summaries, fh, ensure_ascii=False, indent=2)
    print("\nWROTE", mp4)
    print("WROTE", mkv)
    print("WROTE", summary_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
