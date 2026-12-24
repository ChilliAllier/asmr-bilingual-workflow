# 字体安装位置（不随包分发）

本包不附带字体二进制文件（约 73 MB）。`subtitle_style.json` 的 `font_files` 使用**相对于
`subtitle_style.json` 所在目录**的路径。把 8 个字体按下表平铺放到 `assets/fonts/` 下，即可让
`mux_softsub.py` 自动嵌入 MKV 字体附件，`ffmpeg` 预览也可直接把 `fontsdir` 指到该目录。
`build_subtitles.py` 生成 ASS 时只写字体名，不读取字体文件。

| 预设 | 中文行 | 日文行 |
|---|---|---|
| `01_soft_round_strawberry`（默认） | `assets/fonts/ResourceHanRoundedCN-Medium.ttf` | `assets/fonts/MPLUSRounded1c-Medium.ttf` |
| `02_healing_letter_peach` | `assets/fonts/LXGWWenKaiScreen.ttf` | `assets/fonts/KleeOne-SemiBold.ttf` |
| `03_sweet_pop_mint` | `assets/fonts/ZCOOLKuaiLe-Regular.ttf` | `assets/fonts/HachiMaruPop-Regular.ttf` |
| `04_marshmallow_lavender` | `assets/fonts/ResourceHanRoundedCN-Bold.ttf` | `assets/fonts/ZenMaruGothic-Bold.ttf` |

## 上游来源

- Google Fonts（OFL 1.1）：`https://raw.githubusercontent.com/google/fonts/main/ofl/`
  - `mplusrounded1c/MPLUSRounded1c-Medium.ttf` → `assets/fonts/MPLUSRounded1c-Medium.ttf`
  - `kleeone/KleeOne-SemiBold.ttf` → `assets/fonts/KleeOne-SemiBold.ttf`
  - `zcoolkuaile/ZCOOLKuaiLe-Regular.ttf` → `assets/fonts/ZCOOLKuaiLe-Regular.ttf`
  - `hachimarupop/HachiMaruPop-Regular.ttf` → `assets/fonts/HachiMaruPop-Regular.ttf`
  - `zenmarugothic/ZenMaruGothic-Bold.ttf` → `assets/fonts/ZenMaruGothic-Bold.ttf`
- 霞鹜文楷 Screen v1.530（OFL 1.1）：
  `https://github.com/lxgw/LxgwWenKai-Screen/releases/download/v1.530/LXGWWenKaiScreen.ttf`
  → `assets/fonts/LXGWWenKaiScreen.ttf`
- 资源圆体 Resource Han Rounded v0.990（OFL 1.1）：
  `https://github.com/CyanoHao/Resource-Han-Rounded/releases/download/v0.990/RHR-CN-0.990.7z`
  解压后取 `ResourceHanRoundedCN-Medium.ttf`、`ResourceHanRoundedCN-Bold.ttf`
  放到 `assets/fonts/`。

请同时保留上游发行包的 `OFL.txt` / `LICENSE` 等授权文件。各字体只用于本机个人视频时也必须遵守
其授权；对外分发字幕/视频或再分发字体前请重新核对上游许可。`SHA256SUMS.txt` 记录本机已验证的
8 个字体文件的 SHA-256，可直接用于校验下载结果。

> 如果只想先跑通默认样式，最少只需默认预设的两个字体：
> `assets/fonts/ResourceHanRoundedCN-Medium.ttf` 和
> `assets/fonts/MPLUSRounded1c-Medium.ttf`。
