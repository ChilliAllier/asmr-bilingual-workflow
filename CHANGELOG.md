# 版本记录

## v1.2.1 — 2026-12-26

- 新增根目录 `LICENSE`（MIT License，Copyright (c) 2026 ChilliAllier）与 README 的 License 说明。
- `workflow.json` / `MANIFEST.json` 增加 `license: MIT` 元数据并重新生成发布包；功能代码未改动。
- 第三方工具、模型、字体、Cookie、真实音视频与真实字幕不随包分发，不在 MIT 授权范围内。

## v1.2.0 — 2026-12-26

- 新增 `tools/bilibili_favorites.py`：把**整个 Bilibili 收藏夹**作为原视频/音轨来源（也支持单个
  Bilibili 视频 URL）。`--list-only` 只枚举；默认处理收藏夹全部条目、同一夹内重复 BV 去重；
  `--parts first` 默认夹内多 P 仅做 P1，`--parts all` 才做全部分 P；`--limit N` 用于局部预演。
  自动建 `manifest.json`（每 job 的 prefix / source_url / audio.primary / video.path / status），
  并生成 `favorites_inventory.json`、`job.json`、`NEXT_STEPS.md`。
- 新增**字幕-only 选项**：`bilibili_favorites.py --subtitle-only`（等价
  `--mode subtitles-only`）。只下载 ASR 音轨，不下载视频轨、不渲染静态图、不 mux；最终
  `final/` 只交付字幕文件（+stats/report，可选 QA PNG），禁止音频/视频文件。
- 新增 `tools/verify_subtitle_only.py`：检查字幕文件齐全、条数与 `stats.json` 一致，
  并强制 final 中无任何音频/视频媒体；成功标志 `SUBTITLE_ONLY_VERIFY_PASS`。
- `workflow.json` 升到 schema/1.2，增加 `delivery_modes.subtitle-only`、收藏夹适配器与阶段。
- `mux_softsub.py` / `verify_delivery.py` 接受 **H.264 或 HEVC** 视频流直通；本地 HEVC
  （`hvc1`）不再强迫转码（Bilibili 下载默认仍是最高兼容 H.264）。此前的本机局部修复正式纳入包。
- 更新 README、AGENT_RUNBOOK（新增 1.1 字幕-only、1.2 整夹、10C QA）、INPUT_SOURCES、
  STILL_VIDEO、CHECKLIST、报告模板与 VALIDATION。

## v1.1.0 — 2026-12-24

- 新增 `INPUT_SOURCES.md`：Bilibili、**nicoch（Niconico Channel / Channel Plus）**、
  **YouTube**、**本地文件**的输入适配（探测、Cookie/登录、音轨/视频获取或直接输入）。
- 新增 `STILL_VIDEO.md` + `tools/render_still_video.py` + `tools/verify_still_video.py`：
  给定图片 + 音频 + 烧录 ASS 双语字幕的静态视频模式（默认 MP4 H.264/AAC；
  可选 MKV FLAC 直接复制）；纯音频模式也有明确交付路径。
- 默认规则更新：**用户给了图片就优先静态图+字幕，不再下载原视频画面**；
  纯音频无图只交付音频+字幕；仍支持原画面 softsub 模式。
- 静态图默认 1920×1080、15 fps、H.264 CRF 18、AAC 192k（音轨可由 FLAC copy 到 MKV 保持无损）。
- 更新 README、AGENT_RUNBOOK、DEPENDENCIES、CHECKLIST、workflow.json、报告模板与样例。
- 新增合成 `sample_cover.png`、`sample_audio.m4a/.flac`、`expected/still_preview_sample.png`
  作为离线/在线测试素材；它们均为合成内容，不是真实视频。

## v1.0.0 — 2026-12-24

首个独立交接版本。把原工作区已实测的工作流封装为相对路径可移植包。

包含的策略与修复：

- 默认中日双语软字幕，MKV 默认 ASS + 2 个内嵌字体；MP4 默认双语 mov_text + 单语/日文轨。
- 四套字体/配色预设写入 `subtitle_style.json`；默认 `01_soft_round_strawberry`（软团子·草莓牛奶）。
- 音频默认 **FLAC 优先**：有 Bilibili `30251` 时用 FLAC 做 ASR 和 MKV 音轨；MP4 用
  `30280` AAC 兼容轨；两者只流复制。`mux_softsub.py` 新增 `--audio-mp4`。
- `build_subtitles.py` 改为参数化视频前缀/输入/输出，可由其它 Agent 复用；
`ROOT` 根据脚本自身位置推导，不再写死原工作区。
- `mux_softsub.py` 的 `font_files` 相对路径按 `subtitle_style.json` 所在目录解析。
- 新增 `tools/check_font_coverage.py`（可选 `fonttools`）与 `tools/verify_delivery.py`
  （需 ffmpeg/ffprobe）作为 QA 门禁。
- 多 P 范围规则：未指定只做 P1 并说明；用户指定哪 P 做哪 P。
- 改名规则记录：`かりん/カリン` 的中文译名按用户要求为 **花凛**；原文轨保持原样。

本包不包含第三方工具/模型/字体/Cookie/实际项目媒体与字幕；依赖清单见 `DEPENDENCIES.md`。
