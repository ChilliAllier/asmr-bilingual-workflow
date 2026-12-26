# 输入来源适配：Bilibili / nicoch / YouTube / 本地

v1.2.0 起，`AGENT_RUNBOOK.md` 的探测→转写→翻译→字幕→校验流程适用于单个视频、整个
Bilibili 收藏夹、nicoch、YouTube、本地文件；字幕-only 选项适用于所有来源。
**只要拿到音轨，从 `AGENT_RUNBOOK.md` 第 5 步（ChickenRice）继续即可。**
如果用户给了一张背景图，不需要下载原视频画面：只取音轨，然后按 [STILL_VIDEO.md](STILL_VIDEO.md)
生成“给定图片 + 烧录字幕 + 音频”的视频即可。

公共变量沿用 Runbook：

```powershell
$Pkg   = 'C:\handoff\asmr_bilingual_workflow_v1.2.0'
$Work  = 'C:\ASMR-Work'
$InDir = Join-Path $Work 'input'
$YtDlp = 'C:\Tools\yt-dlp\yt-dlp.exe'
$FFmpegDir = 'C:\Tools\ffmpeg\bin'
$Prefix = 'src_xxxxxxxx'   # 输出文件名前缀，任意安全字符；例如 yt_abc123 / nico_ch123_456 / local_myaudio
```

## 1. Bilibili

详见 `AGENT_RUNBOOK.md` 第 3–4、8 步。要点：

- 多 P：`--no-playlist` + URL `?p=N`；未指定只做 P1 并说明。
- 格式化选择：视频-only 最高兼容 H.264；音频有 `30251` FLAC 就优先 FLAC，没有则 `30280` AAC。
- 用 `--cookies $Cookies`（本机 Netscape cookie 文件）；不要输出 Cookie。
- 只有音频、且有给定图片 → 跳过视频轨下载，直接用 `$FlacInput`/`$AacInput` 渲染静态图视频。
- **只要字幕**：`--subtitle-only` / `--mode subtitles-only` 的优先级最高；只取 ASR 音轨，
  不下载视频轨、不渲染、不封装，`final/` 只有字幕文件/统计/报告。

### 1.1 整个 Bilibili 收藏夹（v1.2.0）

收藏夹 URL（或旧的 `https://www.bilibili.com/medialist/detail/ml<id>`）可用新工具一次性
准备整个列表，支持私有收藏夹（cookie 只下载当前账号本来可见的条目）：

```powershell
$FavUrl = 'https://space.bilibili.com/<mid>/favlist?fid=<fid>&ftype=create'
$FavWork = Join-Path $Work 'favorites\fav_<fid>'

# 先枚举、不下载；看 favorites_inventory.json
python -X utf8 "$Pkg\tools\bilibili_favorites.py" --url $FavUrl `
  --work-root $FavWork --list-only --cookies $Cookies --yt-dlp $YtDlp

# 整个收藏夹作为原视频（最高兼容 H.264 + 音频；默认夹内每个多P只做 P1）
python -X utf8 "$Pkg\tools\bilibili_favorites.py" --url $FavUrl `
  --work-root $FavWork --mode original `
  --cookies $Cookies --yt-dlp $YtDlp --ffmpeg-dir $FFmpegDir

# 只输出字幕：只下载音频，不下载视频轨、不渲染、不封装
python -X utf8 "$Pkg\tools\bilibili_favorites.py" --url $FavUrl `
  --work-root $FavWork --subtitle-only `
  --cookies $Cookies --yt-dlp $YtDlp --ffmpeg-dir $FFmpegDir
```

- `--parts first|all`：默认 `first`（多 P 视频只做 P1）；想连同夹内多 P 视频全部分 P 处理才加
  `--parts all`。`--limit N` 只建议用于预演/分块，整夹默认不限制。重复 BV 自动去重。
- `--mode still --image <png>` 也可配合整夹：只下载音频，之后逐条用给定图片跑 `render_still_video.py`。
- 产出 `<work-root>/manifest.json`（jobs + failures + mode/deliverables）、
  `favorites_inventory.json`、`NEXT_STEPS.md`、每个 job 的 `output/<prefix>/job.json`。
  对每个 job，按 Runbook 第 5–7 节 ASR→翻译→字幕；`original` 才用 `video.path` 封装，
  `still` 才渲染，`subtitles-only` 只交付字幕并跑 `verify_subtitle_only.py`。
- 私有/失效/无权限条目会记入 `failures` 且命令返回非 0；不要尝试绕过权限。
  本工具只准备源，不会自动 ASR/翻译/渲染。Cookie 只传路径，不写入清单/报告。

## 2. nicoch（Niconico Channel / Channel Plus）

目标 URL 可能是：

- 传统频道：`https://ch.nicovideo.jp/<channel>/video`
- 单视频页：`https://www.nicovideo.jp/watch/sm...`（也可含频道视频）
- Channel Plus：`https://nicochannel.jp/...`

### 登录与能力

- 会员限定/付费内容必须使用**已登录且有频道会员权限**的账号；**没有权限就不能下载**。
  `yt-dlp` 的 Cookie 只传递账号本来就能看的内容；本流程不绕过 DRM/付费墙。
- 当前 yt-dlp 2026.12.12 已带 `niconico`、`niconico:channel`、`niconico:live`、
  `niconico:playlist`、`niconico:series`、`NiconicoChannelPlus` 等 extractor；先更新到最新版。
- 优先用浏览器登录态（不要导出到公共日志）：
  ```powershell
  # 关掉占用 Cookie 数据库的浏览器后再试，或导出 Netscape cookies.txt
  $NicoAuth = @('--cookies-from-browser','edge')   # 也可 firefox/chrome
  # 或 $NicoAuth = @('--cookies', 'C:\Secrets\niconico_cookies.txt')
  ```
  B 站 Cookie 不能用于 Niconico，必须单独登录。

### 探测与下载音轨

```powershell
& $YtDlp @NicoAuth --no-warnings --skip-download --dump-single-json $Url > "$InDir\nico_probe.json"
& $YtDlp @NicoAuth --no-warnings --skip-download -F $Url

# 静态图模式只需音轨；让 yt-dlp 选最佳音频（不要强制 -x，避免无谓转码）
& $YtDlp @NicoAuth --ffmpeg-location $FFmpegDir --newline --no-warnings `
  --no-playlist -f 'bestaudio/best' -P $InDir -o "$Prefix.%(ext)s" $Url
```

- 下载后看终端给出的实际文件名，或：
  ```powershell
  $AudioInput = Get-ChildItem $InDir -Filter "$Prefix.*" |
    Where-Object { $_.Extension -in '.m4a','.webm','.opus','.flac','.mp3','.wav' } |
    Sort-Object LastWriteTime -Descending | Select-Object -First 1 -ExpandProperty FullName
  & (Join-Path $FFmpegDir 'ffprobe.exe') -v error -show_entries format=duration:stream=codec_name,codec_type -of default=nw=1 $AudioInput
  ```
- 若无 bestaudio 单文件（只有 HLS），可让 yt-dlp 合并：`-f 'bestaudio/best' --merge-output-format mkv`，
  再把结果当作音频输入（ChickenRice/ffmpeg 会读取其中的音频流）。
- 若返回会员权限/登录错误：确认账号是否真的订阅频道、浏览器是否登录该账号、Cookie 是否有效；
  **仍无权访问时停止，不要尝试绕过。**
- 原视频软字幕（非静态图模式）才需要视频轨：用 `-F` 选 H.264；没有 H.264 时再询问用户是否
  接受 HEVC/AV1 或改用静态图模式。多数频道视频用静态图模式更省事。

## 3. YouTube

```powershell
$YtAuth = @('--cookies-from-browser','edge')   # 公开视频可省略；会员/年龄限制/私有需要已授权登录
& $YtDlp @YtAuth --no-warnings --skip-download --dump-single-json $Url > "$InDir\yt_probe.json"
& $YtDlp @YtAuth --no-warnings --skip-download -F $Url

# 只要音轨（静态图模式）
& $YtDlp @YtAuth --ffmpeg-location $FFmpegDir --newline --no-warnings `
  --no-playlist -f 'bestaudio/best' -P $InDir -o "$Prefix.%(ext)s" $Url
```

- 更新到最新版 yt-dlp；2026 年的 YouTube 常需要 JS challenge 运行时。若报
  `No supported JavaScript runtime` / `PO Token` 问题，安装 **Deno 2.3.0+** 并确保在 PATH，
  必要时配合浏览器 Cookie；详见 yt-dlp 官方 PO Token Guide。不要用过期 yt-dlp。
- `bestaudio` 常见为 `.webm` / Opus。ChickenRice/ffmpeg 可直接解码 Opus/WebM，不需要先转码。
  在 Runbook 第 5 步把 `--audio_suffixes` 改为实际后缀（如 `webm`）。
  渲染静态图 MP4 时 `render_still_video.py` 会用 AAC 输出（这是新编码，不影响 ASR 的源音轨）。
- 不建议默认下载原视频：静态图模式已经够用。若用户要原画面 softsub，再用
  `-F` 选 H.264 视频档并配 `--no-playlist`；playlist 默认不要整列表批量下载。
- 私人/会员/年龄限制视频只能下载当前登录账号本来能看的；无权就停止。

## 4. 本地文件

本地视频、音频不必经 yt-dlp：

```powershell
$LocalSource = 'D:\media\record.flac'    # .flac/.wav/.mp3/.m4a/.webm/.mp4/.mkv 等
$Prefix = 'local_record'
$InDir = Join-Path $Work 'input'
New-Item -ItemType Directory -Path $InDir -Force | Out-Null
& (Join-Path $FFmpegDir 'ffprobe.exe') -v error -show_format -show_streams -of json $LocalSource
```

- **纯音频文件**：直接作为 ChickenRice 的输入（Runbook 第 5 步）；`--audio_suffixes` 填实际后缀。
  有背景图时，`render_still_video.py --audio $LocalSource ...` 直接生成静态图视频。
- **本地视频文件**：若只做静态图+字幕，也不需要抽轨：ChickenRice 和
  `render_still_video.py` 都能从视频文件读取音轨。若做原画面 softsub，需要分别给
  `mux_softsub.py` 传视频轨输入与音频输入；可以先 ffmpeg `-vn -map 0:a:0 -c:a copy` 抽出音轨
  （或直接选一条视频+音频的完整文件作为 `--video` 并 `<audio>` 用同文件，确认 ffprobe 映射正确）。
- 若文件有多个音轨，先用 ffprobe 看清并用 `-map 0:a:N` 指定需要的音轨；本流程默认第一条。
- 本地文件没有 Cookie、代理、平台登录或网络下载步骤。

## 统一原则

- **来源只影响“怎么拿到音频/是否要原视频”；之后的 ASR、翻译、方案 01 字幕、静态图/软字幕
  封装和校验规则完全相同。**
- 用户给了背景图：优先走静态图模式，只拿音轨即可（见 STILL_VIDEO.md）。
- 纯音频且没有图：交付 `音轨 + SRT/VTT/ASS + stats.json + report.md`，并说明“没有视频轨；
  如需视频请给一张图片”。不要用黑色空画面冒充用户给的图。
- 无论来源是什么，都必须把原始 ASR 保持原样、翻译后检查条数/字形覆盖/最终文件。

## 如果 yt-dlp 失败

1. 更新 yt-dlp 和 ffmpeg，确认 PATH/路径正确。
2. 确认 URL 正确、内容未删除/未地区限制、Cookie 属于正确账号且已授权。
3. 需要登录态的站点关掉浏览器再 `--cookies-from-browser`，或导出 `cookies.txt` 用 `--cookies`；
   Cookie 不需要也不能跨站复用。
4. YouTube 的 JS challenge 问题：安装 Deno 2.3+；详见 yt-dlp 的 PO Token Guide。
5. 站点付费/DRM/会员限制：只使用账号本来能访问的下载方式；若无法合法取得，停下来告诉用户，
   不要尝试绕过。若只是画面编码不支持，可改用静态图模式（只需要音轨）。
