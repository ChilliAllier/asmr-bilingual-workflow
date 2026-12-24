# 合成冒烟样例

这些文件是为验证脚本而合成的 4 句日语样例/正弦音/抽象封面，**不是任何真实视频内容**。

- `sample.ja.srt` / `sample.vtt`：模拟 ChickenRice 原始 ASR 输出
- `sample_translations.tsv`：对应的简体中文译稿
- `sample_segments.json`：`tools/srt_to_segments.py` 从 `sample.ja.srt` 解析出的中间格式
- `sample_cover.png`：合成的 1920×1080 抽象背景图（用于测试给定图片模式）
- `sample_audio.m4a`：13 秒合成 AAC 正弦音
- `sample_audio.flac`：13 秒合成 FLAC 正弦音
- `expected/`：用 `tools/build_subtitles.py` 生成的参考字幕输出，以及一张
  `still_preview_sample.png`（静态图视频 1.5 秒处的抽帧，显示烧录后的中/日字幕）

## 字幕构建冒烟

从包根目录运行：

```powershell
python -X utf8 .\tools\build_subtitles.py `
  --video-id sample --segments .\examples\sample_segments.json `
  --translations .\examples\sample_translations.tsv `
  --raw-srt .\examples\sample.ja.srt --raw-vtt .\examples\sample.vtt `
  --out-dir .\examples\my_check --title 'Sample 中日双语'
```

预期：`STYLE_PRESET 01_soft_round_strawberry`、4 条双语/中文 cue、`stats.json`。

## 静态图视频冒烟（需要 fonts 与 ffmpeg）

把默认两个字体按 `assets/fonts/README.md` 放进 `assets/fonts/` 后：

```powershell
python -X utf8 .\tools\render_still_video.py `
  --image .\examples\sample_cover.png --audio .\examples\sample_audio.m4a `
  --ass .\examples\expected\sample.bilingual.ass --out .\examples\sample.still.mp4

python -X utf8 .\tools\verify_still_video.py `
  --video .\examples\sample.still.mp4 --audio .\examples\sample_audio.m4a
```

预期：`STILL_VIDEO_OK ... video=h264 audio=aac` 与 `STILL_VERIFY_PASS`。
参考帧 `expected/still_preview_sample.png` 展示的是同一样例在 1.5 秒处的烧录字幕效果。
