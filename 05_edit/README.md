# 逐镜重渲与组片

源工程保存渲染参数。1280 × 720，100% 比例，24 fps，RGB PNG 16 位，Cycles CPU，最多 10 采样，开启自适应采样，阈值 0.064，种子 14，OpenImageDenoise 在 CPU 上工作。sRGB 显示、AgX、Medium High Contrast、曝光 0、伽马 1。初始相对输出为 `//../04_render/SH01/Peal_`。没有外部后期工程、音轨、滤镜包、字体或调色文件。

以下命令在完整包根目录运行，blender 代表 Blender 5.3.0 主程序。命令会分别启动后台校验或重渲。不要在开着未存工程的交互窗口中运行脚本。命令中使用的输出目录需尚不存在，且在原交付目录外。

## 看模型和触发逻辑

```sh
blender --background --factory-startup --disable-autoexec --offline-mode --threads 1 --python-exit-code 1 01_project/Peal.blend --python verify.py
```

检查场景、相机、挂点、蒙皮、节点和参数。内存中平移和抬高骨架，临时改速度、延迟、启用开关和触发帧，恢复后对照 288 帧测量表。脚本不会保存源工程。通过标记为 `PASS PEAL 288 frames | 5 shots | 75 contact | 56 cyan | 36 amber`。

## 渲染

```sh
blender --background --factory-startup --disable-autoexec --offline-mode --threads 1 --python-exit-code 1 01_project/Peal.blend --python 05_edit/render_frames.py -- ../Peal-proof --frames 26 75 110 149 232
```

这会渲染每镜的中帧，偶数张时取靠前一张。要只重渲第三镜，另选一个空闲目录，将最后的 `--frames 26 75 110 149 232` 改为 `--span 99 122`。要出全片，另选新目录并去掉 `--frames` 及其帧号。程序按切点输出 SH01 到 SH05。

**避免覆盖原图。** 请勿在交付目录直接点击「渲染动画」。默认路径只指向 SH01，整段渲染不会按标记自动换文件夹。手动输出时，先复制工程，将输出改到新的空目录，再依 shotlist.csv 逐镜设置帧段与子目录。原 PNG 与另一次渲染记录的耗时可能不同。请比较解码后的 16 位像素。跨处理器、不同 Blender 构建或降噪库会造成数值差异。

## 从原图组片

需要 Python 3.11 或以上、本机 FFmpeg（含 libx264、scale、tile 和 vstack）及 ffprobe，三者加入 PATH。组片脚本只用 Python 标准库。第一条使用交付的 288 张原图，第二条仅在自行渲染完整帧序列到指定目录后使用。

```sh
python 05_edit/assemble.py ../Peal-cut
python 05_edit/assemble.py ../Peal-cut-new --frames ../Peal-all-frames
```

按 1 至 288 帧串接，直接切镜，不补帧、不混帧、不改速。成片为 1280 × 720，H.264，24 fps，yuv420p，BT.709 矩阵、sRGB 传递特性、电视范围，影片和视频轨同时用每秒 24000 个时间单位，CRF 15，首帧与每镜起点强制关键帧。小样为 640 × 360，24 fps，CRF 20，峰值控制参数为 1800 kbps，缓冲区 2000 kbit。编码器实际输出会随版本和短镜头长度变化。联系表采用脚本内绘制的帧号标题，未加载外部字体。

## 核对交件

```sh
python 05_edit/check_media.py --files-only
python 05_edit/check_media.py
```

前一条核对文件名、大小、摘要、帧段、PNG 结构和表格。后一条另用 FFmpeg 和 ffprobe 检查视频的尺寸、帧率、时长、显示时间和重渲像素。完整检查要求包内的五张同帧重渲图与交付原帧解码后的 RGB 16 位像素逐个相等。这个判据限于包内同机生成的两组图片。请在未修改的完整包上运行。
