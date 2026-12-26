# {{VIDEO_ID}} 工作流处理报告

日期：{{YYYY-MM-DD}}  
来源：{{Bilibili / nicoch / YouTube / 本地文件}} — {{URL 或本地路径}}  
范围：{{单P / 仅 P1 / P1-Pn / 单文件}}  
标题：{{TITLE}}  
作者/UP：{{CREATOR}}  
上传日期：{{UPLOAD_DATE}}（本地文件可写文件时间）  
时长：{{DURATION}} 秒（{{HH:MM:SS}}）

## 媒体形态与交付文件

媒体形态：{{subtitle-only 只输出字幕 / still 静态图+烧录字幕 / original softsub 原画面软字幕 / audio-only 纯音频无图}}  
最终目录：`{{FINAL_DIR}}`

- 主成品：`{{MAIN_OUTPUT}}` — {{例如 1920×1080 H.264/AAC 烧录双语字幕、H.264+FLAC+ASS 软字幕，或 subtitle-only 无视频仅字幕}}
- 其它成品：{{*.still.mkv（可选 FLAC）/ *.softsub.mp4 等；没有则写“无”}}
- `{{PREFIX}}.bilingual.ass`、`{{PREFIX}}.bilingual.srt` / `.vtt`
- `{{PREFIX}}.zh-CN.srt` / `.vtt`（{{N}} 条）
- `{{PREFIX}}.ja-raw.srt` / `.vtt`（{{N}} 条）
- `stats.json`、`report.md`；`ass_preview.png`（subtitle-only 可选 QA）
- {{如有：*.softsub.probe.json / *.still.* 等}}

## 输入与音频/视频

- 获取方式：{{yt-dlp / 本地文件直接输入；哪些来源参数/Cookie 登录态；是否只取音频}}
- 音轨：{{格式 id/来源编码/采样率/声道/码率/字节数；例如 Bilibili FLAC 30251 或 AAC 30280 或 yt-dlp bestaudio}}
- 下载/获取用时：{{...}}；是否用了代理：{{...}}
- 若做 still（给定图片）：图片路径 `{{IMAGE}}`，`--fit {{cover/contain}}`，
  {{1920x1080}}、{{15}} fps、CRF {{18}}、x264 preset {{medium}}，音频 {{AAC 192k / copy 源编码}}。
- 若做原画面 softsub：视频轨 {{格式 id/分辨率/fps/codec/字节数}}；有没有 1080P/60fps，实际选了哪档及原因。
- 若 subtitle-only：只取 ASR 音频输入 {{...}}；**未下载视频轨、未渲染、未封装**，final 无音视频；已跑 `verify_subtitle_only.py` → `SUBTITLE_ONLY_VERIFY_PASS`。
- 若 audio-only 无图（未指定 subtitle-only）：只有音频输入 {{...}}；明确没有视频轨。
- 若来源是整个 Bilibili 收藏夹：favorites URL、条目总数/处理数/跳过重复数、`manifest.json` 路径、失败项、`--parts` 与 `--limit`（如有）。

## 转写

- 工具/版本：ChickenRice {{版本}}，{{bfloat16 / int8_float16}}，`--no_merge_segments`。
- 用时：{{...}} 秒；VAD 语音 {{MM:SS}}（{{...}}%）；{{...}} 个分块。
- 输出：{{N}} 句段，原始日文 {{N}} 字。
- 如跑了对照（AAC vs FLAC / int8 vs bf16）：{{保留位置与差异，正式采用哪遍}}。

## 翻译与字幕

- 逐段翻译 {{N}} 句，中文 {{N}} 字符；译稿文件 `zh_translations.tsv`。
- 专名/译名决定：{{例如 かりん → 花凛；原始日文轨保留原写法}}。
- 样式预设：`{{键}}`「{{名称}}」；中文 `{{字体/字号/颜色}}`，日文 `{{字体/字号/颜色}}`，描边 `{{颜色}}`。
- 输出：单语中文 {{N}} 条、双语 {{N}} 条；中位时长 {{...}} 秒、最短 {{...}}、最长 {{...}}。
- 字体覆盖：中文 {{N}} 个不同字符（缺 {{N}}），日文 {{N}} 个（缺 {{N}}）→ `FONT_COVERAGE_PASS`。

## 封装/渲染与校验

- 静态图：`render_still_video.py` 是否成功；`verify_still_video.py` → `STILL_VERIFY_PASS`；
  抽帧 `ass_preview.png`（时间点 {{...}} 秒）已确认看到中文+日文字幕；无软字幕轨符合预期。
- 原画面：`mux_softsub.py` 自动嵌入字体 {{字体 1}}、{{字体 2}}；输出大小 MKV {{N}} / MP4 {{N}}；
  `verify_delivery.py` → `VERIFY_PASS`；尾部 5 秒解码通过。
- 若 only audio：无视频；字幕文件数量/校验通过；明确告知需用户给图再生成视频。
- 若 subtitle-only：`verify_subtitle_only.py` → `SUBTITLE_ONLY_VERIFY_PASS`；final 内无媒体文件；不得声称生成了视频。
- 重要质量限制：{{ASR 误识、未人工听校、非语音无声学字幕、含成人向内容等}}。

## 备注

{{未处理的分P/播放列表、来源权限限制、Cookie/登录只在本机使用且未写入报告等；不得包含 Cookie 值}}
