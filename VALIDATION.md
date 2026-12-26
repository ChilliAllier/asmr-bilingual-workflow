# 自检记录（v1.2.1）

日期：2026-12-26  
环境：Windows，Python 3.9.1，yt-dlp 2026.12.12，ffmpeg/ffprobe 8.1.2 essentials，fontTools 4.58.1。

## v1.2.1 许可补丁

- 仅新增根目录 MIT `LICENSE`、README License 说明、`workflow.json`/`MANIFEST.json` 的许可证
  元数据与发布包；Python 工具和命令行行为未改动，沿用 v1.2.0 的实测结果。
- 发布包重新计算 SHA-256；`LICENSE` 纳入 MANIFEST。无外部工具、字体二进制、Cookie 或真实媒体。

## v1.2 新增：整夹 / 字幕-only / HEVC 直通

- `bilibili_favorites.py --list-only`：用本机已登录 B站 cookie 对一个小型测试收藏夹（2 条）
  实测，`FAVORITES_INVENTORY_OK count=2 selected=2 duplicates=0`，退出 0；
  `favorites_inventory.json` 写出 schema/kind/source_url/entries。未下载任何媒体。
- `bilibili_favorites.py --subtitle-only --limit 1`：实测一条约 212 秒的收藏视频，
  退出 0，`BILIBILI_PREPARE_DONE mode=subtitles-only prepared=1 failed=0`；
  `input/BV.../` 仅有 5,261,596 字节的 `.m4a`，没有视频文件；manifest
  `mode=subtitles-only`、`deliverables=subtitle-files-only`、`jobs[0].video={}`、`failures=[]`。
- `bilibili_favorites.py --mode original --limit 1`：同一测试视频，退出 0，prepared=1，
  `video.format_id=30064`、HEVC 候选未被选为默认、输出 18,298,942 字节的
  `BV1bW411B7qn.720p30.avc.mp4` + 5,261,596 字节 AAC `.m4a`；没有重编码。
- `bilibili_favorites.py --mode still --image examples/sample_cover.png --limit 1`：
  退出 0，prepared=1；manifest 记录 image 路径，`video={}`，input 只有 5,261,596 字节 AAC。
- 多 P 清单：`bilibili_favorites.py --list-only --parts all --url
  https://www.bilibili.com/video/BV1PW421c7SB` → `SOURCE_INVENTORY_OK entries=2`，
  prefix 为 `BV1PW421c7SB_p1` / `BV1PW421c7SB_p2`。
- 纯逻辑单测（导入脚本模块）：重复 BV 去重/`--limit`、从模拟 formats 中选最高 H.264 而排除
  HEVC 候选、FLAC 30251 优先于 AAC 30280、video label 归一化为 `1080p60` →
  `V12_UNIT_TESTS_PASS`。真实测试条目是 AAC-only，FLAC 分支由该单测覆盖选择逻辑。
- `verify_subtitle_only.py`：把既有真实字幕（local_20200309_asmr）只复制字幕/stats/report
  到一个无媒体的 final 目录 → `SUMMARY: 11 passed, 0 failed, 0 warnings` /
  `SUBTITLE_ONLY_VERIFY_PASS`，退出 0；向同一目录放入一个假 `bad_media.mp4` 后重新运行 →
  `SUBTITLE_ONLY_VERIFY_FAIL`，退出 1（验证“final 不能有媒体”的反向用例）。
- HEVC 直通（v1.2 纳入）：真实本地 `local_20240116_makoto` 源为 HEVC Main / 1280×720 /
  `hvc1`；`mux_softsub.py` + `verify_delivery.py` 通过，`VERIFY_PASS`，
  34 passed / 0 failed / 0 warnings，MP4 仍为 HEVC `hvc1`，未转码。
- 整夹工具只准备源并写 manifest，不调用 ASR/翻译/渲染；如名单巨大，用户可按条或按 `--limit`
  分批。失败条目记录为 failures 并返回非 0；没有绕过平台权限。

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
