# ASMR 双语软字幕工作流 · Agent 交接包 v1.2.1

更新：2026-12-26  
适用对象：接手 ASMR/日语音频视频的另一个 Agent 或操作者。

> v1.2.1 是许可补丁版：新增根目录 [MIT License](LICENSE)，并在 README、`workflow.json`、
> `MANIFEST.json` 标注；功能与 v1.2.0 相同。

给定来源（Bilibili 单视频 / **整个 Bilibili 收藏夹** / nicoch / YouTube / 本地文件）的音频或视频，工作流可完成：
日语转写 → 简体中文翻译 → 中日双语字幕 → 校验与报告。成片/交付有三种形态：

1. **给定图片 + 烧录字幕（v1.1 起的新默认）**：用户提供一张背景图时，只取音频，
   用图片循环 + 中文双语 ASS 烧录成静态图视频（默认 `*.still.mp4`），不再下载原视频画面。
2. **原画面软字幕**：仍然支持 `*.softsub.mkv` + `*.softsub.mp4`（不重编码原音视频）。
3. **只输出字幕（v1.2.0，`--subtitle-only`）**：只取 ASR 音轨，不下载视频轨、不渲染、不封装；
   `final/` 仅交付字幕文件。

第三方工具、模型、字体二进制、Cookie、实际项目的视频/音频和实际字幕都不打进包里；
`examples/` 里只有合成的 13 秒音频、抽象封面与抽帧预览；依赖详见
[DEPENDENCIES.md](DEPENDENCIES.md)，字体安装见 [assets/fonts/README.md](assets/fonts/README.md)。

## 新版本要点（v1.2.0）

- 新增 `tools/bilibili_favorites.py`：把 **整个 Bilibili 收藏夹**（也支持单个视频 URL）作为原视频/音轨来源。
  自动枚举、去重、按视频建 manifest，支持 `--list-only` 预览清单，以及 `--mode original|still|subtitles-only`。
  整夹 URL 即表示明确授权处理该收藏夹的全部条目；夹内多 P 视频默认只做 P1，`--parts all` 才做全部分 P。
- 新增 **字幕-only 选项**：`bilibili_favorites.py --subtitle-only`（等价 `--mode subtitles-only`）。
  只下载 ASR 所需音轨；**不下载视频轨、不渲染静态图、不 mux**，final 只交付字幕文件。
  新增 `tools/verify_subtitle_only.py` 校验字幕完整且 final 中没有音频/视频媒体文件。
- 支持本地 HEVC 直通：`mux_softsub.py` / `verify_delivery.py` 接受 H.264 **或** HEVC（`hvc1`）视频流复制，
  不为了兼容性擅自转码；Bilibili 下载默认仍选最高兼容 H.264。

## v1.1.0 新增（保留）

- 新增 [INPUT_SOURCES.md](INPUT_SOURCES.md)：Bilibili、**nicoch（Niconico Channel/Channel Plus）**、
  **YouTube**、**本地文件**的探测、登录、下载/输入适配。
- 新增 [STILL_VIDEO.md](STILL_VIDEO.md)：**给定一张图片 + 音频 + 烧录双语字幕**的静态视频模式。
- 新增 `tools/render_still_video.py` 与 `tools/verify_still_video.py`。
- **纯音频适配**：有图 → 生成静态图视频；无图 → 交付音频 + 各字幕格式，明确说明无视频轨。
- 保留原画面软字幕模式：`tools/mux_softsub.py` 仍可用（FLAC→MKV、AAC→MP4、自动嵌字体）。

## 默认规则

| 项目 | 默认 |
|---|---|
| 范围 | 多 P/播放列表先探测；**用户指定哪一部分就只做哪一部分**。未指定时先只做 P1 并在回复中说明，不批量处理其他分P/频道列表。用户明确给 Bilibili 收藏夹 URL 时，视为授权处理整个收藏夹；夹内多 P 默认仍只做 P1（`--parts all` 可做全部） |
| 来源 | Bilibili 视频 / **整个 Bilibili 收藏夹** / nicoch / YouTube / 本地文件，见 `INPUT_SOURCES.md`；只需音轨时不要下载原视频 |
| 只输出字幕 | **`--subtitle-only` 最高优先级**：只取 ASR 音轨，不下载视频轨、不渲染/封装视频；final 只有字幕文件（+stats/report），用 `verify_subtitle_only.py` |
| 用户给背景图 | **优先静态图+烧录字幕**：`*.still.mp4`（可选 `*.still.mkv` FLAC 版）；不需要原视频画面 |
| 纯音频且无图 | 交付音轨+SRT/VTT/ASS+报告，说明暂无视频；请用户给图再做视频 |
| 若无图且要原画面 | 原画面 softsub 模式：MKV 默认 ASS 双语 + 字体附件；MP4 为兼容 `mov_text` 版 |
| 交付语言 | **中日双语**：简体中文在上、日文原始 ASR 在下；另保留单语中文、原始日文轨 |
| 音轨优先级 | 平台提供 FLAC（如 Bilibili `30251`）则优先 FLAC；否则用 yt-dlp 的 `bestaudio/best`。原画面 MKV 音频尽量无损直接复制；静态图默认 MP4 的音频为 AAC（兼容） |
| 视频轨（仅 softsub 模式） | 可用的最高兼容 H.264 档（优先 1080P/60fps；按实际最高）；不重编码 |
| 字幕样式 | `subtitle_style.json` 的 `active`：`01_soft_round_strawberry`「软团子·草莓牛奶」；内含 4 套预设 |
| 字体 | 中文行与日文行分别使用对应字体；默认资源圆体 Medium + M PLUS Rounded 1c Medium |
| 转写 | ChickenRice v1.10，`bfloat16`，`--no_merge_segments`；8GB 显存 OOM 时退回 `int8_float16` 并写明 |
| 命名 | 单 P：`BV...`；多 P：`BV..._pN`；非 B 站来源可用自定义安全前缀（如 `yt_xxx`、`nico_xxx`、`local_xxx`） |

历史用户偏好：`かりん/カリン` 的中文译名用 **花凛**（原始日文轨不改）；新项目以用户指定为准。

## 目录结构

```text
asmr_bilingual_workflow_v1.2.1/
├─ README.md                 本文件
├─ AGENT_RUNBOOK.md          逐步执行手册（主入口，Bilibili 命令为基准）
├─ INPUT_SOURCES.md          nicoch / YouTube / 本地 / Bilibili 输入适配
├─ STILL_VIDEO.md            给定图片烧录字幕的静态视频 + 纯音频模式
├─ DEPENDENCIES.md           外部工具/模型/字体/账号依赖清单（不含二进制）
├─ CHECKLIST.md              执行前后检查清单
├─ CHANGELOG.md              版本与策略记录
├─ VALIDATION.md             自检与回归记录
├─ workflow.json             机器可读阶段/默认策略/输出清单
├─ MANIFEST.json             文件清单与 SHA-256
├─ LICENSE                   MIT License
├─ subtitle_style.json       4 个样式预设 + active + 相对字体路径
├─ tools/
│  ├─ build_subtitles.py     翻译 TSV + ASR segments → SRT/VTT/ASS
│  ├─ mux_softsub.py         原画面：音频+视频+字幕 → 软字幕 MKV/MP4
│  ├─ srt_to_segments.py     ChickenRice SRT → idx/start/end/text JSON
│  ├─ render_still_video.py  图片循环 + 音频 + 烧录 ASS → still.mp4 / still.mkv
│  ├─ verify_still_video.py  静态视频的容器/编码/时长校验
│  ├─ bilibili_favorites.py  单个视频 / 整个 Bilibili 收藏夹准备；--subtitle-only 选项
│  ├─ verify_subtitle_only.py 字幕-only 交付校验（final 不允许有音视频媒体）
│  ├─ check_font_coverage.py 可选 QA：检查当前预设字体缺字（需要 fontTools）
│  └─ verify_delivery.py     原画面软字幕成品的最终交付校验
├─ templates/
│  ├─ report_template.md     交付报告模板
│  └─ translation_guide.md   翻译、专名与断句约定
├─ examples/                 合成的最小输入、参考输出和 sample_cover.png
└─ assets/fonts/             字体安装说明与校验清单（字体二进制不随包分发）
```

## 最小冒烟测试（不需要外部工具）

```powershell
Set-Location 'C:\path\to\asmr_bilingual_workflow_v1.2.1'
python -X utf8 .\tools\build_subtitles.py `
  --video-id sample `
  --segments .\examples\sample_segments.json `
  --translations .\examples\sample_translations.tsv `
  --raw-srt .\examples\sample.ja.srt `
  --raw-vtt .\examples\sample.vtt `
  --out-dir .\examples\check_out `
  --title 'Sample 中日双语'
```

期望：`STYLE_PRESET 01_soft_round_strawberry`，生成 4 条中文/双语字幕和 `stats.json`。
装上字体和 ffmpeg 后，可用 `examples/sample_cover.png` 调 `render_still_video.py` 验证静态图模式：
```powershell
python -X utf8 .\tools\render_still_video.py `
  --image .\examples\sample_cover.png --audio .\examples\sample_audio.m4a `
  --ass .\examples\expected\sample.bilingual.ass --out .\examples\sample.still.mp4
```
（示例音频很小，可按 `VALIDATION.md` 中的合成命令自行生成，或换任何短音频。）

## 一次真实任务的最短路径

1. 按 [DEPENDENCIES.md](DEPENDENCIES.md) 准备工具、Cookie、字体。
2. 按 [INPUT_SOURCES.md](INPUT_SOURCES.md) 按来源取得音频（静态图模式无需视频轨）。
3. 按 [AGENT_RUNBOOK.md](AGENT_RUNBOOK.md) 执行：ASR → 翻译 → `build_subtitles.py`。
4. 有给定图片：按 [STILL_VIDEO.md](STILL_VIDEO.md) 生成 `*.still.mp4` 并校验；
   否则按 Runbook 第 8–9 步取得原视频并封装 softsub，或用纯音频交付。
5. 交付 `final/`：成品视频（若有）、所有 SRT/VTT/ASS、预览图、`report.md`。

## 整夹原视频 / 只输出字幕（v1.2.0 快速用法）

```powershell
# 1) 先只枚举收藏夹，不下载任何东西
python -X utf8 .\tools\bilibili_favorites.py `
  --url 'https://space.bilibili.com/<mid>/favlist?fid=<fid>&ftype=create' `
  --work-root 'D:\ASMR-Work\favorites\fav_<fid>' --list-only `
  --cookies 'C:\Secrets\bilibili_cookies.txt' --yt-dlp 'C:\Tools\yt-dlp\yt-dlp.exe'

# 2a) 整个收藏夹 -> 原视频 + 音频，用于原画面 softsub（不重编码）
python -X utf8 .\tools\bilibili_favorites.py --url '<favorites URL>' `
  --work-root 'D:\ASMR-Work\favorites\fav_<fid>' --mode original `
  --cookies 'C:\Secrets\bilibili_cookies.txt' --yt-dlp 'C:\Tools\yt-dlp\yt-dlp.exe' `
  --ffmpeg-dir 'C:\Tools\ffmpeg\bin'

# 2b) 只输出字幕：仅下载音频，不下载视频轨、不渲染、不封装
python -X utf8 .\tools\bilibili_favorites.py --url '<favorites URL>' `
  --work-root 'D:\ASMR-Work\favorites\fav_<fid>' --subtitle-only `
  --cookies 'C:\Secrets\bilibili_cookies.txt' --yt-dlp 'C:\Tools\yt-dlp\yt-dlp.exe' `
  --ffmpeg-dir 'C:\Tools\ffmpeg\bin'
```

运行后看 `<work-root>\manifest.json`：每个 job 有 `prefix`、`source_url`、`audio.primary`、
（仅 original 模式）`video.path` 和 `status`。之后逐 job 按 Runbook 5→7 做 ASR/翻译/字幕；
`subtitles-only` 模式跳过 7.5、8、9，只跑第 10 节字幕-only QA。整夹工具只准备源文件，
**不会替 Agent 调翻译，也不会自动渲染**。详细规则见 `AGENT_RUNBOOK.md` 第 1.1/1.2 节与
`INPUT_SOURCES.md`。

## 不包含内容与合规

包内只有文本、脚本、配置、合成样例和一张合成封面；**不包含** yt-dlp、ffmpeg/ffprobe、
ChickenRice 与模型、字体二进制、Cookie、实际音视频或实际字幕。Cookie 是凭证：
不要放入交付包、日志或报告。只处理用户有权访问/备份的内容；不绕过 DRM、付费墙或访问控制。

## License

本项目中的脚本、文档和合成示例采用 [MIT License](LICENSE)。

仓库不分发第三方工具、模型、字体、Cookie 或真实音视频素材；这些内容及其使用受各自的上游
许可证和平台条款约束。MIT License 不授予任何第三方视频、音频、转写稿、翻译稿、字体或
商标的使用权。
