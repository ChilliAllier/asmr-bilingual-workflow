# 自检记录（v1.1.0 打包前已执行）

日期：2026-12-24  
环境：Windows，Python 3.9.1，ffmpeg/ffprobe 8.1.2 essentials，fontTools 4.58.1。

## v1.1 新增：静态图渲染 / 纯音频 / 多来源适配

- 在隔离副本（v1.1.0 包 + 临时放入默认 2 个字体到 `assets/fonts/`）中执行：
  - `render_still_video.py --image examples/sample_cover.png --audio examples/sample_audio.m4a
    --ass examples/expected/sample.bilingual.ass --out …/out_still_mp4.mp4 --crf 22`
    → 退出码 0，`STILL_VIDEO_OK`，1920×1080、15 fps、H.264 + AAC，13.000 秒，310,684 字节。
  - `render_still_video.py --image … --audio examples/sample_audio.flac --audio-codec copy
    --out …/out_still_mkv.mkv` → 退出码 0，`STILL_VIDEO_OK`，H.264 + FLAC，13.000 秒，
    289,113 字节（FLAC 直接复制）。
  - `verify_still_video.py` 对上述 MP4 与 MKV 分别运行均 `STILL_VERIFY_PASS`：
    1 条 H.264、1920×1080、1 条音频、0 条软字幕、音频时长匹配。
  - 在 1.5 秒处抽帧并目视确认：画面为合成封面 + 已烧录的中文「晚上好。」/日文「こんばんは。」；
    抽帧 PNG 与包内 `examples/expected/still_preview_sample.png` SHA-256 相同
    （`1e2d9511…bada`，177,398 字节）。
  - 同一个隔离副本中 `check_font_coverage.py` → `FONT_COVERAGE_PASS`（zh 15 / ja 28 unique，
    0 缺字）。脚本会自动读取 active 预设的字体名，`render_still_video.py` 对相对字体路径解析成功。
- 未把合成测试音频/字体二进制放进交付包；只保留合成封面、样例音频和抽帧 PNG 作为示例。
- 多来源适配是文档/命令层面的适配（yt-dlp 支持 niconico:channel / NiconicoChannelPlus /
  YouTube / 本地 ffprobe+ChickenRice 直接输入），没有在本机构建真实的会员频道/YouTube 下载回归；
  静态图路径对本地音频/合成材料已完成实测。

## v1.0 基线回归（仍适用）

- 离线样例 `build_subtitles.py`：4 条中文/双语/日文，默认预设 01。
- 原画面 softsub（合成 13 秒 H.264 + FLAC/AAC）：
  `mux_softsub.py` 自动嵌入相对路径字体，MKV 用 FLAC、MP4 用 AAC；`verify_delivery.py`
  → 32 passed / 0 failed / 2 warnings（样例无 report/preview，正式交付须有）→ `VERIFY_PASS`。
- 真实 FLAC 成品 `BV17YpRzfEYT`：`verify_delivery.py` → 34 passed / 0 failed / 0 warnings。
- AAC-only 成品 `BV1Kz4y1z7Es_p1`：`verify_delivery.py` → 34 passed / 0 failed / 0 warnings。

## 不随包分发

- 包内没有 yt-dlp、ffmpeg/ffprobe、ChickenRice、ASR 模型、字体二进制、Cookie、真实视频/音频
  或实际项目的字幕/翻译；`assets/fonts/` 只有 README 与 SHA256SUMS。
- 包内 `examples/sample_audio.m4a`、`sample_audio.flac`、`sample_cover.png` 与抽帧预览均为
  合成样例（13 秒正弦音 + 抽象封面），不是用户视频内容。
