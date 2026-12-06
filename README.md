# python-video-player

用 Python 写的两个视频播放器小玩具，一共不到 800 行，没有大依赖，装上三个库就能跑。

- **`video_player_ui.py`** — 带界面的播放器：填一个地址（本地路径或网络直链）就能播
- **`terminal_video.py`** — 在命令行里用彩色字符块播放视频（终端马赛克效果）

## 效果

`video_player_ui.py`：一个窗口，上面是地址栏，下面是画面和进度条。

`terminal_video.py`：终端里出现一块一块的彩色字符，远看像视频。

## 安装

需要 Python 3.8+，Windows 上测试通过。

```bash
pip install -r requirements.txt
```

三个依赖各管一件事：

| 库 | 用途 |
| --- | --- |
| `opencv-python` | 打开视频读元信息（帧率、分辨率、总帧数） |
| `pillow` | 把解码出来的帧贴到 tkinter 上 |
| `imageio-ffmpeg` | 自带 ffmpeg.exe，负责解码和缩放，不用另外装 ffmpeg |

## 用法

### 图形界面版

```bash
python video_player_ui.py
```

1. 地址栏填视频地址，按回车或点「播放」
2. 也可以点「浏览…」挑文件

支持三种地址：

- 本地完整路径：`D:\Videos\movie.mp4`，带不带引号都行
- 网络地址：`http://` / `https://` 的 mp4 直链，以及 `rtsp://` 直播流
- 相对路径：和脚本放在一起的文件名

快捷键：`Esc` 退出，`空格` 暂停/继续，`F` 全屏，`←` `→` 快退/快进 5 秒。点画面也能暂停。

想双击就打开、不弹黑色命令行窗口，把 `video_player_ui.py` 改名成 `.pyw` 即可。

### 终端版

```bash
python terminal_video.py 你的视频.mp4
```

不带参数会弹出文件选择框。`Esc` 退出，`空格` 暂停。

清晰度在文件开头的三个常量里调：

```python
FONT_HEIGHT = 8      # 控制台字号（像素），越小格子越多越清晰
MAX_COLS = 200       # 最大字符列数，越大越清晰也越吃 CPU
MAXIMIZE = True      # 启动时自动最大化窗口
```

## 实现上的几个点

**为什么不用 OpenCV 直接解码画面**

OpenCV 的 `VideoCapture.read()` 解 2560×1400 的录屏要 30–58ms 一帧，怎么调都在 20fps 左右。改成让 ffmpeg 子进程解码并用 `scale` 滤镜直接缩到窗口大小，Python 从管道读 `bgr24` 原始帧，只要 17.6ms 一帧，稳定跑满 29fps。

**为什么要限速解码**

ffmpeg 解码比显示快得多，队列一满就得丢帧，看上去就像按了快进。所以解码线程按 `1/fps` 卡节拍，队列只当缓冲用，实测 8 秒显示 220 帧、解码 230 帧，差值就是预读的那几帧。

**为什么要把系统定时器精度提到 1ms**

tkinter 的 `after()` 底层跟着系统时钟走，默认粒度 15.6ms。29fps 需要 34ms 一帧，被这个粒度一取整就掉到 26fps 左右。开头调用 `timeBeginPeriod(1)` 就好了。

**终端版为什么用半个方块字符**

一个字符格竖着切两半（`▀` 上半块 + 前景/背景双色），等于一个字符画两个像素，垂直分辨率翻倍，而且像素变成正方形，画面不会被拉长。

## 已知限制

- 只支持 Windows：用到了 `ctypes.windll`、`msvcrt`、`CREATE_NO_WINDOW` 这些平台相关的接口
- 图形界面版跳转会有约 1 秒停顿，因为要重启 ffmpeg 进程并重新找关键帧
- 没有音轨，纯画面。加声音要另接 `sounddevice` + PCM 推送，这套代码里没做
- 网络播放依赖源站能直连，YouTube、B 站这类页面地址不行，要的是直链

## License

MIT