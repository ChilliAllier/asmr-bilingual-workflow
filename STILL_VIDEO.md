# 给定图片 + 烧录字幕的静态视频 / 纯音频模式

v1.1.0 新增；v1.2.0 增加优先于它的 **`--subtitle-only`（只输出字幕）**：
该选项生效时即使有图片也**不渲染静态视频**，只交付字幕文件（见 Runbook 1.1）。适用于：

- 用户给了一张背景图，**不想下载原视频**（YouTube / nicoch / Bilibili / 本地视频都可用）；
- 输入只有音频（ASR 后拿到字幕），需要生成一个可直接播放的视频；
- 想让成品不再携带原画面/原视频轨道，只保留音频 + 字幕画面。

## 默认策略

1. **给了背景图 → 优先做静态图视频**。不需要下载原视频画面，只需要音频用于转写与成片。
   - 主成品：`*.still.mp4`（H.264 1920×1080、15 fps、AAC 192k、烧录双语 ASS）
   - 如源音频有 FLAC（或想保留源音频编码），可另生成 `*.still.mkv`（H.264 + FLAC 直接复制）。
2. **纯音频但没有给图** → 不生成视频；交付音轨 + `*.bilingual.srt/vtt/ass`、
   `*.zh-CN.srt/vtt`、`*.ja-raw.srt/vtt`、`stats.json`、`report.md`，明确告诉用户没有视频轨。
   请用户给一张图后再运行本脚本，**不要擅自选图或用纯黑图冒充**。
3. 仍需要原画面的软字幕模式：继续用 `mux_softsub.py` 生成 `*.softsub.mkv/mp4`（见 Runbook 第 8–9 步）；
   静态图模式**不需要** `mux_softsub.py`，也不需要下载原视频画面。

## 前提

- 已完成 `build_subtitles.py`，有包含样式与时间轴的 `*.bilingual.ass`；
- 有 ASR/封装用的音轨（Bilibili 有 FLAC 则用 FLAC，没有则 AAC；YouTube/nico/本地则为取得的最佳音频）；
- 已在 `assets/fonts/` 按 active 预设放好字体，或显式给 `--fonts-dir`；
- 有 ffmpeg（libx264 + libass）。`render_still_video.py` 会自动从 `subtitle_style.json`
  active 预设读取字体；也可以 `--preset` 指定预设。`--fonts-dir` 若给出会覆盖预设。

## 生成静态图视频

```powershell
$Image = 'D:\media\my_cover.png'       # 用户给定的图片
$AudioForAsr = $FlacInput              # 有 FLAC 用它；否则 $AacInput / 本地音轨
$Pkg = 'C:\handoff\asmr_bilingual_workflow_v1.2.1'

& python -X utf8 "$Pkg\tools\render_still_video.py" `
  --image $Image `
  --audio $AudioForAsr `
  --ass "$FinalDir\$Prefix.bilingual.ass" `
  --out "$FinalDir\$Prefix.still.mp4" `
  --style-config "$Pkg\subtitle_style.json" `
  --title "$Title 中日双语"
```

- 默认 `--size 1920x1080`，与 ASS 的 PlayRes 一致；**不要随意改小**（ASS 不会自动缩放坐标）。
- 默认 `--fit cover`：等比放大铺满 1920×1080 并居中裁切；不想裁切就加 `--fit contain`
  （其余区域黑边）。
- 默认 `--fps 15 --crf 18 --x264-preset medium --audio-codec aac --audio-bitrate 192k`。
  可通过参数调节；静态图 + 字幕用 15fps 足够、体积也小。
- 脚本会把 ASS 字幕用 libass **烧录进画面**，而不是新增软字幕轨；输出没有 subtitle stream。
- 字幕字体通过 active 预设的 `font_files` 自动定位；若报字体缺失，按 `assets/fonts/README.md`
  安装，或用 `--fonts-dir` 指向字体所在目录（目录内放 `.ttf/.otf`）。

可选：保留 FLAC 无损音轨的 MKV 版本（不重新编码音频）：

```powershell
& python -X utf8 "$Pkg\tools\render_still_video.py" `
  --image $Image --audio $FlacInput `
  --ass "$FinalDir\$Prefix.bilingual.ass" `
  --out "$FinalDir\$Prefix.still.mkv" `
  --style-config "$Pkg\subtitle_style.json" `
  --audio-codec copy
```

- `--audio-codec copy` 只在容器支持源音频编码时用；`.mkv` 可存 FLAC/Opus/AAC 等，`.mp4` 用 `copy`
  时要求源音频已是 AAC。默认 MP4 的 `aac` 是重新编码（静态图模式本来就重新编码视频）；
  **MKV + `copy` 的 FLAC 才是无损保留**。
- 对 Bilibili：有 FLAC 时建议同时交付 `*.still.mkv`（FLAC）和 `*.still.mp4`（兼容）。
  YouTube/本地若源音频不是 FLAC，就没有所谓“无损版”，默认 `*.still.mp4` 即可。

## 校验

```powershell
& python -X utf8 "$Pkg\tools\verify_still_video.py" `
  --video "$FinalDir\$Prefix.still.mp4" --audio $AudioForAsr

# 可选：从某个有字幕的时间点抽一帧，人眼确认真有烧录文字
& (Join-Path $FFmpegDir 'ffmpeg.exe') -ss 1.5 -i "$FinalDir\$Prefix.still.mp4" -frames:v 1 `
  -y "$FinalDir\ass_preview.png"
```

- `verify_still_video.py` 应输出 `STILL_VERIFY_PASS`：1 条 H.264；1920×1080；
  1 条音频（aac/flac/opus/vorbis/mp3）；0 条软字幕；可选音频时长对比 ±2s。
- 仍需运行 `check_font_coverage.py`（与软字幕模式相同），确保中文/日文字体 0 缺字。
- **请在至少一个有字幕的时间点抽帧查看**，确认文字烧录正确且可读；如果抽到的时间没有字幕，
  换到 `*.bilingual.srt` 里第一条 cue 的时间。`ass_preview.png` 可作为报告配图。
- 静态图成品不再使用 `verify_delivery.py` 的 softsub 检查；`verify_delivery.py` 只验证原画面
  软字幕 MKV/MP4。

## 报告应写

- 图片路径、画幅策略（cover/contain）、尺寸/fps/CRF、音频编码（AAC/FLAC copy）；
- 生成的主静态视频文件及大小；若有 FLAC 版本也列出；
- `STILL_VERIFY_PASS` 与抽帧检查结论；
- 若是纯音频且没有图片：说明只交付了音频+字幕、暂无视频。
