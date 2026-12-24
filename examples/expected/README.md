# 样例参考输出

- `sample.*`：由 `examples/sample_segments.json` + `examples/sample_translations.tsv` 通过
  `tools/build_subtitles.py` 生成；4 条句段，默认预设 01。`sample.bilingual.ass` 只含字体名，
  不依赖字体文件是否存在。
- `still_preview_sample.png`：用 `examples/sample_cover.png` + `sample_audio.m4a` + 上面的
  `sample.bilingual.ass` 经 `tools/render_still_video.py` 生成的静态图视频在 1.5 秒处的抽帧，
  显示中文「晚上好。」/日文「こんばんは。」已烧录进画面。

这些全部是合成样例，不是真实视频字幕。
