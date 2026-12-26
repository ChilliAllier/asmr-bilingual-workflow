# tools 说明

所有脚本均可从任意当前目录运行（内部按 `__file__` 推导包根目录；输入输出由参数决定）。

| 脚本 | 作用 | 外部依赖 |
|---|---|---|
| `srt_to_segments.py` | 把 ChickenRice 的 SRT 解析成 `idx/start/end/text` JSON | Python 标准库 |
| `build_subtitles.py` | `segments.json` + `translation.tsv` → 单语/双语 SRT、VTT、ASS、统计 | Python 标准库 |
| `mux_softsub.py` | 视频 + 音频 + 字幕 → 软字幕 MKV/MP4，自动嵌入 active 预设字体 | ffmpeg、ffprobe（由 `--ffmpeg-dir` 或 PATH） |
| `render_still_video.py` | 给定图片 + 音频 + 烧录 ASS → 静态图视频（`.mp4` 默认 AAC；`.mkv --audio-codec copy` 可保留 FLAC/Opus） | ffmpeg（libx264、libass）、ffprobe |
| `verify_still_video.py` | 静态图成品 QA：H.264、1920×1080、音频存在、0 条软字幕、音频时长匹配 | ffprobe |
| `check_font_coverage.py` | 检查 active 预设的两个字体是否覆盖中文/日文全部字符 | `fonttools`（`pip install fonttools`） |
| `verify_delivery.py` | 最终 QA：文件、轨序、条数、编码、字体附件、默认轨 | ffmpeg、ffprobe |
| `bilibili_favorites.py` | v1.2：单个 B站视频或**整个收藏夹** → 枚举/建 manifest/按模式下载源；`--subtitle-only` 只取音轨 | Python 标准库、yt-dlp |
| `verify_subtitle_only.py` | v1.2：字幕-only 交付 QA——字幕条数/统计一致，且 final 无任何音/视频媒体 | Python 标准库 |

```powershell
python .\tools\srt_to_segments.py --help
python .\tools\build_subtitles.py --help
python .\tools\mux_softsub.py --help
python .\tools\render_still_video.py --help
python .\tools\verify_still_video.py --help
python .\tools\check_font_coverage.py --help
python .\tools\verify_delivery.py --help
python .\tools\bilibili_favorites.py --help
python .\tools\verify_subtitle_only.py --help
```

`bilibili_favorites.py --subtitle-only`（等价 `--mode subtitles-only`）只取 ASR 音频，
不下载视频轨、不渲染/封装；它本身不调用 ChickenRice 或翻译。`--list-only` 只枚举收藏夹。
整夹 manifest 写到 `--work-root\manifest.json`；默认夹内多 P 只做 P1，`--parts all` 才全做。

`build_subtitles.py` 与 `mux_softsub.py` 省略字体/素材路径时的个别默认值是历史上第一个样例视频的
旧路径，仅作向后兼容；新任务**始终显式传参**，具体命令见 `AGENT_RUNBOOK.md`。
