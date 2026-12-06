# -*- coding: utf-8 -*-
"""
终端播放视频（彩色字符块）· 高清版
----------------------------------
双击运行，按 Esc 退出，空格暂停。

清晰度就三个旋钮，在下面【清晰度】区域改：
  FONT_HEIGHT  控制台字号（像素），越小能塞下的字符越多 → 越清晰
  MAX_COLS     最大字符列数，越大越清晰，但也越吃 CPU
  MAXIMIZE     启动时自动最大化窗口，强烈建议开

原理：一个字符格竖着切成上下两半（▀ 半个方块 + 前景/背景双色），
所以实际画面是「列数 × 行数×2」个像素，比一颗字符画一个点清晰一倍。
"""

import os
import sys
import time
import ctypes

try:
    import cv2
except ImportError:
    print("没装 opencv-python，先运行：pip install opencv-python")
    input("按回车退出...")
    raise SystemExit

# ==================== 清晰度 ====================
DEFAULT_VIDEO = r""   # 换成你的视频路径；留空会弹选择框
FONT_HEIGHT = 8      # 控制台字号(像素)：8 很细很清晰，10 舒服，12 大一点但糊
MAX_COLS = 200       # 最大列数：200 清晰，300 更清晰但可能掉帧，120 最流畅
MAXIMIZE = True      # 自动最大化窗口（提升清晰度最明显的一步）
MAX_CELLS = 26000    # 单帧字符格上限，防卡死，一般不用动
# ===============================================

SPEED = 1.0
MARGIN_COLS = 1
MARGIN_ROWS = 2


class COORD(ctypes.Structure):
    _fields_ = [("X", ctypes.c_short), ("Y", ctypes.c_short)]


class SMALL_RECT(ctypes.Structure):
    _fields_ = [("Left", ctypes.c_short), ("Top", ctypes.c_short),
                ("Right", ctypes.c_short), ("Bottom", ctypes.c_short)]


class CONSOLE_SCREEN_BUFFER_INFO(ctypes.Structure):
    _fields_ = [("dwSize", COORD), ("dwCursorPosition", COORD),
                ("wAttributes", ctypes.c_ushort), ("srWindow", SMALL_RECT),
                ("dwMaximumWindowSize", COORD)]


class CONSOLE_FONT_INFOEX(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("nFont", ctypes.c_ulong),
                ("dwFontSize", COORD), ("FontFamily", ctypes.c_ulong),
                ("FontWeight", ctypes.c_ulong), ("FaceName", ctypes.c_wchar * 32)]


def setup_console():
    k = ctypes.windll.kernel32
    try:
        k.SetConsoleOutputCP(65001)
        k.SetConsoleTitleW("终端播视频 - Esc 退出 / 空格暂停")
    except Exception:
        pass

    # 开 ANSI 转义（24 位色 + 光标控制）
    try:
        h = k.GetStdHandle(-11)
        mode = ctypes.c_uint32()
        if k.GetConsoleMode(h, ctypes.byref(mode)):
            k.SetConsoleMode(h, mode.value | 0x0004)
    except Exception:
        pass

    # 最大化窗口
    if MAXIMIZE:
        try:
            hwnd = k.GetConsoleWindow()
            ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
            time.sleep(0.35)
        except Exception:
            pass

    # 缩小字号换分辨率
    try:
        h = k.GetStdHandle(-11)
        info = CONSOLE_FONT_INFOEX()
        info.cbSize = ctypes.sizeof(CONSOLE_FONT_INFOEX)
        if k.GetCurrentConsoleFontEx(h, False, ctypes.byref(info)):
            info.dwFontSize = COORD(0, int(FONT_HEIGHT))
            info.FontFamily = 54          # FF_MODERN | TMPF_TRUETYPE
            info.FontWeight = 400
            info.FaceName = "Consolas"
            k.SetCurrentConsoleFontEx(h, False, ctypes.byref(info))
            time.sleep(0.2)
    except Exception:
        pass


def console_size():
    """返回当前可见窗口的 (列, 行)"""
    try:
        k = ctypes.windll.kernel32
        h = k.GetStdHandle(-11)
        info = CONSOLE_SCREEN_BUFFER_INFO()
        if k.GetConsoleScreenBufferInfo(h, ctypes.byref(info)):
            cols = info.srWindow.Right - info.srWindow.Left + 1
            rows = info.srWindow.Bottom - info.srWindow.Top + 1
            if cols > 10 and rows > 5:
                return cols, rows
    except Exception:
        pass
    try:
        s = os.get_terminal_size()
        return s.columns, s.lines
    except OSError:
        return 80, 24


def pick_video():
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        p = filedialog.askopenfilename(
            title="选一个视频文件",
            filetypes=[("视频文件", "*.mp4 *.avi *.mov *.mkv *.webm *.flv"), ("所有文件", "*.*")])
        root.destroy()
        return p
    except Exception:
        return ""


def choose_size(w, h, cols_max, rows_max):
    """算出 (列, 像素行)。半格渲染后像素是正方形，所以 列/像素行 = w/h"""
    rows_sub_max = rows_max * 2
    cols = min(cols_max, max(20, int(round(rows_sub_max * w / h))))
    rows_sub = max(4, int(round(cols * h / w)))
    if rows_sub > rows_sub_max:
        rows_sub = rows_sub_max
        cols = max(20, int(round(rows_sub * w / h)))
    # 单元格总量限流，保证不卡
    while cols * (rows_sub // 2) > MAX_CELLS and cols > 20:
        cols = int(cols * 0.92)
        rows_sub = max(4, int(round(cols * h / w)))
    rows_sub -= rows_sub % 2
    return cols, max(2, rows_sub)


def render(img):
    """半格渲染：每格上下两个像素，用 ▀ 的前景色 + 背景色拼出来"""
    rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
    h, w = rgb.shape[:2]
    if h % 2:
        rgb = rgb[:h - 1]
    out = []
    for y in range(0, rgb.shape[0], 2):
        top = rgb[y]
        bot = rgb[y + 1]
        line = []
        last_fg = last_bg = None
        for x in range(w):
            t = top[x]
            b = bot[x]
            fg = (int(t[0]), int(t[1]), int(t[2]))
            bg = (int(b[0]), int(b[1]), int(b[2]))
            if fg != last_fg:
                line.append("\033[38;2;%d;%d;%dm" % fg)
                last_fg = fg
            if bg != last_bg:
                line.append("\033[48;2;%d;%d;%dm" % bg)
                last_bg = bg
            line.append("\u2580")
        line.append("\033[0m")
        out.append("".join(line))
    return "\n".join(out)


def main():
    setup_console()

    path = DEFAULT_VIDEO
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        path = sys.argv[1]
    if not os.path.isfile(path):
        path = pick_video()
    if not path:
        print("没有选视频，退出。")
        input("按回车关闭...")
        return

    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        print("打不开这个视频：\n" + path)
        input("按回车关闭...")
        return

    fps = cap.get(cv2.CAP_PROP_FPS) or 25
    if fps <= 1 or fps > 240:
        fps = 25
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    vw = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)) or 16
    vh = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)) or 9

    cols_win, rows_win = console_size()
    cols_max = max(20, min(MAX_COLS, cols_win - MARGIN_COLS))
    rows_max = max(4, rows_win - MARGIN_ROWS)
    cols, rows_sub = choose_size(vw, vh, cols_max, rows_max)

    print("源视频 %dx%d   终端 %dx%d   渲染 %d 列 x %d 像素行（%d 行字符）"
          % (vw, vh, cols_win, rows_win, cols, rows_sub, rows_sub // 2))
    print("3 秒后开始播放…  Esc 退出 / 空格 暂停")
    time.sleep(3)

    ok, frame = cap.read()
    if not ok:
        print("读不到画面")
        input("按回车关闭...")
        return

    import msvcrt
    delay = 1.0 / (fps * SPEED)
    played = 0
    paused = False
    start = time.perf_counter()
    next_time = start

    sys.stdout.write("\033[2J\033[?25l\033[H")
    sys.stdout.flush()

    try:
        while True:
            if not paused:
                small = cv2.resize(frame, (cols, rows_sub), interpolation=cv2.INTER_AREA)
                sys.stdout.write("\033[H" + render(small))
                sys.stdout.flush()
                played += 1

                ok, frame = cap.read()
                if not ok:
                    break

                next_time += delay
                gap = next_time - time.perf_counter()
                if gap > 0:
                    time.sleep(gap)
                else:
                    next_time = time.perf_counter()   # 跟不上就降速播，不跳帧

            while msvcrt.kbhit():
                key = msvcrt.getwch()
                if key == "\x1b":
                    raise KeyboardInterrupt
                if key == " ":
                    paused = not paused
                if key in ("\x00", "\xe0"):
                    msvcrt.getwch()
    except KeyboardInterrupt:
        pass
    finally:
        cap.release()
        sys.stdout.write("\033[0m\033[?25h\033[2J\033[H")
        sys.stdout.flush()

    used = time.perf_counter() - start
    print("结束：%d / %d 帧，用时 %.1f 秒，平均 %.1f fps"
          % (played, total, used, played / used if used else 0))
    input("按回车关闭窗口...")