#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Prepare a Bilibili video or an ENTIRE Bilibili favorites folder for the workflow.

This script only prepares inputs; it does not transcribe, translate, mux or render.
It writes a manifest so the agent can continue with ChickenRice -> translation -> subtitle build.

Modes
-----
original       Original-footage softsub prep: download highest compatible H.264 video-only
               track and copy the best audio. FLAC 30251 is preferred for MKV; AAC 30280 is
               also kept for MP4 compatibility. No re-encoding.
still          Still-image prep: download audio only; no video track.
subtitles-only Same audio-only acquisition, but the downstream delivery is ONLY subtitle
               files: do not download a video track and do not run render_still_video.py or
               mux_softsub.py. --subtitle-only is a shorthand for this mode.
--list-only    Enumerate a favorites folder (or single video pages) without downloading.

Favorites scope
---------------
A favorites URL is an explicit request for the ENTIRE folder (all entries).
Each entry selects only P1 when it is a multi-P video, unless --parts all is passed.
Duplicate BV ids in one favorites list are processed once.
Cookie values are never printed or written to the manifest; pass only a cookie file path.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

SCHEMA = "asmr-bilibili-source-manifest/1.2"
INVENTORY_SCHEMA = "asmr-bilibili-source-inventory/1.2"
BV_RE = re.compile(r"BV[0-9A-Za-z]{10}")


class SourceError(RuntimeError):
    pass


def eprint(*a, **kw):
    print(*a, file=sys.stderr, **kw)


def write_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def find_ytdlp(explicit):
    if explicit:
        p = Path(explicit).expanduser()
        if not p.is_file():
            raise SourceError("yt-dlp not found: %s" % p)
        return str(p)
    for name in ("yt-dlp.exe", "yt-dlp"):
        found = shutil.which(name)
        if found:
            return found
    # Helpful for the standard workspace/package layout.
    here = Path(__file__).resolve()
    for p in (here.parent / "yt-dlp" / "yt-dlp.exe",
              here.parents[1] / "tools" / "yt-dlp" / "yt-dlp.exe",
              here.parents[1] / "yt-dlp" / "yt-dlp.exe"):
        if p.is_file():
            return str(p)
    raise SourceError("yt-dlp not found; pass --yt-dlp or add it to PATH")


def auth_args(args):
    out = []
    if args.cookies:
        p = Path(args.cookies).expanduser()
        if not p.is_file():
            raise SourceError("cookie file not found: %s" % p)
        out += ["--cookies", str(p)]
    if args.proxy:
        out += ["--proxy", args.proxy]
    return out


def run_capture(cmd, timeout=None):
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=timeout, env=env)
    except subprocess.TimeoutExpired as exc:
        raise SourceError("yt-dlp timed out after %s s" % timeout) from exc
    if p.returncode != 0:
        err = p.stderr.decode("utf-8", "replace").strip()
        tail = "\n".join(err.splitlines()[-4:])
        raise SourceError("yt-dlp failed (exit %s): %s" % (p.returncode, tail))
    return p.stdout.decode("utf-8", "replace")


def run_json(cmd, timeout=None):
    out = run_capture(cmd, timeout=timeout)
    # Be tolerant of an accidental leading log line, but a bare JSON document is the norm.
    start = out.find("{")
    if start < 0:
        raise SourceError("yt-dlp produced no JSON")
    try:
        return json.loads(out[start:])
    except json.JSONDecodeError as exc:
        raise SourceError("cannot parse yt-dlp JSON: %s" % exc) from exc


def is_favorites_url(url):
    parsed = urlparse(url)
    host = (parsed.netloc or "").lower()
    path = (parsed.path or "").lower()
    if "favlist" in path and "space.bilibili.com" in host:
        return True
    if "/medialist/detail/ml" in path:
        return True
    if "favlist" in parsed.query.lower() and "bilibili.com" in host:
        return True
    return False


def bv_from(value):
    if not value:
        return None
    m = BV_RE.search(str(value))
    return m.group(0) if m else None


def base_cmd(ytdlp, args):
    cmd = [ytdlp, "--no-warnings", "--socket-timeout", "20"] + auth_args(args)
    if args.ffmpeg_dir:
        cmd += ["--ffmpeg-location", args.ffmpeg_dir]
    return cmd


def fetch_flat_favorites(ytdlp, args):
    cmd = base_cmd(ytdlp, args) + ["--skip-download", "--flat-playlist",
                                   "--dump-single-json", args.url]
    data = run_json(cmd, timeout=args.meta_timeout)
    raw = data.get("entries") or []
    if not raw:
        raise SourceError("favorites folder returned no entries; is it accessible with this login?")
    entries, seen, duplicates = [], set(), []
    for e in raw:
        eid = bv_from(e.get("id")) or bv_from(e.get("url"))
        u = e.get("url") or (("https://www.bilibili.com/video/" + eid) if eid else None)
        if not u:
            continue
        key = eid or str(u)
        if key in seen:
            duplicates.append(key)
            continue
        seen.add(key)
        entries.append({"index": len(entries) + 1, "id": eid or key, "url": u})
    if args.limit and args.limit > 0:
        entries = entries[:args.limit]
    return data, entries, len(raw), duplicates


def fetch_info(ytdlp, args, url):
    cmd = base_cmd(ytdlp, args) + ["--skip-download", "--dump-single-json", url]
    return run_json(cmd, timeout=args.meta_timeout)


def flatten_source(info, args, ytdlp):
    """Return [(page_info, part_no, parts_total), ...] for the requested range."""
    if info.get("_type") == "playlist" and info.get("entries"):
        pages = []
        for i, e in enumerate(info["entries"], 1):
            if not e.get("formats") and e.get("url"):
                e = fetch_info(ytdlp, args, e["url"])
            pages.append((e, i, len(info["entries"])))
        if args.parts == "first":
            pages = pages[:1]
        return pages
    return [(info, None, 1)]


def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return 0.0


def fps_of(f):
    v = _num(f.get("fps"))
    if v > 0:
        return v
    rate = f.get("avg_frame_rate") or "0/0"
    try:
        n, d = str(rate).split("/", 1)
        return float(n) / max(float(d), 1.0)
    except Exception:
        return 0.0


def choose_video_h264(formats):
    cand = []
    for f in formats or []:
        vc = str(f.get("vcodec") or "").lower()
        ac = str(f.get("acodec") or "none").lower()
        if vc.startswith("avc1") and ac in ("none", ""):
            cand.append(f)
    if not cand:
        raise SourceError("no video-only H.264 format; original mode needs a compatible H.264 track")
    return max(cand, key=lambda f: (_num(f.get("height")), fps_of(f),
                                    _num(f.get("tbr")), _num(f.get("filesize_approx")),
                                    _num(f.get("filesize"))))


def choose_audio(formats):
    audio = []
    for f in formats or []:
        ac = str(f.get("acodec") or "none").lower()
        vc = str(f.get("vcodec") or "none").lower()
        if ac not in ("", "none") and vc in ("none", ""):
            audio.append(f)
    flac = [f for f in audio
            if str(f.get("format_id")) == "30251" or "flac" in str(f.get("acodec") or "").lower()]
    aac = [f for f in audio
           if str(f.get("format_id")) == "30280" or "aac" in str(f.get("acodec") or "").lower()]
    flac = max(flac, key=lambda f: (_num(f.get("abr")), _num(f.get("tbr")))) if flac else None
    aac = max(aac, key=lambda f: (_num(f.get("abr")), _num(f.get("tbr")))) if aac else None
    best = flac or aac or (max(audio, key=lambda f: (_num(f.get("abr")), _num(f.get("tbr")))) if audio else None)
    return flac, aac, best


def video_label(f):
    h = int(_num(f.get("height")))
    raw_fps = fps_of(f)
    # Bilibili sometimes exposes 30000/1001 as 29.412; normalize to familiar 30p/60p labels.
    fr = int(round(raw_fps))
    if abs(raw_fps - 29.97) < 1.0:
        fr = 30
    elif abs(raw_fps - 59.94) < 1.0:
        fr = 60
    elif abs(raw_fps - 23.976) < 0.5:
        fr = 24
    return ("%dp%d" % (h, fr)) if h else ("fmt%s" % f.get("format_id"))


def download_one(ytdlp, args, format_id, template, in_dir, out_url, kind):
    cmd = base_cmd(ytdlp, args) + [
        "--newline", "-c", "--no-playlist",
        "-f", str(format_id), "-P", str(in_dir), "-o", template, out_url,
    ]
    print("[%s] download format %s -> %s" % (kind, format_id, template), flush=True)
    env = os.environ.copy()
    env.setdefault("PYTHONUTF8", "1")
    env.setdefault("PYTHONIOENCODING", "utf-8")
    p = subprocess.run(cmd, env=env)
    if p.returncode != 0:
        raise SourceError("yt-dlp download failed for format %s (exit %s)" % (format_id, p.returncode))


def _glob_media(in_dir, pattern):
    hits = [Path(x) for x in glob.glob(str(Path(in_dir) / pattern))]
    return sorted([x for x in hits if x.is_file() and not x.name.endswith((".part", ".ytdl"))],
                  key=lambda x: x.stat().st_size, reverse=True)


def prepare_audio(ytdlp, args, job, chosen):
    """Download audio for the job; returns dict of actual paths."""
    flac, aac, best = chosen
    in_dir = Path(job["input_dir"])
    prefix = job["prefix"]
    url = job["source_url"]
    out = {}
    if args.mode == "original":
        # MKV audio: FLAC where available. MP4 audio: always retain AAC 30280 when offered.
        if flac:
            tmpl = prefix + ".flac.%(ext)s"
            fmt = str(flac.get("format_id"))
            if not _glob_media(in_dir, prefix + ".flac.*"):
                download_one(ytdlp, args, fmt, tmpl, in_dir, url, "audio-flac")
            hits = _glob_media(in_dir, prefix + ".flac.*")
            if not hits:
                raise SourceError("FLAC download finished but file was not found")
            out["flac"] = str(hits[0])
        if aac:
            tmpl = prefix + ".%(ext)s"
            fmt = str(aac.get("format_id"))
            if not (in_dir / (prefix + ".m4a")).is_file():
                download_one(ytdlp, args, fmt, tmpl, in_dir, url, "audio-aac")
            hits = [in_dir / (prefix + ".m4a")] + _glob_media(in_dir, prefix + ".*")
            hits = [p for p in hits if p.is_file() and ("flac" not in p.name.lower())
                    and p.suffix.lower() in (".m4a", ".aac", ".mp3", ".opus")]
            if not hits:
                raise SourceError("AAC download finished but file was not found")
            out["aac"] = str(hits[0])
        if not out:
            raise SourceError("no usable audio format found")
        out["primary"] = out.get("flac") or out.get("aac")
        return out

    # still / subtitles-only: audio is needed for ASR. Prefer FLAC when offered.
    chosen_best = best
    if not chosen_best:
        raise SourceError("no usable audio format found")
    fmtid = str(chosen_best.get("format_id"))
    is_flac = chosen_best is flac or "flac" in str(chosen_best.get("acodec") or "").lower()
    if is_flac:
        tmpl = prefix + ".flac.%(ext)s"
        if not _glob_media(in_dir, prefix + ".flac.*"):
            download_one(ytdlp, args, fmtid, tmpl, in_dir, url, "audio-flac")
        hits = _glob_media(in_dir, prefix + ".flac.*")
        if not hits:
            raise SourceError("FLAC download finished but file was not found")
        out["flac"] = str(hits[0])
        out["primary"] = str(hits[0])
    else:
        tmpl = prefix + ".%(ext)s"
        expected = in_dir / (prefix + ".m4a")
        if not expected.is_file():
            download_one(ytdlp, args, fmtid, tmpl, in_dir, url, "audio-aac")
        hits = [expected] + _glob_media(in_dir, prefix + ".*")
        hits = [p for p in hits if p.is_file() and p.suffix.lower() in (".m4a", ".aac", ".mp3", ".opus")]
        if not hits:
            raise SourceError("AAC download finished but file was not found")
        out["aac"] = str(hits[0])
        out["primary"] = str(hits[0])
    return out


def write_next_steps(path, manifest):
    lines = [
        "# Next steps",
        "",
        "Mode: %s" % manifest["mode"],
        "Manifest: %s" % path,
        "",
    ]
    if manifest["mode"] == "subtitles-only":
        lines += [
            "No video track is needed. Do NOT run render_still_video.py or mux_softsub.py.",
            "Transcribe each job's audio.primary, translate, build subtitles, then deliver",
            "SUBTITLE FILES ONLY (SRT/VTT/ASS + stats.json + report.md).",
            "Validate with verify_subtitle_only.py.",
        ]
    elif manifest["mode"] == "still":
        lines += [
            "Still-image mode: transcribe audio.primary, build ASS, then use",
            "render_still_video.py with the image recorded in job.image.",
            "No original video track was downloaded.",
        ]
    else:
        lines += [
            "Original-footage softsub mode: transcribe audio.primary, build subtitles, then",
            "mux_softsub.py using video.path and audio.flac/audio.aac (audio.primary for MKV).",
        ]
    lines += ["", "Jobs:"]
    for j in manifest.get("jobs", []):
        lines.append("- %s  [%s]  audio=%s" % (j.get("prefix"), j.get("status"),
                                                (j.get("audio") or {}).get("primary")))
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def prepare_job(ytdlp, args, info, root_info, part_no, parts_total, source_url):
    prefix = info.get("id") or (root_info.get("id") or "")
    if not prefix:
        raise SourceError("could not determine prefix/id")
    # Page ids in a multipart playlist are BV..._pN; keep them unchanged.
    if not re.fullmatch(r"BV[0-9A-Za-z]{10}(?:_p\d+)?", prefix):
        raise SourceError("unexpected Bilibili id/prefix: %r" % prefix)
    work_root = Path(args.work_root).resolve()
    in_dir = work_root / "input" / prefix
    out_dir = work_root / "output" / prefix
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    job_url = info.get("webpage_url") or info.get("original_url") or source_url
    formats = info.get("formats") or root_info.get("formats") or []
    job = {
        "prefix": prefix,
        "video_id": root_info.get("id") or prefix,
        "part": part_no,
        "parts_total": parts_total,
        "title": info.get("title") or root_info.get("title"),
        "uploader": info.get("uploader") or root_info.get("uploader"),
        "upload_date": info.get("upload_date") or root_info.get("upload_date"),
        "duration_s": info.get("duration") or root_info.get("duration"),
        "source_url": job_url,
        "mode": args.mode,
        "input_dir": str(in_dir),
        "output_dir": str(out_dir),
        "status": "planned",
        "audio": {},
        "video": {},
    }
    if args.image:
        job["image"] = str(Path(args.image).resolve())
    flac, aac, best = choose_audio(formats)
    seen_audio_ids = []
    for x in (flac, aac, best):
        if x and str(x.get("format_id")) not in seen_audio_ids:
            seen_audio_ids.append(str(x.get("format_id")))
    job["audio"]["available_format_ids"] = seen_audio_ids
    job["audio"]["primary_codec"] = ("flac" if (flac or (best and "flac" in str(best.get("acodec") or "").lower())) else
                                     ("aac" if aac or best else "unknown"))
    try:
        aud = prepare_audio(ytdlp, args, job, (flac, aac, best))
        job["audio"].update(aud)
        if args.mode == "original":
            vf = choose_video_h264(formats)
            label = video_label(vf)
            vid_prefix = prefix + "." + label + ".avc."
            vid_tmpl = vid_prefix + "%(ext)s"
            existing = _glob_media(in_dir, vid_prefix + "*")
            if not existing:
                download_one(ytdlp, args, str(vf.get("format_id")), vid_tmpl, in_dir, job_url, "video-h264")
            existing = _glob_media(in_dir, vid_prefix + "*")
            if not existing:
                raise SourceError("H.264 video download finished but file was not found")
            job["video"] = {
                "format_id": str(vf.get("format_id")),
                "height": vf.get("height"),
                "fps": fps_of(vf),
                "codec": vf.get("vcodec"),
                "path": str(existing[0]),
            }
        job["status"] = "prepared"
    except Exception as exc:
        job["status"] = "failed"
        job["error"] = str(exc)
        eprint("[FAIL] %s: %s" % (prefix, exc))
        if args.fail_fast:
            raise
    write_json(out_dir / "job.json", job)
    return job


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True,
                    help="Bilibili favorites URL, video URL, or old medialist/detail/ml<id> URL")
    ap.add_argument("--work-root", required=True,
                    help="Batch work directory; creates input/<prefix> and output/<prefix>")
    ap.add_argument("--mode", choices=["original", "still", "subtitles-only"], default=None,
                    help="original=video+audio for softsub; still=audio only + image; subtitles-only=audio only, subtitles only")
    ap.add_argument("--subtitle-only", action="store_true",
                    help="shortcut for --mode subtitles-only: no video track downloaded/rendered")
    ap.add_argument("--parts", choices=["first", "all"], default="first",
                    help="For multi-P items: first (default, P1 only) or all")
    ap.add_argument("--limit", type=int, default=0, help="Only process the first N favorite entries (0=all)")
    ap.add_argument("--list-only", action="store_true", help="Only enumerate; do not download anything")
    ap.add_argument("--image", help="Image for still mode; required for --mode still")
    ap.add_argument("--cookies", help="Netscape cookie file path (never written to output)")
    ap.add_argument("--yt-dlp", help="Path to yt-dlp executable")
    ap.add_argument("--ffmpeg-dir", help="Directory containing ffmpeg/ffprobe (passed to yt-dlp)")
    ap.add_argument("--proxy", help="Optional proxy URL for yt-dlp")
    ap.add_argument("--meta-timeout", type=int, default=180, help="Seconds per metadata call (default 180)")
    ap.add_argument("--fail-fast", action="store_true", help="Stop at first failed item")
    args = ap.parse_args(argv)

    if args.mode is None:
        args.mode = "original"
    if args.subtitle_only:
        if args.mode != "original" and args.mode != "subtitles-only":
            ap.error("--subtitle-only conflicts with --mode %s" % args.mode)
        args.mode = "subtitles-only"
    if args.mode == "still" and not args.image:
        ap.error("--mode still requires --image (only audio is downloaded; no video track)")
    if args.image and not Path(args.image).is_file():
        ap.error("--image not found: %s" % args.image)

    try:
        ytdlp = find_ytdlp(args.yt_dlp)
        work = Path(args.work_root).resolve()
        work.mkdir(parents=True, exist_ok=True)
        created = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        favorite = is_favorites_url(args.url)

        if args.list_only:
            if favorite:
                data, entries, raw_count, dups = fetch_flat_favorites(ytdlp, args)
                inv = {
                    "schema": INVENTORY_SCHEMA, "created": created, "kind": "bilibili-favorites",
                    "source_url": args.url, "favorite_id": data.get("id"),
                    "title": data.get("title"), "uploader": data.get("uploader"),
                    "raw_entry_count": raw_count, "selected_entry_count": len(entries),
                    "duplicates": dups, "entries": entries,
                }
                out = work / "favorites_inventory.json"
                write_json(out, inv)
                print("FAVORITES_INVENTORY_OK count=%d selected=%d duplicates=%d -> %s" %
                      (raw_count, len(entries), len(dups), out))
            else:
                info = fetch_info(ytdlp, args, args.url)
                pages = flatten_source(info, args, ytdlp)
                inv = {
                    "schema": INVENTORY_SCHEMA, "created": created, "kind": "single",
                    "source_url": args.url, "title": info.get("title"),
                    "uploader": info.get("uploader"), "entry_count": len(pages),
                    "entries": [{"index": i, "id": p.get("id"),
                                 "url": p.get("webpage_url") or p.get("url")}
                                for p, i, _ in pages],
                    "note": "multi-P: --parts first selects P1 only; --parts all selects all pages",
                }
                out = work / "source_inventory.json"
                write_json(out, inv)
                print("SOURCE_INVENTORY_OK entries=%d -> %s" % (len(pages), out))
            return 0

        manifest = {
            "schema": SCHEMA, "created": created, "source_url": args.url,
            "kind": "bilibili-favorites" if favorite else "single-video",
            "mode": args.mode, "parts": args.parts, "work_root": str(work),
            "deliverables": "subtitle-files-only" if args.mode == "subtitles-only" else
                            ("audio+image for still.mp4" if args.mode == "still" else
                             "original video + audio for softsub"),
            "jobs": [], "failures": [],
        }
        if favorite:
            data, entries, raw_count, dups = fetch_flat_favorites(ytdlp, args)
            manifest.update({"favorite_id": data.get("id"), "favorite_title": data.get("title"),
                             "favorite_uploader": data.get("uploader"),
                             "raw_entry_count": raw_count, "duplicates_skipped": dups})
            # Persist a discovery checkpoint before potentially long downloads.
            write_json(work / "favorites_inventory.json", {
                "schema": INVENTORY_SCHEMA, "created": created, "kind": "bilibili-favorites",
                "source_url": args.url, "favorite_id": data.get("id"), "title": data.get("title"),
                "uploader": data.get("uploader"), "raw_entry_count": raw_count,
                "selected_entry_count": len(entries), "duplicates": dups, "entries": entries,
            })
        else:
            entries = [{"index": 1, "id": bv_from(args.url), "url": args.url}]

        manifest_path = work / "manifest.json"
        for ent in entries:
            eprint("[FAV] %d/%d %s" % (ent["index"], len(entries), ent["id"]))
            try:
                root_info = fetch_info(ytdlp, args, ent["url"])
                pages = flatten_source(root_info, args, ytdlp)
                for info, part_no, parts_total in pages:
                    job = prepare_job(ytdlp, args, info, root_info, part_no, parts_total, ent["url"])
                    manifest["jobs"].append(job)
                    if job.get("status") != "prepared":
                        manifest["failures"].append({"id": ent["id"], "part": part_no,
                                                     "error": job.get("error", "failed")})
                    write_json(manifest_path, manifest)
            except Exception as exc:
                err = {"id": ent.get("id"), "error": str(exc)}
                manifest["failures"].append(err)
                eprint("[FAIL] %s: %s" % (ent.get("id"), exc))
                write_json(manifest_path, manifest)
                if args.fail_fast:
                    break

        write_json(manifest_path, manifest)
        write_next_steps(work / "NEXT_STEPS.md", manifest)
        prepared = sum(1 for j in manifest["jobs"] if j.get("status") == "prepared")
        failed = len(manifest["failures"])
        print("BILIBILI_PREPARE_DONE mode=%s prepared=%d failed=%d manifest=%s" %
              (args.mode, prepared, failed, manifest_path))
        if args.mode == "subtitles-only":
            print("SUBTITLE_ONLY: no video track was requested. Do not render; deliver subtitle files only.")
        return 0 if failed == 0 else 1
    except SourceError as exc:
        eprint("ERROR:", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
