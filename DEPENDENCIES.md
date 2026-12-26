# 依赖清单（不随包分发）

本交付包**只含工作流文档、脚本、配置与合成示例，不包含下列第三方工具、模型、字体或账号凭证**。
版本为本机 Windows 实测版本；更新版本只要兼容对应命令行接口一般也可用。

## 必需

| 组件 | 实测版本 | 用途 | 获取 / 说明 |
|---|---|---|---|
| Python | 3.9.1 | 运行 `tools/*.py`；核心脚本只依赖标准库（另需 `fonttools` 才能跑字形覆盖 QA） | python.org / 系统包管理器；建议 Python 3.9+ |
| yt-dlp | 2026.12.12 | 探测/下载 Bilibili、nicoch、YouTube 音轨/视频轨、Cookie、DASH/HLS | https://github.com/yt-dlp/yt-dlp/releases 。本机为单文件/onedir `yt-dlp.exe`；需能运行 `--dump-single-json`、`-f`、`-P/-o`。站点 extractor 会变化，优先用最新版 |
| ffmpeg + ffprobe | 8.1.2-essentials_build（gyan.dev） | 封装软字幕、读取轨道信息、静态图+字幕渲染；libx264、libass | https://www.gyan.dev/ffmpeg/builds/ 。`ffprobe` 不可缺；需支持 `mov_text`、`ass`、`flac`、`aac` 流复制，以及静态图模式的 `libx264`、`libass` |
| ChickenRice | v1.10，Windows `cu128-transcribe` | 日语 ASR；`bfloat16` / `int8_float16`，ASMR VAD | https://github.com/TransWithAI/Faster-Whisper-TransWithAI-ChickenRice/ 。解压后的目录名示例 `ChickenRice/`，含 `infer.exe` |
| Whisper-ja 1.5B CT2 模型 | `TransWithAI/whisper-ja-1.5B-ct2`（`models/model.bin`，约 3.09 GB） | ChickenRice 的主模型 | 随 ChickenRice 模型下载；请以上游发行说明为准 |
| ASMR VAD 模型 | `TransWithAI/Whisper-Vad-EncDec-ASMR-onnx`（`models/whisper_vad.onnx`，约 119 MB） | 语音活动检测/分块 | 同上 |
| NVIDIA GPU + CUDA | 实测 RTX 4070 Laptop 8GB / i7-14650HX / 16GB RAM；`cu128` 构建 | ASR 推理 | 8GB 显存跑 `bfloat16` 长音频约剩很少余量；OOM 用 `int8_float16`；CPU 模式慢 |
| Bilibili 登录 Cookie | 路径由操作者指定；Netscape cookie 格式 | 账号可见画质/会员内容；不随包提供 | 浏览器登录 B 站后导出 `cookies.txt` 或使用已有的 cookie 文件。凭据只能放本机安全位置 |
| Niconico 登录 Cookie（nicoch/Channel Plus 需要付费会员时） | 浏览器登录态；不随包提供 | `ch.nicovideo.jp` / `nicochannel.jp` 账号本来可见的会员视频 | 用 `yt-dlp --cookies-from-browser edge` 或导出的 Netscape cookie。B站 Cookie 不能用于 Niconico；无权限就不要下载 |
| 开源字体 | 见下表；最少默认预设 2 个 | ASS `fontname` 对应字体 + MKV 附件 + 字形覆盖 | 安装到 `assets/fonts/`；来源/哈希见 `assets/fonts/README.md` 与 `SHA256SUMS.txt` |

### 各来源的额外要求

- **Bilibili**：只依赖上表必需项；画质/会员档位取决于 Cookie 账号。v1.2.0 的整夹工具
  `tools/bilibili_favorites.py` 使用 yt-dlp 的 `BilibiliFavoritesList` 枚举和普通 Bilibili
  extractor 取条目，只需要 Python 标准库；整夹只准备源，不新增依赖。
- **nicoch（Niconico Channel / Channel Plus）**：yt-dlp 2026.12.12 已带 `niconico:channel` 等
  extractor；会员限定内容需要对应账号的 Niconico 登录态（`--cookies-from-browser` 或 cookie 文件）。
  无权限时停止，不要绕过。
- **YouTube**：可能需要 JS challenge 运行时。若 yt-dlp 报 `No supported JavaScript runtime` /
  `PO Token` 等问题，安装 **Deno 2.3.0+** 并在 PATH；优先更新 yt-dlp + 使用已登录浏览器
  Cookie。详细提示以 yt-dlp 的错误与官方指南为准。
- **本地文件**：无额外依赖；只要 ffprobe 能读。可直接把本地音频/视频传给 ChickenRice；
  静态图模式下 `render_still_video.py --audio` 也接受带音轨的视频文件。
- **给定图片模式**：除 ffmpeg（libx264+libass）外无额外工具；图片 PNG/JPG/WebP 等 ffmpeg 可读即可。

## Python 可选依赖（只有 QA 脚本需要）

| 包 | 实测版本 | 用于 |
|---|---|---|
| `fonttools`（import 名 `fontTools`） | 4.58.1 | `tools/check_font_coverage.py` 读取字体 cmap 检查缺字。安装：`python -m pip install fonttools` |

另外，若要自己生成字体对比参考图，本机还有 `Pillow 11.0.0` + `numpy 1.26.3`；**核心工作流不需要**。

## 字体安装清单（默认 4 套预设）

| 预设 | 中文行字体 → `assets/fonts/` 文件名 | 日文行字体 → 文件名 |
|---|---|---|
| 01 软团子·草莓牛奶（默认） | `ResourceHanRoundedCN-Medium.ttf` | `MPLUSRounded1c-Medium.ttf` |
| 02 治愈手帐·奶油蜜桃 | `LXGWWenKaiScreen.ttf` | `KleeOne-SemiBold.ttf` |
| 03 甜系 Pop·薄荷巧克力 | `ZCOOLKuaiLe-Regular.ttf` | `HachiMaruPop-Regular.ttf` |
| 04 棉花糖圆体·薰衣草牛奶 | `ResourceHanRoundedCN-Bold.ttf` | `ZenMaruGothic-Bold.ttf` |

来源：Google Fonts 的 `mplusrounded1c`、`kleeone`、`zcoolkuaile`、`hachimarupop`、`zenmarugothic`；
LXGW WenKai Screen v1.530；Resource Han Rounded v0.990。详细 URL、路径与校验哈希见
`assets/fonts/README.md` 和 `assets/fonts/SHA256SUMS.txt`。均为开源 OFL 系列授权，
分发前请保留上游 `OFL.txt`/`LICENSE` 并重新核对。

## 环境变量/命令习惯

- `yt-dlp` 通过 `$YtDlp` 变量或 PATH；如代理可用，追加 `--proxy http://127.0.0.1:7890`（本机实测
  该端口经常未启动；直连 B 站也可用）。
- `ffmpeg`/`ffprobe` 可通过 `--ffmpeg-dir` 传给 `mux_softsub.py`、`verify_delivery.py`；或加进 PATH。
- ChickenRice 必须在它的安装目录下运行/或提供其模型相对路径，所以手册使用 `Push-Location $ChickenRice`。
- 磁盘：以 1.8 小时视频为例，FLAC 约 0.97 GB、AAC 约 0.15 GB、H.264 视频约 1–3.7 GB、最终
  MKV+MP4 约 1.1–3.9 GB；建议每个任务预留 **8–12 GB** 并保留源文件直至校验通过。

## 明确不包含

- `yt-dlp.exe` / `yt-dlp` 可执行文件或压缩包
- `ffmpeg.exe` / `ffprobe.exe`
- ChickenRice `infer.exe`、模型 `model.bin`/`whisper_vad.onnx` 及任何运行库
- 任何字体二进制（`assets/fonts/` 只有 README 与校验清单）
- Cookie、账号、令牌、代理订阅
- 下载的视频/音频、实际项目的转写或翻译稿
- Python 第三方包（`fontTools` 等）或批处理文件

> 合规提醒：如需公开再分发成品，请确认源视频/音频/译文的授权与平台条款；本工作流只做
> 可访问内容的本地备份、转写与双语软字幕，不绕过 DRM、付费墙或访问控制。
