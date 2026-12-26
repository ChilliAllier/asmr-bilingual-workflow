# Agent Runbook — Bilibili / nicoch / YouTube / 本地 ASMR → 中日双语字幕（v1.2.1）

本文件是另一个 Agent 的操作入口，以 Bilibili 的具体格式命令为基准。其它来源（nicoch /
YouTube / 本地文件）如何取得音频见 [INPUT_SOURCES.md](INPUT_SOURCES.md)；给定图片的
静态视频和纯音频模式见 [STILL_VIDEO.md](STILL_VIDEO.md)。拿到音频后从第 5 步继续。
按阶段执行，不要跳过“范围确认 / 翻译完整性 / 字体覆盖 / 最终校验”。

## 0. 任务目标与完成标准

给定一个来源（Bilibili 视频 / **整个 Bilibili 收藏夹** / nicoch / YouTube / 本地文件），**先选媒体形态**：

- **只输出字幕（v1.2.0 选项，优先级最高）**：用户说只要字幕、不要下载/渲染视频时，使用
  `--subtitle-only` / `--mode subtitles-only`。只获取 ASR 所需音轨，**不下载视频轨，不运行
  `render_still_video.py` 或 `mux_softsub.py`**；`final/` 只放字幕文件（SRT/VTT/ASS），
  `stats.json`、`report.md` 是审计附件；不得在 `final/` 放音频/视频。用
  `tools/verify_subtitle_only.py` 校验。即使同时给了图片，也以 `--subtitle-only` 为准。
- **用户给了一张背景图 → 优先静态图+字幕**：只需音频；用 `render_still_video.py`
  产出 `*.still.mp4`（H.264/AAC，烧录 ASS），有 FLAC 时可另出 `*.still.mkv`（FLAC copy）。
  **不需要下载原视频画面，也不需要 mux_softsub.py。** 详见 STILL_VIDEO.md。
- **纯音频且没有图**：不生成视频；交付音轨 + 字幕文件，明确说“目前无视频，要视频请给图”。
- **无图、需要原画面软字幕**：走 `mux_softsub.py` 的原画面 softsub 路径（下面的 8–9 步）。

任何模式都共享的字幕/源材料（放 `final/`）：

- `*.bilingual.ass`、`*.bilingual.srt`、`*.bilingual.vtt`
- `*.zh-CN.srt`、`*.zh-CN.vtt`
- `*.ja-raw.srt`、`*.ja-raw.vtt`（原始 ASR，不人工改）
- `stats.json`、`report.md`、`ass_preview.png`
- 另保留 `segments.json`、`zh_translations.tsv` 源材料，便于复核/续做

可选成品：

- **静态图模式**（优先）：`*.still.mp4`（默认 H.264 1920×1080 15fps + AAC 192k，ASS 已烧录）；
  可选 `*.still.mkv`（源音频 FLAC/Opus 时 `--audio-codec copy`）。校验用 `verify_still_video.py`。
- **原画面 softsub 模式**：`*.softsub.mkv`（H.264 + FLAC 优先/AAC + 默认双语 ASS + 2 个字体附件）、
  `*.softsub.mp4`（H.264 + AAC + 3 条 `mov_text`）、`*.softsub.probe.json`。校验用
  `verify_delivery.py`。

**完成标准**：`check_font_coverage.py` 0 缺字；字幕-only 模式 `SUBTITLE_ONLY_VERIFY_PASS`
且 final 内没有音视频；静态图模式 `STILL_VERIFY_PASS`；或原画面 softsub 模式
`VERIFY_PASS`。成品必须经过抽帧/轨道/条数检查；报告记录实际版本、耗时、源格式、媒体形态、
源准备 manifest（整夹批量时）和注意事项。

## 1. 操作边界（先读）

- **分 P 默认真实规则**：多 P 视频如果用户指明只做某 P，就只下载/转写/封装那 P；没指明时
  先只做 **P1** 并在回复中说明“只做了 P1，其他 P 未处理”。不要擅自批量做全部分 P。
- **整个 Bilibili 收藏夹（v1.2.0）**：用户给出收藏夹 URL 即明确授权把**整个收藏夹的全部条目**
  当成原视频来源批量准备；不再只取第一条。使用 `tools/bilibili_favorites.py` 枚举全部条目
  （`--list-only` 可只出清单），用 cookie 访问该账号本来能看的私有收藏夹；不可见/失效项记录为
  failure，不绕过权限。夹内每个多 P 视频仍默认只做 P1，只有显式 `--parts all` 才做该视频全部分 P。
  同一收藏夹内重复 BV 只处理一次；`--limit` 只用于小规模预演/部分处理，默认不传（整夹全量）。
- **HEVC 本地直通**：Bilibili 下载默认仍选最高兼容 H.264；但本地给定 HEVC（如 `hvc1`）视频时，
  不要擅自转成 H.264，`mux_softsub.py` / `verify_delivery.py` 可接受 H.264 或 HEVC 视频流复制，
  并在报告说明实际 codec/tag、提示仅 H.264 设备需要另行转码。
- 用户指定分 P 时，所有 yt-dlp 命令加 `--no-playlist`，URL 加 `?p=N`。
- 原始 ASR（`ja-raw`）只记录模型识别结果，不把错字“修正”进原始轨；中文译名统一写在译文里。
  用户确认的译名优先（例如 `かりん → 花凛`）。
- 不展示、不记录 Cookie 内容；不把 Cookie 文件/登录响应放进交付包或报告。
- 原画面 softsub 模式不重编码视频/音频：直接流复制。静态图模式本来就是用给定图片+字幕
  重新编码成新视频；默认 MP4 音频为 AAC，可另出 MKV `--audio-codec copy` 保留 FLAC。
- 用户给图时默认不再下载原视频画面（只取音轨）；纯音频无图时不要把黑屏/占位图当作用户的图。
- 只下载/处理用户有权访问或备份的内容，不绕过付费墙、DRM 或账号权限；不要公开分发付费内容。
- 不编造转写。严重乱码的句段可译为 `（听不清）` 并在报告说明。
- 字幕-only 模式只跳“视频媒体”；ASR 仍必须跑 ChickenRice 并逐段翻译，不能凭标题生成字幕。

### 1.1 只输出字幕（`--subtitle-only` / `--mode subtitles-only`）

这是所有来源通用的交付选项，优先级高于“给图片→静态图”和“无图→原画面”。语义是：
**只为 ASR 下载/取得音轨；不下载视频轨，不运行 `render_still_video.py`，不运行 `mux_softsub.py`。**
`final/` 只交付 `*.bilingual.ass/.srt/.vtt`、`*.zh-CN.srt/.vtt`、`*.ja-raw.srt/.vtt`、`stats.json`、
`report.md`（可选 QA PNG）；**不得有 mp4/mkv 等任何音视频媒体**。音轨留在 input，不放进 final。

```powershell
# Bilibili 单视频（或下面的收藏夹）用新工具：只下载音频
python -X utf8 "$Pkg\tools\bilibili_favorites.py" `
  --url $PartUrl --work-root $Work --subtitle-only `
  --cookies $Cookies --yt-dlp $YtDlp --ffmpeg-dir $FFmpegDir
# → 看 manifest.json 的 job["audio"]["primary"]，从第 5 节 ChickenRice 继续
```

其他来源或手动 yt-dlp 时：只执行音轨获取，不执行原视频轨下载；跳过 7.5、8、9 节。完成第 7 节
字幕构建和第 10 节 `FONT_COVERAGE_PASS` 后运行：

```powershell
python -X utf8 "$Pkg\tools\verify_subtitle_only.py" --final-dir $FinalDir --basename $Prefix
# 期望：SUBTITLE_ONLY_VERIFY_PASS（final 内没有音频/视频媒体）
```

### 1.2 整个 Bilibili 收藏夹（v1.2.0）

工具：`tools/bilibili_favorites.py`（只需要 Python 标准库 + yt-dlp）。它只负责**准备源**和写
manifest，不替 Agent 转写/翻译/渲染。建议给整夹单独一个工作根：

```powershell
$FavWork = Join-Path $Work 'favorites\fav_<fid>'

# 只枚举清单（不下载）；清单写到 $FavWork\favorites_inventory.json
python -X utf8 "$Pkg\tools\bilibili_favorites.py" `
  --url 'https://space.bilibili.com/<mid>/favlist?fid=<fid>&ftype=create' `
  --work-root $FavWork --list-only --cookies $Cookies --yt-dlp $YtDlp

# 整个收藏夹作为原视频（视频轨最高 H.264 + FLAC 优先/AAC；不重编码）
python -X utf8 "$Pkg\tools\bilibili_favorites.py" `
  --url 'https://space.bilibili.com/<mid>/favlist?fid=<fid>&ftype=create' `
  --work-root $FavWork --mode original `
  --cookies $Cookies --yt-dlp $YtDlp --ffmpeg-dir $FFmpegDir

# 或只输出字幕：仅音轨，不下载视频轨、不渲染、不封装
python -X utf8 "$Pkg\tools\bilibili_favorites.py" `
  --url 'https://space.bilibili.com/<mid>/favlist?fid=<fid>&ftype=create' `
  --work-root $FavWork --subtitle-only `
  --cookies $Cookies --yt-dlp $YtDlp --ffmpeg-dir $FFmpegDir
```

- 收藏夹 URL 即授权**全部条目**（包括私有收藏夹中当前 cookie 账号本来可访问的条目）；
  仅给普通视频 URL 时必须按原来的“未指定分 P 只做 P1”规则。旧 `medialist/detail/ml<id>` URL
  也可用。`--parts all` 才处理夹内多 P 视频的全部分 P；默认 `first` 只做 P1。
- `--limit N` 只用于预演/局部测试（默认 0=整个收藏夹）。`--list-only` 不下载，也不会生成 jobs。
  同一收藏夹的重复 BV 去重；权限不足/已失效条目记录到 `manifest.json` 的 `failures`，进程返回非 0。
- `manifest.json` 每个 job 含 `prefix`、`video_id`、`part`、`parts_total`、`title`、`duration_s`、
  `source_url`、`input_dir`、`output_dir`、`status`、`audio.primary`；`original` 模式还有
  `video.path`、`video.format_id`、`height`、`fps`，以及 `audio.flac`（若平台提供 30251）和
  `audio.aac`。每个 job 的副本在 `output/<prefix>/job.json`。
- 各模式下载内容：
  - `original`（默认）：最高兼容 H.264 视频轨 + 音频；有 FLAC 时同时保留 FLAC 与 AAC，
    无 FLAC 时用 AAC。后续用 `video.path` 与 `audio.flac` / `audio.aac` 调 `mux_softsub.py`。
  - `still`：只音轨；**必须给 `--image`**，manifest 记录路径，后续用 `render_still_video.py`。
  - `subtitles-only`（或 `--subtitle-only`）：只音轨；不下载视频轨、不渲染、不封装；
    只按 1.1 的 subtitle-only 交付与 QA 规则执行。
- **下一步**：按 `manifest.json` 的 `jobs` 逐条做 ChickenRice → 翻译 → `build_subtitles.py`；
  可按 `output/<prefix>/job.json`、`NEXT_STEPS.md` 检查路径。每处理完一条把进展/报告写回。
  整夹工具本身不自动调用 ASR、翻译或渲染，避免越权/无人确认的批量渲染。
- Cookie 只作为 yt-dlp 参数文件使用，绝不写入 manifest/report；下载文件只在 `input/<prefix>/`，
  不要把 Cookie 或 yt-dlp 缓存打进发布包。

## 2. 一次性环境设置

在 PowerShell 中把路径改成实际安装位置（路径都**不是**写死的；仅示例）：

```powershell
$Pkg        = 'C:\handoff\asmr_bilingual_workflow_v1.2.1'
$Work       = 'C:\ASMR-Work'
$YtDlp      = 'C:\Tools\yt-dlp\yt-dlp.exe'
$FFmpegDir  = 'C:\Tools\ffmpeg\bin'
$ChickenRice= 'C:\Tools\ChickenRice'
$Cookies    = 'C:\Secrets\bilibili_cookies.txt'

$VideoId = 'BVxxxxxxxxxx'          # 视频号（不带 URL）
$Part = 1                          # 分P编号
$Prefix = 'BVxxxxxxxxxx_p1'        # 多P：BV..._pN；单P：BV...
$PartUrl = "https://www.bilibili.com/video/$VideoId?p=$Part"
$InDir = Join-Path $Work "input\$VideoId"
$OutDir = Join-Path $Work "output\$Prefix"
$FinalDir = Join-Path $OutDir 'final'
New-Item -ItemType Directory -Path $InDir,$OutDir,$FinalDir -Force | Out-Null
```

1. 安装 [DEPENDENCIES.md](DEPENDENCIES.md) 中的必需工具，确认 `yt-dlp`、`ffmpeg`、`ffprobe`、
   ChickenRice 可用，且已有带频道/画质权限的 Cookie（或不带 Cookie 也能取到所需档位）。
2. 把字体安装到 `assets/fonts/`（见 [assets/fonts/README.md](assets/fonts/README.md)）。
3. 预检：
   ```powershell
   & $YtDlp --version
   & (Join-Path $FFmpegDir 'ffmpeg.exe') -version | Select-Object -First 1
   & (Join-Path $FFmpegDir 'ffprobe.exe') -version | Select-Object -First 1
   Test-Path $Cookies
   Test-Path (Join-Path $Pkg 'assets\fonts\ResourceHanRoundedCN-Medium.ttf')
   Test-Path (Join-Path $Pkg 'assets\fonts\MPLUSRounded1c-Medium.ttf')
   & nvidia-smi --query-gpu=name,memory.total,memory.free --format=csv,noheader
   ```
   本机实测：RTX 4070 Laptop 8GB / i7-14650HX / 16GB RAM，ChickenRice `bfloat16` 可跑 ~1.8h
   音频（约 4–5 分钟）。显存不足时改用 `int8_float16`。
4. 如果代理可用，可在 yt-dlp 命令加 `--proxy http://127.0.0.1:7890`（或其他代理地址）；
   不可用时不要卡住，测试环境直连 B 站也成功。

## 3. 探测与范围确认

```powershell
$Probe = Join-Path $Work "$VideoId.probe.json"
& $YtDlp --cookies $Cookies --no-warnings --skip-download --dump-single-json $VideoIdUrl `
  | Set-Content -LiteralPath $Probe -Encoding UTF8
```

（单视频的 `$VideoIdUrl = "https://www.bilibili.com/video/$VideoId"`。）

用 Python 读取：
```powershell
python -X utf8 -c "import json; d=json.load(open(r'$Probe',encoding='utf-8-sig')); print(d.get('_type'), d.get('id'), d.get('title')); print('duration', d.get('duration')); print('entries', [(e.get('id'), e.get('title'), e.get('duration')) for e in (d.get('entries') or [])])"
```

- `_type == "playlist"` 且有 `entries` → 多 P：列出每个分 P 的 id、标题、时长，按用户范围选。
  未指定时只做 P1 并在回复里说明。
- 单 P 的 yt-dlp id 通常是 `BV...`；多 P 条目 id 是 `BV..._pN`。**`$Prefix` 必须与实际文件名一致**。
- 查格式：
  ```powershell
  & $YtDlp --cookies $Cookies --no-warnings --no-playlist -F $PartUrl
  ```
  只选视频轨（`vcodec != none`、`acodec == none`）和音频轨。
- 记录：标题、UP 主、上传日期、时长、分 P 范围、实际格式 id 到报告。

## 4. 下载音轨（默认优先 FLAC）

**选择规则：有 `30251` FLAC 就用 FLAC；否则用 `30280` AAC。**
有 FLAC 时还要另外下载 AAC `30280` 给 MP4 兼容版（不转码，直接流复制）。

```powershell
# 1) 视听轨列表里是否有 30251（FLAC）
& $YtDlp --cookies $Cookies --no-warnings --no-playlist -F $PartUrl

# 2) 有 FLAC 时：
& $YtDlp --cookies $Cookies --ffmpeg-location $FFmpegDir --newline --no-warnings `
  -c --no-playlist -f 30251 -P $InDir -o "$Prefix.flac.%(ext)s" $PartUrl
#   Bilibili 的 FLAC 可能落在 .flac.m4a 容器里；用 ffprobe 确认为 flac。
$FlacInput = Get-ChildItem $InDir -Filter "$Prefix.flac.*" |
  Where-Object { $_.Extension -in '.m4a','.flac' } | Select-Object -First 1 -ExpandProperty FullName
& (Join-Path $FFmpegDir 'ffprobe.exe') -v error -select_streams a:0 `
  -show_entries stream=codec_name,sample_rate,channels,bits_per_raw_sample -of default=nw=1 $FlacInput

# 3) 始终下载平台 AAC 30280（MP4 兼容版；没有 FLAC 时它也是 ASR 输入）：
& $YtDlp --cookies $Cookies --ffmpeg-location $FFmpegDir --newline --no-warnings `
  -c --no-playlist -f 30280 -P $InDir -o "$Prefix.%(ext)s" $PartUrl
$AacInput = Join-Path $InDir "$Prefix.m4a"
```

- 若 `-F` 没有 `30251`：跳过第 2 步，令 `$FlacInput = $null`。
- 不建议依赖 `-f ba/b` 自动猜：虽然 yt-dlp 通常会把 FLAC 选为 bestaudio，但显式 `30251` 更明确。
- 不要用 AAC 转码/重采样来制造 FLAC，也不要删掉 AAC 源。
- 下载后确认文件存在；如果 Cookie 鉴权/链接过期，重新探测/下载，不要复用过期链接。

## 5. ChickenRice 转写

```powershell
$AudioForAsr = if ($FlacInput) { $FlacInput } else { $AacInput }
$AsrStem = [IO.Path]::GetFileNameWithoutExtension($AudioForAsr)   # 例: BV...flac 或 BV...
$AsrSrt = Join-Path $OutDir "$AsrStem.srt"
$AsrVtt = Join-Path $OutDir "$AsrStem.vtt"
$Segments = Join-Path $OutDir 'segments.json'

Push-Location $ChickenRice
.\infer.exe --device=cuda --compute_type=bfloat16 --task=transcribe `
  --audio_suffixes=m4a --sub_formats=srt,vtt,txt --overwrite --log_level=INFO `
  --no_merge_segments --output_dir="$OutDir" $AudioForAsr
Pop-Location

& python -X utf8 "$Pkg\tools\srt_to_segments.py" --srt $AsrSrt --out $Segments
```

- `--no_merge_segments` 保留自然句段，避免把多句合成 20 秒长字幕。
- 如果输入后缀不是 `.m4a`，把 `--audio_suffixes` 改成实际后缀（或重命名输入）。
- 若 bfloat16 OOM：用 `int8_float16` 重跑到单独的子目录，必须写入报告并说明与 bfloat16 的差异；
  不要把降精度悄悄当成默认。
- 日志会显示 VAD 语音时长/占比与分块数；把这些和 ASR 用时、句段数写入报告。
- 原始 ASR 有低声误识是常态；不要假设它已经校订。

## 6. 翻译（Agent 的核心人工步骤）

读取 `segments.json`（`idx/start/end/text`），以每个 idx 为单位翻译成自然简体中文。

输出 `$OutDir\zh_translations.tsv`：每行 `idx<TAB>中文译文`，idx 从 1 连续覆盖所有段。
**不要跳段/合段/重新编号**（之后的时间轴继承 ASR 句段）。句内切分由脚本完成。

```powershell
$Translations = Join-Path $OutDir 'zh_translations.tsv'
```

质量要求（也见 [templates/translation_guide.md](templates/translation_guide.md)）：

- 每行一个译段，不能含真实换行；不添加原文没有的信息；不要翻译 `idx`。
- 专名/称呼统一；遇到用户指定译名必须照用（本项目历史：`かりん / カリン → 花凛`）。
- ASR 明显误识时结合上下文意译；实在不可辨写 `（听不清）` 并在报告列出。
- 译文要朗读通顺、适合字幕；避免超出字体覆盖的生僻字符/其他语言字母。
- 检查完整性（应该输出 `missing []`）：
  ```powershell
  python -X utf8 -c "import json; s=json.load(open(r'$Segments',encoding='utf-8')); t={int(l.split('\t',1)[0]) for l in open(r'$Translations',encoding='utf-8-sig') if l.strip()}; print('missing', [x['idx'] for x in s if x['idx'] not in t])"
  ```

## 7. 生成字幕（样式默认方案 01）

```powershell
& python -X utf8 "$Pkg\tools\build_subtitles.py" `
  --video-id $Prefix `
  --segments $Segments --translations $Translations `
  --raw-srt $AsrSrt --raw-vtt $AsrVtt `
  --out-dir $FinalDir --title "$Title 中日双语"
```

期望输出：`STYLE_PRESET 01_soft_round_strawberry`、`zh-CN`/`ja-raw`/`bilingual` 的 SRT/VTT 与
`bilingual.ass`、`stats.json`。脚本会校验译文非空且未缺失。

- 方案 01 为默认 active。**要换预设：编辑 `subtitle_style.json` 的 `active` 为**
  `02_healing_letter_peach` / `03_sweet_pop_mint` / `04_marshmallow_lavender`；
  不要只对 `build_subtitles.py` 传 `--preset` 而让 mux 仍读 old active（字体附件会不匹配）。
- `stats.json` 记录 `zh_cues`、`bilingual_cues`、`asr_segments`、时长等；后续 QA 会用它。

## 7.5 给定图片时的默认产物：静态图 + 烧录字幕

若任务指定 `--subtitle-only`，**跳过本节**（即使给了图片也只交字幕）。
如果用户给了一张背景图（`$Image`），或任务本身是“纯音频+图片”，**不要下载原视频画面，
也不要走第 8–9 步的 mux_softsub**。直接用本包新增脚本生成“图片 + 烧录双语字幕 + 音频”的
静态视频（详细参数/纯音频规则见 [STILL_VIDEO.md](STILL_VIDEO.md)）：

```powershell
$Image = 'D:\media\given_cover.png'        # 用户给定的图片
& python -X utf8 "$Pkg\tools\render_still_video.py" `
  --image $Image --audio $AudioForAsr `
  --ass "$FinalDir\$Prefix.bilingual.ass" `
  --out "$FinalDir\$Prefix.still.mp4" `
  --style-config "$Pkg\subtitle_style.json" `
  --title "$Title 中日双语"
```

- 默认 H.264 1920×1080、15 fps、CRF 18、AAC 192k；ASS 被烧录进画面（无软字幕轨）。
- 用户图片默认按 `--fit cover` 铺满 1080p；不想裁切用 `--fit contain`。
- 若源音频是 FLAC/Opus 等，可另出无损复制音频的 `*.still.mkv`：
  同一个脚本加 `--audio-codec copy --out "$FinalDir\$Prefix.still.mkv"`。
- **纯音频且没有图片**：不要渲染黑屏；交付音轨 + 字幕文件，说明暂无视频、请给图片。
- 静态图完成后跳到第 10 节里“静态图成品 QA”；不需要 `verify_delivery.py` 或尾部 softsub 解码。

## 8. 下载视频轨（H.264，最高兼容档）——仅原始画面 softsub 模式

> 若已按 7.5 生成给定图片视频，本步和第 9 步可以跳过。非 Bilibili 来源的取流方法见
> [INPUT_SOURCES.md](INPUT_SOURCES.md)；只需视频的 H.264 兼容档。

从探测结果的 `formats` 里只选 **视频-only** 的 H.264（`vcodec` 以 `avc1` 开头，`acodec=none`）。
优先级：最高分辨率 → 最高 fps → 更高码率/更大文件。不要选 HEVC/AV1 作默认（兼容性差）。

常见格式 id（不同视频可能不同，必须以实际 `-F` 为准）：

- `30116`：1080P 60帧 H.264
- `30112`：1080P 高码率 H.264（可能只有 30fps）
- `30080`：1080P 标准 H.264
- `30064`：720P H.264（视频最高只有 720P 时使用）

```powershell
#  $VideoFormatId = 30116 / 30112 / 30064 ...
#  $VideoInput = Join-Path $InDir "$Prefix.1080p60.avc.mp4"   # 自行按档位命名
& $YtDlp --cookies $Cookies --ffmpeg-location $FFmpegDir --newline --no-warnings `
  -c --no-playlist -f "$VideoFormatId" --write-info-json `
  -P $InDir -o "$Prefix.<resolution>.avc.%(ext)s" $PartUrl
```

下载后用 ffprobe 确认 codec/size/duration。DASH 视频轨只有画面没有音频，是预期行为。
如果实际最高只有 720P/30fps，就在报告明确写“没有 1080P/60fps，按最高可用 H.264 档”。
**本地给定 HEVC 源（v1.2.0）**：不强制转 H.264；`mux_softsub.py` / `verify_delivery.py`
已接受 H.264 或 HEVC 流复制。验证 MP4 的 HEVC tag 应为 `hvc1`，并在报告注明仅 H.264 设备需另行转码。

## 9. 封装原画面软字幕（FLAC→MKV，AAC→MP4；自动嵌字体，仅 softsub 模式）

把第 4/7/8 步的实际路径填进参数；下面的 PowerShell 分支可直接使用：

```powershell
$Common = @(
  '--video', $VideoInput,
  '--zh-srt', (Join-Path $FinalDir "$Prefix.zh-CN.srt"),
  '--ja-srt', (Join-Path $FinalDir "$Prefix.ja-raw.srt"),
  '--bilingual-srt', (Join-Path $FinalDir "$Prefix.bilingual.srt"),
  '--bilingual-ass', (Join-Path $FinalDir "$Prefix.bilingual.ass"),
  '--out-dir', $FinalDir, '--basename', $Prefix,
  '--title', "$Title 中日双语"
)
if ($FlacInput) {
  & python -X utf8 "$Pkg\tools\mux_softsub.py" --audio $FlacInput --audio-mp4 $AacInput @Common
} else {
  & python -X utf8 "$Pkg\tools\mux_softsub.py" --audio $AacInput @Common
}
```

- `mux_softsub.py` 会从 `subtitle_style.json` 的 active 预设读取 `font_files`（相对配置目录解析）
  并将字体作为 TTF 附件嵌入 MKV；`--font-file` 仍可追加。
- v1.2.0 起脚本接受本地 HEVC `hvc1` 直通（不转码）；下载得到的 Bilibili 默认仍优先选 H.264。
- MKV 音频 = `--audio`（FLAC 优先）；MP4 音频 = `--audio-mp4`（平台 AAC）。两者均 `-c:a copy`。
- 若没有 FLAC，必须走 else 分支（同一个 AAC 用于 MP4/MKV）。
- 封装脚本会先自检并写出 `*.softsub.probe.json`；失败时检查字体路径、ffmpeg、音频参数。

## 10. 最终 QA

无论哪种媒体形态，先跑默认预设的字形覆盖：

```powershell
& python -X utf8 "$Pkg\tools\check_font_coverage.py" `
  --style-config "$Pkg\subtitle_style.json" `
  --zh-srt "$FinalDir\$Prefix.zh-CN.srt" --ja-srt "$FinalDir\$Prefix.ja-raw.srt"
```

覆盖率输出必须是 `FONT_COVERAGE_PASS`。

### 10A. 静态图成品（给定图片时的默认）

```powershell
# 主 MP4
& python -X utf8 "$Pkg\tools\verify_still_video.py" `
  --video "$FinalDir\$Prefix.still.mp4" --audio $AudioForAsr --ffmpeg-dir $FFmpegDir
# 可选的无损音频 MKV
& python -X utf8 "$Pkg\tools\verify_still_video.py" `
  --video "$FinalDir\$Prefix.still.mkv" --audio $AudioForAsr --ffmpeg-dir $FFmpegDir

# 从有字幕的时间点抽一帧，人眼确认烧录文字可读
$PreviewTime = 1.5   # 换成 *.bilingual.srt 第一条 cue 的中间时间
& (Join-Path $FFmpegDir 'ffmpeg.exe') -ss $PreviewTime -i "$FinalDir\$Prefix.still.mp4" `
  -frames:v 1 -y "$FinalDir\ass_preview.png"
```

- 两个视频都应有 `STILL_VERIFY_PASS`：1 条 H.264、1920×1080、1 条音频、0 条软字幕；
  时长与 `$AudioForAsr` 差 ≤2 秒。实际字幕是否正确需看 `ass_preview.png` 抽帧确认。
- 若纯音频且没有图片（只交付字幕+音频）：没有 `*.still.*`，在报告中写明“无视频轨、需用户给图”。

### 10B. 原画面软字幕成品（仅 softsub 模式）

```powershell
& python -X utf8 "$Pkg\tools\verify_delivery.py" `
  --final-dir $FinalDir --basename $Prefix --ffmpeg-dir $FFmpegDir

# 可选：尾部解码 5 秒
& (Join-Path $FFmpegDir 'ffmpeg.exe') -v error -sseof -5 `
  -i "$FinalDir\$Prefix.softsub.mkv" -map 0:v:0 -map 0:a:0 -f null -
```

- 必须是 `VERIFY_PASS`。它期望 MKV 有 3 条字幕轨（ASS 双语默认 + 2 条 SRT）与 ≥2 个 TTF 附件；
  MP4 有 3 条 mov_text。字幕轨条数 = `stats.json` 的 `[bilingual_cues, zh_cues, asr_segments]`。
- 若同时交付原画面 MP4/MKV，用其中的 `*.softsub.mkv`（或任一软字幕视频）取一帧作
  `ass_preview.png`；也可用 ffmpeg 的 `ass` 滤镜 + 背景色源渲染，但不要伪造预览。
- 若换了预设或改了译文，必须重新 build → 重新 mux（或重新 render still）→ 再 verify。

### 10C. 字幕-only 成品（`--subtitle-only` / `--mode subtitles-only`）

```powershell
python -X utf8 "$Pkg\tools\verify_subtitle_only.py" --final-dir $FinalDir --basename $Prefix
# 必须是 SUBTITLE_ONLY_VERIFY_PASS
```

- 它核对 7 个字幕文件（双语/单语/日文 SRT+VTT 以及双语 ASS）的条数、`stats.json` 一致性，
  并强制 `final/` 内**没有任何音频/视频文件**（`.mp4`、`.mkv`、`.m4a`、`.mp3` 等）。
- `report.md` 必须写明“字幕-only 模式；未下载视频轨、未渲染/封装视频；音轨仅用于 ASR，仍在
  input”。可把 QA 抽帧 PNG 放 `qa/`；不要为了预览而交付任何视频。
- 不能运行 `render_still_video.py` / `mux_softsub.py` / `verify_still_video.py` /
  `verify_delivery.py` 作为本模式的必需步骤；仍要执行 `check_font_coverage.py`。

把结果写入 `$FinalDir\report.md`（模板：[templates/report_template.md](templates/report_template.md)）。
报告至少包含：**来源（Bilibili/nicoch/YouTube/本地）与媒体模式（still/softsub/audio-only）**、
来源 URL 或本地路径、标题/UP/日期/分P或范围、音轨格式与码率、视频（有则）分辨率/fps、
ASR 用时/句段数、翻译来源与字数、字幕条数、字体覆盖、成品大小、音频编码、校验结论、质量注意项。
静态图模式还需要写用户给的图片路径、`--fit`、分辨率/fps/CRF、是否输出了无损 FLAC MKV。

## 11. 回复用户的格式

用中文简洁回复：来源与处理范围（尤其多P/播放列表只做哪一部分）；采用了静态图还是原画面
softsub（或纯音频无视频）；默认方案与样式；成品链接；音频是 FLAC 还是 AAC；字幕条数；已通过
的校验；已知质量限制。

- 静态图模式：推荐 `*.still.mp4`（普遍可直接播放）；有 FLAC 时也推荐同时给 `*.still.mkv`。
- 原画面 softsub：推荐 `*.softsub.mkv`，提醒 MP4 的 `mov_text` 不保留字体/颜色。
- 不要把 Cookie 或冗长日志贴给用户。
