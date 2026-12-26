# 执行检查清单（v1.2.0）

## 开始前

- [ ] 已读 `AGENT_RUNBOOK.md`、`INPUT_SOURCES.md`、`STILL_VIDEO.md`、`DEPENDENCIES.md`
- [ ] 已确认来源：Bilibili / nicoch / YouTube / 本地文件；URL/本地路径有效
- [ ] 范围明确（哪P/哪些视频/单文件）；多P或播放列表未指定时只做 P1 并说明
- [ ] `yt-dlp` / `ffmpeg` / `ffprobe` / ChickenRice / Python 可用
- [ ] 对应来源的 Cookie/登录态有效，且不会进入报告/包/日志
- [ ] 用户是否给了背景图？若是 → 记住 `$Image`，静态图模式只需音轨
- [ ] 用户是否只要字幕（`--subtitle-only` / `--mode subtitles-only`）？若是 → 只取 ASR 音轨，**不下载视频轨、不渲染静态图、不 mux**；即使同时有图片也不渲染
- [ ] 来源是否整个 Bilibili 收藏夹 URL？若是 → 用 `tools/bilibili_favorites.py`；用户已授权整夹全部条目；先 `--list-only` 核对待处理数；默认夹内多 P 只做 P1，`--parts all` 才全做
- [ ] GPU 可用、显存/磁盘足够；`nvidia-smi` 有输出
- [ ] `assets/fonts/` 已放默认字体（至少方案 01 的 2 个）
- [ ] `subtitle_style.json` active 是预期预设（默认 `01_soft_round_strawberry`）

## 来源与媒体形态

- [ ] 来源命令按 `INPUT_SOURCES.md` 选择；不把 B 站 Cookie 用于 Niconico/YouTube
- [ ] Bilibili：有 `30251` FLAC 优先用 FLAC，否则 `30280` AAC；有 FLAC 时也保留 AAC 给静态图 MP4/兼容版
- [ ] nicoch/YouTube：只取用户要求的条目；会员/付费/限权内容只下载账号本来可见的部分
- [ ] YouTube 若报 JS runtime/PO Token → 更新 yt-dlp、安装 Deno 2.3+、Cookie 修复后再试
- [ ] 本地文件：确认音频轨编号/编码；直接喂 ChickenRice 或 `render_still_video.py --audio`
- [ ] 本地 HEVC 视频：不强行转 H.264；`mux_softsub.py`/`verify_delivery.py` 接受 HEVC 直通，报告写明 codec/tag
- [ ] 用户给了背景图 → **默认静态图+烧录字幕**，不下载原视频
- [ ] 纯音频且无图 → 仅交付音频+字幕，说明暂无视频；不用黑屏/占位图
- [ ] 要原画面 → 才走 softsub 模式

## 阶段检查

- [ ] 探测 JSON 显示来源/标题/时长/分P；符合用户范围
- [ ] 用 ffprobe 确认 FLAC 输入 `codec_name=flac`（Bilibili 文件可能是 `.flac.m4a` 容器）
- [ ] 转写使用 `--task=transcribe --no_merge_segments --compute_type=bfloat16`
- [ ] 记录 ASR 用时、VAD 语音占比、句段数、失败回退情况
- [ ] `segments.json` 的 idx 完整；翻译 TSV 覆盖所有 idx，无缺项
- [ ] 原文中明显误识未擅自回写进 `ja-raw`；中文译名按用户约定（如 かりん→花凛）
- [ ] `build_subtitles.py` 打印正确预设；`stats.json` 有 zh/bilingual/asr 计数
- [ ] 原画面模式：最高兼容 H.264 视频轨；没有重编码
- [ ] 静态图模式：图片由用户给定；`render_still_video.py` 成功输出 `*.still.mp4`
- [ ] 静态图可选 FLAC 版：`--audio-codec copy --out *.still.mkv` 且音频为 FLAC/源编码
- [ ] 原画面 softsub：MKV 有 ASS 默认轨 + 2 条 SRT + 2 个字体附件；MP4 有 3 条 mov_text 轨
- [ ] `check_font_coverage.py` → `FONT_COVERAGE_PASS`
- [ ] 静态图：`verify_still_video.py` → `STILL_VERIFY_PASS`；有字幕的抽帧已人眼确认
- [ ] 原画面 softsub：`verify_delivery.py` → `VERIFY_PASS`；尾部 5 秒解码无错误
- [ ] 字幕-only：`verify_subtitle_only.py` → `SUBTITLE_ONLY_VERIFY_PASS`；final 内无任何 mp4/mkv/m4a/mp3 等音视频
- [ ] 整夹：`manifest.json` 的 `failures` 已处理或说明；jobs 均已逐条完成/标记未处理；未把 `--limit` 预演误当全量
- [ ] 已生成/尝试生成 `ass_preview.png`，失败已说明而非伪造
- [ ] `report.md` 已写入来源、媒体模式、实际参数与质量限制

## 交付前

- [ ] `final/` 内无 Cookie、无临时未用文件、无旧版本混淆
- [ ] 静态图模式推荐 `*.still.mp4`（有 FLAC 可同时给 `*.still.mkv`）
- [ ] 原画面模式推荐 `.softsub.mkv`，并说明 MP4 `mov_text` 不保存字体/颜色
- [ ] 字幕-only 只推荐字幕文件（final 无音视频）；说明未下载视频轨、未渲染/封装视频，音轨仅留在 input
- [ ] 整夹说明实际处理的条目数、跳过的重复/失败项、多 P 范围（默认 P1）和 manifest 路径
- [ ] 说明本次来源与范围（单 P / P1 only / 全部分P / 单文件）
- [ ] 纯音频无图：明确写“没有视频轨；如需视频请给一张图片”
- [ ] 说明 ASR/翻译未逐句听校，以及可辨的质量注意点
