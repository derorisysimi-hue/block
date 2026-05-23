import json
import os
import sys
import time
import math
import re
import ctypes
import threading
import subprocess
import hashlib
import shlex
import socket
import winsound
import base64
from pathlib import Path
from urllib.parse import urlparse
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog

try:
    from PIL import Image, ImageTk, ImageSequence
except Exception:
    Image = ImageTk = ImageSequence = None

try:
    import cv2
except Exception:
    cv2 = None

try:
    import winreg
except Exception:
    winreg = None

try:
    import psutil
except ImportError:
    psutil = None

try:
    import pystray
except Exception:
    pystray = None

APP_NAME = "BlockSecurity Free"
APP_DIR = Path(os.getenv("APPDATA", str(Path.home()))) / "BlockSecurity"
APP_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = APP_DIR / "config.json"
LOCK_PATH = APP_DIR / "blocksecurity_free.lock"


def is_pid_running(pid):
    try:
        pid = int(pid)
        if pid <= 0 or pid == os.getpid():
            return False

        # First verify that process exists.
        exists = False
        if os.name == "nt":
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if handle:
                ctypes.windll.kernel32.CloseHandle(handle)
                exists = True
        else:
            try:
                os.kill(pid, 0)
                exists = True
            except Exception:
                exists = False

        if not exists:
            return False

        # Important: PID can be reused by another app. Only block launch if this PID
        # really looks like BlockSecurity.
        try:
            if psutil is not None:
                p = psutil.Process(pid)
                name = (p.name() or "").lower()
                cmd = " ".join(p.cmdline()).lower()
                current_file = Path(sys.argv[0]).name.lower()

                markers = [
                    "blocksecurity",
                    "blocksecurity_free",
                    "block security",
                    current_file,
                ]

                if any(m and m in cmd for m in markers):
                    return True
                if "blocksecurity" in name or "block security" in name:
                    return True

                # If it's just another python.exe with unrelated script, do not block.
                return False
        except Exception:
            pass

        # Without psutil, keep old behavior only for real existing process.
        return True
    except Exception:
        return False



def acquire_single_instance_lock():
    """
    Защита от второго окна без ложных срабатываний.
    При запуске .py не блокируем старт, чтобы stale lock/старый python.exe не мешал тестам.
    """
    try:
        if str(sys.argv[0]).lower().endswith(".py"):
            try:
                LOCK_PATH.write_text(str(os.getpid()), encoding="utf-8")
            except Exception:
                pass
            return True

        old = ""
        if LOCK_PATH.exists():
            old = LOCK_PATH.read_text(encoding="utf-8", errors="ignore").strip()

        if old and is_pid_running(old):
            return False

        LOCK_PATH.write_text(str(os.getpid()), encoding="utf-8")
        return True
    except Exception:
        return True



def release_single_instance_lock():
    try:
        if LOCK_PATH.exists():
            current = LOCK_PATH.read_text(encoding="utf-8", errors="ignore").strip()
            if current == str(os.getpid()):
                LOCK_PATH.unlink()
    except Exception:
        pass


EMBEDDED_ICON_SVG_B64 = "PHN2ZyB3aWR0aD0iMTAyNCIgaGVpZ2h0PSIxMDI0IiB2aWV3Qm94PSIwIDAgMTAyNCAxMDI0IiB4bWxucz0iaHR0cDovL3d3dy53My5vcmcvMjAwMC9zdmciPgogIDxkZWZzPgogICAgPGxpbmVhckdyYWRpZW50IGlkPSJwdXJwbGVEaXNjIiB4MT0iNTEyIiB5MT0iMTY0IiB4Mj0iNTEyIiB5Mj0iODYwIiBncmFkaWVudFVuaXRzPSJ1c2VyU3BhY2VPblVzZSI+CiAgICAgIDxzdG9wIG9mZnNldD0iMCIgc3RvcC1jb2xvcj0iIzhCNEJGRiIvPgogICAgICA8c3RvcCBvZmZzZXQ9IjEiIHN0b3AtY29sb3I9IiM2NTMwRTUiLz4KICAgIDwvbGluZWFyR3JhZGllbnQ+CiAgICA8bGluZWFyR3JhZGllbnQgaWQ9InN5bWJvbCIgeDE9IjUxMiIgeTE9IjM1NCIgeDI9IjUxMiIgeTI9IjY3MCIgZ3JhZGllbnRVbml0cz0idXNlclNwYWNlT25Vc2UiPgogICAgICA8c3RvcCBvZmZzZXQ9IjAiIHN0b3AtY29sb3I9IiNDOEI2RkYiLz4KICAgICAgPHN0b3Agb2Zmc2V0PSIxIiBzdG9wLWNvbG9yPSIjOUI2M0ZGIi8+CiAgICA8L2xpbmVhckdyYWRpZW50PgogIDwvZGVmcz4KCiAgPCEtLSBubyBiYWNrZ3JvdW5kIC0tPgoKICA8Y2lyY2xlIGN4PSI1MTIiIGN5PSI1MTIiIHI9IjM0OCIgZmlsbD0idXJsKCNwdXJwbGVEaXNjKSIvPgoKICA8cGF0aAogICAgZD0iTTUxMiAyMTIKICAgICAgIEM0MzAgMjcyIDM1NiAzMDYgMjgyIDMyMgogICAgICAgQzI2MiAzMjYgMjUwIDM0MiAyNTIgMzY0CiAgICAgICBDMjY3IDUzNiAyOTYgNjc2IDUxMiA4MjQKICAgICAgIEM3MjggNjc2IDc1NyA1MzYgNzcyIDM2NAogICAgICAgQzc3NCAzNDIgNzYyIDMyNiA3NDIgMzIyCiAgICAgICBDNjY4IDMwNiA1OTQgMjcyIDUxMiAyMTJaIgogICAgZmlsbD0iIzE3MUEzMyIKICAgIHN0cm9rZT0iI0VFRjBGRiIKICAgIHN0cm9rZS13aWR0aD0iNDgiCiAgICBzdHJva2UtbGluZWpvaW49InJvdW5kIi8+CgogIDxyZWN0IHg9IjQ5MCIgeT0iMzU0IiB3aWR0aD0iNDQiIGhlaWdodD0iMzE2IiByeD0iMTIiIGZpbGw9InVybCgjc3ltYm9sKSIvPgogIDxjaXJjbGUgY3g9IjUxMiIgY3k9IjUxMiIgcj0iMTA4IiBmaWxsPSIjQzhCNkZGIi8+CiAgPGNpcmNsZSBjeD0iNTEyIiBjeT0iNTEyIiByPSI1MiIgZmlsbD0iIzc5M0RGRiIvPgo8L3N2Zz4K"
EMBEDDED_ICON_SVG_PATH = APP_DIR / "block_security_icon.svg"
EMBEDDED_ICON_ICO_PATH = APP_DIR / "block_security_icon.ico"


def ensure_embedded_icon_files():
    """
    Иконка встроена прямо в .py/.exe.
    При запуске файл сам кладёт SVG/ICO в папку настроек и использует его для окна.
    """
    try:
        try:
            if EMBEDDED_ICON_ICO_PATH.exists():
                EMBEDDED_ICON_ICO_PATH.unlink()
        except Exception:
            pass
        # Перезаписываем SVG каждый запуск, чтобы не оставалась старая неправильная иконка.
        EMBEDDED_ICON_SVG_PATH.write_bytes(base64.b64decode(EMBEDDED_ICON_SVG_B64))

        if not EMBEDDED_ICON_ICO_PATH.exists():
            try:
                from PIL import Image, ImageDraw
                sizes = [16, 24, 32, 48, 64, 128, 256]
                imgs = []
                for size in sizes:
                    scale = 4
                    W = H = size * scale
                    img = Image.new("RGBA", (W, H), (8, 11, 25, 0))
                    d = ImageDraw.Draw(img)

                    def sc(v):
                        return int(v * scale)

                    cx = cy = W // 2
                    r = sc(size * 0.34)
                    d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=(122, 61, 255, 255))

                    shield = [
                        (cx, cy - sc(size * 0.31)),
                        (cx + sc(size * 0.235), cy - sc(size * 0.19)),
                        (cx + sc(size * 0.205), cy + sc(size * 0.125)),
                        (cx, cy + sc(size * 0.33)),
                        (cx - sc(size * 0.205), cy + sc(size * 0.125)),
                        (cx - sc(size * 0.235), cy - sc(size * 0.19)),
                    ]
                    d.polygon(shield, fill=(23, 26, 51, 255))
                    d.line(shield + [shield[0]], fill=(238, 233, 255, 255), width=max(2, sc(size * 0.038)), joint="curve")

                    line_w = sc(size * 0.045)
                    d.rounded_rectangle(
                        [cx-line_w//2, cy-sc(size*0.18), cx+line_w//2, cy+sc(size*0.19)],
                        radius=line_w//2,
                        fill=(167, 119, 255, 255),
                    )

                    ro = sc(size * 0.105)
                    ri = sc(size * 0.052)
                    d.ellipse([cx-ro, cy-ro, cx+ro, cy+ro], fill=(200, 182, 255, 255))
                    d.ellipse([cx-ri, cy-ri, cx+ri, cy+ri], fill=(121, 61, 255, 255))

                    imgs.append(img.resize((size, size), Image.Resampling.LANCZOS))

                imgs[-1].save(EMBEDDED_ICON_ICO_PATH, sizes=[(s, s) for s in sizes], append_images=imgs[:-1])
            except Exception:
                pass

        return EMBEDDED_ICON_ICO_PATH if EMBEDDED_ICON_ICO_PATH.exists() else EMBEDDED_ICON_SVG_PATH
    except Exception:
        return None


HOSTS_PATH = Path(r"C:\Windows\System32\drivers\etc\hosts") if os.name == "nt" else Path("/etc/hosts")
HOSTS_MARK_START = "# >>> BlockSecurity START >>>"
HOSTS_MARK_END = "# <<< BlockSecurity END <<<"

IFEO_ROOT = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
IFEO_TAG = "BlockSecurityGuard"
FREE_BLOCK_LIMIT = 3
PRO_TELEGRAM_OWNER = "@BlackNoirDev"
SITE_FIREWALL_RULE_PREFIX = "BlockSecuritySiteBlock_"


SELF_PROTECT_NAMES = {
    "blocksecurity.exe",
    "blocksecurity free.exe",
    "block security.exe",
    "block security free.exe",
    "blocksecurityfree.exe",
    "blocksecurityfreesetup.exe",
    "blocksecuritysetup.exe",
}


def is_blocksecurity_program_name(value):
    try:
        raw = str(value or "").strip().strip('"').lower()
        name = Path(raw).name.lower() if ("\\" in raw or "/" in raw) else raw
        if name and not name.endswith(".exe"):
            name = name + ".exe"
        compact = name.replace(" ", "")
        blocked_compact = {x.replace(" ", "") for x in SELF_PROTECT_NAMES}
        return name in SELF_PROTECT_NAMES or compact in blocked_compact or ("blocksecurity" in compact and compact.endswith(".exe"))
    except Exception:
        return False


def win_no_window_kwargs():
    """Run subprocesses silently on Windows, without flashing/cascading console windows."""
    if os.name != "nt":
        return {}
    kwargs = {}
    try:
        kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
    except Exception:
        pass
    try:
        si = subprocess.STARTUPINFO()
        si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
        si.wShowWindow = 0
        kwargs["startupinfo"] = si
    except Exception:
        pass
    return kwargs


def run_silent(cmd, **kwargs):
    """subprocess.run wrapper: no visible console windows on Windows."""
    base = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False)
    base.update(win_no_window_kwargs())
    base.update(kwargs)
    return subprocess.run(cmd, **base)


def popen_silent(cmd, **kwargs):
    """subprocess.Popen wrapper: no visible console windows on Windows."""
    base = dict(stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False)
    base.update(win_no_window_kwargs())
    base.update(kwargs)
    return subprocess.Popen(cmd, **base)


BASE = {
    "bg": "#070913",
    "card": "#101426",
    "card_alt": "#161B30",
    "stroke": "#2B3354",
    "text": "#F5F3FF",
    "muted": "#9AA2C7",
    "sidebar": "#090B16",
    "title": "#070A14",
    "danger": "#FF6288",
    "success": "#4BE493",
}

THEME_PRESETS = {
    "purple": {"name": "Фиолетовый", "accent": "#7A3DFF", "accent_hover": "#8D59FF", "accent_soft": "#20123D",
               "rings": ["#0B0622", "#120731", "#1B0C4B", "#28105F", "#5F29FF"]},
    "blue": {"name": "Синий", "accent": "#4A6BFF", "accent_hover": "#6B88FF", "accent_soft": "#141E45",
               "rings": ["#091022", "#0F1731", "#17254B", "#1E3872", "#4A6BFF"]},
    "green": {"name": "Зелёный", "accent": "#39D982", "accent_hover": "#59E79C", "accent_soft": "#112A20",
                "rings": ["#081711", "#0A2117", "#103326", "#19503C", "#39D982"]},
    "pink": {"name": "Розовый", "accent": "#D94ADA", "accent_hover": "#EB62EC", "accent_soft": "#2B1230",
               "rings": ["#12091A", "#1A0C24", "#2A1239", "#4C1F60", "#D94ADA"]},
    "orange": {"name": "Оранжевый", "accent": "#F48632", "accent_hover": "#FFA351", "accent_soft": "#2E1A10",
                 "rings": ["#170D08", "#25140A", "#3A1F0E", "#5C3016", "#F48632"]},
    "red": {"name": "Малиновый", "accent": "#FF3B73", "accent_hover": "#FF5D8E", "accent_soft": "#34111E",
              "rings": ["#18080F", "#240A16", "#3A0F24", "#62173A", "#FF3B73"]},
    "white": {"name": "Белый", "accent": "#EAEAF1", "accent_hover": "#FFFFFF", "accent_soft": "#232535",
                "rings": ["#101216", "#161924", "#202432", "#2E3345", "#EAEAF1"]},
    "violet": {"name": "Неон", "accent": "#A500FF", "accent_hover": "#BF33FF", "accent_soft": "#230F37",
                 "rings": ["#11091F", "#190D31", "#28144C", "#411D73", "#A500FF"]},
}

DEFAULT_CONFIG = {
    "ui_version": 28,
    "transparency": 0.99,
    "theme": "purple",
    "settings_tab": "main",
    "background_color": BASE["bg"],
    "custom_accent_color": "",
    "background_mode": "default",
    "background_path": "",
    "background_dim": 42,
    "minimize_to_tray_on_close": True,
    "notifications": True,
    "always_on_top": False,
    "button_sounds": True,
    "ui_animations": True,
    "minimize_to_tray_on_close": True,
    "blocked_programs": [],
    "blocked_sites": [],
    "program_options": {},
    "site_options": {},
    "history": [
        [time.strftime("%H:%M"), "Добро пожаловать в BlockSecurity Free"],
        [time.strftime("%H:%M"), "Команды ещё не выполнялись"],
    ],
}

THEME = {}

def _hex_to_rgb_tuple(value):
    value = str(value or "").strip().lstrip("#")
    if len(value) != 6:
        return None
    try:
        return tuple(int(value[i:i+2], 16) for i in (0, 2, 4))
    except Exception:
        return None


def _rgb_to_hex_tuple(rgb):
    return "#{:02X}{:02X}{:02X}".format(*[max(0, min(255, int(v))) for v in rgb])


def mix_hex(fg, bg, bg_weight=0.75):
    a = _hex_to_rgb_tuple(fg)
    b = _hex_to_rgb_tuple(bg)
    if not a or not b:
        return fg
    return _rgb_to_hex_tuple(tuple(a[i] * (1 - bg_weight) + b[i] * bg_weight for i in range(3)))


def lighten_hex(value, amount=0.12):
    a = _hex_to_rgb_tuple(value)
    if not a:
        return value
    return _rgb_to_hex_tuple(tuple(a[i] + (255 - a[i]) * amount for i in range(3)))


# Real Lucide SVGs for list action buttons.
ACTION_REAL_LUCIDE_SVG = {
    "trash-2": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#F2EEFF" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18"/><path d="M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"/><path d="M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"/><line x1="10" x2="10" y1="11" y2="17"/><line x1="14" x2="14" y1="11" y2="17"/></svg>',
    "ellipsis-vertical": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#F2EEFF" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="1"/><circle cx="12" cy="5" r="1"/><circle cx="12" cy="19" r="1"/></svg>',
}

ACTION_REAL_LUCIDE_PNG = {
    "trash_white_22": "iVBORw0KGgoAAAANSUhEUgAAABYAAAAWCAYAAADEtGw7AAAABmJLR0QA/wD/AP+gvaeTAAAB0ElEQVQ4je2UsWsUQRjFf28vV4R4Oe7EQoloQLwiiIiCpdpI8H+wECtLwSaFYmEv2gjBQoKVQkotLNRSUAQlYEQUFLSQ2/XmFMVc5llkz1yO3K3JtT4Ydvi+eW9/M8OuKFAI3hkj+3trEh+qVaVF3k1lW+3UN0PqGFK7b8R20zdsa5B/YCM0fR5xG4jAx/wJkAD7ACHOTdZ0Z0vEIfP9kNrtzFf6e62mr4bUDpnvDSW2XW5nXJTYY3OUhCUip4Fp4CHwqtdkc1hiFvEe8YjIjMQLm8+VGtclrQignfmkzeMtbWkQqThVqelJP/EZmxOYJRKeCQ7EyHOJlQ3EopzAMUfeAccRMxJPbR50iTe8LaSey2994V8JQ+qF3DPXW0+2v+nhKgwOqedD5uVWy/VWy/WQeTmkni/yjRUtMMzK7FWHBgDioGF8ZOLt6n/wXxVenqADEEtrH0kS12ujBYtLMXKkWuUlQEi5liRr85GCKzUtAos9pctFHug7Y0HIp1PDfuJd5Wum+rzdrHWFr25Q4jVQBr4APwuyx4HdwG9WOTS5S283DQZoZT4rcwuYKCLO9d1woVrX3YHEXfmTx3/soNERpWGJY2Z14htvNK1f/b0/8pPdArX4VgUAAAAASUVORK5CYII=",
    "kebab_white_22": "iVBORw0KGgoAAAANSUhEUgAAABYAAAAWCAYAAADEtGw7AAAABmJLR0QA/wD/AP+gvaeTAAABM0lEQVQ4jdWUQUoDQRRE308cUGPPIiYiWSgK4kYEr6NH8BSKR9Aj6HUUdKEuIyEhkx7JTAQXJuVCEVd2xwhqQW+aqv+r69Mf/hsshlSWak5e2AeozHHhnGUzd5aUFF73RS69n1tJcyFdJeh2wCbGluBScAVslwM2Q7pgZ/dMu6yRGey9PYG+G9EO6eIyzrUzgUOACpy5ut3E6H4X3iv1XmksPzg8gGGuk8ToJUZv6HUcowlm/JSpNa7SAbrv/NXqmFatad2ZHJt9NDcsbthRhRcb1pE4BpwJJ3EUcjsVvFeaZXI/VvC7iMpslGv30wc5Xarb9cyF9aCFskYbaLxd0HcF67Zhz1/pwktonjWg8bGEjJVyibWQLghJSfGou2nXZlTGRaFljTkAsCrnaWp+VsN/D69yU4eJeHm2QQAAAABJRU5ErkJggg==",
}


def draw_action_svg_icon(canvas, key, x, y):
    try:
        img = tk.PhotoImage(data=ACTION_REAL_LUCIDE_PNG[key])
        if not hasattr(canvas, "_action_svg_images"):
            canvas._action_svg_images = []
        canvas._action_svg_images.append(img)
        return canvas.create_image(x, y, image=img, anchor="center")
    except Exception:
        return None


CTA_LUCIDE_ARROW_RIGHT_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="#F2EEFF" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>'
CTA_LUCIDE_ARROW_RIGHT_PNG = "iVBORw0KGgoAAAANSUhEUgAAABwAAAAcCAYAAAByDd+UAAAABmJLR0QA/wD/AP+gvaeTAAAA8ElEQVRIie2WPQrCQBBGv1EhqIlgoWKjtxBFsBcLj2FnI7Yi1h7Be3gBU3kHwcI0gQSjYoLI2Fgs/g8RUcyDLWZgeLPLDrtAxK9D0gLL4pSexAgA/AOG+Txt39+Wwtrlrucwn9fMttmQ1MekQgKWSljX4phKpWI8h/vKLtlz2Iyk/yO9mkPL4lRaQ4cIBYmUCDVmNJTUggJUjSLZD4Wey2MwehLZ/S4wz2SpoqbEcxiWxGViu8cgrWH1liP10Qrd4S0+elMj2Q/KXG5fyERvongOGSgroRkc0czlaPNq/dUcPmO3x0RPogR86IsR8XWcAO2eK+ZHLv7fAAAAAElFTkSuQmCC"


def draw_lucide_arrow_right(canvas, x, y):
    try:
        img = tk.PhotoImage(data=CTA_LUCIDE_ARROW_RIGHT_PNG)
        if not hasattr(canvas, "_lucide_arrow_right_images"):
            canvas._lucide_arrow_right_images = []
        canvas._lucide_arrow_right_images.append(img)
        return canvas.create_image(x, y, image=img, anchor="center")
    except Exception:
        return None


# Real Lucide SVGs for CTA/banner icons.
CTA_REAL_LUCIDE_SVG = {
    "shield": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.68-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/></svg>',
    "arrow-right": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14"/><path d="m12 5 7 7-7 7"/></svg>',
    "sparkles": '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M9.937 15.5A2 2 0 0 0 8.5 14.063l-6.135-1.582a.5.5 0 0 1 0-.962L8.5 9.936A2 2 0 0 0 9.937 8.5l1.582-6.135a.5.5 0 0 1 .962 0L14.063 8.5A2 2 0 0 0 15.5 9.937l6.135 1.582a.5.5 0 0 1 0 .962L15.5 14.064a2 2 0 0 0-1.437 1.436l-1.582 6.135a.5.5 0 0 1-.962 0z"/><path d="M20 3v4"/><path d="M22 5h-4"/><path d="M4 17v2"/><path d="M5 18H3"/></svg>',
}

CTA_REAL_LUCIDE_PNG = {
    "shield_accent_24": "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAABmJLR0QA/wD/AP+gvaeTAAACWElEQVRIie2VS2gTYRSFvzupCa3txgfFhdr6WLkRIhS1DQEFsaIFJWCL4EYLCvWBIG1TcBaSqJRKfCBWqm60KC6CoqIrIdqFWtSFglRsqYhVCq4aMenMdZFUp8mkadSFC89q5t5zz3d/mOGHEtRer8u6AlpbyozMxmQGtTJlcQnYCYByPVVBa/dDmfhjQEdAG0WJAStyWkNAWyQhD0oCdAW0VmExNmsQWhT8DncvigHscdSei02/7eGZCh9OPJKRgoCOgMZEOeCyyIjC4WhC4lnfdlFOA0tyjQo90YQcyQO0B7XGsBh2eCeBAVWu+r5yzXwtKWdQ22b1VU6wS2x2I6wFyqYYllJz8rGM4ijCJPOncAohX5J75qAkXU4DwNn78h3oA/pMv1aky9miwk1ABBYCowCG27AqwzOF58oclKQF7916roC/qf+Afwhg2FhTz+L8fGcp8eD9mSWk8wB4+Owo5v2hxWTorxmvxVgeIJKQT2gGorChVIAqGwEQPpoD8iUPkFU8a2rprNPq2YZ3NugioDlD4razNw2gwhnAAqrEy+VQSD3Fws2glgFXgLlA2rCJFQREE/IGoTuzCI0rx7hhBrWyUPjR9VqVsrgFbAJAOHX8ibwtCADwGnQh3Mm+7khZvAzX69bpLpVwgzaVGbwCmrLF+FA1x3LzXG80c5V60/M4p7DXYXxhCxcNG1WDfSirHSMXxpMc7B2UdG7WjFdmR0C3idIDLC9geQcciiTkbqGMondyq1/nLCinGWE/UJctP0U5P/6Nfretf1vhdbq0Pag1pcz8AB1vxhvdwFY3AAAAAElFTkSuQmCC",
    "arrow_white_22": "iVBORw0KGgoAAAANSUhEUgAAABYAAAAWCAYAAADEtGw7AAAABmJLR0QA/wD/AP+gvaeTAAAAm0lEQVQ4je3UPQoCMRAF4DdT6yLoyVy8iY1iLxYeQbD3aEuyMGl13zZuI/4FMoU/r5sUX5gwGeCf3KTAOgUuiqJNw7FFXiySFrkqilvLwxUui5NUCzwOeGq5+S5cbg/MOOs6VM9wEaicsYNgDgCq2I4msn4Ip8CagtO9C1+3gn01leVQajbwZtyeIjsuk/E5KOD0pV2XkMva/I30N4bGYNNSF5IAAAAASUVORK5CYII=",
    "sparkles_accent_24": "iVBORw0KGgoAAAANSUhEUgAAABgAAAAYCAYAAADgdz34AAAABmJLR0QA/wD/AP+gvaeTAAACtElEQVRIiZ2VXUsUYRTHf2dmWElMg/TGhMiUbooKJU1ZG73yPskrP0AQJAQL6xpMoBZdReIn6FL8BrGObUahFkQ3YpBdJ2ElyS4ze7qYZ7Zd2djZ/vDAcJ7z8pyX/xloAhlXezKu9jRjYyVVzI3ptBOy74TsZ9M6VU8nm9aubFq7/iuAKncBG7AF7p2891ztFNgT2PNc7WwqgDegrcBwlWjYyCovPw6ZBDqAjuOQyTgTJ0mAUhujlGmpErUEpxgBXnqudpZC9uzIOURpvgB+eK72JStRmXHzdWgOZWEiiWnSHsTOfGADAImCer4cKPSHMBMrhzCj0O/5ciCNPGdG9bRj8R1wRLmvFoLyDAhSJc567+QnRE0uhXwGSNn0eb4cNMzAG9J2x+YBplfqkLchb66dYopZb0jbqzOJXx77qMnAG9BW09BxU5YB/g7C1lJBboBKLs2OwnUjD4AdII/FeuqITW9HftcEyI3ptJnzYaiZlhhbZZs7T3zZB5gf0wuqrGr0gJMoAm9FWVl8LauSu6nn1OErEYliHAIbouTVIb/ky6d6JZxz9bIETGg0UbeAM1XXQVDmfMIp0jrDUE9WC8cyStm0Thn61y2RwAcRbi+8ki8A8yN6UW3WFK7W8RuVCJYXC7KWuMkCO4sFGQSVuTHeo1wzZo2bHCPeH48L8g2iMS2mmBV4BIDNFbuMhMpHU6SHLUWex1yoh0qA+XG9VA7YBrAcBhfWZReSE+1fsCBioXHeBrSVA7bjlft0U36ZEqDCOGr2krDdyDkk3KZE7B0C3IpEWU9iGGXgy4HlMAgcAUeWw2A13bEqzs6Yg6WVldE4AMDCuuwq9Cr0xvWPkTpik2j8YhSdY94kCdCQLDHm0uoTsRVgY6kgbhK7xP9kUVaAEAgElpPaNYXMqHZnRrW7GZs/fYgXAtiwjCkAAAAASUVORK5CYII=",
}


def draw_cta_svg_icon(canvas, key, x, y):
    try:
        img = tk.PhotoImage(data=CTA_REAL_LUCIDE_PNG[key])
        if not hasattr(canvas, "_cta_svg_images"):
            canvas._cta_svg_images = []
        canvas._cta_svg_images.append(img)
        return canvas.create_image(x, y, image=img, anchor="center")
    except Exception:
        return None



# Real Lucide SVG sources for sidebar icons 3 and 4.
# Display uses PNG rendered from these exact SVGs so Tkinter can show them.
SIDEBAR_REAL_LUCIDE_SVG = {
    "site": '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.65" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><path d="M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"/><path d="M2 12h20"/></svg>',
    "settings": '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.65" stroke-linecap="round" stroke-linejoin="round"><path d="M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"/><circle cx="12" cy="12" r="3"/></svg>',
}

SIDEBAR_REAL_LUCIDE_PNG = {
    "site": {
        False: "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABmJLR0QA/wD/AP+gvaeTAAAEyUlEQVRYhdWXW6hUZRTHf2vPuaXHmXEGL4GSaR5JikJKy8wsS06ZCfrQQ70EVkQXHxTKCCICrezyoNFL9FRhD2qYdoqOpWiXk2RqKF3sjiIje8+ePdpxjjN79TDf3vPNnJljh4RowTDf+v7r8v8ue+214T8WGY2x52mqXelVh3kCU1VZBCDCHoU/JWRgCPqyWQkuKoFiXheqsg64Dei4gPkQsBtYn8zI/n9FoFDQmVLhVeDuf0K0iezQBGtSKTneysBpmdzVXqlwoCF5SeCQpav5ASDCt0DJwu+RCgd8V5eMikDR04dE2AmkzNQg8FJFmKXCpZbpRoTXYjbKpDL0ABuBc2Y67Qi7AldXtSJRJwVXewNPy4Gnan6HfV8vN9jz1vxRVe1Q1c7A0++j+WJenwXwfZ0eeHrEsj8/0k4AEJzWnsBT33Lqy+W0G+D0aR1nY3awgqdLLR/31CkdC5DLaXfgaZ+Feb6vM1oT8HSnvULX1WSEFT192MK+GOab169j3NpuQ+Kw5fu+7RffgWJeFwJLjToYOiyzn2eF+63x640EFDbHinBfNJw4Uc6EDiuo3YnlgacLhhEwz3kkm9Jp+SVeXaBZ4MZqbP5KnmVbI4HBElupXlaAm/N5TUdYOi0/YxOklsuBaoWjWmQASqHDC3XRKywAEmaln8pUGaRBJk+Ws8BeoyYSygIb1wQbqBYpgMXR8TpUI99FrcLtTqclX+ccMsdSh51/JCJ8bo1tH1Ip8QQ+M2pnB/TGBES4LnaED4dHpscaH21FADgWk1ZmNoKhsCvGhesB2gDCkGmOxI5zAk+fbPCdawW+PfD0ymbZQ2WKVdtvGBYnZFZc/JVp1fUABU9zAhNGWNnFFyGXHC+ToiPQC9lfbNGw+t8GQMg+hJWG2VsoPzbYPwjMAFDYJHCiWVCBKQqPGfU48GaDwSyUB4y2p0bA4bdoD0Q5OC4jdYWm6Ok1agiI0J8cLzuaESjmdQUaE/gymZEXbbyQ1yeiKyDCH9XUgIQciIy0ybs/VH6iZnBVs+RGYkzE8jHiWLFFGYgJDEEftSJxa6GgGdtRHL6x1JtaplfmW6QP2lAQaFaVW4xaOhfycUzA1PzdBuyUCk/VxXXYD1QABBadPKljGnPnctqtxAnKFahvxyo8Ta3Y9U+YIMWYgJEN1vhx39fpkZJKiQfVKqcwZmwXKxoJdLWzEugy6r5MRgoRVijoFSiPNssVE0hmZB8QXa4uJ+QD+3Us8I41ji5aTUJrTnk7GuZy2i0VtgGdBtuezEhcsutaMk2wBvCNOrtdeC9qSAbLvGth8wqe3hn5BZ4uo1bO3TMltkC1ibmkja3A1QbLhwnWDiNvi+/qksDT81YDcSTqYgquPmfNH1PVTv1Vu4K8/mC1ZM9AddsDT79raMnuaMzXtC0PXF2F8AZRnag2E5vLsKkNvoK4MX1ZlHYVVhv9RBnmtwmrzZl3mvkyyiPJrNQXplYEop1whC3AeGt6SOCYwrVGj0q4AIhwSJXZ1H+85EPl3nRWPmmWZ8QPE9/XGU7IK8DykexairI9TLDW7q5GRSAS08OtAxZT29ZWUgL6UdYns9KyeRkVgUhcV5Md0KsOcwUuMx+nirAX+F1CBs6FfBQVmf+F/A39X59p1lVB7gAAAABJRU5ErkJggg==",
        True: "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABmJLR0QA/wD/AP+gvaeTAAAFJklEQVRYhdWXW2xUVRSGv3Wm08Gm3GOIBpXILYJGRaFCp3W0BCuIRAghXl5I0MSI8gCBTgfMmNALF+EBlBfikxqMARKkgli0N1orERFijQpGJbyQSBUKZU47Z/kw+5w5c5gWGjHGlUzmrPWvvf5/79l7nT3wH5sMJXndXB1ZYFOpSglwl0AMQKEJOCdCZzjFoWSnXLqlAhLlWo4SV3gSKLxBuo1wVBxqa9qk7R8JWF+uk1XZpvDMzQjNYwecEKvrm+TMQAnWQEBVVCsd5XiAPIVw0uer+QAgwrdAyoc/a6U5XlWu84YkIBHVVyzhIDDShHoFNkuYqTjc4RHCFoXtnhplXKEyBdgCXDPhUZbSUF2mK25KQFVUK1V4FwiZ0ClLmF7TKuuwWYEwzsS7whfZ0FNMNfCjid1pw/LaVlnrKNMVTpt4AbAr30rk7IF4VKeI8LU7c4HD4RBLk03Ss7ZUhxdYnHMxR3iqvkWOAFSX6QLgoClz0b6Nu7cekSvJmBb3pflYodJg3VaamRvb5WzeFRBhG9ll7wrbLEs2SQ9AKMQLPqzDJQeobZUG4LhxxxT28jxAskl6wiGWAqcMNtoJ8baf0xOQKNdyYIFxex1lof88i/KST+g7waVE2Zl95EX3OdkkPVaaxWT3xKJEVKPXr4AS9whgR32b/OL68QodC8w27tWrfewL8ttF7AV6zfiyZExHudjGdjmrZAUiWS4LMh3ONBmAVFqp9xe3bKKYTSnwxfYO6Q0K2HpErgg0GzeU6ifqxyP91AF2Zq5UJEt0hCeg4BrzMR1O4Gh9m3QH6s9wHxTag+SuOcIx3yxn+LFkh1wEvnT12JHMxrTMwEc9AuHTYGGFKT78+4EEAF1ZfibnwRu8OspMyJxPRJngHUiHGdVRXRcYOMsrnGZudVTvy8euacb7dtVjwTqiTFXxBE4w3xAv0wsCtw8ys1tuolyoaZNxrl4dNPtfMMd8Z34CaAWWGCnvAT/5kwVeVmGiGbkD4Xy+oiqMF1hp3DMou3PqCFMVlgOIRZMnAOVXbw9YnKhtkZxGEy/TB4WMAA3RWNciB/IJiJfrYjQjQKCjpk02+fFEVN9weVT5PUOXUeO2UUSvf/db8HN2mtyfjzyIqX9MNuav3ekJCKc4RLZJPJGcrWP8Ax3hG5+Y0oH4Beb43BN+LF6hYxEeN24q7fCZJyDZKZcQjhowYhdQ5R8c6aMNSBuBseQjWhQkT8a0GDyC/nSE3OuYTTXZ61zj5mNy2RMAoEKdL/31qqje6xXPdDG3yxXZRSwOCkg5LAGGZYrRuqlR/nKxqphOEnjN4yLL5Qmoa5ZWwN1cwyzhE7dfA4jygY9vJQGT3Nj7nviYFkuafUDEJO6vaxWvZefcB5wQq4E/jTutr5CPzNISLuBDH1ZSXapPu+MSUV2Ieu38j8Je9gCsLdXhfWn2CjxgsG7HYU1AeK5Vles8S2nAHFGF06E0z21sl7OJMn1L4U2T+sPlYh4e24vYab7DvC9U2FDXIhurYjrJ6mc/4p2Mfizm1zbL54MKADAXyF2uCOCaws6IssMWvoLMxVRhqyhhhFWm2vnCQuakUqwyv3nEI4dXa1tlNwEb8H+BWYk9wGhf2EboQnnI+G4LFwBRTqowjdw/L91YLAvO/IYCANbP0YnmDrdosLwBTdjvOKzx366GJMC1RFSjCHGFCrLLOpClgEYRamtaZMDLy5AEuJYs0RF2hEocZiHcIxBTUIVmUX4T6OxTDrtN5n9hfwMugdRVK1Z/0QAAAABJRU5ErkJggg==",
    },
    "settings": {
        False: "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABmJLR0QA/wD/AP+gvaeTAAAEv0lEQVRYhcWXbYhUZRTHf+fO7K7azuzOrG5mZW2QCWlikBa90VoGSWAiWlgaS4Uk+K0PCRUJUUSfehOlIMWgkl6EJCxUsBdbSiRLJC1tbZFyvXdm7oya6+z998E7d+/Mvi+IBx64zzn/c87/nudwnnvhMouNx+lMj64qJ1iDMR8A0Zko83Zjq/1zyQn4ru7A2AFkakyuAhY1TbbOS0agp0ephgRHgKlDQE7+V+am1lYrjTamMxYCDQ7LY8mPmdFuDguAv0LdtAl1LB1LzDERwAnPHEC8msrYnlSz7TZ4Laa/fSwhk7UKSUk/xzITD8iYaHDQxHY53Ih4rIIz48fYc6cUhVjh5/SVBfyBsTiA2SbOyfgmneETMyvH81X1gO9rMn3sQMwbgfiedNbaq3w97QXuHsGvkySL0mlzK4rqIyizecTk4mhSrKxVl+Fx4M8RCMynzOa4IqpAydMtAfwSbs/LeM7gbwIWAzdjlICd5/t4Z8oUKw4W3XWVrjPWAA9iTCLgEA5fCK4z8TrQAGBiVqrFDlU5+646fE8K18ZhiyA5hdOa57vq8F11FE7rNkmJ4Xz8nN6rxC/kFFUwakIZvVE5bMCQ6Q/k6U4/x1vmMDeCG/g5Dvie1qaz9t2gjgGZqN4iasSoBwLjWyAIAUsLrtbXxsi7WgjsMfqT93NmLrA7xNSSfgVjSbjtqxN7BxDIZKxLUCm9mfGC7+rpil1SnWNsBOpCVTfwRri6Q12dY2yUVMFQ9LQaWBcjumFSi1Xw1SKp3ve0pXJWRU9dkgygmFd7rEeOuq7SFT/XVdr3dDTyy6s9jGe+p+7Iz9UHcXJVFQhfuzeV4UmgC0Aw/ZzHNQAEzIxBt7W0mF/ZhM/bImuIzeeZDlwdao+nsnSY2YUhCUQ8Rr6kxnWNDyZVBCQ1lHJsEUwPVV0Ts+H5Godj0GW5nJorG89TE7A8Ru8wQHMzJ+jvj7Zijs2S6uM5q0exp01A1HiIp9It9n5ILlnMcQRoC60nMT4KcY8C00L98VSGGZWZX/T0TKy5EWxoytqzA0qRz6vN99QXNkxQzOmlWkwprwW+p95YM9au3lJeC2r9Cq7W+56CEFM+6+raii06AhN3VfaCj1MZe7k2UGOz7ULca7C/1mawX+KexmbbVWtrarEXMT4Nt4kL1n9pRZPQAuorB2LgM4SkW2yfpHmFAnMdMRsgMH5tauKAmQVD+QGFGNsob/TgGD/FvFcVcjrswAmJRwSzDIpmfN0b8KaZ+VysQlUlPE9NdcZaiYWCKwx+w/icgDbEE1GugJ/7ucTE97QDeGiYtwA4Vob7slk7EVfmcro+IXbT36RDyZfprD0ckakyJVkJ7BshwA1J2FqrTIito0j+vRKsiisGDBRJiZLHUjncb2Ki4CB9bCfBDOBDIBUyn9OYtYMA+bxudYLoOHxgBX0cIcFigzkyzlnAzsYsn5lZ3wgkhxbf06bYXI/mRdHT6uiu97RhLDEHfJQOK6ITCweVsa50WsfLhgM8X4HEP1ZHI2Oa6adOqXFCkt/pn3q10n22l5lTp9qZ0cYc039Ba6uVFLAEcAcx9yhgyViSwzhvtdK/urIvyRrHufgTEgT84NTzbiplp8YT77LK/7+cWL9dZJnNAAAAAElFTkSuQmCC",
        True: "iVBORw0KGgoAAAANSUhEUgAAACAAAAAgCAYAAABzenr0AAAABmJLR0QA/wD/AP+gvaeTAAAFC0lEQVRYhcWXa2wUVRTHf2e23aIEUGNQ0GBrApqURxBCVTqlAmKQmCDhoYJgNBAj0RgThO5WM4DtauWT+AgmfKiiAesDEggBApRuKa5QjWBDxELlEURNTSxV7HZnjh86Mzu7bSltQjjJJPec+z/n/7+PmXsHbrDJQJIipo5AWKlKEYAIiU6D99+tlUvXXUDZNH1IHHYBt2Z1taoyJ1Yviesm4PWpOiTX4JTCnb1ALoZD3GfVSvu11jT6IyDHYFGA/AwG0w1hBvCrGxuZtJnfn5r9EgBda+5arPKQHHyrTg6o8LYfVR7sT8Gc7IBVqjlJh4UojyrcBBzPcdiRMhgNPO0DQ3zrNSVFgpDnsDhq6m7DodkW5qowTuAKwr6wwRdWraSCfBl7wCrV25M2u4ApV5WtHKysl+nBUKRY6xDMPgac0DBzYvul1QtkLEGnTXWf5PBLKoel2UEblgCn+8gtkiTVwYA/AxFTxwM/um4HsErhvAFzVShUpR1hj23zQdVhudxTdatIhybDrAQeA24GmgS2o9yjQhWQBxByGLv+sDRBcA8ok305QnVlnWx0ve3diFCj02SyKmMBnBAnTg/ne6tG2oCY+2RYtFjHq/ACgC1MApoguARCMoDP/sj4Vmbq1E6TYwoJhM0Imw2H78Zc4mi0WIt7y9NgTYNUuunx28QBx0XPj5i6LrvImhKdJXBQYWIPBBNVOLCmRGdl90VNrUCY57p2yqCum4CKBjkLbPL0AG+Umbrc618xSXMNZROQ64YuKGxQ2ABccGO5hrJpxST1MERNfVEhEhD6UVWtePjMtyD8F68KfOrPCpSDCsDwwZhAvtvVHE5SGIvLqlhcVoWTFALNbl++iwVUVCgP1Ktu/ZfXgpwZAqwmSebGeQ4464ZGRUu4G0Ad7g9Aa6yEtPl5Xe0af5QuNvowo1DucsMtuXGe/7hROnsVANC0AKGPQ0p0YMd4T5Yh4OXZmjf6Nz4BRrmhsxV1XeurIU56OBUWWqV6i+evnqnDgEV+v4utaOAc6f1RkDSptgo1HOTMOAuGtrNRhWcCROtBFCAsxJPQAhQA9yZtmspM3QogHTwFjHTTWsJCvKspKqrrVfzNvSR5G5eBlzwOfyrLS7TAUZrdWVGUtZX1sjYoMGLqDGA36Tch2zqB2ZVx2Z+Vtw4od/lsEQoq6uQ8BJbAdigO+NuyyQEq47JfDaYJNGb3CTSKQ0k2uZv3JvCV64aU9KGVXgKDMOpXa6MXix2SIxY65b9iJhrCOABHOTGonh8sxOktT5S/1ZtvJ82bEwAc9dHKsqipJx3hnChPIozF4bIa7M3r4D0rIW3U00jWTKyeqcNCHbwCzBIYDPyE8g1QoMKzfnnhmM8bLBA1dZfC472NwrUztvLIO/VyLhhcU6r5hs0BujZpryawsyIuT3h+xmvohFkKHOlDwL0h2JIdNGy29EUOHM5NsSxLUKYtWKChMb8zX5WZ3pUs5LBDhTEqfAYMcaETKuNyHCBi6gOkl6NNlcXAKYS5okwQuALsOTWCr2tqxA7ydbsTuoBt7hO0n6OmblVYDqBdF9Tj7iimaBr3eaxedrrtqj5mpLuAq5kjJES7BAhEyou1JWVgqFLmYVTSl9VrsX5dy/MMtgEXXTffEfYZyh7Sn+4LnYP48roJsGqlXZV5QGsP3X86BvM27JV/+lNzYD+nRXoHYVb6PyEGDeEUH1oN8sdA6t1Q+x+JctVbOgFrVAAAAABJRU5ErkJggg==",
    },
}


def _recolor_sidebar_png(raw_b64, color):
    try:
        if Image is None or ImageTk is None:
            return tk.PhotoImage(data=raw_b64)

        import io
        import base64 as _base64
        img = Image.open(io.BytesIO(_base64.b64decode(raw_b64))).convert("RGBA")

        value = str(color or "#7A3DFF").strip().lstrip("#")
        if len(value) != 6:
            value = "7A3DFF"

        r = int(value[0:2], 16)
        g = int(value[2:4], 16)
        b = int(value[4:6], 16)

        px = img.load()
        for y in range(img.height):
            for x in range(img.width):
                pr, pg, pb, pa = px[x, y]
                if pa > 0:
                    # Preserve antialias alpha, replace only visible color.
                    px[x, y] = (r, g, b, pa)

        return ImageTk.PhotoImage(img)
    except Exception:
        try:
            return tk.PhotoImage(data=raw_b64)
        except Exception:
            return None


def draw_sidebar_real_svg_icon(canvas, icon, cx, cy, active=False, color=None):
    try:
        key = "settings" if icon in ("settings", "gear", "cog", "⚙") else "site"

        # IMPORTANT:
        # Do not use old active=True PNG because it is hardcoded purple.
        # Use the white original icon shape and recolor it to current theme accent.
        raw = SIDEBAR_REAL_LUCIDE_PNG[key][False]

        if color is None:
            color = THEME.get("accent", "#7A3DFF") if active else "#F2EEFF"

        if active:
            img = _recolor_sidebar_png(raw, color)
        else:
            img = tk.PhotoImage(data=raw)

        if img is None:
            return False

        if not hasattr(canvas, "_real_svg_sidebar_images"):
            canvas._real_svg_sidebar_images = []
        canvas._real_svg_sidebar_images.append(img)
        canvas.create_image(cx, cy, image=img, anchor="center")
        return True
    except Exception:
        return False



REAL_LUCIDE_SVG = {
    "home": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M15 21v-8a1 1 0 0 0-1-1h-4a1 1 0 0 0-1 1v8"),
            ("path", "M3 10a2 2 0 0 1 .709-1.528l7-5.999a2 2 0 0 1 2.582 0l7 5.999A2 2 0 0 1 21 10v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"),
        ],
    },
    "shield-check": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.68-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"),
            ("path", "m9 12 2 2 4-4"),
        ],
    },
    "globe": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("circle", "12", "12", "10"),
            ("path", "M12 2a14.5 14.5 0 0 0 0 20 14.5 14.5 0 0 0 0-20"),
            ("path", "M2 12h20"),
        ],
    },
    "settings": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M9.671 4.136a2.34 2.34 0 0 1 4.659 0 2.34 2.34 0 0 0 3.319 1.915 2.34 2.34 0 0 1 2.33 4.033 2.34 2.34 0 0 0 0 3.831 2.34 2.34 0 0 1-2.33 4.033 2.34 2.34 0 0 0-3.319 1.915 2.34 2.34 0 0 1-4.659 0 2.34 2.34 0 0 0-3.32-1.915 2.34 2.34 0 0 1-2.33-4.033 2.34 2.34 0 0 0 0-3.831A2.34 2.34 0 0 1 6.35 6.051a2.34 2.34 0 0 0 3.319-1.915"),
            ("circle", "12", "12", "3"),
        ],
    },
    "trash-2": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M3 6h18"),
            ("path", "M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6"),
            ("path", "M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2"),
            ("line", "10", "11", "10", "17"),
            ("line", "14", "11", "14", "17"),
        ],
    },
    "ellipsis-vertical": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("circle", "12", "12", "1"),
            ("circle", "12", "5", "1"),
            ("circle", "12", "19", "1"),
        ],
    },
    "palette": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M12 22a1 1 0 0 1 0-20 10 9 0 0 1 10 9 5 5 0 0 1-5 5h-2.25a1.75 1.75 0 0 0-1.4 2.8l.3.4a1.75 1.75 0 0 1-1.4 2.8z"),
            ("circle", "13.5", "6.5", ".5"),
            ("circle", "17.5", "10.5", ".5"),
            ("circle", "6.5", "12.5", ".5"),
            ("circle", "8.5", "7.5", ".5"),
        ],
    },
    "image": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("rect", "3", "3", "18", "18", "2", "2"),
            ("circle", "9", "9", "2"),
            ("path", "m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"),
        ],
    },
    "badge-check": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M3.85 8.62a4 4 0 0 1 4.78-4.77 4 4 0 0 1 6.74 0 4 4 0 0 1 4.78 4.78 4 4 0 0 1 0 6.74 4 4 0 0 1-4.77 4.78 4 4 0 0 1-6.75 0 4 4 0 0 1-4.78-4.77 4 4 0 0 1 0-6.76Z"),
            ("path", "m9 12 2 2 4-4"),
        ],
    },
    "crown": {
        "viewBox": "0 0 24 24",
        "elements": [
            ("path", "M11.562 3.266a.5.5 0 0 1 .876 0L15.39 8.87a1 1 0 0 0 1.516.294L21.183 5.5a.5.5 0 0 1 .798.519l-2.834 10.246a1 1 0 0 1-.956.734H5.81a1 1 0 0 1-.957-.734L2.02 6.02a.5.5 0 0 1 .798-.519l4.276 3.664a1 1 0 0 0 1.516-.294z"),
            ("path", "M5 21h14"),
        ],
    },
}

def _lucide_path_to_points(d):
    """
    Tiny parser for the exact Lucide path commands used above.
    Supports M/L/H/V/C/Q/A/Z enough to draw true icon outlines as polylines.
    Arcs/curves are approximated only for display; source path remains real Lucide SVG data.
    """
    import re, math
    tokens = re.findall(r"[MmLlHhVvCcSsQqTtAaZz]|-?\d*\.?\d+(?:e[-+]?\d+)?", d)
    i = 0
    cmd = None
    x = y = 0.0
    sx = sy = 0.0
    paths = []
    cur = []

    def num():
        nonlocal i
        v = float(tokens[i])
        i += 1
        return v

    def add(px, py):
        nonlocal x, y, cur
        x, y = px, py
        cur.append((x, y))

    def close():
        nonlocal cur
        if cur:
            cur.append((sx, sy))
            paths.append(cur)
            cur = []

    while i < len(tokens):
        if re.match(r"[A-Za-z]", tokens[i]):
            cmd = tokens[i]
            i += 1
        if cmd is None:
            break

        try:
            if cmd in "Mm":
                px, py = num(), num()
                if cmd == "m":
                    px, py = x + px, y + py
                if cur:
                    paths.append(cur)
                cur = []
                x, y = px, py
                sx, sy = x, y
                cur.append((x, y))
                cmd = "L" if cmd == "M" else "l"

            elif cmd in "Ll":
                px, py = num(), num()
                if cmd == "l":
                    px, py = x + px, y + py
                add(px, py)

            elif cmd in "Hh":
                px = num()
                if cmd == "h":
                    px = x + px
                add(px, y)

            elif cmd in "Vv":
                py = num()
                if cmd == "v":
                    py = y + py
                add(x, py)

            elif cmd in "Cc":
                x1, y1, x2, y2, x3, y3 = num(), num(), num(), num(), num(), num()
                if cmd == "c":
                    x1, y1, x2, y2, x3, y3 = x+x1, y+y1, x+x2, y+y2, x+x3, y+y3
                x0, y0 = x, y
                for step in range(1, 11):
                    t = step / 10
                    bx = (1-t)**3*x0 + 3*(1-t)**2*t*x1 + 3*(1-t)*t**2*x2 + t**3*x3
                    by = (1-t)**3*y0 + 3*(1-t)**2*t*y1 + 3*(1-t)*t**2*y2 + t**3*y3
                    cur.append((bx, by))
                x, y = x3, y3

            elif cmd in "Qq":
                x1, y1, x2, y2 = num(), num(), num(), num()
                if cmd == "q":
                    x1, y1, x2, y2 = x+x1, y+y1, x+x2, y+y2
                x0, y0 = x, y
                for step in range(1, 9):
                    t = step / 8
                    bx = (1-t)**2*x0 + 2*(1-t)*t*x1 + t**2*x2
                    by = (1-t)**2*y0 + 2*(1-t)*t*y1 + t**2*y2
                    cur.append((bx, by))
                x, y = x2, y2

            elif cmd in "Aa":
                # rx ry xrot large sweep x y ; approximate as straight segment
                rx, ry, rot, large, sweep, px, py = num(), num(), num(), num(), num(), num(), num()
                if cmd == "a":
                    px, py = x + px, y + py
                # simple line is enough for these tiny icons if cairo is absent
                add(px, py)

            elif cmd in "Zz":
                close()
                cmd = None
            else:
                break
        except Exception:
            break

    if cur:
        paths.append(cur)
    return paths


def draw_real_lucide_svg(canvas, icon, cx, cy, size=30, color="#F2EEFF", active=False):
    """
    Draws embedded real Lucide SVG data as anti-aliased PNG.
    No external SVG files; click handlers stay untouched.
    """
    try:
        if Image is None or ImageTk is None:
            raise RuntimeError("PIL unavailable")

        from PIL import ImageDraw
        scale = 4
        W = H = int(size * scale)
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)

        icon = {
            "apps": "shield-check",
            "grid": "shield-check",
            "programs": "shield-check",
            "sites": "globe",
            "world": "globe",
            "globe-lock": "globe",
            "gear": "settings",
            "cog": "settings",
            "house": "home",
        }.get(str(icon), str(icon))

        data = REAL_LUCIDE_SVG.get(icon, REAL_LUCIDE_SVG["shield-check"])
        pad = 2.0
        k = (size - pad * 2) * scale / 24.0
        off = pad * scale
        stroke_w = max(2, int(2.65 * scale))

        def T(x, y):
            return (off + float(x) * k, off + float(y) * k)

        for el in data["elements"]:
            kind = el[0]
            if kind == "path":
                for pts in _lucide_path_to_points(el[1]):
                    if len(pts) >= 2:
                        d.line([T(x, y) for x, y in pts], fill=color, width=stroke_w, joint="curve")
            elif kind == "circle":
                _, x, y, r = el
                x, y, r = float(x), float(y), float(r)
                d.ellipse([*T(x-r, y-r), *T(x+r, y+r)], outline=color, width=stroke_w)
                if r <= 1.1:
                    d.ellipse([*T(x-r, y-r), *T(x+r, y+r)], fill=color)
            elif kind == "line":
                _, x1, y1, x2, y2 = el
                d.line([T(x1, y1), T(x2, y2)], fill=color, width=stroke_w)
            elif kind == "rect":
                _, x, y, w, h, rx, ry = el
                d.rounded_rectangle([*T(x, y), *T(float(x)+float(w), float(y)+float(h))], radius=float(rx)*k, outline=color, width=stroke_w)

        img = img.resize((size, size), Image.Resampling.LANCZOS)
        tk_img = ImageTk.PhotoImage(img)
        if not hasattr(canvas, "_lucide_svg_images"):
            canvas._lucide_svg_images = []
        canvas._lucide_svg_images.append(tk_img)
        canvas.create_image(cx, cy, image=tk_img, anchor="center")
        return tk_img

    except Exception:
        try:
            canvas.create_text(cx, cy, text="✦", fill=color, font=("Segoe UI Semibold", int(size * 0.55)))
        except Exception:
            pass


CLICK_SOUND_B64 = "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GQAaAAsACwD8//z/7v/t/+L/4P/Y/9b/0P/P/83/zP/O/8z/0v/R/9r/2P/k/+P/8P/v//z//P8JAAoAFAAVAB4AHwAlACYAKQAqACkAKwAnACkAIgAkABsAHAARABEABgAGAPv/+//x//D/6P/m/+D/3//b/9r/2f/Y/9r/2f/d/9z/4//j/+z/6//1//X//////wgACQAQABEAFwAYABwAHQAeACAAHwAgAB0AHgAYABkAEwAUAAsADAADAAMA+//6//P/8//s/+z/5//n/+X/5P/j/+L/5f/k/+f/5v/r/+v/8v/x//j/+P8AAAAABwAHAA0ADQARABIAFQAWABYAFwAWABcAFAAVABEAEgAMAA0ABwAHAAEAAQD7//v/9f/1//H/8P/u/+7/6//r/+v/6v/s/+v/7//t//L/8f/2//b/+//7/wEAAQAFAAYACgAKAA0ADQAPABAAEAAQAA8AEAAOAA8ADAAMAAgACQAEAAQAAAAAAPv/+//3//f/9P/0//L/8f/x//D/8P/w//H/8f/0//P/9v/2//n/+f/9//3/AQABAAQABAAHAAcACQAJAAsACwALAAwACwALAAoACgAIAAgABQAFAAMAAwD/////+//7//n/+f/3//f/9f/1//T/9P/0//T/9f/1//f/9v/5//n/+//7//7//v8AAAAAAwADAAUABQAGAAcABwAHAAcABwAHAAcABgAGAAUABQADAAMAAQABAP7//v/8//z/+//7//n/+f/5//j/+P/4//j/+P/5//n/+v/5//v/+//9//3//v/+/wEAAQACAAIAAwADAAQABAAEAAUABQAFAAQABQAEAAQAAwADAAIAAgD//wAA/v/+//3//f/8//z/+//7//r/+v/6//r/+v/6//v/+//7//v//P/8//7//v//////AAAAAAEAAgACAAIAAwADAAMAAwADAAMAAwADAAIAAgABAAEAAQABAAAAAAD+//7//f/9//3//f/8//z//P/8//z/+//8//z//P/8//3//f/9//3//v/+/wAAAAD//wAAAQABAAEAAQACAAIAAgACAAIAAgACAAIAAQABAAEAAQD/////AAD///7//v/+//7//f/9//3//f/9//3//f/9//3//f/9//3//f/9//7//v/+//7//////wAAAAAAAAAAAQABAAEAAQABAAEAAQABAAEAAQAAAAAAAAAAAAAAAAAAAAAA/v/+//7//v/+//7//v/+//3//f/9//3//v/+//7//v/+//7//v/+//7//v8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP/////+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+/wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v//////AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//////8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7//v/+//7/AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABjdWUgHAAAAAEAAAABAAAAAAAAAGRhdGEAAAAAAAAAAAAAAABMSVNUHgAAAGFkdGxsYWJsEgAAAAEAAABUZW1wbzogMTIwLjAAAGJleHRbAgAAABcAAB8GtQr//////////xwESQUGCLUGsM+lVv9/AACgzqVW/38AAAAAAAAAAAAAAAClVv9/AAAAAAAAAAAAALDPpVb/fwAA9Ay6DAEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACiEPJQ4SECQNAAAAAAAAAACiq6oyAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA/ip9br5F/YAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAExvZ2ljIFBybyBYAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAyMDE1LTAyLTAxMDM6NDQ6MDFAfHYJAAAAAAEAAAAAAIIjSkMQVAD3cNilVv9/AAAAHeMAAGAAAAAAAAAAAAAAxvQVCgEAAABwUG11/38AAKDQpVb/fwAA6sYuiwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=="
CLICK_SOUND_PATH = APP_DIR / "click_select.wav"
TOGGLE_SOUND_B64 = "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LwAzABUAEwDX/9X/vf+6/+L/3v8kACQAUABRADgAOQDv//D/uf+6/8H/vP/5//T/KwAqADEALgAOAAoA5v/m/9r/2v/y//P/GgAcABwAHgADAAMA8f/v/wAAAQAYABsAGwAdAAIABQDc/+D/0v/U//T/9P8nACQAPAA5AB8AHQDo/+T/wf++/9b/0v8UABEAQABAADYAOAD+/wEAz//R/87/zv/7//n/LAAsADEAMwAPAA8A4v/g/9n/2f/o/+3/BAAMAA8AEgAMAAgADAAIAAkABgAOABAABAAFAPj/+P/x//X/9v/7/wgAEAASABkAEgASAPz/9f/b/9b/0f/T/+T/6P8CAAUAIQAiACEAIAADAAQA6//u/93/3P/k/+X//f/+/xEAFAAOABEAAQADAPz//v/z//P/7f/q/+f/5//w//L/BQAGAAwADAATABMAEAAPAAMAAgDu//L/5//v//7/AwAdABkALAAkABkAEQD2//H/4//i/+3/7f////r/DQAGABEADQAFAAEAAgD+/////f8FAAMABgAGAPz/AQD0//j/9//5/wkACwAMAA4ACAAIAPH/7//h/93/6//p/wMAAQATABEAFAARAAYA+//r/9//5//h//r/+f8TABUAGgAeAAYADADv//P/6v/q//b/9P8DAAMABgAGAAcABAAJAAQAEgAQABEAEgANABAAAgAHAOz/7//o/+f//f/5/xcAEwAbABoACgAHAO//6P/g/9f/8v/p/xQACwAhABsAFQAQAPv/9v/n/+P/7P/p/wcABAAdAB4AHgAiABAAEwD8//3/8//x//r/9/8FAAIABAAGAAAABAABAAAACwAIABAADwAEAAMA9v/z/+P/3v/s/+n/BAAGABYAGAAeAB4ACQAJAPT/8v/o/+X/9f/x/w8ACwAWABUACgAMAPL/9f/h/+X/7f/1//7/BgAEAAkAAQAEAPH/7//w/+r/8f/x//T/9//9/wAA/v///wMAAQAGAAQADgANABUAFwAFAA0A7v/0/+P/4//x//P/CQAOABEAFQAMABEA/f8BAPH/8f/w/+3/AAD9/w4ADQAUABMADgAKAPz/9f/1/+7/+v/5/woADQAKAAkACQADAAQAAAD5//r//v8CAP7/AQAAAAIAAAD8//v/9v/6//b/BAACAA4ADQAHAAQA///5//T/7//3//T/CQAIABMAEgAIAAoA//8DAPT/8//t/+r/9P/2//7/AwAIAAoAAQABAPr/+v8AAPv/BwD//w0ACQABAAYA8//7//L/9f8AAPv/DgAKAAsADQAJAAkAAgABAPT/9f/y//L/AQAAAAQACQABAAkAAgAHAP7/AgD5//z//f/+/woACwAJAAwABwANAAkADgAJAAcADQAIAAUAAwD5//r/+P/2/wIAAQAPABEAFQAWAA4AEAD5//3/6f/t/+n/7f/1//r/CQAOAA0AEQAHAAQAAAD2//D/6f/x//L/+v/9/wEAAwD//wQA+/8CAP3/AAD+//z//v/+//n//P/z//b/8//2//b/+f/7//f/CQD//wUA+v/6//P/9v/y//b/9f8FAAMABwAGAAMABgD8////8f/x//r/9f8GAP3/DQAEABQADQAJAAkA9v/8//L/9f/6//v/AgAEAP//AAABAP//AwADAP//AgD9/////f/8//z/+v/6//v/9f/6//n//P8CAAMACAAOAAkAEQD+/wMABAADAAcAAgAIAAEADQADAA0ABwAPAA8AEgAQAAsABgD+//7//P8AAPz////+//7/AwADAAEAAgD9/wEA/f8BAPb/+//y//r//v8GAAYACgANAAsAEQANAA4ACwAHAAoA9//9//b//v/+/wYABQAHABAACwAOAAcABwAGAPv////y//f/8//0//r/8/8HAAEACgAJAAAABQD1//v/9P/4//P/8P/3//P/BwAEABcAEwARAA0A///9//b/8//s/+r/+f/2/wcAAwANAAgAEgAQAAIAAwDy//D/6//q//P/8v8DAAIACwALAAgACAD8//n/+P/z//j/8v/0/+7/8f/t//T/8f8EAAEACgAKAAUABQADAAMA/f8BAPP/9//1//X/BwAEABYADwAXABAAAwD//+//7f/o/+j/8v/3/wIABQAEAAcABQAGAPb/9//o/+f/5//m//v/+/8QABIADwAVAA8AEAAJAAcA/v/9//7////+/wAA+//+/woACQAXABIAGwAVABMAEQADAAQA9P/3/+X/6P/t/+v/BwAAABsAFgAcABwACgAKAPf/+f/y//P/+P/4/wsADAAYABkAHgAeABAAFAD8/wUA9v8AAPr//f8JAAUAEQAMAA8ACgAKAAkADAALAAIAAAD0//P/8f/z//b/+P8CAAUADgAPAA8ADQAFAAQA9f/y/+j/5f/k/+f/8f/2/wMABAASAA4ACgAJAPj/+v/y//H/7//r//X/7v/8//T/AgABAAEABQD7//v//P/6//f/9f/6//b//P/6//3///8DAAQAAQAEAPf//f/w//T/8//0//b/9v//////CAAMAAcADQD7//3/9f/4//T//f/z//v/BAAGAA4ADgAUABcAFwAaAAIAAgDu//L/6//w//j/+f8EAAEACQACAAwABgAHAAQA/v/+//T/9P/0//D//v/4/wcAAwAJAAsAAAAHAPz/AAADAAAABAAEAP7//v8HAAMAGgAVABsAFwALAAUA9v/x//b/8v/7//v/AQACAAgABgAKAAQADAAHAP///v/t/+//7v/v/wQABwASABQADQANAAgACQAGAAcAAgAFAPr//v/v//L/+P/4/xMADwAdABUAEwAPAAQABgD5//7/9f/5/+3/8v/3//7/CwASABoAHQASABAA+f/z//H/6//4//T//f/9//v//f/7/wAACAAPAAkADQD/////9v/0//3/+v8KAAYACQAEAAMA//8DAAAADQAJAP//+//l/+f/4f/m//L/+P8MABAACwALAPz/+f/z//T/7//1/+7/9f/v//X/AAAFABMAFAAQAAsA8//u/+T/5P/2//r/CQAOAAgADAAAAAEABgAHAAkACwABAP//8//u//D/6v8BAP7/BgAFAP7//v8CAAAACwAHAAYAAwDv//H/5v/q//r///8WAB0AHQAiAAwADQD7//v/AAAAAP///v/3//f//f///w0AEQAdAB0ADQAKAPH/8f/z//T/BAAHAAUACgD2//r//P/9/wkADQAHAA0A+v/8//T/8f8BAP//DgAMAAoABQAAAPz/BgADABAADgAFAAIA8//y//P/8v8NAAsAHgAbAA0ACwD5//n/9f/4//3//P/x//H/6f/v//b//P8MAAwADgAMAPr/+//y//L/AgD//w4ACAD8//f/8P/t/wEAAQAPABEABAAFAPP/9v/0//j/BgAGAAoABgD1//T/8P/z/wEABwAHAA0A9f/7/+r/7v8BAAIAFAASAAkACgD2//z/+v8BABAAEgAMAAoA9P/w/+//6P8IAAQAFQAYAAIACQD0//r//P8AAAwADAAIAAgA+//+/wAABAAOABAADAAMAPr/9//2//D/AQD8/wIAAgD3//v/7v/y//r//P8JAAsACQAMAP7/AQD4//n////+/wMAAgD8//7/9v/7/wIABwALAA4AAwABAPX/8v/2//T/BAAFAAEABAD4//z/9v/8//v/BgACAAsA+f////T/+P///wMACQAKAAQAAwD5//b/+P/2/wQAAgAFAAQA/f/9//n/+f8FAAQACQAJAP7//P/1//L/9f/1/wUABAASAAsADAAGAAMAAwD//wYA9//+/+P/6P/Y/93/2f/c/9v/2//w//H/AgD+/wkAAgAXABAAJQAgABsAGwDu//b/1//h/+T/6/8FAAoAHAAiABQAGQAPABIA//8BAOj/6v/c/97/6//w/xQAHAAjACYAEAAOAPT/8//m/+j/9v/2////+f8JAAQAGgAfACUAKgAXABcA8f/t/+T/3//q/+n/+P/4/wsADQATABkAJgAqACgAKQD4////1f/e/9n/4//9/wsAHQAlABoAHwARABUAAQAEAOv/8P/c/+P/5f/r/w0ADwAqACQAIAAWAP7/+P/s/+z/9f/4//r/+v/6//f/CgAJABwAHwAZAB4A9P/7/9P/2v/e/9//9f/x/wMAAgAMAA4AEgAUABIAEQDu/+3/zf/N/9P/z//5//n/IgAmACAAIQARAA4A/P/7/+v/7v/g/+H/3P/b/wQABgAoACsAKAAoAAUAAQDc/9b/6v/k//b/8//x/+//CQADACoAJQAqACgA///+/+H/4f/g/+P/7f/t/xUAEQAlACEAGQAVABQAEAAEAAIA2//b/8X/xP/4//X/NAAxADIAMQAUABEABQD8//f/6f/o/+D/6//o/w0ADgAqACwAKgAuABoAHgDo/+v/0v/V/+L/6P/2//3/BQAIABgAHAA2AD0AHQAhANz/2//O/8z/6//o/woACAAjACAALgAvACAAJgD1//j/2//Z/9b/1//k/+v/GAAgADcAOgAfAB4A7f/t/93/3f/i/+b/2f/e//X/9/8rACgANAAwABwAGwDw/+//1v/T/9r/2P/p/+n/EQARABsAHAAbABwAHQAeAOv/8P++/8L/0v/O/wgABQAeABwAGAAXAB4AHwAEAAYA3P/Z/9n/1//x//D/FAAUACgAKQAoACoABQAEANb/1P/c/+D/7f/u//b/8P8SAAwAMQAvACMAJgDt//H/2v/a/+r/6f/v//L/BQAFACgAJAAoACYACgAKAOr/5//R/8//vv+//9D/0v8IAAoAGwAeAA8AEgAIAAoA+v/6/+7/7f/p/+n/AwAEABkAFwAUABIAIgAfABIADgDt/+3/6v/t//3/AgAEAAYAAwADACAAIQAkACcA8v/y/9r/2f/l/+b/+f/3/xAACQAoAB4ANQAsABMACgD9//P/9P/t/+L/5P/4//z/IgAmADYANwAOAAwA8P/q//3/+f/z//L/7P/s/wkACwAeACIAIAAiAAwACwD2//H/4P/c/+D/3/8JAAkAEAAPAAUABgAXABgAEAARAOP/5P/E/8b/6f/u/xYAGwAUABYAEgASAAoACwDu//H/1//Z/9X/2P/w//P/CQAHACsAIgApACEA7v/s/9z/3v/s//H/7f/y//P/9f8SABQANQA6ABcAHQDd/+D/1f/V/+H/3v/y//H/DQAOABsAGwAXABUABwAFAPf/+P/T/9P/2P/V/xYAEAAwACsAHwAbAAkACAAAAAAA6P/l/8z/yf/e/+D//v/+/xcAFQApACcAHQAWAAIA+//n/+T/5f/j//j/9/8SABMAPQA+ADcAOAD7//v/yv/I/9P/zv8LAAQALAAoADYAMwAnACUA+P/5/9r/2f/h/93/AAD//x8AHwApACUAJQAfAAMAAQDy//L/+//9//X/+P/u//H/+f/6/xoAGQAoACMAGQAVAAYAAwDl/+X/1f/T/+7/6f8bABYANgA2ACkALQD8/wMAxP/L/7H/t//l/+f/JQAjADYANgAdAB4A+P/1/9r/1//R/9D/7//t/x0AGgAiAB4AEgAPAPz////n//D/5//w/+7/8P/0//P/7//w//3/AgAYABsAEAATAPr//f/d/9//0f/R/+f/4v8NAAkANQA3ACoALgD4//v/zv/Q/7n/u//a/9j/GAAVAEAAOgAtACQA+f/y/+L/3//g/+H/6//u/w8ADQAjAB4AGAATAAUA///7//b/+//3//L/7//0//T/+f/7/////f8gAB0ALAAuABEAEwDb/9v/x//J/+v/6/8NAA4ANAA3AD0APwAPABQA2//g/8T/yP/m/+j/GwAbAD0APAA4ADgAAgADANv/2//f/9j/+P/r/wwABQASABMAGQAaABAADAD6//b//P/5//z//P/v//P/7v/y//7/AQAZABwAHgAiAA8AFQDv//H/0P/M/+P/4f8JAAoAKgApACoAKwAOAA8A7P/s/8b/yP/U/9j/CAANACYAKAAjACIADAAMAPT/+P/n/+f/8f/q/wIA/P/5//j/9v/2/wQABQALAAwAEwAWABQAGAACAAcA3f/j/9L/2f/4//3/GgAfACEAJwANABIA6//v/9X/2P/d/97/BQAKAB8AJgAbAB8ADwAMAPP/7//j/+H/8//u/xMADAAbABMACQABAAUA/v8HAAAAAQD8//7/+//9//n/+v/3//r/+v8CAAYADwAUAAoADwD3//z/4//p/97/4//y//P/FwATACoAJQASABAA7v/q/9//1//l/9v//f/3/xgAFwAWABkAAwAJAPH/9v/u//H/+//7/w4ACwAQAA8ABgAKAAIABwD//wMAAgAEAP7////z//T/9v/2/wQAAQAVABQAHAAcAA4ADwD2//T/5v/i//D/7/8LAA8AJQAoACgAJgAIAAUA5f/o/9r/3//u//D/EwAPACUAHwAcABcABQAEAPD/7//w/+3/AAD9/wwADgANABMABAANAAAACAD//wAAAgD///7//f/z//T/8//1//7//P8QAA4AEgAUAAEABADu//P/4v/k/+v/5v8GAAEAGwAbABkAGgAAAAAA6v/q/97/3f/t/+v/DQALAB0AHQATABcA/v8BAOv/6//s/+f/9P/u/wEA/f8IAAcABgAFAP//AAD2//v/9//5//v/+f/8//n/+//4/wAA/f8MAAcAEAAPAAUABAD1//D/6v/n/+z/7//8/wIAEAAQABoAFAAMAAYA8f/u/+X/4P/u/+r/BwAHABsAHAAbAB0ABwANAPL/+P/u//L/9//6/wcABQASAA0ADgAMAAQABAD4//z/9f/9//j/AgD5/wAA//8EAAMABgAHAAkADQALAAgABwD8//z/7v/y//D/8v8BAAAAEQAPABUAGgAHAA0A8//2/+f/6f/r/+3/AwACABcAFAAXABIACQAGAPT/8//o/+v/9f/2/wcABQAPAA4ACwALAP//AgD1//j/9//1///////+/wIA/P/8//v/9/8AAPv/CAADAAoACAAGAAYA//////v//f/9/wIABAAHAAUABwD+////+//5/wAA+v8GAPz/CgD//woAAAABAP///P//////AgAHAAMACQABAAMAAQD8/////P/6/wEA/v8GAAYAAwACAP7//f/6//v//P/6/wMA/v8GAAcACAAJAAUA/f8AAPX//P/3//7//P8CAAMABQAKAAQABgD+//n/+f/1//v/+//+/wUA/v8IAPz/AQD6//n/+//4//7//f8BAAEABQADAAMA///+//3/+v/8//7/AAAGAAMABQACAP3/+//2//f/+P/6/wAAAQAJAAYACgAEAAIA/v/6//n/9//2//3/+v8FAP//CgADAAgAAgAAAP///P////3///8BAAEABAAFAAEAAQAAAP///f8BAP3/BQABAAgA//8IAPr/BQD6/wIA//8DAAYABQAKAAUACQABAAQA/P/9//n//f/7/wQAAgAIAAoABwALAAEAAwD7//n/+v/4//3//v8CAAcABAAKAAIACAD+/////v/7/wEA+f8DAP3/BQAEAAIAAwAAAP7////9/wAAAAAAAAIA///+//z//P/4//r//P/9/wEAAQAEAAUABgAEAAIA///6//f/9v/0//v//f8CAAYACQAKAAcABwD6//z/8v/3//X/+//9/wUABAAKAAUACgAAAAQA+f/6//j/9//8//r///8AAAAAAAD+//7/+f////r/AQACAAEABwAAAAMA/f/+//n//f/5/wEA/v8FAAYACAAHAAUAAQD9//v/+P/5//v/AAADAAoACAARAAIACwD4//3/8f/3//L/+f///wEACQAHAAgABQABAP3/+//4//v/9v8AAPr/BwAEAAgAAwAHAP7/AwD6/wMA/v8CAAQAAQAGAP7/AgD6//3/+//7/wIA//8IAAgABQAMAP3/BAD4//n/9v/0//v/+f8FAAMACgAKAAYABwD9//3/9v/4//X/+v///wEADAAKAAwADAAEAAQA+//8//n/+//7//z/AwACAAcAAgAIAAIABgADAAAABAD9/wUA+/8FAPr/AQD8//7///8BAAEABgADAAYABAAEAP///P/8//P//f/1//z///8AAAgABgALAAcABwABAAEA+v/+//f/+//7//z/BQABAAcAAwABAAIA/f/9//7/+v8BAPj/AgD5/wEA+/8AAPz/AQAAAAAA/////wIA//8EAP3/AgD6//7/+v/7////AAAEAAIACQAEAAYAAwD8////9//7//r//f/9/wMAAAAEAAQAAAADAP7//P////n//////wAAAgACAAAAAQD///3////8/wEA/P8DAP3/AwD//wAA/P/9//v/+/////z/AgACAAMABAAGAP//AwD8//v//v/7/wAAAwAEAAgABgAKAAAACAD4/wIA+f/6//7/+f8CAP//BAABAAYAAQAEAAMAAQADAAIAAQADAAEAAQAEAP3/AgD8/wMAAAAFAAMABgAFAAIABAD//wAA/P/9//f/AgD5/wYAAAAFAAcAAgAFAP3//v/7//v/+//+/wAAAQAJAAMACgADAAYAAwD//wEA+f/+//n//v/+//7/AwAAAAUAAgABAAMA//8CAP7////9//n//f/4//3/+P8AAP7/BAACAAUAAwAFAAEAAQD9//7/+//7//z//P8CAAAABAAEAAAABgD9/wAA+v/6//n/+//5/wAA/f8CAAEAAQABAAIA/P8CAPv//v/8//z/+/8BAP7/AgADAAEABAADAAMAAwAEAAAABQD9/////v/6//7/+f8AAAAAAgAHAAMABQADAAAAAQD+//z//v/6//7/AQD+/wcAAQAGAAQABAADAAAA///+//7//f8BAP//AwAEAAAABgABAAQAAgD//wAA//8BAP7////+/wAA/v8BAAAA/v8FAP3/BAABAAEAAQD+//3//v8AAPv/AQD7/wIAAgADAAUAAwABAAQA/v8CAP3/+//+//v/AAABAAAABQACAAUAAgABAAAA/v////7/AAD+/wEA//8BAP///v8AAP3/AQD9/wAA//8BAAAAAgD//wMA+/8CAP3//f8BAP3/AwAAAAEA///+/wAA/P8EAPz/BAD+/wEAAQACAAEABQD9/wQA/v///wAA/f8BAP7/AQACAAEAAwD//wEA///+/wIA+/8EAP//AgAAAAAA/v8BAP3/AAD+/wAAAAABAAEAAwADAAIAAAABAPz/AgD8/wAA/v8BAAEAAwABAAMA//8BAPz/AAD8////AAD+/wMA//8EAAAABAD9/wEA/P////z//v/+//z/AgD9/wIAAAABAP//AgD//wMA//8DAP3/AwD8/wAA/v/+/wEA/////wMA/v8EAAAAAgACAP3/BAD5/wIA+//+//7//v8DAP//BwAAAAQAAAD+/wIA/P8BAP3////+/wEAAAADAAEAAgABAAAAAQD9//7//f////3/AwD+/wMAAgABAAMAAwAFAAIABAAAAAIA/v8AAP3////+/wEAAAAEAAIAAwAEAAAAAwD9////+//8//z//P8AAAAAAAADAAEAAgAEAP7/AAD+//3///8AAP3/AQD//wMAAQAFAAIABAACAAUA/v8DAP3/AAAAAP7/AQD//wIAAQACAAAABAACAAEAAwD7/wIA+P////n//f/8//3/AQD+/wIAAAABAAIAAQD//wAA+v8AAPn/AwD8/wUABAABAAkA/P8IAP3/AQD+//z///8AAPz/AwD+/wEAAwAAAAMA//8AAP///f////3////+/wIA//8AAAAA/v8CAP7/AgD+/wIAAAD//////f/9//z//f/9/wEAAgADAAUAAwAGAAMABAABAP//AAD8//3/AAD+/wIAAwACAAUAAgADAP7/AAD8//v////5/wMA/P8CAP//AAABAP//AAAAAPv/AgD7/wIA//8BAAEAAwD//wIAAQD//wQA/////wQA/f8CAAAA/f8BAP7///8CAAAABAADAAUAAgAHAP7/AgD9//z//P/5//z//P8AAAAAAgAEAAIABgD+/wQA/P8AAPv//v/8////AAAAAAYAAAAJAP//BwAAAAMAAQACAAAAAQABAAAAAAABAP7/AwD//wEAAwAAAAUA//8EAPz/AAD7//7/+P8CAPj/BgD+/wUAAQAEAAEAAQD+//3/+//8//v//f///wAAAQAEAAMABAACAAIA/v8BAP7////8/////P8AAP3/AAD//wAAAQAAAAEAAwABAAEAAQD///7//v/+//3/AQD7/wMA/f8DAP7/AgD9/wEA/v/+//7//v/+/wEAAAACAAMAAwABAAIAAAAAAAAA//8AAP3/AwD+/wUAAQADAAIABAACAAIA///+//7//f/9/////f8BAAEA/v8EAP3/BgD+/wUA/v8EAPz/AQD7/wIA+/8BAP3///8BAP//AgABAAEAAAABAAAAAAACAPz/AwD8/wQAAAAEAAIAAwABAAEA/////////f8BAPz/AgD9/wIAAAD//wAA/v8BAAAA/v8AAPz////9/wMA/f8GAP7/BAAAAAAAAwD+/wQA/f8CAP7/AQD///7/AAD//wIAAwABAAQAAQADAAAAAQABAP//AQD+/wAA/P8DAPv/BAD//wMAAQAAAAIA/f8BAP3///8AAAEAAAAAAAIA/f8CAP7/AwD//wQA/v8DAP//AQD//wIAAAACAAIAAQACAP//AgD//wEAAQADAP//AQD+//7//P8AAPv/AgD//wIAAQABAP////8AAP///v8BAP3/AQD+//7/AQAAAAEAAwD+/wMA+/////v//f///wEAAAAEAAEAAgABAPz/AwD7/wQA+/8DAP3/AgD9/////f8CAP//AgD//wAA/////wAAAQABAAEAAAD+/wAA/P/+//////8DAAEAAwACAAEAAQD9/wEA/f8AAAAA/f8CAP3/AAACAP7/BgABAAMABAD//wIA+/8DAPv/BQD+/wMA//8AAPz/AgD6/wYA+v8GAP3/AwD+//////8AAAIAAgAAAAMA+/8DAPr/AwD+/wIAAgAAAAEAAAD9/wEA/f8CAAEABQABAAUA/v8BAAAAAAD//wEA///9/wEA+f8CAPv/AAACAP//BAAAAAEAAQD/////AQD+/wUA/f8CAP3//v8AAP7/AwD//wUA/v8DAPz/AgD9/wMA/v8FAP7/AwD8/wEA+v8BAP////8FAP3/BAD9/wAA/P8DAP7/BAAAAAMA/v8CAP//AAADAAEABAADAAAAAAD9//7//f8BAAAAAwACAAEAAQD///////8BAAEAAwAAAAEAAQD8/wYA+/8HAP//AwACAAAA/v8BAPv/AwD9/wIA/f///////f///wAA/v8FAAAABAAAAAEA/v8AAP3//v8AAPz/AQD8////AAD8/wIA/v8DAAEA//8BAP3//v////3//v8DAPr/BQD7/wIA/P8BAP7/AQAAAAIA/v8CAPz/AAAAAAAAAgACAAEAAQAAAP////8BAPv/BAD8/wEA/v//////AQAAAAQAAQADAAEA/////wAA+/8CAPz/AgAAAAIAAgACAAAAAwD+/wQA/f8CAPr/AAD4////+P/+//j//v////z/BAD8/wYA/f8IAP//CQADAAMABQD6/wMA9v8CAPn/AQABAAEABwABAAYA//8EAP//AQD+/wAA+v8AAPn/AgD+/wQAAwAEAAUAAQACAP3//f/+//z/AAAAAAAAAgABAAEABAACAAUAAwAEAAEA/v////r////7//3/AAD+/wMAAgACAAYAAgAIAAIABgD9//7/+//5//z//P/9/wQAAAAGAAIAAwADAAEAAAAAAP/////9/////f8BAAEABAADAAUABAAAAAQA+f8EAPn/BAD8/wEA/f8AAP3/AAABAP//BwD9/wcA+/8AAPv/+f/+//n/AQD7/wEAAAAAAAMAAAADAAEAAgD8//7/+P/8//j//f/+//7/BwABAAUABQD+/wUA/v/9/wMA+f8BAPv//v/8/wAAAAAEAAUAAQAGAP3/AwD5//z//P/9/////v/+//3/AAAAAAQABAAFAAYAAAACAPz////7/wAA/f8AAAMAAwAFAAcAAAAHAP//BQD//wAA/P/7//v/+v///wAABgAHAAYABwABAAQA/v8DAPz////9//3//v///wEAAgAFAAUABQAFAAUAAgABAPz/+//9//v/AAD8/wEA//8DAAIAAwAIAAYABwACAP//+f/9//b/AAD7/wEAAwACAAcABQAEAAYA//8DAPr//v/4//r/+//7//7/AQAGAAMACgABAAYA/P/+//v/+v////v//f/8////AQADAAcABQAFAAYAAAABAPv//f/5//z/+v/8//z/AgABAAIABQAAAAcAAAAEAP7/+//7//X//P/4/wEA//8FAAEABgD//wYAAQACAP///v/4////+P8EAPv/CAD//wkAAgAIAAIAAgD9//3/+P/+//v//v////3/AQAAAAQABQAFAAUAAwD///7/+//8//z////8/wAA//8DAAEACQD//woA/v8DAPz//v/5//v/9v/5//v/+v8CAAEABAAEAAMAAgACAAIA///+/wEA+/8DAPr/BgD+/wcAAAAFAAEABAADAAIAAAD///z////+/wAAAQAAAAEAAAD//wUAAAAHAAMAAAAAAPr//f/9//z/AQD+/wMAAQAGAAIABwAGAAIAAwD+/////v/9//3/+v8CAP3/BgAEAAcABgADAAAA///7/wEA/f8AAP3////8/wQA//8FAAIABQADAAIAAQD+//7//f/7//z//v/+/wQA/v8DAP3/AgABAAMAAgADAPv/AAD2//3/+v///wMAAQAGAAAAAwADAAEAAQD///3//P/6//v/+P////v/AgAAAAQABAAEAAQA/f/+//r//f/+//3////+//7/AQAAAAQABAAIAAEABQD7//7/+//9//r/AAD8/wEAAAABAAQAAQAFAAIAAwD+/wQA+/////n/+//7/wEAAgAEAAYAAgAFAAAAAwD//wEA+v////j/+f/9//v/AgABAAIABQAEAAcAAgAEAP/////+//z//v/9/wAA//8EAAEACAAIAAQACQD8/wMA9v/+//f//v/+/wEABAAFAAQABwADAAYA//8BAPr////6//7//////wMAAwAFAAYABAAFAAAABAD+//7/AQD8/wAA/f/+//7/AQD+/wQABAAEAAUAAwACAAAAAQD6////9/////n/AgABAAIACAADAAgAAQAFAPv////3//r/9v/9//3/AgAIAAAACwD//wYA////////+P////j//v/+/wMAAQAFAAEABAADAAAAAAD///v/AQD6/////P/+//7//f/9////AQACAAQAAQACAAEA/f8AAPj//v/3/wEA+f8FAP7/CAAEAAYAAgAAAAAA+P/9//b/+f/6//z/AgADAAUACQADAAgA/f8CAPr/AQD5/wEA+v////7/AwABAAQAAQADAAEAAQD+/wIA+v8EAPr////+//3/AAAAAP7/AwABAAYABQAFAAIAAwD7//3/+//4/wEA+/8FAAAACAAEAAoABAAGAP//AAD6//z/+P/+//3/AQAFAAMACwADAAsA//8BAAAA+f8BAPf/AAD8/wEA//8CAAMAAgAFAAMAAQACAP////8BAP7//v8AAPz/AAD9/wIA//8FAAMABAADAAQA/v8DAPn//v/4//7/+/8CAAAABAAFAAQABQACAAIA/f8AAPf//P/4//3///8AAAUAAgAFAAQAAgACAAEA/f8AAPz//v/8/wAA/P8CAPz/AAD//wAAAQACAAIAAgAEAAAABAD///7////3/wAA9v8CAP3/BQABAAYAAwAAAAUA+f8DAPb//v/6//z/AAACAAIABQADAAMABAACAP///v/9//3//f//////AQAEAAEABAAAAAAABAD+/wMA/////wAA///9/wAA/P8BAPz/AwD9/wQAAAAEAAAAAwD+/wAA/f/8//7/+v8DAPv/BgAAAAcABAADAAMA/f8BAPr//f/9//v/AQD9/wMAAgAEAAIAAgACAP7/BAD6/wMA/P8AAAAAAAABAAEAAgAAAAMA//8CAAEA//8DAPz/BAD5/wMA+v8CAP3/BAD//wYAAgADAAIAAgD//wAA/f/9/////f8CAAAABAAEAAIABwD+/wMA/f/+//3/+/////3/AQADAP//BwD//wUAAAABAAAA/f8BAPr/AwD8/wMA/v8CAAEAAQACAP//BAD//wIAAAABAAEA/v8AAP3/AAD+//////8CAAIAAQACAAAA//8BAPz//v/9//z////+/wAAAQAEAAEABAAAAAAA/v/+//7//P////v/BAD+/wYAAAAFAAIA//8EAPv/AQD9//3////8/wAAAAD//wAAAQD//wIAAAD//wAAAQD9/wIA///+/wEA+/8DAPv/BQD6/wgA/P8GAP7/AQD///7//f/9//3//v///wAAAQACAAMAAQADAP//AAD///3//v/9//7/AAABAAIABAACAAQAAgACAP//AQD9/wAA//8AAAEA/v8EAP7/AwABAP//AQAAAP////8CAPz/BAD9/wAAAQAAAAAAAgD+/wQAAAABAAMA//8CAP///v8AAP3/AQD//wEAAQACAAMAAQACAAAA//8BAPr/AQD8//3/AgD8/wYA/v8FAP//AgACAP7///////v/AwD8/wIAAQAAAAEAAQD//wIA/v8AAP7//////wAAAAD+/wIA/v8CAP3/AAD+/wEA/v8BAAEA//8EAP7/AgAAAAAA//8CAP7/AQD//wIA/f8EAPr/AwD/////AwD8/wQAAAD//wMA/f8CAP///v8AAAAA/v8FAPz/BQD//wIAAQAAAAAA//8AAP7/AgD8/wUA+/8EAP//AAACAP//AgAAAAAAAQAAAAEA//8CAP//AAAAAP//AAAAAAAAAgD+/wMA/f8CAAEA/v8AAP7//v8AAP//AAABAAEAAQADAP3/BAD6/wUA+f8CAP3/AAAAAP//AgD//wUA/P8FAP3/AQAAAP7/AQD+/wIA/f8CAP7///8BAP7/AgD//wAAAgD//wIAAAD////////9/wEA/f8CAP3/AwD+/wQA/f8FAPr/BgD5/wQA/P8BAP//AAABAAEAAAAEAP3/BAD+////AQD9/wEAAAD+/wMA/v8EAP3/BAD+/wQA/P8EAPz/BQD8/wMA/v8BAAAAAQD//wEAAAAAAAMAAAACAAAAAgAAAP//AQD8/wMA+/8CAP//AQAAAAEAAQD//wQA+/8DAP7///8BAP//AAAAAAIAAAACAAEAAAD//wEA/f8BAP//AAD//wIA/f8EAP3/AgD9/wEA//8BAP//AQD+/wEAAQD9/wUA+/8EAP7///8CAPz/BAD+/wIA//8CAP7/AgD+//7/AQD8/wMA/f8DAAAAAQABAP//AgD+/wAA///+/wAA/v8BAAAA//8DAP7/AwD///3/AQD9/wEA/v8AAAAAAAACAAAAAgD+/wMA/f8DAP3/AgD+/wMA/f8EAP3/AwD/////AgD+/wMA//8BAAEA//8DAP3/AwD7/wEA/P8BAP3/BAD8/wgA+v8IAP3/AQAAAP7//v///////v8BAP7/AwABAAAAAgD//wEAAAD+/wEA/v8AAAAA//8CAP//AgD//wEA//8BAAEA//8BAAAAAAABAP//AAD+/wAA/v8BAAAAAAABAAAAAgAAAAEA/v8BAPz/AQD9////AQAAAAAABQD//wUA//8BAP////////3/AAD//wAAAgD//wMAAgAAAAQA/v8CAP///v8BAP3/AgD+////AQD//wAAAQAAAAAAAgAAAAAAAQD+////AAD9/wIA+/8DAP3/AwABAAEAAgABAP//AwD/////AAD9/wEA//8AAAAAAwAAAAMAAQD//wEA////////AQD9/wIA/f8DAP7/AwD9/wMA/f8EAPz/AgD9////AQD9/wQA+/8FAPr/BgD9/wEAAQD+/wMA//8AAAAA//8BAPz/AwD9/wEAAwD8/wYA/P8DAP//AAD//wAA/v///wAA/v8CAAEA/v8FAPz/BQD9/wEA/f8BAP7/AAD+/wEA/v8EAPz/BAD9/wIA//8AAAAA/v8AAAAA/v8DAP3/AgD//wEAAAAAAAIAAAACAAAA//8CAP//AAD///////8BAP7/AwD+/wMA//8AAAEAAAD+/wIA/P8CAAAA/v8DAP//AQACAP//AQAAAAAAAAAAAAAA//8BAP//AAABAP//AgD//wIA//8CAP//AQAAAP//AQD+/wIA/f8BAP//AAACAP//AwD+/wQA/f8DAP3/AwD8/wIA/f8BAAAA//8CAAAAAAADAP7/AwD+/wAAAAD//wAA/v8AAAAA//8BAP//AAABAAAAAQAAAAAAAAD//wIA/v8AAAIA/f8CAAAA//8CAP//AgD//wEA/f8BAP///v8AAP3/AQAAAAEA//8CAP7/AgD+/wEA/v8BAP3/AgD9/wAAAQAAAAEAAQAAAAIAAAAAAAIA/v8DAP3/AwD8/wMA/v8AAAAA//8AAAEAAAABAP//AgD+/wAAAAD8/wMA/f8BAP//AAACAAAAAgD//wIA//8BAAAA/v8BAP//AAABAAEAAAACAAEA/v8GAPr/BQD9/wAAAAAAAP7/AgD+/wIA/v8CAAAAAAABAP//AQABAP7/AQD/////AQD+/wEAAAABAP7/BAD9/wQA/v8BAP//AgD8/wQA+/8DAP//AAADAP3/BAD9/wIAAAD+/wEA/v8AAAAA//8BAP//AwD9/wMA/f8CAP7/AQD9/wEA/v8BAP//AgD+/wIA/v8CAP//AAD//wAA//8BAP//////////AQD//wIA/v8EAP3/AwAAAAAAAQD//wAA//8CAPv/BQD8/wMA//8BAAAAAgD/////AQD+/wIA/f8CAP7/AwD+/wIA//8BAAAAAQAAAAAAAAD//wIA//8CAP7/AgAAAAAAAgD9/wIA//8BAAEA//8AAAEA/v8CAP7/AQAAAP//AgD+/wIAAAAAAAIA/v8BAP//AAD/////AAAAAP//AQD//wIAAAD//wIA/f8DAP3/AgD+/wAAAQD//wIA/f8DAP7/AgD+/wIA/v8CAP7/AgD+/wAAAQD9/wIA///+/wMA+/8FAPz/BQD9/wIA/v8CAP3/AgD+/wAA//8BAP//AgAAAAAAAQAAAAAA/v8AAAAA/f8CAPz/AgAAAAAAAgD//wEAAQAAAAEAAQD+/wIA/P8DAP3/AQD//wAAAQD//wMA/v8EAP3/AwD+/wAAAQD8/wIA/f8BAAAAAAABAAAAAwD+/wMA/v8CAP7/AQD9/wEA//8AAAEA//8CAAAAAQABAAAAAgD+/wIA/v8AAAAA//8BAAAAAQD//wIAAAACAAAAAQD+/wIA/f8BAP7///8AAP//AQD//wIA/v8FAPz/BQD8/wIA///+/wEA/f8BAAAA//8EAPz/BwD7/wUA/v8BAP7/AQD9/wIA/f8CAP3/AwD+/wMA//8BAAAAAQD+/wEA///+/wIA/f8BAP//AAD//wMA/f8FAPz/BAD9/wIA/v8AAP3/AgD9/wEAAAD//wMA//8DAP//AgD//wEAAAD+/wEA/f8BAP//AAABAAEAAAABAAAAAQD+/wIA/P8DAPv/AwD8/wMA/v8BAAEA//8CAP//AgD+/wEA//8AAAAA//8AAP//AwD8/wQA/v8BAAEA//8BAAAA/v8CAPv/BAD8/wIA//8BAAAAAgAAAAEAAAAAAAAAAAD9/wIA/P8CAP//AQAAAAIAAAABAAMA/v8BAAEA/f8CAP7///8BAP////8DAAAAAQACAP7/BAD//wIAAAD+/wIA/v8AAAAA//8AAAIA//8BAAIA/v8DAP//AAAAAP7//////wEA/f8DAP7/AgD//wMA/v8EAP3/AQD/////AAD//wAA//8BAAAAAQABAP//AgD//wIA/v8BAP7/AAD///7/AAD//wAAAAAAAAEAAQAAAAEA/v8DAP3/AQD+////AQD+/wIA/f8EAP3/AwD//wAA//8BAP7/AgD8/wIA/v8BAAAAAAAAAAIA//8BAAIA/P8FAPn/BgD7/wIA/v8BAP7/AwD+/wMA//8BAAAAAAAAAP7/AQD+/wAAAAD+/wIAAAD//wQA/f8EAP////8CAP3/AQD///7/AQAAAP//AgD+/wMAAAAAAAIA/v8CAP//AAAAAP//AAABAP7/AgD//wEAAgD+/wEAAAAAAAEA/v8CAPz/AgD/////AQD//wAAAwD+/wMA/f8EAPz/AwD+/wEA/v8BAP//AAABAAAA//8DAP7/AgD//wAAAAD//wAAAAAAAAAAAQD+/wQA/v8CAAAA//8BAAAA//8AAP//AAD//wIA/f8EAP3/AwD+/wMA/v8CAP//AAAAAAAA/v8BAP////8CAP7/AwD//wMA/v8DAP7/AgD+/wIA/v8BAP7/AgD+/wIAAQD//wIA//8AAAEA/v8BAP3/AgD9/wMA/f8CAP//AQAAAAEA//8BAP//AQD//wAA//8AAP//AgD9/wMA/f8BAAEA/v8CAP7/AQACAPz/AwD9/wAAAgD8/wMA/v8CAAAAAAABAP7/AgD9/wEA//8AAAAA//8AAAAAAQAAAAEA//8CAP7/AAAAAP7/AQD//wAAAAABAP7/AwD9/wQA/f8CAAAA/v8CAP3/AgD+/wEA//8AAAIA//8CAAAAAAACAP7/AgD//wAAAQD9/wEA/v8CAP7/AwD+/wIAAAABAAAAAQD//wAAAgD9/wMA/f8BAAIA/f8EAP3/BAD+/wMA/f8DAP7/AQD//wEA//8CAP//AQAAAAAAAQAAAAAAAAD//wAAAAD+/wIA/P8DAP7/AQABAAAAAAACAP7/AgD//wAAAQD+/wAAAAD+/wMA/P8EAP7/AgAAAP//AgD+/wEA//8AAAAAAQD9/wIA/v8BAAEA//8BAP//AQAAAP////8AAAEA/v8CAP7/AQAAAAEA/v8DAP3/AwD//wAAAAD//wAA/v8BAP//AQAAAAAAAAAAAAEA//8BAP//AQD/////AgD9/wMA/v8CAP//AgD//wMA/P8EAPv/BAD9/wAAAAD//wAAAQD+/wIA//8BAAEA//8BAP//AQD+/wIA/f8BAAAA//8CAP7/AQAAAAAAAQD+/wQA+/8GAPr/AgD/////AQD//wEA//8BAP//AQAAAAAA//8CAP3/BQD6/wYA+v8GAPz/AwAAAP//AwD+/wIA/v8BAP//AAABAP7/AQABAP7/AgAAAAAAAgD+/wIA//8AAAAA//8AAAAAAQD+/wQA/P8FAP3/AwD//wAAAQD+/wMA/P8CAP7///8CAPz/AwD9/wMA/P8FAPv/BAD+/wAAAgD//wAAAAAAAP//AgD8/wMA/v8BAAAA//8CAP//AQD//wAAAAAAAP//AgD8/wQA/P8DAP7/AQAAAAEA//8BAP7/AQD//wEA/v8CAP7/AwD9/wMA/v8DAP7/AQAAAP//AQD+/wEA/////wEA/v8CAAAA//8BAAEA//8BAAEA/v8DAP3/AgD+/wEA//8AAAEA//8CAP//AQD//wIA/f8EAP3/AQAAAP//AgD+/wMA/v8CAAAAAAABAAAA//8AAAAAAAAAAAAA//8CAP3/AwD+/wIA//8AAAAAAAABAP3/AgD+/wAAAQD//wAAAgD+/wEAAQD+/wMA/f8BAAAA/v8BAP7/AQAAAP//AQAAAAEAAAD//wEAAAD//wEA/v8CAP3/AgD//wAAAQD+/wMA//8CAP3/AgD//wAAAAD+/wEA//8BAP//AAAAAAAAAAACAP//AgD+/wEA/v8CAP7/AQD//wEAAQAAAAEA//8DAP7/AQD//wEA//8AAP////8CAP3/BAD+/wIAAAAAAAEAAAD//wEA/v8BAP//AAAAAAAAAAAAAAIA//8BAAIA/v8CAP7/AAAAAP////8AAP//AwD9/wIA//8BAAIAAAAAAP//AAD//wAA/////wAAAQAAAAEAAAAAAAIA//8BAP////8BAP7/AAAAAP7/AgAAAP//BAD9/wMA/v8AAAAA/v8BAP///v8CAPz/BAD9/wMA/v8DAP7/AgD//wAA//8AAP////8AAP//AQAAAAAAAQD//wIA//8BAAAA/f8DAPz/AQD/////AgD//wEAAAACAP//AQAAAP//AgD9/wAAAQD+/wIA//8CAP//BAD8/wUA/f8DAP7/AAD+/wEAAAD//wIA/P8EAP//AQACAP7/AwD+/wEA//8AAP//AAD+/wIA//8BAAAAAQABAAAAAQD//wIA/f8CAPz/AgD8/wMA/P8EAP3/AgAAAAEAAAAAAAAAAQD+/wEA/v8AAAEA//8CAP//AQABAAAAAAACAP7/AgD+/wAA/v8CAP7/AQD//wEA//8CAP3/BAD9/wMA/v8AAP//AAD+/wEA/v8CAP//AgAAAP//AwD//wAAAgD9/wIA/f8AAAAA//8BAP//AQAAAAIAAAACAP7/AQD/////AQD/////AgD9/wMA/v8DAP7/BAD9/wIA//8AAAAA/////wAAAAD//wIA//8BAAEA/v8DAP3/AwD+/wIA/v///wAA//8CAP7/AwD+/wMA//8BAAEA/v8CAP7/AAAAAP3/AQD//wAAAAABAP//AwD//wEA//8BAP7/AAAAAP7/AgD//wAAAAABAAAAAQABAP//AgD+/wAA//8AAP//AAAAAP//AgD//wIAAAD//wIA/f8FAPv/AwD9/wAAAQD9/wMA/f8EAP7/AwD+/wEAAAD//wIA/f8BAP3/AgD9/wMA/v8BAAEAAQD//wIA//8BAAAA/v8BAP3/AwD8/wMA//8AAAIA//8CAAAAAgD+/wEA/v///wAA//8AAAAAAAABAAEA//8DAP3/BQD7/wIA/////wIA/f8BAAEA//8CAAEA/f8GAPv/BQD8/wIA/f8CAP7/AAAAAP3/BAD8/wUA/f8CAAAAAQAAAAAA//8AAP//AAD+/wIA/v8DAP7/AgABAP//AwD9/wMA/P8CAP3/AAABAP3/AwD//wEAAgD//wEAAAAAAAAA//8AAP////8CAP3/BAD9/wMA/v8EAPz/BAD8/wMA/f8CAP3/AQD//wAAAAAAAAEA//8CAAAAAAABAAAA/v8DAPv/AwD9/wIA/v8DAP3/BAD//wEAAAABAP7/AgD8/wEA///+/wIA/v8CAAAAAQAAAAIA//8BAP7/AgD9/wIA/P8DAP7/AQAAAP//AgAAAAEA//8CAP3/AwD9/wIA/f8BAP//AQAAAP//AQAAAAEAAQD//wIA/f8DAPz/AQD///7/AwD9/wMAAAAAAAIAAQD+/wQA+/8DAP3/AAAAAP//AQD//wIAAAADAP//AgD+/wIA/f8CAP7/AAAAAP7/AgD//wEAAAABAAAAAQD//wEA/v8CAP////8AAP//AAABAP//AQAAAAEAAAABAAAAAAABAP3/AgD8/wMA/f8DAP7/AQABAAEAAAABAP//AAAAAP///////wEA/f8EAP3/AwAAAP//AwD+/wIA/////wEA/v8CAPz/BAD7/wUA/f8BAAAA//8DAP7/AgD/////AwD8/wMA/f8BAP//AAAAAP//AgD+/wQA/f8DAP3/AwD9/wEA//8AAP//AgD9/wUA/P8EAP7/AgD//wEA/v8BAP//AAAAAAEA/f8FAPv/BQD+/wAAAQD//wAAAAABAP7/AQD//wEA/v8DAP3/AgAAAP//AgD//wAAAQD+/wIA/////wEA//8AAAAAAQAAAAEAAQD+/wMA/v8AAAAA/v8CAP3/AgD+/wIA//8CAP7/AgAAAP//AgD8/wMA/////wIA/f8DAP7/AgD+/wQA/P8DAP3/AgD//wAAAQD+/wEA//8BAP//AQAAAAAAAQAAAAAA//8CAP7/AQD//wAA/v8EAPz/AwD//wEAAQD+/wMA+/8GAPn/BQD7/wMA/////wMA/f8DAP//AQAAAP//AAABAP3/AwD+/wEAAAD//wIA/v8DAP7/AQAAAAAAAAABAP//AQD//wEA//8BAP7/AgD+/wMA/v8BAAAA//8CAP7/AQD//wAA//8CAP7/AQAAAAEAAAABAP////8DAPz/AwD+/wAAAQD//wAAAQABAP//AwD8/wQA/P8DAP7/AQD//wAAAAAAAAAA//8CAP7/AgD//wAAAAAAAAEA/v8CAP7/AQAAAP//AAABAP//AgD+/wIA//8AAAAAAAAAAP//AAD//wEA//8BAAAAAAAAAAEA/v8CAP////8BAP//AAAAAAAAAAACAP//AQD//wEAAAD//wEAAAD//wAAAAABAP//AQD//wAAAQD//wAAAgD9/wIA//8BAAAA//8CAP3/AwD+/wAAAwD8/wUA+/8EAP3/AgAAAP7/AgD9/wMA/v8CAP//AQD//wIA/f8DAP3/AgD+/wEA/v8CAP//AQD//wIA/v8DAP3/AgD+/wIA/v8CAP3/AwD+/wIA/v8BAP//AgD+/wMA+/8FAP3/AQABAP3/AwD///7/AwD8/wMAAAD+/wMA/v8BAAEA//8BAP//AAAAAAAAAAABAP7/AgD+/wMA/v8BAP//AAABAAAA//8BAP//AQD//wEA//8BAP//AAABAAAAAAABAP//AQD//wIA/f8DAP3/AQAAAAAAAAABAP//AAABAAAAAAAAAP//AgD9/wQA/P8CAAEA/f8FAPr/BgD7/wQA/f8CAP//AAABAP7/AgD+/wIA/v8BAP//AQD//wIA/v8CAP7/AQD//wIA/f8CAP7/AQAAAAAA//8CAP7/AgD+/wMA/f8BAAEA/P8GAPr/BAD///7/BAD7/wQA/v8AAAEA/v8BAAAAAAD//wEA//8CAP7/AAABAP7/AwD9/wIA/////wEA//8BAAAA//8AAAEA//8CAP7/AQAAAAAAAQD/////AgD+/wAAAgD9/wQA/f8CAAAAAAAAAAEA/v8DAP3/AQABAP3/BAD8/wQA/v8BAAEA/f8EAP7/AAABAP//AQAAAP//AQD//wEAAAD//wIA/v8BAAAA//8CAP3/AwD9/wMA/f8CAP//AQAAAAAAAAAAAAIA/P8FAPr/BQD9/wEA//8CAP//AAABAP7/AwD+/wEA//8AAAAA//8BAAAA/v8DAP3/AwD/////AQAAAP//AQD//wAAAQD+/wMA/f8DAP3/AgD//wEA/v8DAP3/AwD8/wQA/P8EAPz/AwD+/wEA//8BAAAAAAAAAAAAAAD//wIA/P8EAPz/AwD+/wIA/v8CAP//AQD//wEA//8AAAEA/f8DAP7/AQABAP3/BAD9/wIA//8BAP7/AgD//wAAAQD/////AgD+/wEAAAD//wEA//8BAAAA//8BAAAAAAAAAP7/AgD+/wIA/v8BAAEA/v8DAP3/AgAAAP//AQD//wAAAQD//wEA//8BAP//AgD+/wEAAAD//wAAAQD//wAAAQD//wEAAAD//wEAAAD//wIA/f8DAP7/AQD//wAAAQD//wEA/v8CAP3/BAD8/wQA/f8CAP//AgD9/wMA/f8CAP//AAABAP//AQAAAP//AgD//wAAAQD9/wMA/v8AAAEA/v8CAP//AAABAP7/AgD+/wIA/v8BAAAA//8CAP3/AgD//wEA//8BAP7/AgD+/wMA/f8DAP3/AwD9/wMA/f8CAAAA//8BAAAA//8CAP//AAAAAAAAAAD//wIA/P8FAPz/AgAAAP7/AwD+/wEAAAD//wAAAQD+/wMA/f8DAP3/AwD/////AgD+/wEAAQD8/wYA+v8EAP7/AQAAAAAA//8CAP7/AgD9/wMA/////wEAAAD//wEA//8AAAEAAAD+/wMA/v8BAAAA/v8DAP7/AAABAP7/AgD//wAAAQD//wIA/v8DAPz/BAD8/wMA/v8BAAAAAAAAAAAAAAABAP//AgD+/wEAAAD//wEAAAD//wEA//8AAAEA//8AAAEA/v8CAP//AAABAP3/BAD8/wQA/P8EAP3/AQABAP//AQD//wEAAAD//wEA/v8CAAAA//8BAP//AAABAP//AgD+/wEAAAD//wEAAAD//wIA/v8BAP//AQAAAP//AgD9/wIAAAD//wEAAAD+/wMA/v8BAAAA//8CAP7/AgD//wAAAAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAABAP//AAD//wEAAQD+/wMA+/8FAPz/AgABAP7/AQAAAP//AQAAAP//AgD+/wIA/f8DAP7/AQD//wEA/v8DAPz/BAD8/wMA/v8BAP//AQD//wEA//8AAAEA//8BAP7/AgD//wEA//8BAP//AgD+/wEAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wMA/f8CAP////8DAPz/AwD/////AgD+/wEAAAAAAP//AgD+/wIA/////wIA/v8DAP3/AwD8/wUA/P8DAP7/AQABAP7/AgD+/wEAAAD//wIA/////wIA/f8DAP//AQD//wEA/v8CAP//AQD//wEA/v8CAAAA//8CAP3/AwD+/wEAAAD//wIA/v8BAP//AQD//wIA/////wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD+/wMA+/8GAPr/BAD+/wAAAQD//wEA/v8DAPz/AwD/////AgD9/wMA/f8DAP3/AwD8/wQA/f8CAAEA/f8CAP//AQD//wIA/P8FAPv/AwD+/wEAAAAAAP//AQD//wEA/v8DAPz/BAD9/wIA//8AAAEA//8BAAAA//8BAAAA//8CAP7/AgD//wEA//8BAAAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAP//AwD8/wQA/f8BAAAAAAABAP//AAAAAAAAAAAAAP//AgD+/wIA/v8CAP7/AwD9/wIA//8AAAEA//8AAAIA/f8DAP3/AgAAAAAAAAAAAP//AAACAP7/AgD+/wAAAAABAP7/AgD+/wEA//8CAP3/AwD+/wEAAAD//wEA//8BAAAA//8BAP//AQAAAAAAAAD//wIA/f8DAP3/AgD+/wIA/v8BAAAA//8CAP7/AgD+/wIA/v8CAP//AQD+/wEA//8CAP//AAAAAP//AgD//wAAAQD+/wMA/f8CAP7/AQABAP7/AgD//wAAAQD//wEAAAD//wEA//8CAP7/AQD//wIA/v8CAP////8DAP3/AgD//wAAAAAAAP//AQAAAP//AQD//wEAAAAAAAAAAAAAAAEA/v8CAP7/AQD//wEAAAD//wEA//8BAAAA//8CAP7/AgD9/wIAAAD+/wMA/f8DAP7/AAABAP//AgD+/wEA//8AAAAAAAAAAP//AQAAAP//AQD//wAAAgD9/wMA/f8CAP//AAAAAAAAAAD//wIA/v8CAP7/AgD//wEA/v8CAP//AAAAAP//AQABAP7/AgD+/wIA//8BAP//AQD+/wIA/v8BAAAA//8CAP//AAAAAAEA//8CAP3/AwD9/wIA/////wIA//8AAAEA/v8BAAEA//8BAP//AAABAP//AQD//wAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAP//AQD//wEAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wEAAAD//wMA+/8FAP3/AwD+/wAAAAAAAAAAAgD9/wEAAAD//wIAAAD+/wIA/v8DAP3/BAD8/wMA/v8BAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AQD//wEA//8AAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD9/wMA/f8EAPz/AwD9/wMA/v8CAP3/AwD+/wIA/v8BAP//AQAAAP//AAABAAAA//8BAP7/AwD/////AQD+/wMA/f8DAP3/AgAAAP7/AwD+/wAAAgD+/wAAAgD9/wMA/v8BAP7/AwD9/wMA/v8BAAAA/v8DAP7/AQD//wAAAAABAP//AAAAAAEA//8BAP//AQD//wEA/v8DAPz/BQD7/wQA/f8DAP3/BAD8/wQA/f8CAP7/AgD+/wIA/v8BAAAA//8BAP//AgD+/wIA/v8CAP7/AwD8/wQA/P8EAP3/AgD+/wIA/v8DAP3/AwD9/wIA//8AAAEA/v8CAP//AAAAAP//AgD+/wIA/v8CAP////8DAPz/BAD9/wIA/v8DAP3/AgD//wAAAQD+/wMA/P8EAP3/AQABAP3/AwD+/wIA//8AAP//AQABAP7/AgD9/wMA/v8BAP//AQD//wEA//8AAAAAAQD//wEA/v8BAAAAAAAAAP//AQD//wEAAAD//wIA/v8BAAEA/v8CAP//AAAAAAAAAAABAP//AQD//wEAAAD//wIA/f8EAPz/AgAAAP//AgD+/wIA/f8FAPr/BgD7/wQA/f8CAP//AQD//wAAAQD+/wQA+/8DAAAA/v8DAP3/AgD//wAAAQD//wEA//8AAAAAAQD//wEA/v8DAP3/AwD9/wIA//8BAP//AQD+/wMA/f8DAP7/AQD//wEA//8BAAAA//8BAP7/AwD+/wAAAgD9/wIA//8AAAAAAQD+/wIA/v8BAAAAAAAAAAAAAAABAP7/AwD8/wUA/P8CAAAA/v8DAP3/AgD//wAAAAAAAP//AgD+/wIA//8AAAAAAQD+/wMA/f8CAAAA/v8DAP3/AgAAAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQD//wEA//8AAAAAAQD9/wQA/P8DAP7/AgD9/wQA/P8EAPz/AwD+/wIA/////wIA/f8EAP3/AQABAP7/AgD+/wMA/P8EAPz/AwD+/wIA/f8DAP7/AQAAAP//AgD//wAAAAD//wIA/v8CAP7/AQAAAP//AQAAAAAAAAAAAP//AgD+/wIA/v8BAAAA//8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD//wAAAQD+/wIA//8BAP//AQD+/wIA//8AAAAAAQD+/wIA//8AAAEA//8AAAEA//8AAAAAAAABAP//AAAAAAEA//8BAP//AQAAAP//AgD9/wMA/f8CAP//AAABAP//AAAAAP//AwD9/wMA/f8CAP//AAACAP3/AgD//wEA//8BAP7/AwD9/wMA/f8CAAAA/v8CAP//AAABAP7/AwD8/wQA/f8CAP//AAABAP7/AgD//wAAAQD//wAAAQD//wEA//8BAP//AAABAP//AAAAAP//AQAAAP//AQD//wEA//8CAP7/AQAAAAAAAQD+/wIA/v8DAP3/AQAAAAEA//8BAP//AAACAP3/AwD9/wIA//8AAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AQD+/wMA/v8BAP//AQD+/wQA/P8CAAAA/v8DAP3/AgD+/wIA/v8CAP7/AwD9/wIA//8BAAAAAAD//wEA//8CAP3/AgD//wAAAQD//wAAAQD//wEA//8BAP7/AwD9/wMA/f8DAPz/BAD+/wEAAAAAAP//AgD9/wQA/f8CAP7/AgD+/wMA/f8CAAAA//8BAAAA//8CAP3/AgAAAP7/BAD7/wQA/f8CAAAA//8CAP3/AgAAAP//AQD/////AwD9/wIA/v8CAP//AQD//wAAAQD//wEA//8BAP//AAABAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8DAPz/BQD7/wUA+/8FAPz/AwD+/wEA//8BAP7/AwD+/wIA/f8CAAAA//8CAP3/AwD9/wMA/f8DAP3/AwD9/wMA/////wMA/f8CAP7/AwD9/wMA/f8BAAEA/v8CAP////8DAPz/BAD9/wMA/f8CAP//AAABAP7/AgD//wAAAAAAAAAAAQD/////AwD8/wQA/f8BAAAAAAAAAAEA/v8CAP7/AgD//wAAAAD//wIA/v8BAAAA//8BAAAA/v8EAPz/BAD7/wUA/P8DAP3/AgD//wAAAQD9/wQA/P8DAP7/AwD8/wQA+/8FAP3/AQD//wEA/v8DAP3/AwD+/wEAAAD//wIA/v8CAP7/AQD//wEAAAD//wEA//8CAP7/AgD+/wEAAQD//wAAAAD//wIA/v8BAP//AgD+/wIA/f8EAP3/AgD+/wEAAAABAP3/AwD9/wMA/v8BAP//AQAAAP//AgD9/wMA/f8CAP7/AgD/////AgD+/wMA/P8FAPr/BgD8/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/f8EAPz/BAD9/wEAAAAAAAAAAQD+/wIA/v8CAP7/AQD//wEA//8BAP7/AwD9/wMA/f8DAP7/AgD9/wIAAAD//wEA//8AAAEA//8BAP//AgD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8CAP7/AgD//wAAAQD+/wIA//8AAAAAAAAAAAAAAQD9/wQA/f8BAAIA/P8EAP7/AAABAP//AAABAP//AAAAAAEA/v8DAP3/AwD9/wIA/v8CAP////8BAP//AQD//wEA//8BAAAA//8BAP//AQAAAP//AAABAP//AQD//wEA//8CAP3/AwD+/wIA/v8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AQD//wEA//8BAP//AQD+/wIA//8CAP3/AgD//wAAAQD//wAAAAAAAP//AgD+/wIA/v8CAP//AAABAP7/AwD9/wIA/v8BAAAA//8CAP7/AgD+/wEAAAABAP//AAAAAAAA//8CAP7/AQABAP3/BQD6/wYA+/8EAP7/AAAAAAEA/v8CAP////8DAPz/AwAAAP7/AwD9/wEAAQD/////AwD8/wMA/v8BAAAAAQD+/wIA/v8DAP3/AwD9/wIA//8AAAEA/v8CAP//AAAAAAEA//8AAAEA/v8CAP////8CAP////8CAP7/AgD//wAAAQD+/wMA/f8CAP////8CAP7/AwD9/wEAAQD+/wMA/f8CAP//AQD//wEA/v8CAP7/AgD/////AwD8/wQA/f8CAP//AQD//wEA//8AAAEA//8BAP//AAACAP3/AwD+/wEAAAAAAP//AgD9/wMA/v8AAAIA/f8DAP7/AAACAP3/AwD+/wEA//8AAAEA//8BAP7/AgD//wEA//8AAAEA//8BAP//AAABAP//AQD+/wIA//8BAP//AQD+/wIA//8AAAEA/v8BAAAAAAAAAAAAAAAAAAEA//8BAP//AAABAP//AAAAAAAA//8DAPz/BAD9/wIA//8BAP//AgD9/wMA/v8BAAAA//8CAP3/AwD+/wIA//8AAP//AgD//wEA/v8CAP7/AgD/////AwD8/wQA/f8CAP//AQD+/wIA/v8DAPz/BAD8/wMA//8AAAAAAAABAP//AQD+/wIA//8BAAAA/v8CAP7/AgAAAP7/AgD//wAAAQD//wAAAQD+/wMA/f8CAP//AQD//wAAAQAAAAAAAAD//wIA/////wIA/f8EAP3/AAABAP//AQAAAAAA//8BAP//AQAAAP//AgD9/wMA/v8AAAEAAAD//wIA/f8DAP3/BAD7/wUA+/8DAAAA//8CAP3/AQABAAAAAAD//wEA//8BAAAA/v8DAP3/AgD+/wIA/v8CAP//AAABAP7/AgD//wEAAAD//wEA//8BAP//AQAAAP//AQD//wAAAgD9/wIA/////wMA/f8BAAEA/v8CAP//AQD+/wMA/f8CAAAA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAAAAAABAP7/AwD7/wYA+/8DAP7/AgD+/wIA/f8DAP7/AgD+/wEAAAD//wEAAAAAAAAAAAD//wMA/P8EAPz/AwD+/wIA/v8CAP7/AQAAAAAAAAABAP7/AgD+/wIA/v8CAP3/AwD+/wEAAAAAAP//AQAAAP//AwD8/wMA/v8CAP7/AQD//wEAAQD9/wQA+/8FAP3/AQAAAAAA//8CAP3/BAD7/wUA/P8DAP7/AQAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wIA/v8BAAAA//8BAAAAAAD//wIA/f8CAP//AAABAAAA/v8CAP//AQAAAP7/AwD+/wIA/v8BAP//AQAAAP//AQD+/wIAAAD+/wIA/v8CAP//AAAAAAEA//8AAAEA/v8DAP3/AgD//wAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wIA/v8BAP//AQAAAP//AQD//wEAAAD//wAAAQD//wIA/f8CAP//AQAAAP7/AwD9/wMA/v8AAAEAAAD//wIA/f8EAPz/AwD/////AgD+/wEAAQD+/wIA/v8CAP//AAAAAAAAAAD//wIA/v8BAAAA//8BAAAA//8BAP//AQD//wEA/v8CAP//AAAAAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AQAAAP//AQAAAP7/BAD7/wUA/P8DAP7/AQAAAP//AgD9/wMA/v8BAAAA//8BAP//AQAAAAAA//8BAAAAAAABAP3/BAD8/wQA/P8EAPz/BAD8/wMA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAAAAD//wIA/v8BAAEA/f8EAPv/BQD8/wIAAAD+/wQA/P8CAP//AQD//wEA//8BAP//AAAAAAEAAAD//wEA//8AAAIA/f8DAP///v8DAP3/AgAAAP//AQD//wAAAQD//wEAAAD//wEA//8BAAAA//8CAP3/AwD+/wEA//8CAP7/AgD+/wEA//8CAP7/AQAAAP//AQD//wAAAQAAAP7/AwD9/wIAAAD+/wMA/f8DAP3/AgD//wEA//8BAP//AQD//wEA//8BAAAA//8AAAEA//8BAAAA/v8CAP//AQAAAP//AQD//wEA//8CAP7/AQD//wEAAAABAP3/AwD+/wEAAAD//wEA//8BAP//AAABAP//AQD//wEA//8CAP3/AwD8/wQA/v8AAAEA/f8DAP//AAAAAAEA/f8EAP3/AQABAP7/AgD+/wIA//8BAP7/AgD+/wIA//8AAAAA//8CAP7/AQAAAP//AQAAAP//AgD+/wEAAAAAAAAAAAD//wIA/v8BAP//AgD9/wMA/f8DAP7/AQD//wAAAgD8/wUA+/8DAAAA/v8DAPz/BAD9/wMA/v8AAAEA//8CAP3/AwD+/wAAAgD+/wEA//8CAP3/BAD8/wMA//8AAAEA/v8CAP7/AgD+/wMA/P8EAP3/AgD+/wMA/f8DAP3/AwD9/wIA//8BAP//AQD+/wMA/f8CAP//AAABAP//AAAAAAEA//8BAP//AQD//wIA/v8BAAAA//8BAAAAAAD+/wMA/f8CAAAA/v8CAP//AQD//wEA/v8DAP3/AgD//wAAAQD+/wMA+/8GAPv/BAD9/wEAAAAAAAAA//8CAP3/AwD9/wIA//8BAAAA//8BAP//AQD//wIA/f8EAPz/AgAAAP//AgD+/wAAAgD9/wMA/v8BAAAA//8BAP//AQAAAP//AQD//wEA//8BAAAA//8CAP7/AQABAP7/AwD8/wQA/f8BAAIA/P8FAPv/AwD//wAAAQD//wAAAAAAAAEA//8AAAAAAAABAP//AQD//wEA/v8DAP3/AwD+/wAAAQD//wEAAAD+/wMA/v8BAP//AAABAP//AgD8/wMA//8AAAEA/v8CAP//AAABAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/f8CAAAA//8AAAEA//8BAP//AQAAAAAAAAD//wIA//8BAP3/BAD8/wQA/P8DAP3/BAD8/wMA/f8EAPz/AwD+/wEAAQD+/wAAAQD//wEA//8AAAAAAQD+/wIA/v8CAP//AAAAAAAAAQD+/wIA/////wQA+/8EAP7/AAAAAAIA/P8FAPz/AgD+/wIA//8AAAIA/P8EAPz/BQD6/wYA+/8EAP7/AAD//wMA/f8DAP7/AAABAP//AQAAAP//AgD9/wMA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wAAAgD+/wEAAAD+/wQA/P8EAPz/AwD/////AgD9/wMA//8AAAAA//8CAP7/AgD+/wEAAQD9/wMA/v8BAAAAAAD//wIA/v8CAP//AAABAP7/AgAAAP7/AgD//wAAAQD+/wEAAQD+/wIA/v8CAP//AAAAAAEA//8BAP//AAACAP3/AwD+/wAAAgD9/wQA+/8FAPz/AwD+/wEA//8BAAAAAAAAAP//AQAAAAAAAQD+/wIA/////wMA/f8CAAAA/f8FAPr/BgD8/wIA//8AAAAAAQD//wEA/v8DAP3/AgD//wEA//8BAP//AQAAAP//AQD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAD//wIA/v8AAAEA//8BAP//AAAAAAIA/f8DAP3/AgAAAP//AgD9/wMA/v8AAAEA/v8EAPv/BAD9/wEAAgD9/wIAAAD//wIA/f8CAAAAAAAAAP//AQD//wEA//8BAAAA/v8CAP//AAACAP3/AgD//wEA/v8EAPv/BQD8/wIA//8BAP//AgD9/wMA/v8BAAAA//8BAAAAAAAAAP//AgD+/wIA/v8BAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAD//wIA/v8BAAAA//8BAAAA//8BAAAA//8CAP3/AwD9/wMA/v8BAP//AQD//wEA//8BAP//AQAAAP//AQAAAP//AgD+/wEAAAD//wEA//8BAP//AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA//8AAAAA//8BAAAAAAD//wIA/f8DAP7/AAACAP3/AwD+/wAAAQD//wAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wMA/v8BAAAA//8BAP//AgD+/wEA//8CAP7/AgD+/wEAAAAAAAAA//8BAP//AgD9/wMA/f8DAP7/AQAAAAAA//8BAAAA//8DAPz/AwD+/wIA/v8CAP7/AQABAP7/AgD+/wEAAAD//wIA/v8BAAAA//8BAAAA//8BAP//AQAAAAAA/v8CAP//AQAAAP//AQD//wEAAAAAAP//AgD9/wMA/v8BAAAA//8BAP//AQAAAP//AQD//wEA//8CAPz/BAD+/wEAAAD+/wIA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wQA+/8FAPz/AwD/////AgD9/wQA/P8DAP7/AQABAP7/AQAAAAAAAAAAAAAA//8DAPz/AwD+/wIA/v8CAP3/AwD+/wEAAAD+/wQA+/8FAPv/BAD+/wEA//8BAP//AgD9/wQA/P8DAP////8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAAAAAABAP7/AwD8/wQA/f8CAP//AQD+/wMA/P8FAPz/AgD//wAAAQAAAP7/AgD//wEA//8AAAAAAQAAAP//AQD//wEA//8CAP3/BAD8/wIAAAD+/wQA/P8DAP7/AQD//wIA/f8DAP7/AAACAP3/AwD9/wIA//8BAP//AQD//wAAAAABAP//AAABAP7/AwD9/wIA/v8DAP3/AgD/////AwD9/wEAAQD+/wIA//8AAAAAAQD+/wMA/f8DAPz/BQD7/wUA/P8CAAAA//8BAP//AQAAAP//AgD9/wMA/v8BAAAA//8BAP//AgD9/wIA//8AAAEA/////wMA/f8CAP//AQD+/wQA+/8FAP3/AQAAAP//AQAAAAAAAAD//wEAAAD//wEAAAD//wIA/v8BAP//AwD8/wQA/P8CAAEA/v8CAP3/AwD+/wIA/v8BAAAAAAAAAAAAAAAAAP//AgD+/wIA/////wEAAAAAAAEA/v8BAAAA//8DAPz/AwD/////AgD/////AgD+/wEAAAAAAP//AgD9/wQA+/8GAPr/BgD6/wUA/f8BAAAA//8BAAAA//8AAAEA//8BAP//AAABAP//AQD//wAAAQD//wAAAQD+/wIA//8AAAAAAAABAP7/AgD+/wIA//8AAAAAAAABAP//AAAAAAAAAQD+/wMA/P8DAP////8CAP//AAAAAAAAAAABAP7/AwD8/wQA/f8CAP//AAAAAAAAAAAAAAAAAAAAAP//AQAAAP//AgD+/wEAAAD//wIA//8AAP//AgD+/wIA/////wMA/P8DAP//AAAAAAAAAAAAAAAA//8BAAAAAAD//wEA//8BAAAA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP////8CAP7/AQAAAP//AQD//wEA//8BAP7/AgD//wEA/v8CAP////8DAPz/BAD8/wMA/v8CAP7/AQAAAP//AgD+/wEAAAD//wIA/////wEAAAD//wIA/v8AAAIA/f8DAP3/AwD9/wMA/f8CAP//AQAAAP7/AgD+/wMA/f8CAP//AAABAP7/AgD+/wIA/v8CAP////8CAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AQAAAP//AgD9/wMA/f8CAP//AQD//wEA/v8CAP//AQD//wAAAQD+/wMA/f8CAP//AAAAAAAA//8DAPz/BAD7/wUA/P8DAP////8CAP7/AQAAAAAA//8CAP3/AwD+/wEA//8BAAAA//8CAP3/AgAAAP//AgD+/wAAAQD+/wMA/v8AAAEA//8AAAEA//8AAAIA/f8CAAAA//8BAP//AAABAAAA//8BAP//AAACAPz/BAD+/wAAAgD9/wIAAAD+/wMA/f8CAAAA/v8DAP3/AgD//wAAAAABAP7/AgD+/wIA//8AAAAA//8DAPz/BAD9/wEAAQD9/wUA+/8EAP7/AAABAAAA//8CAP3/AwD9/wQA/P8DAP3/AwD+/wEAAAD//wEAAAD//wIA/v8BAAAAAAD//wIA/v8BAAAA//8CAP7/AAACAP3/BAD8/wIA//8BAAAA//8AAAEA/v8DAP3/AgD//wAAAQD+/wIA//8AAAEA//8AAAEA/v8DAP3/AwD9/wIA//8AAAEA//8AAAEA/v8DAP3/AQABAP//AQD//wAAAAABAAAA//8AAAEA/v8DAP7/AAAAAAAAAAAAAAEA/v8CAP////8CAP7/AgD+/wIA/v8BAAAA//8BAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAD//wEAAAAAAAAA//8CAP3/BAD8/wMA/v8AAAIA/v8CAP7/AQAAAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAEA/v8DAPz/BAD9/wIA//8BAP7/AwD9/wIAAAD+/wMA/v8AAAEA//8BAAAA//8AAAEAAAD//wEA//8BAP//AQD+/wMA/f8DAP7/AAACAPz/BQD8/wMA/v8AAAIA/f8EAPv/BQD8/wMA/v8AAAIA/f8DAP3/AgD//wEA//8BAAAA//8BAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP//AQD//wEA//8BAP//AQD//wEAAAD+/wQA+/8FAP3/AQAAAAAAAAAAAP//AQAAAAAAAAD+/wMA/f8EAPz/AwD+/wEAAAD//wEAAAAAAAAA//8AAAEAAAAAAP//AQD//wEA//8AAAIA/P8FAPv/AwD/////AwD9/wIA/////wMA/f8CAAAA/v8DAPz/BAD9/wIA//8AAAEA/v8CAP7/AgD//wAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP////8CAP//AAAAAAAA//8DAPz/AwD+/wEAAAAAAAAAAAAAAAAAAAABAP7/AwD8/wQA/P8EAPz/AwD+/wEAAQD9/wMA/v8BAAAA//8CAP7/AgD9/wQA/P8DAP////8CAP////8CAP7/AgD//wAAAQD+/wMA/f8CAAAA//8CAP3/AwD9/wMA/v8CAP7/AQD//wEAAAAAAP//AQD//wEAAAAAAAAA//8BAP//AQAAAP//AgD9/wIAAAD//wEAAAD//wIA/f8CAP//AgD9/wIA/v8DAP3/AgD+/wIA/v8CAP7/AgD+/wEA//8BAAAA//8CAP3/AwD+/wEA//8CAP7/AQAAAP//AgD+/wIA/f8EAPz/AwD+/wEAAAAAAP//AQAAAAAAAAD//wIA/v8DAPz/AwD/////AgD+/wEAAAD//wEA//8BAP//AQD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD8/wUA+/8FAPz/AgD+/wMA/f8DAP3/AgD+/wIA//8AAAEA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD9/wQA+/8FAP3/AgD+/wEA//8BAAAAAAD//wEA//8BAP//AAAAAAAAAQD/////AgD+/wIA//8AAAAAAAABAP7/AgD+/wIA/v8DAP3/AgD+/wIA/v8DAPz/BQD7/wQA/P8EAP7/AQAAAP7/AwD+/wEAAAD//wEAAAD//wIA/v8BAAAA//8CAP7/AgD9/wQA/P8DAP7/AQABAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAD//wEA//8BAP//AgD9/wMA/f8CAAAA//8BAP//AAABAP7/AgD/////AwD7/wUA/f8BAAAA//8BAAAAAAAAAAAA//8CAP7/AQAAAAAAAQD+/wIA/v8DAP3/AwD9/wIAAAD+/wMA/f8CAP//AQD+/wMA/P8FAPv/AwAAAP3/BQD8/wEAAQD+/wMA/f8CAP//AAABAP//AAABAP7/AwD9/wMA/f8CAP//AQD+/wMA/P8EAP7///8DAPz/BAD+/wAAAQD+/wIA//8AAAEA/v8BAAEA/v8DAPz/BAD9/wIA//8AAAAAAAABAP//AAAAAAAAAAABAP7/AgD//wAAAAABAP//AQD//wEA//8CAP3/AwD+/wEAAAD//wEA//8BAP//AQAAAP//AQD//wAAAgD+/wEAAAD+/wMA/v8BAAAAAAAAAAAA//8CAP7/AwD8/wQA/P8EAPz/AwD+/wIA/v8BAAAAAAAAAP//AQD//wEA//8BAP//AAAAAAEA/v8DAP3/AgAAAP7/AwD9/wIAAAD+/wMA/f8CAP//AQD//wEA//8AAAEAAAD//wAAAQD+/wMA/P8EAP3/AgD//wAAAAABAP7/AwD9/wMA/f8CAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD+/wEA//8BAAAAAQD+/wIA/f8EAP3/AgD//wAAAAABAP7/AgD//wAAAgD9/wMA/f8CAAAA//8CAP7/AQD//wEAAAAAAAAAAAAAAAAAAQD+/wMA/v8AAAIA/P8EAP7/AAABAP//AAAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAEA/f8EAP3/AQABAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAEA//8AAAAAAQD//wEA//8AAAAAAAABAP//AAAAAP//AgD//wAAAAAAAP//AgD+/wIA/v8CAP7/AgD+/wIA//8AAAEA//8AAAEA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP//AQD+/wIA/v8CAP//AAABAP7/AgD+/wIA//8AAAAAAAAAAAEA//8AAAEA/v8DAP3/AgD//wEA//8BAP7/AwD9/wIAAAD+/wMA/f8CAP//AQD//wEA//8BAP//AQAAAP//AgD+/wEAAAAAAAAAAAD//wEAAAAAAP//AQD+/wMA/f8DAP3/AgD//wEA//8BAP//AAABAP//AAAAAAAAAQD+/wEA//8BAAAAAAD//wIA/v8BAAAAAAABAP//AAAAAAAAAAAAAAAAAAD//wIA/f8EAPz/AwD+/wIA/v8CAP////8CAP7/AgD/////AgD9/wQA/P8DAP7/AQD//wEA//8CAP3/AwD9/wMA/f8EAPv/BQD8/wIAAAD//wEA//8BAP//AAABAP7/AwD9/wIA/v8CAP7/AwD9/wEAAAAAAAAAAAAAAAAAAAABAP3/BAD9/wIA/v8CAP7/AgD//wAAAAAAAAEA/v8CAP//AQD//wAAAAABAP//AQD+/wIA//8BAP//AAAAAAEA//8BAP7/AgD//wEA//8AAAEA/v8CAP//AAABAP////8CAP7/AgD//wEA/f8EAPz/BAD9/wEAAQD+/wIA/v8CAP7/AwD8/wQA/f8CAP//AQD//wEA//8BAP//AQD//wEA//8AAAEA//8BAP//AAABAP//AgD+/wAAAgD9/wMA/////wEA//8BAAEA/f8DAP3/AwD+/wEAAAD//wIA/P8FAPz/AwD9/wIA//8BAP7/AwD8/wQA/v8AAAEA//8BAP//AQD//wIA/f8DAPz/BQD7/wUA/P8CAP//AAABAAAA//8BAP7/AwD9/wMA/v///wMA/P8FAPv/BAD9/wIA//8BAP//AQD+/wQA+/8FAPv/BAD+/wEA//8BAP//AAACAP3/BAD7/wQA/v8BAAAA//8BAP//AQAAAP//AQD//wEA//8AAAEA//8BAP7/AgD+/wMA/f8DAP3/AgD//wEA//8CAP3/AwD+/wEAAAAAAP//AgD+/wEAAQD9/wQA/P8DAP7/AQD//wEA//8BAAAA/v8CAP//AQD//wAAAQD//wEA/////wMA/f8DAP3/AgD+/wIA//8AAAAAAAAAAAEA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA//8AAAAAAQD+/wQA+/8EAP3/AgAAAP//AAABAP//AQD//wAAAQD//wAAAAAAAAEA/v8CAP7/AQAAAAAAAAABAP7/AgD+/wIA//8BAP//AAABAP7/AwD9/wMA/f8CAP7/AgD//wAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP3/AwD+/wEAAAD//wEA//8BAP//AgD9/wMA/f8DAP3/AwD+/wEA//8BAP//AgD9/wMA/v8AAAIA/v8BAAAA//8BAAAA//8BAAAA//8BAAAA//8BAP//AQAAAP//AQD+/wQA+/8FAPv/AwAAAP//AQD//wAAAAABAP7/AwD9/wIA/////wMA/P8FAPv/BAD9/wIA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wAAAQD//wEA//8BAP//AQAAAP//AQAAAP//AgD+/wEA//8BAAAAAAAAAP7/BAD7/wYA+v8FAP3/AQAAAAAAAAAAAAAAAQD+/wIA/v8BAAEA/v8CAP////8CAP//AAAAAAAAAQD+/wMA/P8EAP3/AgD+/wIA/v8CAP7/AgD9/wMA/v8BAAAAAAD//wIA/f8DAP7/AgD+/wEA//8BAAAA//8CAP3/AwD9/wIAAAD//wEA//8AAAIA/f8DAP3/AgD//wEAAAD//wEA/v8CAAAA/v8DAPz/BAD9/wIA/v8CAP7/AgD/////AgD+/wEAAAAAAP//AgD9/wIAAAAAAAAA//8BAP//AgD+/wEAAAD//wIA/f8DAP7/AQAAAAAA//8CAP7/AgD+/wIA//8AAAEA/f8EAP3/AgD//wAAAQD+/wMA/P8FAPv/BAD9/wEAAgD8/wUA+v8FAP7/AAABAP7/AgD//wEA//8BAP7/AgD//wEA//8AAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP7/AQABAP7/AgD/////AwD9/wIA//8BAP//AQD//wEA//8BAAAA//8BAP//AQD//wEA//8BAAAA//8BAP//AgD9/wQA+/8FAPz/BAD8/wMA/v8BAAAAAAD//wIA/v8BAP//AQD//wIA/f8DAP3/AwD9/wMA/f8DAP7/AQD//wAAAQD//wEA//8AAAIA/f8DAP3/AwD+/wEA//8BAP//AQD//wAAAQD+/wMA/P8EAPz/BAD9/wIA/v8CAP7/AgD//wAAAAAAAAAAAAAAAP//AgD9/wQA/P8CAAEA/f8EAPz/AwD/////AgD+/wIA/v8BAAAAAAAAAP//AgD+/wIA/v8CAP7/AgD/////AwD8/wMA/v8CAP7/AgD+/wEAAAAAAAAAAQD+/wIA/v8BAAEA/v8DAPz/AwD+/wIA//8BAP7/AgD//wAAAQD+/wIA//8AAAEA/v8BAAAA//8CAP//AAAAAP//AgD+/wMA/P8EAP3/AgD//wAAAAABAP//AAABAP3/BAD+/wAAAQD9/wQA/f8CAP//AAABAP//AAABAP7/AwD9/wIA//8BAP//AAAAAAAAAgD8/wQA/P8EAP3/AgD+/wIA//8AAAEA/v8CAP7/AwD9/wIA/v8CAP//AQD+/wMA/P8FAPv/BAD+////AwD9/wMA/f8CAP//AQD//wEA//8BAAAA//8CAP3/AgAAAAAAAAD//wEA//8CAP7/AQD//wEA//8BAAAA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAP//AAABAP//AQAAAP7/AwD+/wEAAAAAAP//AgD9/wMA///+/wMA/f8CAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AAABAP//AgD9/wIA//8BAP//AQD//wEA//8BAP//AQAAAP7/AwD+/wAAAQD//wEAAAD//wAAAgD9/wMA/v8AAAIA/f8DAP3/AwD+/wEAAAD//wEA//8CAP7/AgD+/wAAAQD//wEAAAD+/wIA//8AAAEA//8AAAEA//8BAP//AQD+/wMA/v8BAAAA//8AAAIA/v8BAAAA//8CAP7/AgD9/wMA/v8BAAEA/v8BAP//AQD//wIA/v8AAAEA/v8DAP7/AAABAP//AQAAAP//AQD//wIA/v8BAAAA//8BAAAA//8BAAEA/f8EAPz/AwD//wAAAAAAAAAAAAAAAP//AQD//wEA//8BAP//AQD+/wMA/f8DAP3/AwD9/wMA/v8BAP//AQD//wEAAAD//wIA/f8CAAAA//8DAPv/BAD+/wAAAQAAAP7/AwD9/wIAAAD//wEA//8BAAAA//8BAP//AQD//wAAAAABAP//AAABAP3/BQD7/wQA/f8BAAEA/v8CAP//AAAAAAAA//8DAPz/BAD9/wEAAQD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD//wAAAAABAP7/AgD/////AgD+/wEAAAD//wIA/v8BAP//AgD+/wIA/v8BAAAA//8CAP7/AgD9/wMA/v8CAP7/AQAAAAAA//8CAP3/BAD7/wUA+/8FAPz/AgAAAP//AQAAAP//AQD//wIA/v8BAP//AAACAP3/AwD9/wMA/f8CAP//AQD//wAAAAABAP//AQD+/wMA/f8DAP7/AQD//wIA/v8CAP7/AQAAAAAAAQD+/wEAAAD//wIA/v8BAAAA//8BAP//AQD//wIA/f8EAPz/AwD+/wEAAAAAAAAAAAAAAAAA//8CAP3/BAD8/wMA/v8BAAAAAAD//wIA/f8EAPz/AwD/////AQD//wEAAAAAAP//AQD//wIA/v8CAP7/AgD+/wIA//8AAAEA/v8DAP3/AgD//wAAAgD8/wUA+/8DAAAA/v8DAP7///8DAP3/AwD9/wIA//8BAP//AQD+/wIA//8AAAEA//8AAAEA/v8DAP3/AgD//wEA//8BAP//AAABAAAA//8CAP3/AwD+/wIA/v8BAAAA//8CAP3/AwD9/wMA/f8DAP3/AwD9/wMA/f8DAP3/AwD+/wAAAQD//wEA//8BAP7/AgAAAP//AQD//wAAAQAAAP//AgD9/wMA/v8BAAAAAAD//wEA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD//wAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wMA/P8DAP7/AgD//wAAAAAAAAAAAQD9/wMA/////wIA/f8CAAAAAAAAAP//AQAAAP//AgD9/wQA/f8BAAEA/v8CAP7/AgD//wAAAQD9/wQA/P8DAP////8CAP7/AQD//wIA/f8EAPz/AwD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/f8EAPz/BAD9/wEAAAAAAAAA//8BAAAAAAAAAP//AQAAAP//AgD+/wIA/v8CAP7/AgD+/wIA//8BAP7/AwD9/wIA//8AAAAAAQD+/wIA/v8CAP////8DAPz/BAD9/wIA//8BAP//AAABAAAA//8CAP3/BAD9/wEAAAD//wIA/////wEAAAAAAAAA//8BAAEA/v8CAP7/AgD+/wMA/P8EAP3/AQABAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAA//8CAP//AAAAAAAAAAAAAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/v8BAP//AAABAAAAAAD//wEA//8CAP3/AwD9/wMA/v8BAP//AQD//wEAAAD+/wMA/P8FAPv/BAD8/wQA/v8AAAEA/v8CAP//AQD//wAAAAAAAAAAAQD+/wIA/v8CAP7/AgD//wAAAQD+/wEAAQD+/wIA//8AAAEA/v8CAP//AAABAP7/AgD//wAAAQD+/wIA/v8DAP3/AgD+/wIA/v8CAP7/AQD//wIA/v8BAAAA/v8DAP////8CAP3/AwD+/wIA/v8BAP//AQAAAAAA//8BAP//AQD//wEA//8BAP//AAABAAAA//8BAP//AQD//wIA/f8EAPv/BQD8/wMA/////wEAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wEA//8BAP//AQD//wAAAQD//wEA//8BAP7/AwD+/wAAAQD//wEA//8BAP//AgD+/wEAAAAAAAEA/v8BAAAAAAABAP7/AgD+/wEAAAD//wIA/v8CAP7/AQD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wMA/f8BAAEA//8BAP//AAAAAAIA/P8EAP3/AgD//wAAAAAAAAAAAAAAAP//AgD+/wIA/v8AAAIA/v8CAP7/AQAAAAAAAAD//wIA/v8DAPz/BAD8/wQA/f8CAP7/AgD+/wIA/////wMA/f8CAP//AAABAAAA//8BAP//AAABAP//AQD//wEA//8BAP//AAABAP//AAACAPz/BAD9/wIA/v8DAP3/AgAAAP7/AgAAAP7/AwD+/wEA//8BAP//AQD//wEA//8CAPz/BQD7/wQA/v8AAAIA/f8DAP3/AwD+/wEA//8BAAAA//8CAP3/AwD///7/BAD7/wUA/P8DAP3/AwD9/wIA//8BAP7/AwD9/wMA/P8FAPz/AgAAAP7/AwD///7/AwD9/wIAAAD+/wQA+/8EAP3/AgD//wEA/v8DAP3/AgD//wAAAAABAP//AAABAP7/AgD//wEA//8BAP7/AgAAAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wMA/f8CAP//AAABAP//AQD//wAAAQD//wAAAQD+/wIA//8AAAAAAAAAAAAAAQD//wAAAQD//wAAAQD//wAAAQD//wEAAAD//wEAAAAAAAEA/v8CAP//AAACAPz/BAD+/wAAAQD//wEA//8BAP7/AwD9/wMA/P8FAPv/BQD7/wQA/v8BAAAA//8AAAIA/f8EAPz/AgAAAP7/AwD+/wIA/f8DAP7/AQABAP3/BAD9/wEAAAAAAAAAAAAAAAAAAAABAP7/AgD+/wMA/P8FAPv/BAD9/wIA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/f8CAP//AQD//wEA//8AAAEA//8BAAAA/v8DAP3/AwD+/wEAAAD//wEA//8BAAAA//8BAP7/AwD9/wMA/f8CAP//AQD+/wMA/f8DAP3/AgD+/wIA//8AAAAA//8BAAAA//8BAP//AAABAP//AQD//wAAAgD9/wMA/v8BAAAAAAD//wEA//8BAP//AQAAAP7/AgD+/wIAAAD/////AgD+/wIA/////wIA/v8CAP7/AQAAAP//AwD8/wQA/P8DAP//AAABAP3/BAD8/wQA/f8BAAAAAAAAAAAAAAAAAAEA//8AAAAAAAABAAAA//8AAAAAAQD//wEA/v8CAP//AAAAAAAAAAAAAAAA//8CAP7/AQAAAAAA//8CAP7/AQABAP7/AQABAP3/BAD8/wMA/v8CAP3/AwD9/wMA/v8CAP3/AwD+/wEA//8BAP//AgD9/wMA/f8DAP3/AgD//wEA//8BAP7/AgD+/wIA//8AAAEA/v8CAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wIA/f8EAPv/BQD8/wIAAAD//wEAAAD+/wQA/P8CAAEA/P8GAPr/BAD9/wMA/v8CAP3/AgD//wIA/v8BAP//AQD//wIA/P8FAPv/BAD+/wAAAQD//wAAAQD+/wMA/f8CAP//AAAAAAAAAAABAP7/AgD9/wQA/f8CAP//AAAAAAEA//8BAP//AQD//wEA//8BAP//AQD//wEA/v8DAP3/AwD+/wAAAQD//wEAAAD//wEA/v8DAP3/AwD9/wIA//8AAAEA//8AAAIA/P8FAPv/BAD+/wEA//8BAP//AgD+/wEAAAD//wIA/v8BAAAAAAAAAP//AgD9/wQA/P8DAP7/AQD//wEA//8BAP//AQD//wAAAQD+/wIA//8AAAEA/v8CAP//AAAAAAAAAQD//wEA/v8CAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AAABAP//AQAAAP//AgD9/wMA/v8BAAAAAAD//wEAAAD//wMA/P8DAP7/AgD//wAAAAD//wMA/P8FAPr/BgD7/wUA+/8DAAAA//8CAP3/AQACAP3/BAD8/wEAAgD8/wUA+/8EAP3/AgD//wAAAAAAAAEA/v8DAPz/BAD9/wIA/v8CAP//AAAAAAAAAAABAP//AAABAP//AQD//wEA//8CAP7/AAACAP3/BAD8/wMA/v8BAAAA//8BAAAA//8BAAAA/v8EAPv/BQD8/wIA//8AAAEA//8AAAEA/v8CAP//AAABAP7/AgD//wAAAQD//wAAAQD//wEAAAD//wEAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP7/AgD//wAAAAAAAAEA//8AAAAAAAABAP//AAAAAAAAAQD//wAAAAAAAAEA//8AAAEA/v8DAP3/AgD//wEA/v8DAPz/BAD9/wIA//8AAAEA/v8DAP3/AgD//wEA//8BAP//AAACAP3/AwD9/wMA/v8BAP//AQAAAP//AQD//wEA//8AAAEA/v8DAPz/AwD//wAAAAAAAP//AwD9/wIA/v8BAAAAAQD+/wIA/v8BAAAAAAAAAP//AgD9/wQA/P8DAP3/AwD+/wEA//8CAP3/AwD+/wAAAgD9/wIAAAD+/wIA//8AAAEA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAEA//8AAAEA/v8CAP//AAABAP7/AgD+/wMA/P8EAPz/AwD//wAAAAAAAP//AgD/////AwD7/wYA+/8DAP7/AgD+/wMA/P8DAP7/AQABAP7/AgD+/wEA//8CAP3/BQD6/wUA+/8FAP3/AgD+/wIA/v8CAP7/AgD//wAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAD//wMA/P8DAP7/AQAAAAAA//8CAP7/AQAAAAAA//8CAP3/BAD8/wMA/f8DAP7/AgD+/wEAAAD//wIA//8AAAAA//8CAP7/AgD/////AwD9/wEAAQD//wEAAAD//wEA//8CAP7/AQD//wIA/f8EAPv/BAD+/wEAAAD//wIA/f8CAAEA/P8FAPz/AgAAAP7/AwD8/wUA+/8EAP3/AgD//wAAAQD+/wIA//8AAAAAAAABAP//AAABAP7/AwD+/wAAAgD9/wMA/v8BAAAAAAD//wEA//8BAAAA//8BAP//AQAAAP//AQAAAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAP//AgD+/wEA//8BAAAAAAAAAP//AQAAAP//AgD9/wMA/v8BAP//AAACAP7/AgD9/wIA//8CAP7/AQAAAP//AgD9/wMA/v8CAP7/AQD//wEAAAAAAAAA//8BAAAAAAAAAAAAAAD//wIA/f8DAP7/AAACAP3/AgD//wEA/v8DAPz/BAD+/wEA//8AAAAAAQD//wEA//8AAAIA/P8FAPv/BQD8/wMA/f8DAP7/AgD+/wEA//8CAP7/AgD+/wEAAAD//wEAAAAAAAAAAAD//wEAAAAAAAAAAAAAAAAA//8BAP//AgD+/wAAAgD8/wUA+/8EAP7/AQAAAP//AgD9/wMA/v8CAP////8BAP//AQAAAP//AQAAAP7/AwD+/wEAAAD+/wMA/v8BAP//AAABAP//AQD//wAAAQD//wEA//8AAAAAAgD9/wMA/f8CAAAAAAD//wEA//8CAP7/AQD//wIA/f8EAPz/AgABAP3/AwD+/wEAAAD//wIA/f8EAPz/AwD//wAAAQD+/wIA/v8CAP//AAAAAAAAAAABAP7/AQAAAAAAAAABAP3/AwD+/wEAAAAAAAAAAAAAAP//AgD+/wIA//8AAP//AgD+/wMA/f8CAP//AAABAP//AAACAP3/AwD9/wIA//8CAP3/AgD//wAAAgD9/wIA/v8DAP3/AwD9/wEAAQD//wAAAQD+/wIA//8AAAEA//8AAAEA//8BAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wEA//8CAP3/AgD//wEAAAD//wIA/P8FAPz/AwD+/wEA//8BAAAA//8CAP7/AQD//wIA/v8BAAAA//8BAP//AQD//wEA/v8CAP//AQD//wAAAAABAP7/AwD8/wQA/f8CAP//AAAAAAEA//8BAP//AAABAAAA//8BAP//AQAAAP//AgD9/wQA/P8DAP////8CAP7/AQAAAP//AQAAAP//AQD//wEA//8AAAAAAQD//wAAAAAAAAEA//8AAAEA//8BAP//AQD//wEA//8BAP//AQD+/wMA/P8EAP3/AgD//wAAAAAAAAEA//8AAAAAAQD+/wMA/P8DAP////8DAPz/AwD/////AwD8/wMA//8AAAAAAAD//wIA/v8CAP7/AQAAAAAA//8DAPv/BQD9/wEAAAAAAP//AgD+/wEAAAD//wIA/////wEA//8CAP7/AgD+/wEAAAD//wEAAAD//wIA/v8BAAAA//8CAP////8CAP7/AgD/////AgD+/wIA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP3/BAD9/wIA/////wIA//8BAP//AAAAAAEA//8AAAAAAAABAP//AQD+/wIA//8BAP//AQD//wEAAAD+/wMA/f8DAP7/AAABAP//AQAAAP//AQD//wEA//8CAP3/AwD+/wAAAQD//wEAAAD//wAAAQD//wIA/f8CAP//AQD//wEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAEA/v8CAP//AQAAAP//AQD//wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD9/wIAAAD//wEA//8BAAAA//8BAP//AgD+/wEAAAD//wEAAAD//wIA/v8BAAAAAAAAAAEA/f8EAPz/BAD9/wIA/v8CAP7/AgD+/wIA//8AAAAAAAD//wIA/v8CAP//AAAAAAAAAAABAP//AQD+/wIA//8BAP//AQD+/wMA/v8BAP//AQD//wEAAAD//wEAAAD+/wMA/v8AAAIA/P8FAPv/BAD8/wQA/f8DAP3/AgD+/wMA/f8DAP3/AwD+/wEA//8BAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD9/wQA/P8CAAAA//8CAP7/AQAAAAAAAAAAAP//AgD//wAAAAD//wEAAAD//wIA/v8BAP//AQAAAAAAAAD//wEAAAAAAAAAAAD//wEAAAD//wMA+/8EAP7/AAACAP7/AQD//wEAAAD//wIA/f8DAP7/AgD9/wMA/f8DAP7/AgD9/wIAAAD//wIA/f8DAP7/AgD9/wMA/v8CAP7/AQD//wIA/v8BAAAA//8CAP7/AQD//wIA/v8BAAAA/v8EAPz/AwD+/wEA//8CAP3/AwD+/wEA//8CAP3/AwD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA//8AAAIA/P8FAPv/BAD9/wMA/f8DAP3/AgAAAP//AQD//wIA/f8DAP3/AwD+/wAAAQD//wAAAQD+/wIA//8AAAAAAAAAAAEA/v8BAAEA/v8DAPz/BAD9/wEAAQD+/wMA/f8CAP//AQD//wEA//8BAAAA//8CAP3/AwD+/wEAAAD//wEAAAD//wIA/f8DAP3/BAD7/wYA+f8HAPr/BQD9/wAAAgD9/wQA/P8CAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAA//8CAP3/BAD7/wUA/P8DAP3/BAD8/wQA/P8DAP//AAAAAAEA/f8FAPv/AwD//wAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAAAAQD+/wMA/P8DAP//AAAAAAEA/v8BAAAAAAAAAAAA//8CAP////8CAP3/AwD/////AgD+/wEA//8CAP3/AwD+/wEA//8BAP7/AwD9/wMA/f8DAP3/AwD+/wEAAAD//wIA/f8DAP3/AwD+/wEA//8AAAEA//8BAP//AAABAP7/AwD9/wIA/v8CAP//AAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAD//wIA/v8BAAAA//8CAP3/AwD+/wEAAAD//wEAAAAAAAAAAAAAAAAAAQD+/wIA//8AAAEA/v8BAAEA/v8DAPz/AwD+/wIA//8AAAAAAAABAP//AQD+/wMA/f8DAP7/AQAAAP//AQD//wIA/v8BAAAA//8CAP7/AQABAP7/AgD+/wIA/v8DAPz/BAD9/wIA/v8CAP7/AgD//wAAAAABAP////8CAP7/AwD9/wEAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAA//8CAP7/AQAAAAAA//8CAP3/AwD+/wEAAAD//wIA/f8CAAAA/v8EAPv/BQD8/wMA/f8DAP7/AQAAAP//AgD+/wEA//8BAAAA//8CAP3/AwD9/wMA/f8CAP//AQD//wAAAAAAAAEA//8AAAEA/v8CAP7/AgD//wEA/v8CAP7/AgD//wAAAAABAP7/AgD+/wIA/v8CAP7/AQAAAP//AgD+/wEA//8BAP//AgD9/wMA/f8CAP//AQD+/wMA/P8EAP3/AgD//wAAAQD+/wMA/f8CAP//AQD+/wIA/////wMA/P8DAP////8CAP7/AQABAP3/BAD8/wQA/f8BAAAAAAABAP////8CAP//AAABAP7/AQAAAAEA/f8EAPz/AwD//wAAAAAAAAAAAAABAP7/AgD+/wIA/v8CAP3/AwD+/wEA//8BAP7/AwD8/wQA/f8CAP//AAAAAAEA/v8DAP3/AgD//wAAAQD//wAAAQD//wEA//8AAAIA/f8CAAAA/v8EAPv/BAD9/wMA/f8CAP//AQD+/wMA/P8DAAAA/v8CAP7/AgD+/wMA/P8DAP//AAABAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAAA//8DAP3/AwD8/wQA/f8DAP3/AgD+/wIA//8AAAAAAAD//wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAEA//8BAP7/AwD8/wUA/P8CAAAA//8AAAIA/f8DAP7/AAABAAAA/v8DAP3/AwD+/wAAAAABAP//AgD9/wIA//8AAAEA//8BAP//AAAAAAEA//8BAP//AAABAP//AQD//wEA/v8DAP3/AgAAAP7/AwD9/wIAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wIA//8AAAIA/f8DAPz/BQD7/wUA+/8EAP7/AQD//wAAAAABAP//AQD//wEA//8AAAEAAAAAAP//AQD+/wMA/v8BAAAA/v8DAP3/AwD+/wEA//8BAP//AQD//wEA//8BAP//AAABAP//AQD//wAAAQD//wEA//8AAAEA//8BAP7/AwD8/wQA/v///wMA/P8EAP3/AgD//wAAAQD//wEA//8BAP//AQAAAP//AgD9/wMA/v8CAP7/AQD//wEAAAAAAP//AgD9/wMA/f8EAPz/AwD+/wAAAgD+/wEAAAD//wEAAAAAAP//AgD+/wEAAAAAAAAAAAAAAP//AwD8/wQA/f8BAAEA/v8BAAEA/v8CAP7/AgD+/wEAAAD//wMA/P8DAP3/BAD8/wQA/P8DAP7/AgD+/wIA/v8CAP////8CAP//AAABAP7/AgD//wAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAP//AgD9/wMA/v8BAAAA/v8DAP3/AwD+/wAAAQD//wAAAQD+/wMA/f8BAAEA/v8DAPz/BAD9/wIA/v8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP//AAAAAAAAAAAAAAAA//8CAP//AAAAAAAAAAABAP//AQD//wEA/v8DAP3/AwD8/wQA/f8DAP3/AgD+/wMA/f8DAP3/AgD//wEA//8BAP7/AwD9/wIA//8BAP//AAAAAAEA//8BAP7/AwD8/wUA+/8EAP3/AwD9/wMA/v8AAAIA/v8BAAEA/f8DAP7/AQABAP3/AwD9/wMA/v8BAP//AAACAP7/AAACAP3/BAD8/wMA/v8BAAAA//8CAP7/AQD//wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/f8DAP7/AQABAPz/BQD8/wMA/v8BAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAEA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAAAAD//wEAAAAAAP//AgD+/wEAAAD//wIA/////wIA/v8CAP//AAAAAAEA/v8CAP//AQD//wEA/v8CAAAA//8BAAAA//8BAAAA//8CAP3/BAD8/wQA/P8DAP7/AwD8/wQA/P8EAPz/AwD+/wEAAAD//wIA/f8EAPz/AwD//wAAAQD//wAAAQD+/wMA/f8DAP3/AgD//wAAAQD//wAAAQD//wAAAQD//wAAAQD//wEA//8BAP7/AwD9/wIA//8AAAEA//8AAAAAAAABAP//AQD+/wIA//8AAAEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAA//8BAAAAAAAAAP//AQD//wEA//8BAP//AQD+/wMA/f8DAP7/AAACAP7/AQAAAP//AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP3/BAD8/wMA/v8BAAAAAAAAAP//AgD+/wIA/v8BAAAAAAD//wIA/f8DAP7/AAABAP//AQD+/wIA//8AAAEA//8AAAEA/v8CAP//AAABAP7/AgD+/wMA/P8FAPr/BgD7/wUA+/8EAP3/AgAAAP7/AgD//wEA//8BAP7/AgD//wAAAQD+/wIA/v8DAP3/AgD/////BAD7/wUA/P8CAP//AQAAAP7/BAD6/wcA+v8DAP//AAABAP////8CAP//AAAAAAAAAAABAP//AAAAAAAAAQD//wAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAAABAP7/AQAAAAAAAAABAP7/AQAAAAAAAQD//wAA//8CAP//AQD//wAAAAABAP//AQD//wAAAQD//wEA//8AAAAAAgD9/wMA/f8CAAAA/v8DAP3/AwD9/wIA//8AAAEA//8AAAEA/v8CAP7/AwD8/wMA/////wMA/f8BAAEA/v8CAP//AQD//wAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAAAAAAABAP7/AgD+/wIA//8BAP7/AwD8/wQA/f8DAP7/AQD+/wMA/f8DAP7/AQAAAP//AQAAAP//AgD9/wIAAAD//wEAAAD+/wIAAAD+/wMA/v8AAAIA/P8EAP7/AQAAAP7/AwD+/wAAAQD+/wMA/f8BAAEA/v8DAP3/AgD//wAAAAABAP//AQD//wAAAQD//wEA//8CAP3/AwD9/wMA/v8BAAAA/v8DAP7/AQD//wEA/v8EAPv/BQD8/wIAAAD//wIA/v8CAP3/BAD9/wIA/////wIA/v8CAP7/AQD//wIA/f8DAP3/AwD+/wEAAAD//wIA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAAAAQD+/wIA/v8CAP//AQD+/wEAAAABAP//AQD9/wQA/P8FAPr/BQD9/wEAAQD+/wEAAQD9/wQA/P8EAP3/AQABAP3/BAD9/wIA/v8CAP7/AwD9/wEAAQD+/wMA/f8BAAIA/f8DAP3/AgD//wEAAAD+/wIA/v8CAP//AAAAAAAAAAABAP7/AwD8/wUA/P8CAAAA/v8DAP7/AQD//wEA/v8DAP7/AQD//wEA//8BAAAA//8BAP//AAABAP//AQD//wEA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wIA//8AAAEA/v8DAP3/AgD//wEA//8BAP7/AwD9/wQA+/8EAP7/AQABAP7/AQD//wIA/v8CAP7/AAACAP3/BAD8/wIAAAD//wIA/v8BAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8BAAAA/v8DAP7/AAACAP3/AwD9/wMA/f8DAP///v8DAP7/AAADAPv/BAD+/wEA//8BAP//AAACAPz/BQD7/wQA/f8CAAAA/v8CAP//AAACAPz/BAD9/wMA/v8BAP//AAACAP3/AwD+/wEA//8BAP//AQAAAP//AQD//wEA//8CAP3/AwD+/wEAAAAAAAAA//8CAP3/BAD8/wMA/v8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AAABAP//AQD//wEA//8AAAEA//8AAAEA/v8DAP3/AgD+/wIA//8BAP//AAABAP//AgD9/wIA//8BAAAA//8AAAAAAAABAP7/AgD+/wIA/v8CAP7/AwD8/wUA+v8HAPn/BgD7/wQA/f8CAP//AQD+/wMA/P8FAPv/AwD//wAAAAAAAP//AgD+/wIA/f8DAP//AAAAAP//AQABAP7/AgD+/wEAAQD9/wQA/P8DAP//AAAAAP//AQAAAAEA/v8CAP7/AgD+/wIA/v8CAP////8CAP7/AgD+/wEAAAD//wIA/////wIA/v8CAP//AAAAAAAAAQD//wAAAAAAAAAAAQD//wAAAAABAP//AAABAP7/AwD+/wAAAQD+/wIA//8BAP7/AgD9/wMA/////wIA/f8DAP7/AQAAAAAA//8BAP//AQABAP3/AwD+/wEAAAD//wIA/v8CAP3/AwD/////AQD//wIA/v8CAP7/AQABAP7/AgD//wAAAAAAAAAAAAABAP7/AQABAP7/AgD/////AgD//wAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAA//8CAP3/BAD9/wEAAAD//wEAAAAAAP//AgD9/wMA/v8BAAAA//8BAP//AQAAAP//AgD8/wUA+/8FAPz/AwD9/wIAAAD+/wMA/f8CAP//AQD+/wMA/f8CAP//AAACAP3/AwD9/wMA/v8BAAAA//8CAP3/BAD8/wMA/v8BAAAA//8CAP3/AwD+/wEAAAAAAP//AgD+/wEAAAD//wIA/v8BAP//AQD//wIA/f8DAP3/AgD//wIA/v8AAAEA//8BAAAA//8CAP3/BAD8/wMA/////wEAAAAAAP//AQD//wEAAAD//wEAAAAAAAAA//8BAAAAAAAAAP//AgD9/wQA+/8FAP3/AAABAP//AAACAP3/AgD//wAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAIA/P8EAP3/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAAAA/v8CAP//AAACAP3/AgD//wEA//8BAAAA//8BAP7/AwD+/wEA//8AAAEA//8BAP//AAABAP//AQD//wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD+/wMA/f8CAAAA/v8DAPz/BAD8/wQA/f8CAP////8CAP7/AgD//wAAAQD+/wIA/////wMA/f8CAP//AAAAAAEA//8AAAEA/v8DAP3/AwD9/wIA//8AAAIA/v8BAP//AQD//wIA/v8BAAAAAAAAAAAAAAAAAAEA/v8CAP7/AQABAP3/BAD8/wIAAAD+/wMA/v8AAAEA//8BAP//AAABAP//AQD+/wMA/f8DAP3/AQACAP3/AwD9/wIA//8BAP//AQD//wAAAQD+/wMA/f8CAAAA/v8DAPz/BAD+/wEA//8AAAEA//8BAP//AAABAP//AQD//wEA/v8DAP3/AwD+/wAAAQD//wEA//8BAP//AAABAP//AQD+/wMA/P8FAPv/BAD9/wIA//8AAAEA/v8CAP//AAAAAAAAAAABAP7/AQAAAAEA/v8CAP7/AQABAP7/AgD+/wEAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAA//8BAP//AQD//wEA/v8DAPz/BQD7/wQA/v///wQA+/8FAPv/BAD9/wIA//8AAAAAAAAAAP//AgD+/wEAAQD9/wQA/P8EAPz/BAD9/wIA//8AAAEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQAAAAAA//8CAP3/BAD8/wQA/P8EAPz/AwD+/wIA/////wIA/f8EAPz/AwD+/wIA/v8BAP//AgD+/wIA/v8BAAAAAAD//wIA/v8CAP7/AQD//wIA/v8BAAAA//8CAP7/AAADAPz/BAD8/wIAAAAAAAEA/v8BAAAA//8DAPz/BAD9/wEAAQD+/wIA//8AAAAAAAD//wMA/f8BAAEA/v8DAP3/AgD//wIA/v8BAP//AgD+/wMA/P8DAP7/AgD//wAAAAD//wIA/f8DAP7/AQD//wIA/f8DAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAABAP//AQD+/wIA//8BAP//AQD+/wIA//8AAAAAAAD//wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AQABAP7/AgD//wAAAQD+/wEAAQD//wAAAQD9/wQA/f8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wMA/f8DAP3/AwD9/wIAAAD//wEA//8AAAEA//8BAP//AQD+/wMA/P8FAPz/AgD//wAAAQD//wEA/v8DAPz/BAD+/wAAAQD+/wIAAAD//wEA/v8DAP3/AwD+/wEA//8CAP7/AQAAAP//AgD//wAAAAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAD//wMA/P8EAPz/AwD//wAAAQD+/wIA//8AAAEA/v8CAP//AAABAP7/AgD+/wIA/v8CAP////8CAP7/AQABAP7/AQABAP7/AgD//wAAAQD+/wMA/f8CAP//AAACAPz/BQD6/wYA/P8BAAEA/v8DAP3/AwD9/wMA/f8DAP3/AwD+/wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQD//wIA/v8BAAAA//8BAAEA/v8CAP7/AgD+/wMA/f8CAP7/AgD//wEA/v8CAP7/AwD9/wIA/v8CAP//AAAAAAEA/v8CAP7/AgD+/wIA/////wMA/P8DAAAA/f8EAPz/AwD//wAAAAAAAAAA//8DAPz/BQD7/wMA//8AAAAAAAAAAAAAAQD+/wIA/f8EAP3/AgD/////AgD//wAAAAAAAP//AgD+/wIA/f8DAP7/AAACAP3/AwD+/wEA/v8DAP3/AwD9/wIAAAD//wEA//8BAP//AgD9/wQA/P8DAP7/AQAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AQD+/wIA/v8CAP//AAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AQAAAP//AQAAAP7/BAD7/wQA/v8AAAIA/f8CAP//AQD//wEA//8BAP7/AwD8/wUA+/8FAPv/BAD9/wEAAgD8/wQA/f8CAP//AAAAAAEA//8AAAAAAQD//wAAAAABAP//AQD+/wIA//8BAAAA/v8DAPz/BQD7/wUA+/8EAP3/AgD//wEA/v8DAP3/AwD9/wIA//8CAP3/AwD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAAD//wIA/f8DAP7/AQD//wIA/f8DAP7/AQD//wIA/f8DAP3/AwD9/wMA/v8BAP//AQD//wIA/v8AAAEA/v8DAP7/AQD//wAAAAACAP3/BAD8/wIAAAD//wEAAAD//wEAAAD+/wMA/f8EAPv/BAD+/wAAAgD+/wEAAAD//wIA/f8EAPv/BQD7/wUA/P8CAP//AQD//wEA//8BAAAA//8BAAAA//8CAP3/AwD+/wEAAAD//wIA/f8DAP7/AQAAAAAAAAD//wEAAAD//wIA/v8BAP//AQD//wIA/v8AAAEA//8BAP//AQD//wIA/f8DAP3/AgAAAP//AgD+/wAAAQD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wIA/f8DAP3/AgAAAP//AQD//wEA//8BAP//AQAAAP//AAABAP//AQD//wAAAAABAP//AQD+/wIA/v8CAAAA/v8CAP7/AQAAAAAAAAAAAAAA//8BAAAA//8CAP3/AwD+/wEAAAD//wAAAgD9/wMA/v8AAAIA/v8AAAEA//8BAAAA//8CAP3/AwD9/wMA/v8BAP//AgD9/wMA/f8DAP////8CAP3/BAD9/wEAAAD//wEAAAD//wEAAAD+/wMA/v8BAAEA/f8DAP3/AwD+/wEAAAD+/wMA/f8DAP3/AwD9/wMA/f8CAAAA//8BAP//AAABAP//AQD//wEA/v8CAP7/AwD9/wEAAQD9/wQA/f8BAAEA/v8BAAAAAQD+/wMA+/8GAPv/BAD9/wIA//8AAAAAAQD+/wMA/f8DAP3/AgD//wEAAAD//wEA//8BAP//AQAAAP7/AwD9/wMA/v8AAAEA//8BAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wMA/f8CAP7/AgAAAP7/AgD9/wQA/P8EAP3/AQABAP3/BAD8/wMA/////wIA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD9/wQA/f8CAP//AAD//wMA/P8DAP////8CAP7/AQAAAAAAAAAAAAAAAAAAAAEA/v8DAPz/AwD/////AwD8/wMA/v8BAAEA/f8EAPv/BgD7/wMA/v8BAAAAAQD+/wIA/v8BAAAAAQD9/wQA/P8DAP///v8EAPv/BgD6/wUA/P8DAP7/AgD9/wQA+/8FAP3/AQAAAAAAAAAAAAEA/v8CAP//AAAAAAAA//8CAP7/AgD+/wEA//8BAAAAAAAAAP//AQAAAP//AgD9/wQA+/8FAPz/AwD+/wEA//8BAP//AQAAAP//AQD+/wMA/v8BAP//AQD//wIA/v8BAAAAAAAAAAAA//8CAP//AAAAAAAAAAABAP7/AwD9/wIA//8BAP7/AwD8/wQA/f8CAP7/AgD+/wEAAAD//wIA/v8BAAAA//8BAP//AQAAAP//AQD//wEAAAD//wIA/f8DAP7/AgD/////AQAAAP//AgD+/wIA/v8BAAAA//8DAPz/AwD+/wEAAAD//wIA/f8EAPv/BQD8/wMA/v8BAP//AQD//wEAAAD//wIA/f8DAP7/AQABAP3/AwD+/wIA/v8BAP//AgD//wAA//8BAAAAAAD//wIA/f8DAP7/AAADAPz/AwD+/wEAAQD+/wIA/v8BAAEA/v8CAP3/AwD+/wIA/v8BAP//AQAAAP//AQD//wEAAAD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAAAAD//wEA//8BAP//AQD//wEA//8AAAEA//8BAP//AAABAP7/AwD9/wIA/v8CAP7/AgD/////AwD8/wQA/f8CAP//AQD//wEA/v8DAP7/AQD//wEA//8BAP//AQD//wEA/v8CAAAA//8BAP7/AgAAAAAAAAD+/wQA+/8FAPz/AwD+/wAAAQD//wEA//8BAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAP//AAACAP3/AgD//wEA//8BAP//AAACAP3/AwD+/wAAAQD//wEA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AAAAAAEA//8BAP7/AgD//wEA//8AAAAAAQAAAP7/AwD9/wIAAAD//wAAAQD//wEA//8BAP//AQAAAP7/AwD9/wMA/f8DAP3/AgD//wEA//8BAAAA//8CAP7/AQD//wIA/v8CAP////8CAP7/AQABAP7/AgD+/wIA//8AAP//AQABAP//AQD+/wEAAAABAP7/AwD9/wIA//8AAAAAAQD//wEA//8AAAEA/v8EAPv/BAD9/wIA//8AAAAAAQD+/wIA/v8CAP//AAABAP//AQD//wAAAQD//wIA/f8CAP7/AwD9/wIA/////wMA/P8EAP3/AgD//wAAAAAAAAEA//8BAP//AAABAP//AQD//wAAAQD//wAAAAABAP7/AwD8/wQA/v8AAAIA/P8FAPv/BAD+/wAAAQD//wEA//8BAP//AQAAAP//AgD9/wMA/f8DAP3/AwD+/wEA//8BAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD9/wQA/P8DAP7/AQAAAP//AQAAAP//AgD9/wMA/v8CAP7/AgD+/wIA/v8CAP//AAAAAP//AgD//wAAAAD//wIA/v8CAP7/AgD+/wIA/f8EAPz/BAD9/wAAAgD+/wIA/v8BAAAAAAAAAAAA//8CAP7/AQAAAAAA//8BAAAA//8CAP7/AAACAP3/AwD+/wEAAAD//wEA//8CAP7/AQD//wEAAAD//wIA/P8GAPn/BgD9/wAAAgD8/wUA/P8DAP7/AAACAP3/AwD+/wAAAgD9/wMA/f8CAAAA//8BAP7/AwD+/wEA//8BAP7/BAD7/wQA/v8AAAEA//8BAP//AQD//wAAAQAAAP//AQD+/wIAAAD//wEA//8AAAEA//8CAP3/AwD8/wUA/P8DAP3/AwD9/wMA/f8DAP3/AwD9/wIAAAD+/wMA/f8CAP//AAABAP7/AwD8/wMA//8AAAEA/v8BAAAAAAABAP7/AgD+/wIA//8AAAAAAAABAP//AAAAAAEA//8BAP//AAACAP7/AAACAP3/AwD/////AQAAAP//AgD+/wAAAgD9/wMA/v8AAAIA/f8DAP3/AwD9/wMA/v8BAP//AQD//wEAAAD+/wMA/f8DAP3/AgD//wAAAQD+/wIA//8AAAEA/v8DAP3/AgD//wAAAgD9/wIA//8BAP//AAAAAAEA//8CAPz/BAD+/wEAAAD//wEAAAD//wIA/f8EAPv/BQD8/wMA/f8CAP//AQAAAP//AAABAP//AQAAAP//AQD//wEAAAAAAAAA//8BAAAAAAAAAP//AgD+/wEAAAD//wIA/f8EAPz/AwD+/wEAAAABAP7/AQAAAAAAAQD+/wEAAAAAAAAA//8BAAAA//8BAP//AQAAAP//AAABAP//AQAAAP7/AwD+/wEAAAD+/wMA/v8BAAAA/v8CAAAA/v8DAP3/AgD//wEA/v8CAP//AAABAP//AAABAP//AQD//wEA//8BAAAA/v8DAPz/BAD+/wAAAQD+/wIA/v8DAPz/BQD7/wMA//8AAAEA//8BAP7/AwD8/wUA/P8CAP//AAABAP//AQD//wAAAgD9/wQA/P8CAP//AgD9/wQA+/8FAPz/AwD+/wEAAAAAAP//AgD+/wEAAQD9/wQA/P8DAP7/AgD+/wIA/f8DAP7/AQAAAP//AQD//wEAAAD//wEAAAD//wEA//8AAAIA/v8BAP//AAACAP3/BAD7/wUA/P8DAP3/AgD//wEA//8BAP7/AgD+/wMA/f8CAP//AAABAP////8DAPz/BAD9/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8BAP//AQAAAP//AQD+/wMA/f8CAP//AAABAP7/AgD//wEA/v8CAP7/AgD//wAAAAABAP3/BAD9/wIA//8BAP7/AwD8/wQA/f8CAP//AAAAAAEA/f8FAPv/AwD/////AgD+/wEA//8BAAAA//8BAP//AQAAAAAA//8CAP7/AgD+/wEAAQD+/wMA/f8CAAAA/v8DAP3/AwD+/wEA//8BAP//AQD//wEA//8BAP//AAAAAAAAAQD//wEA/v8DAPz/BQD8/wIAAAD+/wIAAAD+/wMA/P8FAPr/BgD7/wMA/////wEAAQD9/wQA/P8CAAEA/f8DAP7/AQAAAAAA//8CAP3/AwD+/wEAAAD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQAAAAAAAAAAAP//AgD//wAAAQD+/wEAAAAAAAAAAQD+/wIA/////wMA/f8CAP//AAABAP//AAAAAAEA//8AAAAAAAAAAAEA/v8CAP//AAAAAAAAAQD+/wIA/v8CAP7/AgD9/wQA/P8DAP7/AQD//wIA/f8EAPz/AgAAAAAAAAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AQAAAP//AgD9/wMA/v8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAA//8BAAAA/v8EAPz/AgAAAP//AgD+/wEAAAAAAP//AgD9/wQA/f8CAP7/AQAAAAAAAAABAP7/AwD9/wIA//8BAP//AQD//wEA//8BAP//AAABAP//AQD//wEA//8AAAEA//8BAAAA//8AAAEA//8BAP//AAABAP//AQD//wEA//8CAP3/AwD+/wEA//8BAP//AgD9/wMA/f8DAP7/AQD//wEAAAD//wEA//8BAP//AQD//wEA//8AAAAAAAABAP//AAAAAAAAAQD+/wIA//8AAAEA/v8CAP//AQD+/wIA//8AAAEA/v8CAP//AAAAAAAAAAABAP7/AwD8/wQA/v///wMA/f8CAAAA//8AAAEA//8BAP//AQD//wAAAQD+/wMA/f8DAP3/AQABAP7/AwD9/wEAAAD//wIA/v8CAP7/AQD//wEAAAAAAP//AQD+/wMA/v8AAAIA/P8FAPv/BAD9/wMA/v8AAAEA//8BAAAA//8BAAAAAAAAAP//AgD+/wEAAAD//wIA/v8BAP//AQD//wIA/f8DAP3/AgD//wEA//8BAP7/AwD9/wMA/v8AAAEA//8BAAAA//8BAP7/AwD9/wMA/v8AAAAAAQD//wEA//8AAAEA//8AAAAAAAABAP//AAAAAAEA//8BAP//AQD//wEAAAD+/wQA+v8GAPz/AQABAP7/AgD//wAAAAAAAAEA/v8CAP7/AQABAP7/AQD//wAAAgD+/wEA//8AAAEA//8BAP//AQD//wEA//8BAP//AgD9/wMA/v8BAAAA//8AAAIA/f8DAP3/AgD//wEA/v8DAP3/AwD9/wMA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wEA//8CAP3/BAD8/wMA/v8BAAEA/v8CAP3/AwD//wEA/f8DAP7/AQABAP3/AwD+/wEAAAAAAP//AQD//wIA/v8CAP3/AwD+/wIA/v8BAAAA//8CAP7/AQD//wEAAAAAAP//AQD//wIA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wEAAQD+/wIA/////wMA/f8BAAEA//8AAAEA//8AAAEA/v8CAP//AQD//wAAAAAAAAAAAgD9/wEAAQD9/wYA+v8EAPz/BAD9/wQA/P8BAAEA//8BAAAA/v8DAP7/AAABAP//AQD//wEA//8BAP//AAABAAAA//8BAP//AQD//wIA/f8DAP3/AwD+/wEAAAD//wEAAAD//wIA/v8BAAAAAAAAAP//AgD+/wIA/////wEAAAAAAAEA/////wIA/v8CAP7/AgD+/wIA/v8BAP//AgD+/wEAAAD//wEAAAD//wEAAAD+/wMA/f8DAP7/AQD+/wMA/P8FAPz/AgD//wAAAAABAP//AAABAP7/AgD+/wIA//8AAP//AgD9/wQA/P8DAP7/AgD9/wQA/P8CAAAA//8CAP7/AAABAP//AQD//wEA//8AAAEA//8AAAEA/v8CAAAA/v8DAP3/AgD//wAAAQD//wAAAQD+/wIA/////wIA/v8CAP7/AgD9/wMA/v8BAAAA//8CAP3/AwD+/wEAAQD+/wEAAQD+/wIA//8BAP7/AgD//wAAAQD//wAAAAAAAP//AwD8/wMA/v8BAAAAAAD//wIA/f8EAPz/AwD+/wEAAAD//wEAAAAAAP//AgD9/wQA/f8BAP//AQAAAP//AgD9/wIA//8BAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8CAAAA/v8DAP3/AwD+/wEA/v8DAP3/AwD9/wIA//8AAAEA/v8DAP3/AgD+/wMA/f8CAP//AAABAP7/AwD9/wIA/v8BAAAAAAAAAP//AgD9/wMA/v8BAP//AgD+/wEAAAD+/wQA/P8DAP7/AQAAAP//AQD//wIA/v8BAAAA//8CAP7/AQABAP7/AgD/////AgD/////AgD9/wMA/v8BAP//AQD+/wMA/f8CAAAA/v8DAP3/AgD//wAAAAAAAAEA/v8CAP3/AwD//wAAAAAAAAAAAAABAP3/BAD9/wEAAQD9/wMA/v8BAAAAAAD//wIA/f8DAP////8DAPz/AwD//wAAAAAAAAAAAAAAAP//AgD9/wMA/f8DAP7/AQD+/wMA/f8EAPz/AgAAAP//AgD9/wMA/v8BAAAA//8BAP//AQD//wEA//8BAAAA//8BAP//AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8DAPv/BQD8/wMA/v8BAP//AgD+/wEA//8BAAAAAAD//wEAAAD//wIA/v8BAAAAAAAAAAAAAAABAP7/AwD8/wQA/f8CAP//AAABAP//AAABAP7/AwD9/wIA//8BAP7/AgD+/wMA/f8CAP//AAABAP7/AgD//wEA/v8CAP7/AgAAAP7/AgD//wEAAAD//wAAAQD//wIA/P8FAPv/BAD+/wEAAAAAAP//AgD+/wIA/v8CAP7/AQAAAP//AQAAAP//AQD//wEA//8CAP7/AAABAP//AQD//wEA/v8CAP//AAABAP////8DAP3/AwD+/wAAAQAAAP//AQD//wEAAAD//wIA/f8CAP//AQAAAAAA//8AAAEAAAD//wIA/P8FAPz/AwD9/wMA/f8DAP3/AgAAAP//AQD+/wIA/v8CAP7/AgD+/wEA//8BAAAAAAAAAAAA//8CAP7/AgD//wAAAAAAAP//AwD8/wMA/////wMA/P8DAP//AAABAP//AAABAP//AAACAP3/AgD//wEA//8CAPz/BAD9/wIA//8AAAAAAAAAAAAAAAAAAAAAAQD+/wIA//8AAAEA/v8DAP3/AgD//wEA/v8DAPz/BAD+/wAAAQD+/wIAAAD//wEA//8AAAEA//8BAP//AQD+/wIA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/f8CAP//AAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAAAAAQD9/wQA/P8DAP////8CAP7/AQD//wIA/v8BAP//AQD//wIA/f8DAP7/AQD//wEAAAAAAAAAAAD//wEAAQD+/wMA/P8DAP//AAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAQD+/wIA//8AAAEA/v8CAP//AAABAP//AAAAAAEA/v8DAP7///8DAP3/AQACAPz/BAD9/wEAAQD9/wQA/P8DAP////8CAP3/AwD+/wIA/v8BAP//AgD+/wIA/f8EAPz/BAD9/wEAAQD+/wIA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/f8DAP3/AgD//wEAAAD//wEA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wEAAQD9/wQA/f8BAAAA//8CAP//AAAAAAAAAAABAP7/AgD/////BAD6/wYA+/8DAP//AAAAAAEA//8AAAAAAAAAAAAAAQD+/wIA/v8BAAEA/v8CAP7/AwD9/wMA/P8EAP3/AgD//wAAAQD/////AgD+/wIA/////wIA/v8BAAAA//8BAAAA//8BAP//AAABAP//AQD+/wMA/f8DAP3/AwD9/wMA/v8BAAAAAAAAAAAAAAAAAAAAAAABAP3/BAD8/wMA/v8BAP//AQAAAP//AgD9/wIAAAAAAAAAAAD+/wMA/v8BAAEA/f8DAP3/AwD+/wIA/v8BAP//AgD+/wEAAAD//wIA/v8BAP//AQAAAP//AgD9/wQA/P8DAP7/AQABAP////8BAAAA//8DAPv/BQD9/wEAAQD+/wIA//8BAP//AQD+/wMA/f8CAAAA/v8DAP3/AgD//wEA/v8CAP//AQD+/wIA/f8FAPv/BAD8/wMA//8AAAAAAAD//wIA/v8BAAAAAAD//wIA/v8BAAAA//8BAAAAAAD//wEAAAD//wIA/v8AAAIA/v8BAAAA/v8EAPz/AwD+/wAAAQD//wAAAQD//wAAAAD//wIA/v8CAP////8CAP////8DAPz/AwAAAP3/BQD6/wUA/f8BAAEA/v8BAAEA/v8CAP//AAABAP//AQD//wAAAQD//wEA//8AAAAAAQD//wAAAgD8/wUA/P8CAAAA//8BAP//AQD+/wMA/f8CAP//AAABAP//AAABAP7/AwD9/wIA//8AAAEA//8AAAAAAQD//wEA/v8CAP7/AwD8/wQA/P8EAP3/AQABAP3/BAD9/wIA//8AAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8BAP//AgD+/wIA/v8AAAIA/v8CAP7/AQAAAAAA//8CAP3/BAD8/wMA/f8DAP3/AwD9/wMA/f8CAP//AAABAP//AQD//wEA//8AAAEAAAD//wEA/v8CAP//AQD//wEA//8AAAEA//8BAAAA//8BAAAA/v8DAP7/AAACAP3/AwD9/wIA//8BAAAA/v8DAP3/AwD9/wMA/f8DAP7/AAABAP//AQD//wEA//8BAP//AAABAP//AQD//wAAAQD//wAAAQD//wEAAAD//wEAAAD//wIA/f8EAPv/BQD7/wQA/v8AAAIA/f8CAP//AAACAP3/AwD9/wMA/f8DAP7/AQAAAP//AQAAAP//AQD//wIA/f8DAP3/AgAAAP7/AwD+/wAAAQD//wEA//8BAP7/AgAAAP7/AwD9/wIA//8BAP//AAACAP3/BAD7/wUA/P8DAP7/AgD9/wMA/v8BAAAA//8BAP//AgD+/wAAAQAAAP//AwD7/wQA/v8BAAAA//8BAP//AgD9/wIA//8AAAIA/f8CAP//AAACAP3/AwD9/wMA/v8BAP//AgD9/wMA/f8CAAAA//8BAP//AQD//wEAAAD//wIA/P8GAPr/BQD8/wIAAAAAAP//AQAAAAAAAAAAAAAA//8CAP7/AQABAP3/BAD7/wUA/P8DAP////8BAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAABAP7/AgD+/wMA/f8DAP3/AQABAP//AQD/////AgD//wEAAAD+/wIA//8BAAAA//8BAP//AQAAAAAA//8BAAAAAAAAAP//AQD//wIA/f8DAP3/AwD+/wEA//8BAAAAAAAAAP//AQAAAP//AQD//wEA//8BAP7/AwD8/wUA+/8EAP7/AAABAP//AQD//wEA//8CAP7/AQD//wEAAAAAAAAA//8CAP7/AgD+/wIA/////wIA/v8CAAAA/f8DAP7/AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wEA//8CAP3/AwD9/wIAAQD9/wMA/f8CAAEA/f8DAP3/AwD9/wMA/f8DAP7/AAABAP7/AwD+/wEA//8BAP7/AwD+/wEAAAAAAP//AgD9/wQA/f8CAP7/AAADAP3/AQABAP3/BAD8/wMA/v8CAP7/AQAAAAAAAAD//wMA+/8GAPr/BQD9/wAAAgD9/wMA/f8DAP3/AwD+/wAAAQD+/wMA/v8CAPz/BAD9/wMA/v8AAAAAAQD+/wIA//8AAAAAAQD+/wIA//8AAAEA//8BAP7/AgD//wEA//8AAAAAAAAAAAAAAQD+/wIA/f8DAP7/AgD9/wMA/v8BAP//AQD//wIA/v8BAAAAAAAAAAAA//8CAP//AAAAAAAA//8CAP////8CAP7/AQAAAP//AQAAAP//AQD//wEA//8BAAAA//8CAPz/BQD8/wMA/////wEA//8BAP//AQAAAP7/BAD7/wQA/v8AAAIA/f8DAP7/AQD//wEA//8CAP7/AQD//wEAAAAAAP//AgD9/wQA/P8DAP7/AQAAAP//AQD//wEA//8BAP//AAABAP7/AwD9/wIA/////wMA/P8EAP3/AQAAAAAAAAABAP7/AQAAAAEA/v8DAPz/BAD9/wMA/f8CAP//AQD//wEA/v8DAP3/AwD9/wIAAAD//wEA//8BAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wIAAAD//wAAAQD+/wMA/f8CAP//AQD//wAAAQD+/wMA/f8CAP//AAAAAAEA/v8CAP////8DAPz/BAD8/wQA/P8EAP3/AQABAP3/BAD8/wQA/f8BAAAAAAAAAAAAAAD//wIA/v8CAP3/AwD+/wEAAAAAAP//AQAAAAAA//8BAP//AgD+/wEA//8BAAAA//8CAP3/AwD9/wIA//8BAP//AAABAP7/AgD//wAAAAAAAAAAAQD+/wIA/v8DAP3/AwD8/wQA/v8BAAAA//8AAAEA//8BAP//AAAAAAAAAAAAAAAA//8CAP7/AgD+/wIA/f8EAP3/AgD/////AgD+/wIA/v8CAP//AAAAAAAAAQD//wAAAQD+/wMA/f8CAP//AQD+/wIA//8AAAEA//8AAAEA/v8CAP//AAAAAAAAAAABAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAAD//wMA/P8EAPz/AwD//wAAAQD+/wEAAAAAAAEA/v8BAAAA//8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/////wIA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAP//AgD+/wIA/v8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8BAAAAAAD//wIA/v8BAAEA/f8EAPz/AwD//wAAAAAAAP//AgD/////AgD+/wEAAAD//wEAAQD9/wMA/f8DAP7/AgD+/wAAAgD9/wQA/P8DAP7/AQAAAAAAAAAAAP//AgD+/wMA/P8DAP7/AgD//wAAAQD+/wMA/f8CAP//AAABAP//AAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AQABAP3/AwD9/wMA/v8BAAAA//8BAP//AQAAAAAA//8CAP7/AQAAAAAAAQD+/wIA/f8EAPz/BAD8/wQA/f8BAAAAAAAAAAEA/v8CAP7/AgD+/wMA/P8EAP3/AQABAP7/AwD8/wQA/f8CAP7/AQABAP7/AwD8/wMA//8AAAAAAAAAAAAAAAABAP3/BAD8/wQA/f8CAP//AQD//wEA//8BAAAA//8CAP3/AwD9/wMA/f8CAP//AQD+/wMA/P8FAPv/AwD//wAAAQD//wAAAQD+/wMA/f8CAAAA/v8DAP7/AAABAP//AQD//wEA//8AAAIA/f8DAP3/AgD//wEA/v8DAPz/BAD9/wEAAQD//wAAAQD//wEA//8BAP//AQAAAP//AQD//wAAAQD//wAAAQD//wAAAQD+/wMA/v8AAAEA//8BAAAA//8AAAIA/f8EAPz/AgD//wEAAAAAAP//AAAAAAEA//8AAAEA/v8DAPz/BAD9/wIA//8AAAAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wIA/v8BAP//AQAAAAAAAAD//wEAAAAAAAAAAAD//wEAAAD//wEAAAD+/wMA/v8AAAIA/f8DAP7/AQD//wEA//8BAP//AgD9/wIA//8AAAEA//8AAAAAAAABAP7/AwD8/wQA/f8CAP//AAAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AwD9/wMA/P8FAPv/BAD9/wMA/f8DAP7/AAACAPz/BAD+/wAAAQD+/wIA//8BAP7/AgD//wEA//8AAAAAAQD//wAAAQD+/wMA/P8EAP3/AgD+/wIA//8AAAAAAAD//wMA/P8DAP7/AgD+/wEA//8CAP7/AgD9/wMA/v8BAAAA//8CAP3/AwD+/wEAAAD//wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAEA/f8EAP3/AQABAP7/AgD/////AgD/////AwD8/wQA/P8DAP7/AQABAP7/AgD/////AgD//wEA//8BAP//AAABAP7/AwD9/wIA//8AAAAAAQD+/wIA//8AAAEA/////wMA/f8CAAAA/v8CAP//AAABAP//AQD+/wIA//8AAAEA/v8BAAEA//8AAAAAAAABAP7/AwD9/wMA/f8BAAEA//8BAP7/AgD+/wIA/v8DAP3/AgD//wAAAgD9/wMA/v8BAP//AQD//wEAAAD//wAAAQD//wEAAAD+/wIA//8AAAEA//8BAP7/AgD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD9/wQA+/8FAPz/AgAAAP7/AwD+/wEA//8AAAEA//8BAP//AAABAAAA//8BAP//AQD//wIA/f8EAPz/AgD//wIA/f8EAPz/AgABAP3/AwD+/wEA//8CAPz/BQD8/wIAAAD+/wMA/f8DAP3/AwD9/wMA/f8CAP//AQD//wAAAQD+/wMA/f8CAP//AQD//wEA/v8DAP3/AwD9/wIA//8BAP//AAAAAAEA//8BAP7/AgD//wEA//8BAP7/AwD9/wMA/f8CAP7/AwD9/wIA//8AAAEA/v8CAP7/AgD/////AgD+/wEAAAD//wEAAAD//wEA//8AAAEA/v8DAP3/AgD/////AgD//wAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAABAP7/AgD+/wIA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/f8CAP//AAAAAAEA//8AAAEA//8AAAEA/v8CAP//AAAAAAEA/f8EAPz/BAD9/wEAAQD+/wMA/P8FAPr/BgD8/wIA//8BAP//AQD//wAAAgD+/wEA//8BAP//AQD//wAAAQD+/wIA/v8CAP////8DAPv/BgD7/wMA//8AAAAA//8BAAAAAAAAAP7/AwD9/wQA+/8FAPv/BQD8/wIAAAD//wEA//8BAP//AQD//wEA/v8DAP3/AgAAAP7/AgAAAP7/AwD9/wMA/f8DAP3/AwD9/wMA/f8CAP//AQD//wEA/v8CAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8CAAAA/v8DAPz/BAD9/wIA//8AAAEA/v8CAP7/AgD//wAAAQD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AQABAP7/AwD8/wQA/f8DAP3/AgD+/wIA//8BAP7/AgD+/wEAAQD/////AgD+/wEAAgD7/wYA+v8FAP3/AQABAP7/AgD+/wEAAAAAAAAAAAD//wEA//8BAP//AgD9/wIA//8AAAEAAAD//wEA//8BAP//AgD+/wIA/v8BAAAAAAABAP7/AQAAAP//AwD8/wIA//8BAAAA//8AAAEA//8BAP7/AwD9/wMA/f8CAAAA/v8DAPz/BAD+/wAAAQD+/wMA/v8BAP//AQAAAAAAAAAAAP//AwD8/wQA/P8DAP//AAAAAAAA//8CAP3/AwD+/wEAAAD//wEA//8BAP//AgD9/wMA/v8BAP//AgD9/wMA/v8BAAEA/f8DAP7/AgD+/wIA/v8CAP//AAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAP//AwD8/wQA/P8DAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8BAAAAAAAAAP//AQD//wIA/f8CAAAA//8BAP//AQAAAAAA//8BAAAAAAAAAP//AQD//wEAAAD//wIA/f8CAAAA//8DAPz/AwD+/wIA//8AAAAAAAD//wMA/P8EAP3/AQABAP7/AgD//wAAAQD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAQD+/wIA//8AAAEA/v8DAP3/AgD+/wMA/P8FAPr/BQD9/wIA/v8CAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAP//AgD9/wQA/P8DAP7/AgD9/wQA/P8DAP///v8EAPz/AwD+/wAAAgD+/wIA/f8DAP7/AQAAAP//AQAAAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wMA/v8AAAEA//8BAAAA//8BAP//AQD//wIA/f8DAP3/AwD+/wAAAgD8/wYA+f8HAPv/AwD/////AgD+/wIA//8AAAAA//8CAP7/AgD+/wEAAAD//wEA//8BAP//AQD//wAAAQD//wIA/f8DAP3/BAD8/wMA/v8BAAAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAA//8CAP3/BAD8/wMA/f8DAP7/AQAAAP//AQAAAP//AgD+/wEAAAD//wIA/f8DAP7/AQD//wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8AAAIA/f8DAP3/AwD+/wEAAAD//wIA/v8BAAAA//8CAP3/BAD8/wMA/f8DAP7/AgD/////AgD+/wEAAQD9/wQA+/8FAPz/AgAAAP7/BAD7/wQA/v8BAP//AQD//wIA/f8CAP//AQAAAP//AAABAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AQABAP7/AgD+/wIA//8AAAAAAAABAP//AAAAAAAAAAABAP3/BQD6/wYA+v8FAP3/AgD+/wIA/v8CAP7/AgD9/wQA/P8DAP//AAD//wIA/v8BAAEA/v8CAP7/AQAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAAEA/v8DAP3/AgD//wEA//8AAAEA//8BAAAA/v8EAPv/BQD8/wMA/v8CAP7/AQAAAAAAAAABAP3/BAD8/wQA/f8CAP7/AgD+/wIA/////wIA/v8CAP//AAAAAAAAAAABAP7/AwD8/wQA/f8CAP//AAAAAAEA/v8DAPz/BAD+/wAAAAAAAAEAAAD+/wMA/P8EAP3/AgD//wEA/v8CAP7/AwD8/wQA/P8EAP3/AgD+/wEAAAAAAAEA/f8DAP////8CAP3/AwD//wAAAAD//wEAAQD+/wMA+/8GAPv/BAD9/wIA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/f8CAP7/AgD+/wIA/////wIA/f8EAPz/AwD+/wEAAQD+/wEAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAAA//8CAP7/AQAAAAAA//8CAP3/BAD8/wMA/////wIA/f8DAP7/AgD9/wMA/v8BAAAA//8BAAAA//8CAP7/AQAAAP//AgD+/wIA/f8EAPz/AwD+/wEA//8CAP7/AQAAAP//AQAAAP//AgD+/wEA//8BAAAA//8CAP3/AwD+/wAAAgD9/wMA/f8DAP7/AQD//wEA//8CAP3/AwD9/wIAAAD//wEA//8BAP//AgD9/wMA/v8BAAAA//8BAP//AQAAAP7/AwD9/wMA/f8CAP//AQD//wEA/v8DAP7/AQD+/wMA/f8DAP7/AAABAP//AQAAAP7/AwD8/wUA/P8CAP//AAAAAAEA/v8DAP3/AQABAP7/AgD//wAAAQD//wAAAAABAP//AQD//wAAAQD//wEA/v8DAP3/AgAAAP7/AwD9/wMA/v8BAP//AQAAAP//AgD9/wMA/v8BAAAAAAD//wEAAAAAAAAA//8BAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wEA//8AAAIA/f8DAP3/AgAAAP//AQD//wEA//8BAP7/AwD+/wEAAAD+/wMA/v8BAAAAAAD//wIA/f8DAP7/AQAAAAAA//8CAP3/BAD9/wEAAAD//wEAAAAAAAAA//8BAP//AgD+/wIA/v8BAAEA/v8DAPz/AwD//wAAAQD+/wEAAQD9/wUA+v8FAP3/AgD+/wIA/v8CAAAA/v8CAP7/AgD//wAAAAAAAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD9/wMA/////wIA/v8BAAAAAQD+/wMA/P8EAP7/AQD//wAAAgD9/wQA+/8EAP////8CAP7/AQABAP3/BAD8/wQA/P8DAP3/AwD+/wIA/f8DAP7/AQAAAP//AQABAP3/AwD9/wMA/v8CAP7/AAABAAAAAAAAAP//AQAAAAAA//8CAP7/AgD+/wEAAAAAAAAAAAD//wIA/v8BAAEA/v8CAP7/AQAAAAEA/v8BAP//AQAAAP//AQD//wEAAAD//wEA//8BAAAA//8CAP3/AgD//wEAAAD//wEA/v8DAP7/AQAAAP//AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAAAAAAAAAP//AwD9/wIA/v8BAAEA/v8CAP7/AQAAAP//AQD//wIA/f8CAP//AAABAP//AAAAAAAAAAABAP//AAAAAAAAAAABAP7/AgD+/wIA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wEAAAD//wIA/f8DAP7/AgD+/wIA/v8BAAEA/f8EAP3/AQABAP3/AwD//wAAAAAAAP//AgD//wAAAAD//wIA/v8BAAAA//8CAP7/AAABAP//AQAAAP//AAABAAAA//8CAP3/AwD+/wIA/f8DAP7/AQAAAP//AQD//wEAAAD+/wMA/v8BAAAA//8BAAAA//8CAP3/AwD+/wAAAgD9/wMA/f8DAP3/AwD+/wAAAQD//wEA//8AAAAAAQD//wAAAQD//wEA//8AAAEA//8BAAAA//8BAP7/AwD+/wEA//8BAP//AgD9/wIAAAD//wEAAAD+/wMA/f8DAP7/AQAAAP//AQAAAP//AwD7/wYA+v8GAPv/AwD/////AgD//wAAAAAAAP//AwD8/wMA/v8BAAAAAAD//wEA//8BAAAA//8CAP7/AQAAAP//AgD/////AgD9/wMA/v8BAP//AQD//wEA//8BAP//AQD//wEA//8CAP3/AwD+/wEAAAAAAP//AgD+/wIA/v8CAP7/AgD//wAAAAAAAAEA/v8CAP7/AQABAP3/AwD+/wEAAAD//wEA//8AAAIA/P8FAPv/BAD9/wIA//8AAAAAAQD+/wMA/P8DAP7/AwD8/wQA/P8EAP3/AgD//wAAAAABAP//AQD+/wIA/v8DAP3/AgD+/wIA/v8DAPz/BAD9/wEAAAAAAP//AwD8/wMA/f8EAPz/BAD9/wAAAwD7/wYA+/8EAPz/AwD/////AwD8/wQA/f8CAP7/AgD+/wIA/v8BAAEA/f8EAPz/AgABAP3/BAD8/wMA/f8DAP3/AwD+/wAAAQD//wEAAAD//wEAAAAAAP//AgD9/wQA/P8DAP7/AAACAP3/BAD8/wIA//8CAP7/AgD+/wAAAgD+/wIA/f8DAP3/AwD/////AgD9/wMA/v8CAP7/AgD9/wMA/v8BAAEA/f8EAPz/BAD9/wIA/v8CAP//AAABAP7/AgD+/wIA/v8CAP7/AQABAP3/BAD7/wUA/f8BAAAA//8CAP3/BAD8/wQA/f8CAP3/BAD8/wUA+/8EAPz/AwD//wAAAAABAP7/AgD//wAAAAABAP3/BQD7/wMA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wEA//8CAP7/AgD9/wMA/f8EAPz/BAD7/wYA+v8GAPv/AgABAP7/AgD/////AgD+/wIA/v8BAAAA//8CAP7/AQAAAAAA//8DAPz/BAD8/wMA//8AAAAA//8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AQD//wEA//8BAP//AQD//wEA//8BAAAA/v8EAPv/BQD8/wIA//8BAP//AgD9/wMA/f8DAP7/AQAAAP//AQD//wEA//8BAP7/AwD9/wIA//8AAAAAAAAAAAEA/v8CAP3/BAD8/wQA+/8FAP3/AQD//wEA//8CAP7/AgD9/wMA/v8BAAEA/v8CAP7/AQAAAAEA/v8CAP7/AQAAAAAAAAD//wMA/P8DAP//AAAAAAEA/f8DAP////8CAP7/AAACAP3/BAD7/wUA/P8DAP7/AQD//wIA/v8CAP3/AwD+/wEAAAAAAP//AQD//wEA//8CAPz/BAD9/wIA//8AAAAAAAAAAAEA/v8CAP7/AwD8/wQA/P8EAP3/AQAAAAAAAAAAAAAAAAAAAAEA/v8DAP3/AQABAP7/AwD8/wMA/v8CAP7/AQD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wIA/v8CAP7/AgD//wEA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/f8DAP7/AQD//wEA//8BAP//AQD//wEAAAD//wEAAAD//wIA/v8AAAIA/v8BAAEA/f8EAPz/BAD9/wIA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8BAAAAAAD//wIA/v8BAAAA//8CAP////8CAP3/BAD8/wMA/v8CAP3/BAD7/wUA/f8BAAAA//8BAAAAAAD//wIA/f8DAP7/AQD//wEA//8BAP//AAABAP//AQD//wAAAQD+/wMA/P8EAP3/AgD+/wEAAQD+/wMA+/8GAPv/BAD8/wQA/f8CAP////8DAP3/AQABAP3/BQD6/wYA+v8FAP3/AQABAP7/AgD+/wEAAAAAAAEA/v8BAAAAAAABAP7/AgD+/wIA/////wMA/f8CAP//AQD+/wMA/f8CAP//AAAAAAEA/v8CAP//AAABAP7/AgAAAP7/AwD9/wEAAgD8/wQA/f8CAP//AQD+/wIA//8BAP7/AgD+/wIA/v8BAAAAAAD//wIA/f8EAPz/AwD+/wEAAAD//wEAAAD//wEA//8BAP//AQD+/wMA/f8CAP//AAABAP//AQD+/wMA/f8DAP7/AAABAAAA//8CAP3/AgAAAAAAAAD//wIA/f8DAP7/AQAAAAAA/v8EAPv/BAD+/wEA//8BAP//AQD//wEA/v8EAPv/BAD9/wIA//8BAP//AQD//wAAAQD//wEAAAD+/wMA/f8DAP3/AwD9/wMA/f8CAP//AAABAP//AAABAP7/AgD//wEA//8BAP//AAABAP//AQD//wAAAQD+/wMA/f8CAP//AAABAP//AAAAAAEA//8BAP7/AQABAP//AAABAP7/AgD//wAAAAAAAAAAAAAAAP//AQAAAP//AQD//wEA//8CAPz/BQD8/wMA/v8BAP//AQAAAP//AgD+/wEAAAAAAP//AgD+/wIA/////wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAEA/v8BAAAAAAABAP3/BAD8/wMA/v8BAAAA//8BAP//AQAAAP//AAABAAAA//8BAP7/AwD+/wEA/v8CAP//AAABAP7/AgD//wAAAAABAP7/AwD9/wIA//8BAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wMA/f8CAP//AAACAPz/BQD8/wIAAAD//wEAAAD//wEA//8BAP//AQD+/wIA/v8DAP3/AgD//wAAAgD9/wMA/f8DAP////8BAAAA//8BAAAA//8BAP//AAABAP//AAAAAAAAAAAAAAAAAAD//wIA/f8FAPn/CAD4/wYA/f8AAAIA/v8BAAAA/v8DAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wIA/v8CAP3/AwD+/wEAAAD//wAAAQAAAP//AQD+/wMA/v8BAAAA//8BAAAA//8CAP7/AQAAAAAAAAAAAAAA//8CAP3/BAD8/wQA+/8FAPz/AwD/////AQAAAP//AQAAAP//AQD//wAAAQD+/wIA/v8CAP7/AQAAAP//AQAAAP//AgD9/wMA/v8BAAAA//8CAP7/AQD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AgD//wEAAAD//wEA//8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/////wIA/f8EAP3/AgD/////AgD+/wIA//8AAAEA/v8CAP7/AgAAAP7/AwD8/wQA/f8CAAAA/v8DAPz/BQD8/wMA/v8AAAEAAAD//wEA//8AAAEA//8AAAEA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAAAAAD//wMA+/8FAPz/AgAAAP//AgD+/wEA//8BAAAA//8CAP7/AQD//wEAAAAAAP//AgD9/wMA/v8BAAAA//8BAP//AgD+/wEAAAD//wIA/v8CAP7/AQABAP7/AgD+/wIA/v8CAP////8DAPz/AwD/////AwD8/wMA/////wMA/f8BAAEA/f8FAPv/BAD9/wIA//8AAAEA/v8EAPv/BAD+/wAAAQD//wEA/v8DAP3/AwD9/wIA//8CAP3/AwD9/wMA/v8BAP//AQD//wEA//8BAP//AQAAAP//AQD//wEAAAAAAAAAAAD//wIA/v8CAP//AAAAAAAAAAABAP7/AQAAAAAAAQD+/wEA//8CAP7/AgD+/wIA/f8DAP7/AgD/////AQD//wMA/P8EAPz/AwD+/wEAAQD+/wEAAAD//wIA/v8CAP7/AgD9/wMA/v8CAP3/AwD+/wEAAAAAAP//AgD//wAAAQD+/wEAAQD+/wIA/v8BAAAAAAAAAAAAAAD//wMA/P8EAP3/AQAAAAAA//8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AQD//wIA/v8BAAAA//8CAP7/AgD/////AgD+/wEAAQD9/wMA/v8BAP//AQD//wIA/f8DAP3/AwD9/wMA/v8BAAAA/v8DAP7/AQAAAP//AQAAAP7/AwD+/wEAAAD+/wIAAAD//wEA//8AAAEAAAD//wEA//8BAP//AgD9/wMA/v8BAAAA//8BAAAAAAAAAP//AgD+/wIA//8AAAEA/v8CAP//AQD//wAAAAAAAAEA/v8CAP//AAABAP//AAABAP//AQD//wAAAAABAP7/AgD9/wQA/f8BAAAA//8BAAAA//8CAP7/AAACAP3/AwD+/wEAAAD//wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AAABAP//AAABAP7/AgD//wAAAAAAAAEA/v8CAP7/AgD//wEA/v8CAP7/AgD//wAAAAD//wIA/v8CAP7/AAADAPv/BgD6/wQA/v8BAAAAAAD//wEA//8CAP////8CAP3/BAD8/wQA/P8DAP////8DAPz/AwD+/wIA/v8CAP3/AwD/////AQD//wEAAAD//wEAAAD//wIA/v8BAAAAAAAAAAAAAQD+/wIA/////wMA/f8CAP//AAAAAAEA/f8FAPr/BgD7/wMA//8AAAAAAQD//wAAAQD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAAA//8BAAAA//8CAP3/AwD9/wMA/v8AAAEA//8BAP//AAABAP//AQD//wEA//8BAP//AAACAP3/AwD+////BAD7/wUA/f8BAAAA//8BAAAAAAAAAAAAAAD//wEA//8BAAAAAAD//wAAAQD//wEAAAD+/wMA/v8BAP//AQD//wEAAAD+/wMA/v8BAAAA//8BAAAAAAD//wIA/v8BAAAA/v8EAPv/BgD6/wUA/P8DAP7/AQAAAP//AgD9/wMA/f8EAPz/AwD+/wEAAQD+/wEAAAD//wIA/v8CAP7/AAACAP3/BAD8/wMA/v8BAAAAAAD//wIA/v8BAAAA//8BAAAAAAD//wEA//8BAAAA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQAAAP//AQD+/wMA/v8AAAEA//8AAAIA/f8DAP7/AQAAAP//AQAAAP//AwD7/wQA/v8BAAEA/f8DAP3/AwD///7/AwD9/wMA/v8AAAEA/v8DAP3/AgD//wAAAAABAP//AQD+/wMA/v8BAAAA/v8EAP3/AQABAP7/AgD//wAAAQD//wAAAQD+/wMA/f8DAPz/BQD7/wUA/P8CAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wMA/P8FAPv/BQD7/wUA+/8EAP3/AgD//wEA//8AAAEA//8BAP//AQD//wEA//8BAP//AAAAAAAAAAABAP7/AQAAAAAA//8CAP3/AwD+/wEAAAD//wEAAAD//wMA/P8DAP////8CAP7/AgD//wAAAAAAAP//AwD9/wIA/////wIA/v8CAP7/AgD+/wEAAAD//wEAAQD9/wMA/f8DAP7/AQD//wEA//8BAAAA/v8EAPv/BAD+/wEAAAD//wEAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8CAP3/BAD8/wMA/////wIA/f8EAP3/AQD//wEA//8BAP//AQD//wAAAAABAP7/AwD9/wEAAgD8/wUA+/8EAP7/AQAAAP//AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAABAP7/AgD+/wIA//8AAAEA//8BAP7/AgD//wAAAQD+/wIA/////wIA/v8DAP3/AgD//wAAAQD//wEA//8BAP7/AwD9/wMA/f8BAAEA//8BAP//AAAAAAIA/f8DAPz/BAD9/wMA/f8CAP7/AgD//wAAAQD//wAAAQD//wEA//8BAP//AgD+/wAAAgD9/wMA/v8BAAAA//8BAP//AQAAAP//AQAAAP//AgD+/wAAAgD9/wMA/v8BAP//AAACAP3/AwD9/wIA//8CAP3/AgD//wAAAQD//wEA/v8CAP//AAABAP//AAABAP//AAABAP//AAABAP//AQD//wEA/v8DAP3/AwD9/wMA/f8CAP//AAAAAAEA//8AAAAAAAAAAAEA/v8CAP7/AQAAAAAAAAD//wEAAAAAAAAAAAD//wIA/v8CAP7/AQAAAP//AgD+/wAAAQD//wEA//8BAP7/AgD+/wMA/f8DAPz/AwD//wEA//8AAAAAAAABAP7/AgD+/wIA//8AAAEA/v8CAP7/AgD//wAAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAD//wIA/f8EAPz/AwD9/wMA/v8CAP7/AQD//wIA//8AAAEA/f8FAPv/BAD9/wIA//8BAP7/AwD9/wIA//8AAAEA//8AAAAAAAABAP7/AwD8/wMAAAD+/wMA/f8CAP//AQD+/wMA/f8CAP//AAABAP//AAABAP//AAABAP7/AwD9/wMA/f8DAP3/AgAAAP//AQD//wAAAQD//wEA//8BAP//AQD//wIA/f8DAP3/AwD9/wMA/f8CAP//AQD//wAAAQD+/wMA/f8CAP//AQD+/wMA/f8DAP3/AwD+/wEAAAD+/wMA/v8BAAAA//8BAAAA/v8EAPz/AgABAP3/AwD+/wEAAAAAAP//AgD+/wEAAAD//wIA/v8BAAAA//8CAP7/AQD//wEA//8CAP3/AgD//wEAAAD//wAAAQD//wIA/f8DAP3/AgD//wEA/v8DAP3/AgD//wAAAQD//wEA/v8CAP//AAABAP//AQD//wEA//8BAAAAAAAAAAAAAAD//wIA/v8CAP7/AQD//wIA/v8BAP//AAABAAAA//8BAP7/AwD9/wQA+/8FAPv/BQD8/wIAAAD//wIA/v8BAAAA//8BAAAAAAAAAAAA//8BAAAA//8CAP3/AwD+/wEA//8CAP3/AwD/////AgD/////AgD+/wEAAQD+/wEAAAAAAP//AgD+/wIA/////wEAAQD+/wMA/P8DAP//AAABAP7/AgD//wAAAQD+/wMA/f8CAP//AQD+/wQA+v8GAPv/AwD//wAAAAAAAAAA//8CAP7/AgD//wAAAAAAAAEA/v8DAPz/BQD7/wQA/f8CAP//AAABAP7/AwD9/wEAAQD//wAAAQD+/wIA//8BAP7/AwD8/wQA/f8CAP//AAABAP7/AwD9/wEAAQD+/wMA/f8CAP7/AgD+/wMA/P8DAP7/AgD+/wIA/f8DAP7/AQD//wEA//8BAP7/AgD//wEA/v8CAP7/AwD+/wAAAQD//wEAAAD+/wMA/f8DAP7/AAACAP3/AwD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP3/BAD8/wMA/////wIA/v8BAAAAAAABAP7/AQAAAP//AgD+/wEAAAD//wEA//8CAP7/AgD+/wEAAQD+/wIA/v8CAP//AAAAAP//AQABAP3/BAD8/wMA/f8EAPz/BAD8/wMA/v8CAP7/AQAAAP//AgD+/wIA/v8CAP7/AgD//wAAAAAAAAAAAQD//wAA//8CAP7/AwD8/wQA/P8DAP7/AQAAAAAAAAD//wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AQAAAP//AQD//wEA//8BAP//AAABAP//AAAAAAEA/v8CAP//AAABAP//AAAAAAEA//8AAAEA//8AAAEA/v8CAP//AAAAAAAAAAABAP3/BAD7/wYA+/8DAP7/AQAAAAAA//8CAP3/AwD9/wMA/f8DAP3/AwD9/wIAAAD//wEAAAD+/wQA+/8FAPz/AgD//wIA/f8EAPv/BAD+/wEAAAD//wEA//8BAP//AQD//wEA//8AAAIA/f8DAP7/AQABAP7/AgD+/wIA//8AAAEA//8BAP7/AgD//wAAAgD9/wMA/v8AAAIA/f8DAP//AAAAAP//AQAAAAAAAAD//wEAAAD//wIA/v8AAAIA/v8BAAAA//8CAP7/AgD+/wIA/v8CAP7/AgD//wAAAAAAAAAAAQD+/wIA//8AAAEA//8AAAEA/v8CAP//AQD+/wIA/v8DAP3/AwD8/wQA/v8BAAAA//8BAP//AQAAAAAAAAAAAAAAAAAAAP//AwD8/wQA/P8CAAEA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AQAAAAAA//8DAPv/BQD9/wEAAAD//wEA//8CAP3/AwD9/wMA/v8BAP//AQAAAP//AgD9/wMA/v8AAAIA/f8EAPv/BAD9/wMA/v8BAP//AAABAP//AQD//wEA//8AAAEA//8BAP//AAABAAAA//8BAP7/AwD+/wEA//8BAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAAAA/v8DAP3/AwD9/wIA/v8CAP7/AwD9/wEAAQD9/wUA+/8DAP////8DAPz/BAD8/wMA//8AAAAAAQD+/wMA/f8DAP3/AwD9/wMA/////wIA/v8BAAAAAAD//wIA/v8AAAEA/v8DAP3/AgD+/wIA//8BAP7/AgD+/wIAAAD//wAAAQD+/wMA/v8AAAIA/P8FAPz/AgAAAP7/AwD9/wIAAAD+/wMA/f8CAP//AQD//wEA/v8DAP3/AwD+/wAAAQD//wAAAQD//wAAAQD+/wMA/f8DAP3/AQABAP//AQD+/wIA/f8EAP3/AQAAAP//AgD+/wIA/v8BAAAA//8BAAAA//8BAP//AQD//wIA/f8CAAAAAAD//wEA//8BAAAA/v8CAP//AQD//wEA/v8CAP//AQAAAP//AAABAP//AgD+/wEAAAAAAAAAAAAAAAEA/v8DAPz/AwD//wAAAQD+/wEAAAAAAAAAAAAAAP//AgD+/wEAAQD+/wEAAAD//wIA//8AAP//AgD+/wIA//8AAAAAAAABAP7/AgD/////AwD8/wMA//8AAAAAAAD//wIA/v8BAAAA//8BAP//AgD9/wQA+/8FAPz/AwD/////AgD+/wEAAAD//wEAAQD+/wIA/v8AAAIA/v8CAP////8BAAAAAAABAP////8CAP7/AgD+/wEA//8CAP3/AwD9/wMA/f8DAP3/AwD+/wAAAQD//wEA//8BAP//AQD//wEA/v8DAP3/AwD9/wIA/v8DAP3/AwD8/wQA/f8CAP//AAABAP7/AgD+/wIA//8BAP7/AgD+/wIAAAD//wAAAAAAAAEA//8AAAAAAAAAAAAAAQD9/wQA/P8EAP3/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAP//AgD9/wQA/f8CAP7/AgD//wEA/v8CAP//AQD//wAAAAABAP//AQD//wEAAAD//wEAAAAAAP//AgD9/wQA/P8CAAAA//8BAP//AAABAP7/AwD9/wIA//8AAAEA//8BAP//AQD//wIA/f8DAP3/AwD+/wIA/f8EAPv/BQD8/wQA/P8DAP7/AQAAAP//AQAAAP//AgD9/wMA/v8CAP3/BAD8/wMA/v8BAP//AgD9/wIAAAD+/wQA+v8GAPv/BAD+/wAAAQD+/wIAAAD+/wMA/f8CAAAA/v8CAP//AAABAP7/AgD//wAAAAAAAAEA//8BAP7/AwD9/wIA//8BAP7/AwD8/wQA/f8CAP//AAAAAAEA//8AAAEA/v8DAP7/AAABAP//AQD//wIA/f8DAP7/AQAAAAAA//8BAAAA//8CAP3/AgD//wEA//8BAP7/AgAAAP7/AwD9/wMA/f8DAP3/AwD+/wEA//8BAP//AgD+/wEA//8BAAAA//8CAP3/AwD+/wEA//8BAP//AgD+/wEA//8BAAAAAAAAAP//AgD+/wEAAAAAAAAAAAAAAAAA//8CAP7/AgD//wAAAQD+/wIA/v8DAP7/AAAAAAAAAAABAP7/AgD+/wIA//8AAAEA/v8CAP7/AwD9/wIA/v8CAP//AAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AQAAAP//AgD+/wEAAAAAAAAAAAAAAAAAAAAAAP//AgD//wAAAAD//wEAAQD+/wEAAAD//wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wMA/P8EAP3/AwD9/wIA//8AAAEA/v8CAP//AQD//wAAAQD//wIA/v8AAAEA//8CAP3/AwD8/wUA/P8CAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQAAAP//AQD//wEAAAD//wIA/f8DAP3/AwD+/wIA/v8AAAEA//8CAP7/AAABAP//AAACAPz/BAD9/wIA//8AAAEA/v8CAP7/AgD//wAAAAD//wIA/v8CAP7/AgD//wAAAQD+/wIAAAD+/wMA/f8CAP7/AgD+/wMA/P8DAP7/AgD+/wIA/v8DAPz/BAD8/wQA/f8CAP7/AgD+/wIA/f8DAP7/AQABAP3/BAD7/wUA/P8DAP7/AgD9/wMA/f8DAP7/AQD//wIA/f8DAP7/AQAAAP//AQD//wIA/f8DAP7/AQAAAP//AgD+/wIA/f8EAPz/BAD9/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8DAPz/BAD9/wEAAAABAP7/AwD9/wIA/v8CAP7/AgD+/wIA/v8BAP//AgD+/wIA/v8BAAAAAAAAAAAAAQD//wEA/v8DAPz/BQD8/wIAAAD+/wIA//8AAAEA//8BAP//AQD//wEA//8CAP7/AAACAPz/BQD8/wIA//8BAP//AgD9/wMA/f8DAP7/AQD//wIA/f8DAP3/AwD+/wEA//8BAP//AQD//wEA//8AAAEA/v8DAP3/AwD9/wIA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8CAP3/AwD+/wEAAAD//wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAAAA//8BAP//AQAAAP//AQD//wEAAAD//wIA/f8DAP7/AQAAAAAA//8BAAAA//8CAP7/AQAAAP//AgD+/wEA//8BAAAAAAD//wEAAAD//wEAAAD//wMA/P8DAP7/AQAAAAAAAAAAAP//AgD+/wEA//8CAP3/BAD8/wIAAAD//wEAAAD//wEA//8BAP//AgD9/wMA/f8DAP3/AwD9/wIA//8AAAEA/v8CAP////8CAP7/AwD8/wQA+/8FAP3/AQABAP3/BAD8/wQA/P8EAPz/BAD+/wAAAAAAAAAAAQAAAP7/AgD//wAAAgD9/wMA/v8AAAEAAAD//wEA//8BAP//AQD+/wMA/f8CAP//AQD//wEA/v8DAP3/AwD9/wIA/v8CAP//AQD+/wIA/v8DAP3/AgD//wEA//8BAP7/AwD+/wAAAQD+/wIAAAD//wAAAAAAAAEA//8AAAAAAQD+/wMA/P8EAP3/AQAAAAEA/v8CAP7/AQABAP3/AwD+/wEAAQD8/wUA+/8FAPz/AwD9/wMA/f8EAPz/AgAAAP//AgD+/wEA//8CAP3/AwD/////AgD+/wEAAAAAAP//AgD+/wIA/v8BAAAA//8CAP7/AQABAP3/BAD8/wQA/f8BAAEA/v8DAP3/AgD//wAAAQD//wAAAAABAP//AQD+/wIA//8BAP//AAABAAAA//8BAP7/AgAAAP//AQD//wAAAAABAP7/AwD8/wMA/////wMA/P8DAP7/AQAAAAAA//8CAP3/BAD8/wMA/f8DAP7/AQAAAP//AQAAAP//AQD//wIA/v8CAP3/AwD+/wEAAAD//wIA/v8BAP//AgD9/wQA/P8DAP7/AQAAAAAA//8CAP7/AQABAP7/AQAAAAAAAAABAP3/AwD+/wMA/P8EAPz/AwD//wAAAQD+/wIA//8AAAEA//8AAAEA//8BAP//AAAAAAEA/v8CAP7/AQAAAP//AQD//wEA//8BAP//AQAAAP7/BAD8/wMA/v8BAAAAAAD//wIA/v8BAP//AQAAAP//AQD//wEAAAD//wEA//8AAAIA/v8BAP//AAABAAAA/v8DAP3/AgD//wAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAP//AwD9/wEAAAD//wIA/v8CAP3/BAD8/wQA/P8EAP3/AQABAP3/BAD8/wMA/////wIA/f8DAP//AAAAAAAAAAAAAAAAAQD+/wIA/v8DAPz/BAD9/wEAAQD+/wIA/v8BAAAA//8CAP3/AwD9/wMA/f8DAP3/AgD//wEA//8BAP//AAACAP3/AgAAAP7/AwD+/wAAAgD9/wIAAAD//wEA//8BAP//AAABAP7/AgD+/wIA//8BAP7/AgD//wIA/f8DAP3/AwD//wAA//8BAP//AgD+/wIA/f8DAP7/AgD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8CAP7/AQAAAP//AwD8/wMA/////wMA/P8EAP3/AgD//wAAAQD+/wMA/f8CAP//AQD//wEA//8AAAIA/f8DAP3/AwD9/wMA/f8CAP//AQD//wEA//8AAAEA//8BAAAA//8CAP7/AAABAP//AgD///7/AwD+/wEAAAD//wIA/v8BAAAAAAAAAAAA//8CAP7/AQAAAAAA//8CAP3/AwD9/wMA/v8AAAIA/P8FAPz/AwD+/wEA//8BAP//AgD9/wMA/v8BAAAA//8CAP7/AQAAAP//AwD8/wMA/v8BAAAAAAAAAAAAAAD//wIA/f8DAP7/AQD//wEA/v8EAPv/BQD7/wUA/f8BAAAA//8CAP7/AQAAAP//AgD+/wEA//8BAAAAAAAAAP//AgD+/wIA/v8CAP////8CAP7/AgD//wAA//8CAP7/AgD//wAA//8CAP7/AgD+/wEAAAD//wIA/f8DAP3/AwD9/wMA/f8CAP//AQD//wEA//8BAP//AQD//wAAAgD8/wUA+/8EAP7/AAABAP//AQD//wEA/v8DAP3/AgAAAP7/AwD9/wMA/v8AAAEA//8BAP//AQD//wAAAQD//wEA//8AAAEAAAD//wEA/v8DAP7/AQD//wEA//8CAP3/AwD+/wEA//8BAP//AQAAAP7/AwD+/wAAAQD//wAAAgD9/wIA//8BAP//AQAAAP//AgD9/wMA/v8BAAAA//8BAP//AgD+/wIA/v8BAAEA/f8EAP3/AQABAP7/AgD//wAAAAABAP//AAABAP7/AwD8/wQA/f8CAP7/AgD+/wMA/f8CAP//AAABAP//AQD//wAAAAABAP//AQD+/wIA/v8CAP//AQD/////AwD8/wQA/f8CAAAA/v8DAP3/AgAAAP7/AwD9/wIA//8AAAEA/v8CAP//AAAAAAEA/v8DAP3/AgD//wEA//8BAP//AQD//wEA//8BAP//AAACAPz/BQD8/wIAAAD+/wMA/v8BAP//AQD//wEAAAD//wEAAAD+/wQA+/8EAP7/AAABAP////8CAP7/AgD+/wIA/f8DAP3/BAD7/wUA/P8CAAAA//8BAAAA//8AAAIA/f8EAPv/BAD+/wEAAAD+/wMA/f8CAP//AQD//wAAAAAAAAEA//8AAAEA//8BAP//AAACAP3/AwD9/wIAAAD//wEA//8AAAIA/f8DAP3/AgAAAP//AQAAAP7/BAD7/wQA/f8DAP7/AAABAP7/AwD9/wMA/f8CAP//AAABAP//AAABAP//AAABAP//AQD//wEA//8CAP7/AQD//wEA//8BAAAA/v8DAPz/BQD7/wQA/f8CAP//AAABAP7/AwD9/wIAAAD//wEAAAD//wIA/v8CAP7/AQAAAAAAAAAAAP//AQAAAAAA//8BAP//AgD9/wMA/P8GAPr/BAD+/wAAAgD+/wAAAQD//wEAAAD+/wMA/f8CAAAA//8BAP//AAABAP//AQD//wEA//8BAP7/AwD9/wMA/v8AAAEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wIA/f8DAP7/AQAAAAAAAAAAAAAAAAABAP//AAAAAAEA//8BAP//AAABAP//AAACAP3/AwD9/wIA//8BAP//AQD+/wMA/f8CAAAA/v8DAP3/AgAAAP//AQD+/wMA/v8BAP//AQAAAP//AQD//wEA//8BAP//AQD//wAAAQD//wEA//8BAP//AQAAAP7/AwD9/wIA//8BAP7/AgD+/wIA//8AAAAA//8CAP//AAABAP7/AQABAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD9/wQA/f8CAAAA/v8CAP//AAABAP//AAAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AwD8/wQA/f8DAP7/AAAAAAAAAgD9/wIA/v8CAP//AAAAAAAAAAAAAAAAAAABAP7/AgD//wAAAAAAAAAAAAABAP3/AwD/////AgD9/wMA/v8BAAAA/v8DAP3/AgAAAP//AQD//wIA/f8EAPz/AwD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP//AAABAP7/AwD+/wAAAgD8/wUA/P8CAAAA//8BAP//AQAAAP//AQD//wEAAAD//wEAAAD//wEA//8BAAAA//8CAP7/AQAAAP//AwD9/wIA/v8BAAEA/v8DAP3/AgD+/wIA//8BAP//AAABAP//AAABAP7/AwD+/wAAAQD+/wMA/v8AAAEA//8BAP//AQD//wEA//8AAAEA//8BAP//AAABAP//AQAAAP7/AwD9/wIAAAD//wAAAQD+/wMA/v8BAP//AQD//wIA/v8BAP//AQD//wEA//8BAP//AQD+/wMA/f8DAP3/AwD8/wQA/f8CAAAA//8AAAEA//8BAP//AgD9/wMA/f8CAAAAAAD+/wIA/v8DAP3/AgD+/wEAAQD+/wIA/////wMA/f8CAP//AAABAP//AQD+/wMA/f8CAAAA/v8DAP3/AgAAAP//AQD//wEA//8BAP//AQD//wIA/f8DAP3/AwD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AgD+/wEAAAD//wIA/f8EAPz/AwD9/wIAAAD//wEA//8AAAEA/v8CAAAA/f8FAPr/BQD+////AgD+/wIA/v8CAP7/AQABAP7/AgD/////AgD//wAAAQD+/wIA/v8DAP3/AwD9/wEAAQD+/wMA/P8FAPr/BQD9/wEAAQD+/wIA/v8CAP7/AgD+/wIA/v8BAAEA/v8CAP7/AgD+/wIA/////wMA/P8DAP7/AQAAAAAA//8BAP//AgD9/wMA/f8EAPz/AwD+/wEAAAAAAP//AQAAAP7/AwD9/wIA//8BAP7/AwD9/wIA//8AAAEA//8BAP7/AgD//wAAAQD+/wMA/f8CAP//AAABAP//AQD//wEA/v8DAP3/AwD+/wEA//8BAP//AQAAAP//AAACAPz/BQD7/wQA/f8DAPz/BQD7/wQA/v8AAAIA/f8CAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAA//8CAP7/AgD9/wMA/f8DAP3/AwD9/wMA/f8CAP//AQD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8AAAAAAAABAP//AAAAAAAAAQD+/wIA/v8CAP////8CAP3/BAD8/wMA/v8CAP3/AwD9/wMA/v8BAP7/AwD9/wMA/f8CAAAAAAD//wEA//8BAAAA/v8DAP7/AQD//wAAAQD//wEA//8AAAEA/v8CAP////8CAP////8CAP7/AQAAAAAA//8BAAAA//8BAAAA/v8DAP3/AwD+/wEA//8BAAAA//8BAP//AgD9/wIAAAD//wIA/v8AAAIA/v8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AAACAP7/AgD+/wEA//8CAP3/AwD+/wEA//8CAP3/AwD+/wAAAgD+/wEAAAD//wIA/v8CAP7/AgD+/wIA/////wIA/v8BAAAA//8BAAAA//8BAP7/BAD7/wUA+/8EAP7/AQAAAP7/AwD9/wMA/f8DAP7/AAACAP3/AwD+/wEAAAAAAAAA//8BAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA//8AAAEA//8AAAEA//8BAP//AQD//wIA/f8EAPz/AwD+/wEAAAABAP7/AQAAAP//AgD+/wIA/f8EAPv/BQD8/wMA/v8CAP3/AwD+/wEAAAD//wEA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8CAP3/AwD9/wIA//8AAAIA/f8CAP7/AgD//wEA//8AAAEA//8BAP//AQD//wIA/f8DAP7/AAACAP3/AwD+/wEA//8BAAAA//8CAP3/AwD+/wEA//8BAP//AgD+/wEA//8BAAAAAAAAAP//AQAAAP//AQD//wAAAQD//wAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAABAP7/AwD8/wQA/f8CAP//AQD+/wMA/f8DAP3/AgD//wAAAQD+/wIA//8AAAAAAAAAAAAAAQD//wAAAAAAAAAAAQD+/wIA/v8CAP7/AgD+/wIA//8AAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP7/AgD9/wQA+/8FAPz/AwD+/wEA//8BAAAA//8CAP3/AwD+/wIA/v8BAAEA/v8CAP//AAACAPz/BAD9/wMA/f8DAPz/BAD9/wIA//8AAAAAAAAAAAEA/v8CAP////8DAPz/BAD9/wIA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wEAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAEA/v8CAP//AAACAPz/BQD7/wQA/f8CAP7/AwD9/wIA/v8CAP7/AwD9/wIA/v8BAAEA//8BAP7/AgD+/wMA/f8DAP3/AgD+/wMA/f8DAP3/AQABAP7/AgD//wAAAQD+/wIA/v8DAP3/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/f8DAP3/AgAAAP7/AwD9/wMA/f8DAPz/BAD9/wIA//8AAAAAAAAAAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AQAAAAAAAAABAP7/AgD//wAAAQD//wEA//8AAAEA//8BAP//AQD//wAAAAAAAAEA//8BAP7/AgD+/wIA//8BAP//AAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAAEA/v8CAP//AAABAP7/AgD//wEA//8BAP7/AgD//wEA/////wIA/v8DAP3/AgD+/wIA//8AAAEA/v8CAP//AAABAP//AAABAP7/AwD+/wEA//8BAP//AQAAAP//AQD//wEA//8CAP3/AwD+/wEA//8CAP3/BAD7/wUA/P8DAP7/AQD//wIA/f8DAP3/AwD+/wAAAQD+/wIAAAD+/wMA/f8CAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AAABAP7/AwD9/wMA/v///wMA/f8DAP7/AQD//wEA//8BAP//AQD+/wIA/v8CAP//AAAAAP//AgD//wAAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAAABAP//AAAAAAEA//8CAP3/AwD9/wMA/f8DAP7/AQD//wAAAQD//wEA//8AAAAAAQD//wAAAAABAP7/BAD7/wQA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wMA/f8CAP//AAAAAAEA/v8DAP3/AgD+/wIA//8AAAIA/P8EAP3/AgD//wAAAQD9/wUA+/8EAP3/AgD+/wMA/f8DAP3/AgD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAAAAD//wEA//8BAAEA/f8EAPz/AwD+/wIA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/v8BAAAAAQD9/wQA/P8EAP3/AQABAP3/BAD8/wMA/v8BAAAA//8CAP7/AQAAAP//AgD//wAA//8CAP7/AwD9/wEAAQD+/wMA/f8BAAEA/v8DAP3/AgD+/wIA//8BAP7/AwD8/wUA+/8DAP//AQAAAP7/AwD8/wQA/v8AAAEA/v8DAP3/AgD//wAAAQD//wAAAAABAP//AAAAAAAAAQD//wAAAAAAAAIA/f8CAP//AAACAP3/AwD9/wMA/v8BAP//AAACAP3/BAD7/wQA/v8AAAEA//8BAAAA/v8CAP//AQAAAP//AQD//wEAAAD+/wMA/v8BAP//AAABAAAA//8BAP//AQAAAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8CAP3/AwD+/wEAAAD//wIA/v8BAP//AgD+/wMA/P8DAP7/AgD//wEA/v8CAP//AQD//wAAAQD//wEA//8AAAEA/v8DAP3/AQAAAAEA//8BAP////8DAP7/AQAAAP7/AwD9/wMA/f8DAP3/AwD+/wAAAQAAAP//AgD9/wMA/v8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQAAAP//AQAAAP//AgD+/wIA//8AAAAAAAAAAAEA/v8CAP//AAAAAAAAAAABAP7/AwD8/wQA/v8AAAAAAAAAAAEA/////wEAAAD//wIA/v8BAAAA/v8EAPv/BQD8/wIAAAD+/wMA/f8DAP3/AgD+/wMA/f8CAP7/AgD//wAAAAAAAAAAAQD/////AgD+/wIAAAD9/wQA/P8DAAAA/f8EAP3/AQABAP7/AgD+/wIA//8BAP7/AwD8/wUA+/8EAP3/AgD//wEA/v8CAP7/AgD//wAAAAAAAAEA/v8CAP7/AwD9/wIA//8AAAIA/f8CAP7/AwD9/wMA/f8BAAEA/v8CAP//AAABAP7/AgD//wEA//8BAP7/AgAAAP7/BAD7/wQA/v8BAP//AQD//wIA/f8DAP3/AwD+/wEA//8CAP3/AwD+/wEAAAD//wEA//8BAAAAAAD//wIA/f8DAP7/AQABAP3/AwD9/wMA/f8DAP7/AQAAAP//AQD//wEA//8CAP7/AQD//wEA//8DAPv/BQD8/wMA///+/wQA/P8EAP3/AgD+/wIA//8AAAIA/f8BAAAAAQD//wIA+/8GAPz/AgAAAP7/AwD9/wMA/f8DAP7/AAACAP3/BAD7/wUA/P8DAP7/AgD9/wQA/P8DAP////8CAP7/AgD+/wEA//8BAAEA/v8BAAAA//8CAP7/AQAAAAAAAAAAAP//AQD//wEAAQD8/wUA+/8EAP7/AQD//wIA/f8DAP7/AQABAP3/AwD+/wIA/v8BAP//AgD/////AgD9/wMA/////wIA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP3/AwD+/wEAAAD//wEAAAAAAAAA//8CAP7/AgD+/wEAAAAAAP//AgD+/wEAAQD9/wQA/f8CAP//AAAAAAAAAQD//wEA/v8CAP//AQD+/wMA/P8FAPv/AwD+/wMA/P8EAPz/BAD9/wIA/f8EAPz/BAD9/wAAAgD+/wIA/////wEAAQD+/wIA/v8BAAEA/f8DAP7/AgD/////AQAAAAAAAQD+/wEAAAAAAAEA/v8BAAAAAAABAP//AAAAAAEA/v8CAP//AAABAP7/AgD+/wIA//8AAAAAAAD//wIA/v8BAAAA//8CAP3/AwD+/wEAAAD//wIA/f8DAP7/AAACAP3/AgAAAP//AQAAAP//AgD+/wIA/f8EAP3/AQABAP7/AgD/////AwD8/wQA/f8BAAAAAQD+/wIA/v8CAP7/AwD8/wQA/f8CAP//AAAAAAAAAQD//wEA/v8DAP3/AwD9/wMA/v8BAP//AQD//wEA//8BAP//AQD//wAAAQD//wEA//8AAAAAAAABAP7/AgD+/wIA//8BAP7/AgD//wAAAQD//wAAAQD+/wIA//8AAAAAAAAAAAEA//8AAP//AgD//wAAAQD+/wIA//8AAAEA/v8DAP3/AwD9/wIA//8BAAAA//8BAP//AAACAP3/AwD+/wAAAgD9/wMA/f8DAP7/AQD//wEA//8CAP3/AgD//wEA//8BAP//AQAAAP7/AwD9/wQA/P8DAP7/AQAAAAAAAAAAAAEA/f8EAPz/BAD+////AgD9/wMA//8AAAAA//8BAAAAAAAAAP//AgD+/wIA/v8CAP7/AQABAP7/AwD9/wEAAQD+/wMA/f8DAPz/BQD7/wQA/f8CAP//AQD//wAAAQD//wAAAQD//wEAAAD+/wMA/P8FAPz/AwD9/wMA/f8DAP7/AQAAAP//AQAAAAAA//8BAP//AQAAAP//AAABAP//AAACAPz/BAD9/wIA//8BAP//AQD//wEA//8CAP7/AgD+/wEA//8CAP3/BAD8/wIA//8AAAEA//8AAAAAAAAAAAAAAAAAAAEA/v8CAP//AAABAP//AAABAP//AAABAP7/AgAAAP7/AgD//wAAAgD9/wIA//8BAAAA//8BAP//AQAAAP//AQD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAAA//8CAP7/AgD/////AwD8/wQA/f8CAP//AAAAAAAAAAAAAAAAAQD9/wQA+/8GAPr/BQD8/wMA/////wIA/v8CAP//AAAAAAAAAAABAP7/AwD7/wYA+/8EAP3/AQABAP7/AgD+/wIA/v8DAPv/BQD8/wMA/v8BAP//AQAAAP7/AwD9/wMA/v8AAAEA//8BAAAA//8BAAAA//8CAP7/AgD+/wEAAAD//wMA/P8DAP7/AQAAAAEA/v8CAP7/AQABAP7/AgD/////AgD+/wEAAAD//wIA/v8CAP3/AwD9/wQA/P8EAPz/AwD9/wMA/v8CAP7/AQD//wEA//8BAAAA//8BAP//AQD//wIA/f8EAPz/AwD+/wIA/////wIA/v8CAP////8CAP7/AgD+/wEAAAAAAAAAAAD//wEA//8BAAAA//8BAP//AAACAP3/BAD8/wIAAAD//wIA/v8BAP//AQD//wEA//8AAAEA//8BAAAA/f8GAPn/BgD8/wIA//8BAP7/AwD9/wIA//8AAAIA/f8DAP7/AAACAP3/BAD8/wMA/v8BAAAA//8BAAAA//8BAP//AQD//wEA//8BAAAA//8BAAAA//8BAP//AQAAAP//AgD9/wMA/v8BAAAAAAAAAP//AQAAAP//AwD6/wcA+/8DAP////8BAAEA/f8EAPz/BAD9/wEAAQD+/wIA/v8CAP//AAD//wIA/v8CAP7/AgD//wAAAAAAAAEA//8BAP7/AgD//wEA//8AAAAAAQAAAP7/AgD//wAAAgD8/wQA/f8CAP//AAABAP7/AwD8/wUA+/8EAP3/AgD//wAAAAABAP7/AgD+/wEAAQD+/wEAAAD//wIA/v8BAAAA//8BAAAA//8CAP7/AQD//wIA/v8CAP7/AQAAAAEA/v8BAAAAAAABAP//AAAAAAAAAAABAP7/AwD8/wQA/P8DAP//AQD+/wIA/f8EAP3/AgD+/wEAAAD//wIA/v8CAP3/BAD7/wUA/P8CAAAA//8BAP//AAABAP7/BAD7/wQA/f8CAAAA/v8DAP3/AwD+/wAAAQD//wEA//8BAP//AQD//wEA//8BAAAA//8CAP3/AwD9/wMA/v8BAAAA/v8DAP3/AwD+/wEA//8BAP//AQAAAP//AQD//wIA/f8DAP3/AwD+/wEAAAD//wEAAAD//wIA/v8BAAAAAAD//wIA/v8BAAEA/f8EAPz/AwD/////AQAAAP//AgD9/wIA//8BAP//AQD//wEAAAD//wEA//8CAP7/AgD9/wIAAAAAAP//AQD//wEA//8BAP//AQAAAP7/AwD9/wMA/v8BAAAA//8BAAAA//8BAAAAAAD//wIA/f8EAPz/AwD+/wEAAQD+/wIA/////wIA/v8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AgD//wEA//8AAAEA//8BAP//AAABAP//AAABAP7/AwD9/wIA//8BAP//AQD//wAAAQD//wEA//8BAP//AQD//wAAAgD9/wMA/f8CAP//AQD//wEA/v8CAP//AAAAAAEA/f8FAPr/BgD7/wMA//8AAAEA/v8CAP7/AgD//wAAAAAAAAAAAQD/////AgD+/wIA/v8BAAAAAAAAAP//AgD+/wIA//8AAAAAAAD//wMA/P8DAP7/AQABAP3/AwD+/wEAAAD//wIA/v8CAP3/AwD//wAAAAAAAAAA//8DAPz/BAD8/wMA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/v8AAAIA/v8CAP7/AQAAAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP//AAABAP7/AgD+/wIA/////wIA/v8CAP7/AgD+/wEAAAD//wIA/v8BAP//AgD+/wEAAAD//wMA/P8DAP//AAABAP7/AgD//wEA//8BAP//AQD//wAAAQAAAP//AgD8/wUA+/8EAP7/AAABAP//AAABAP//AAACAP3/AwD9/wMA/v8BAAAA//8BAAAA//8CAP///v8EAPz/BAD9/wEAAAAAAAEA/v8DAPz/BQD7/wQA/f8DAP7/AAABAP7/BAD7/wQA/f8CAP//AQD//wAAAQD+/wMA/v8AAAEA/v8DAP3/AgD//wEA//8BAP7/AgD//wEAAAD+/wMA/f8DAP7/AQD//wIA/v8BAAAA//8BAAEA/v8BAAEA/f8EAPz/BAD9/wEAAQD9/wUA+/8DAP7/AgD//wAAAAD//wIA/////wIA/v8CAP////8CAP//AQD+/wEAAAAAAAEA/f8DAP7/AQAAAP//AgD+/wEA//8BAAEA/////wEA//8BAAAAAAD+/wQA+/8EAP7/AAACAP3/AgAAAP//AgD9/wMA/f8DAP7/AQAAAP//AQD//wIA/f8DAP7/AQD//wEA//8CAP7/AQD//wEAAAAAAP//AgD+/wIA/v8CAP7/AgD//wAAAAABAP3/BAD8/wMA/////wIA/v8CAP7/AQABAP7/AgD/////AgD+/wIA//8BAP7/AgD+/wMA/f8CAAAA/v8DAPz/BAD9/wMA/f8BAAEA//8BAP////8DAP3/AwD9/wIA//8BAP//AAABAP//AQD//wAAAAABAP//AQD+/wIA//8AAAEA//8BAP//AQD+/wQA+/8FAPv/BAD9/wIA//8BAP7/AgD+/wIA/////wMA/P8EAP3/AQAAAAAAAAAAAAEA/v8CAP7/AgD//wAAAQD+/wIA/v8BAAAAAQD+/wEAAAD//wIA/v8BAAAAAAD//wIA/v8BAAAA//8BAAEA/f8EAPv/BQD8/wMA/v8BAP//AQD//wEA//8BAP//AAABAP//AQD//wEA/v8EAPz/AgD//wAAAQAAAP//AAABAP7/BAD7/wQA/v8BAAAA//8BAP//AgD+/wEAAAD//wEAAAD//wIA/f8DAP3/AgAAAP//AQD//wAAAQD//wAAAQD//wAAAAAAAAAAAQD+/wIA//8AAAEA/v8CAP//AQD//wEA//8AAAEA//8CAP3/AwD+/wEAAAD//wEAAAAAAP//AgD+/wIA/v8CAP7/AwD9/wIAAAD+/wMA/f8CAAAA//8AAAEA//8BAP//AQD+/wQA+/8EAP3/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8DAPz/BAD9/wIA//8AAAEA/v8DAPz/BAD9/wIA/v8BAAAAAAABAP7/AgD//wAAAQD//wEAAAD//wEAAAD//wEAAAD+/wMA/v8AAAIA/P8DAAAA/v8DAP3/AQABAP//AAAAAAAA//8DAP3/AgD/////AwD8/wUA+/8EAP3/AgD//wAAAAAAAAAAAAD//wIA/v8BAP//AQAAAP//AQD//wEA//8AAAEA//8BAP7/AgD+/wIA/////wMA+/8GAPv/BAD9/wIA//8BAP//AQD+/wMA/f8CAAAA/v8DAP3/AwD+/wEAAAD//wIA/v8CAP7/AgD9/wQA/P8EAPz/BAD8/wQA/P8EAP3/AgD//wAAAAAAAAEA/v8CAP////8CAP7/AQABAP7/AgD+/wIA/v8CAP//AQD+/wIA/v8DAP3/AgD+/wIA//8AAAAAAAABAP7/AgD+/wMA/v8BAP//AAACAP3/AwD9/wMA/v8BAP//AAACAP3/BAD8/wMA/v8BAP//AgD+/wEAAAAAAP//AgD+/wIA//8AAP//AgD+/wIA/////wEAAAAAAAAAAAD//wIA/v8CAP7/AgD+/wIA/////wMA/P8FAPz/AQAAAAEA//8BAP7/AQABAP7/AgD+/wEAAAAAAAAAAAD//wIA//8AAAAAAAAAAAAAAAD//wIA//8AAAAA//8BAAAAAAABAP3/BAD8/wMA/v8CAP7/AQAAAP//AgD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AQAAAAAAAAD//wAAAgD9/wQA/P8CAAAA//8CAP7/AgD9/wQA/P8DAP////8CAP3/AwD+/wIA/v8BAP//AgD9/wMA/f8EAPv/BQD7/wQA/v8BAP//AQAAAP//AQD//wEAAAD//wIA/f8DAP3/AwD+/wEAAAD//wEAAAD//wIA/f8DAP7/AgD+/wEA//8CAP7/AgD9/wMA/v8CAP7/AQAAAP//AgD+/wEAAAD//wEAAAAAAP//AQD//wIA/v8CAP7/AgD+/wIA/v8DAP3/AgD/////AwD8/wMA/////wIA/v8BAAAAAAD//wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAP//AgD+/wMA/f8BAAAAAAABAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAABAP7/AQABAP7/AwD9/wEAAQD+/wIA/v8BAAAAAAAAAP//AgD9/wQA+/8FAP3/AQAAAP//AQAAAAAA//8BAAAAAAD//wEA//8CAP7/AQAAAP//AgD+/wAAAgD9/wMA/////wEAAAAAAAAAAAAAAAEA//8BAP3/BQD8/wMA/f8BAAEA//8BAP7/AgD//wAAAAAAAAAAAQD+/wIA//8AAAAAAQD+/wMA/f8CAAAA//8AAAIA/P8GAPr/BAD+/wAAAQAAAAAA//8BAP//AQAAAP//AgD9/wIAAAD//wIA/v8AAAEAAAAAAAAA//8BAP//AQAAAP//AgD9/wIA//8BAAAA//8BAP//AQAAAP//AgD9/wMA/f8DAP3/AwD9/wMA/f8CAP//AQAAAP//AAABAAAA//8CAP3/AwD//wAA//8BAAAAAAAAAP//AQD//wIA/f8DAP3/AwD9/wMA/v8BAP//AQAAAP//AgD9/wMA/////wIA/v8CAP7/AgD//wAAAQD9/wQA/v8BAP//AAAAAAEA//8AAAEA/v8DAPv/BgD7/wQA/f8BAAAAAQD//wAAAQD+/wIA//8AAAEA/v8CAP7/AQABAP7/AgD+/wEAAQD+/wMA/P8FAPv/BAD9/wIA//8BAP//AAAAAAAAAQD//wAAAAAAAAEA/v8CAP7/AQAAAP//AgD9/wIA/v8CAP//AQD+/wIA/v8CAP//AAAAAP//AwD8/wUA+v8EAP//AAABAP7/AQAAAAAAAAAAAP//AQAAAP//AQAAAP7/BAD7/wQA/v8AAAIA/f8CAP//AAABAP//AQD+/wIA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAAEA/v8CAP//AAABAP7/AgD+/wMA/P8EAPz/BAD8/wQA/f8BAAEA/v8CAP////8CAP7/AgD+/wEA//8CAP7/AQD//wEAAAD//wIA/f8DAP3/AwD+/wIA/f8DAP3/BAD8/wMA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAAAAAP//AQAAAP//AgD9/wMA/f8DAP7/AAABAP//AQAAAP7/AwD9/wMA/v8AAAEA//8BAAAA//8BAP//AAACAP3/BAD8/wMA/f8DAP7/AgD+/wEAAAAAAAAAAAAAAAEA/v8DAPz/BQD7/wQA/v8AAAIA/P8FAPz/AwD+/wAAAgD+/wIA/v8BAP//AgD+/wEAAAAAAAAA//8CAP3/BQD6/wUA/f8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAEA/v8DAP3/AgD//wAAAgD8/wQA/f8BAAIA/P8EAPz/AwD//wAAAQD+/wIA/v8BAAEA/v8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AgD+/wMA/f8CAAAA/v8DAP3/AwD+/wAAAAAAAAEA/v8CAP7/AgD+/wIA/v8DAPz/AwD+/wIA/v8DAPv/BgD6/wYA+v8GAPr/BQD9/wIA//8AAAAAAAABAP//AAAAAAEA//8AAAEA/v8DAP3/AgD//wEA/v8DAP3/AwD9/wIAAAD//wEA//8BAP//AQD+/wMA/f8DAPz/BAD9/wMA/f8CAP//AQD//wAAAQD//wEA/////wMA/f8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8BAAEA/v8CAP////8BAAEA/f8EAP3/AAACAP3/BAD7/wUA/P8CAAAA/v8CAAAA/v8CAP//AAABAP7/AgD//wAAAAABAP7/AwD9/wIA//8AAAAAAgD9/wMA/f8CAP//AQAAAAAA//8BAAAAAAAAAP//AQAAAP//AQD//wEA//8BAP//AQD//wIA/v8BAP//AQAAAAAAAAD//wEAAAD//wEAAAAAAP//AQD//wIA/////wEA//8BAAAA//8BAP//AAABAP//AQAAAP//AQAAAP//AgD9/wQA/P8DAP7/AQD//wIA/v8CAP//AAAAAAEA//8BAAAA//8BAP//AQAAAP//AQD//wAAAgD9/wMA/f8CAAAA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/P8EAP3/AgD+/wIA/v8CAP7/AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAABAP3/BQD6/wYA+v8FAPz/BAD8/wMA/v8CAP3/AwD9/wMA///+/wIA//8AAAIA/f8CAP//AAABAP//AQD//wEA//8BAP//AQD//wEA//8BAP7/AwD9/wMA/f8CAP//AQD//wIA/v8BAAAA/v8EAP3/AQABAP7/AQAAAAAAAAABAP////8DAP3/AgAAAP3/BQD7/wQA/f8BAAEA//8AAAAAAAAAAAAAAAAAAAAAAAD//wEAAAD//wEA//8BAP//AQD//wAAAQD//wEAAAD+/wMA/f8CAAAA/v8DAP3/AQABAP7/AwD8/wQA/f8CAP//AAABAAAA//8CAP3/AwD+/wEAAAAAAP7/BAD7/wUA/P8DAP7/AQAAAP//AgD+/wEA//8CAP3/BAD8/wMA/v8BAAAAAAAAAP//AgD9/wMA/f8DAP3/AwD9/wMA/v8BAP//AQAAAAEA/f8EAPv/BgD7/wMA/v8CAP7/AgD9/wMA/v8BAAAA/v8DAP3/AwD9/wIA//8BAP//AQD//wEAAAD//wEAAAD//wMA/P8EAP3/AgD//wAAAAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAP7/AgD//wAAAQD+/wIA//8AAAEA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD//wEAAAD+/wIA//8BAAAA//8AAAEA/v8DAP7/AQD//wEA//8BAAAA//8CAP3/AwD+/wIA/v8BAP//AQAAAAAA//8BAP//AAACAP3/AwD+/wAAAgD9/wMA/v8CAP7/AQD//wIA//8AAP//AQD//wIA/v8BAP//AAABAAAA//8BAP//AQAAAP//AQD//wIA/f8DAP3/AwD+/wAAAQD//wEAAAD+/wMA/f8DAP7/AQD//wEA//8BAAAA//8BAP//AQD//wIA/v8BAAAA//8CAP7/AgD+/wEAAQD9/wQA/f8BAAEA/v8CAP////8DAPz/BAD8/wMA/v8CAP7/AgD+/wEAAAAAAAEA/v8CAP3/BAD8/wQA/P8DAP7/AQAAAAAAAAD//wIA/v8CAP7/AQAAAP//AwD8/wMA/v8AAAIA/f8DAP3/AgD//wAAAQD//wEA//8BAP//AQAAAAAA//8CAP3/AwD+/wAAAQD//wEA//8AAAAAAQD+/wMA/f8CAAAA/v8DAP7/AAABAAAA//8CAP3/AwD+/wEA//8BAP//AgD+/wEAAAD//wIA/////wIA/v8BAAEA/f8DAP////8CAP7/AQABAP7/AgD+/wIA/v8CAP3/BAD8/wQA/f8BAAAAAQD+/wMA/f8CAP//AQD+/wIA//8AAAEA/v8CAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8CAP//AAABAP//AQD//wAAAAABAP//AAAAAAAAAQD+/wIA/v8CAP//AAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAQD+/wIA/v8CAP//AAD//wIA/v8CAP7/AQD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AgD+/wEA//8CAP3/BAD8/wMA/v8BAAAAAAAAAAAAAAABAP3/BAD9/wIA/////wIA/v8CAP7/AgD+/wIA/f8EAP3/AgD+/wEAAAAAAAAAAAAAAAAAAAD//wIA/v8DAPz/AwD//wAAAAABAP3/BAD9/wIA/v8BAAAAAAAAAAAA//8CAP7/AQAAAP//AwD7/wUA/f8BAAEA/v8BAAEA/f8FAPv/BAD9/wEAAQD+/wIA//8AAAEA/v8CAP7/AgD+/wIA/v8BAP//AQAAAP//AQD+/wMA/v8BAAAA//8BAAAAAAAAAAAA//8CAP7/AgD+/wEAAAAAAAAAAQD+/wIA/////wMA/f8CAP//AQD+/wMA/f8CAAAA//8BAAAA/v8DAP7/AQD//wEA//8BAP//AQD//wEA//8AAAEA//8BAP//AQD+/wIA//8BAP//AAAAAAEA//8BAP//AQD//wEA//8BAP//AQD+/wMA/f8CAP//AAABAP//AAABAP//AQD//wAAAQD+/wMA/f8CAP//AAAAAAEA/v8DAP3/AwD+/wAAAgD9/wMA/////wIA/f8DAP3/AwD+/wEAAAD//wEA//8BAAAAAAAAAAAA//8CAP7/AgD/////AgD+/wIA//8AAAAAAAABAP7/AwD9/wIAAAD+/wMA/f8CAP//AQD//wAAAAAAAAEA/v8BAAEA/v8CAP////8DAPz/BAD9/wIA//8AAAEA/v8DAP3/AwD+/wAAAQD//wIA/v8BAP//AAABAAAA//8BAP//AAABAP7/AwD9/wMA/v8AAAEA/v8DAP3/AwD9/wMA/P8EAP3/AQABAP7/AgD/////AgD//wAAAAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAQD+/wMA/P8EAP3/AgD+/wEAAAAAAAAA//8CAP7/AgD9/wQA/P8EAP3/AQABAP7/AQAAAAAAAAAAAP//AQD//wIA/f8EAPz/AwD+/wEAAAABAP3/AwD+/wIA/////wEAAAAAAAEA/v8CAP7/AgD//wEA//8AAAAAAAABAP7/AgD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAAD//wIA/v8BAAAAAAD//wIA/f8DAP////8BAP//AQAAAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP//AAD//wMA/P8EAP3/AQABAP7/AQAAAAAA//8CAP3/AwD+/wEAAAD//wEAAAAAAP//AQD//wIA/v8AAAEA//8BAP//AQD//wEA//8AAAEA//8BAP//AQD//wAAAgD9/wQA+/8FAPv/BQD8/wMA/f8DAP7/AAABAP//AQAAAP7/AgD//wEA//8AAAAAAQD+/wIA/v8BAAAA//8CAP3/AwD9/wMA/v8AAAEAAAD//wIA/v8BAAEA/f8EAP3/AgD//wAAAAAAAAAAAAAAAAAAAQD9/wQA/P8DAP//AAAAAAEA/v8CAP//AAABAP//AQD+/wMA/P8EAP3/AgD+/wIA/v8CAP7/AgD//wEA/v8CAP//AQAAAP//AAAAAAEAAAD//wAAAAAAAAEA/////wIA/v8CAP//AAAAAAAAAAAAAAEA/v8CAP7/AgD//wAAAAD//wMA/f8CAP//AAABAP//AQD+/wQA+/8EAP3/AgD//wEA/v8CAP7/AgD//wAAAAAAAAEA/v8CAP7/AQABAP7/AQAAAP//AgD+/wEA//8BAAAAAAD//wEA//8BAAAA//8BAAAA/v8EAPv/BQD8/wMA/v8AAAEA//8BAP//AQD+/wQA+v8GAPv/BAD+/wAAAAAAAAEA/v8DAP3/AQABAP//AQAAAP7/AgAAAP7/BAD7/wUA+/8EAP3/AwD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AQD//wIA/v8BAP//AQAAAP//AgD9/wMA/f8CAP//AQD//wAAAQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD+/wMA/v8AAAAAAAAAAAIA/P8DAP//AAABAP7/AQAAAAEA/v8CAP7/AQAAAAAAAAAAAP//AQAAAP//AgD9/wMA/v8BAP//AQD//wIA/f8DAP3/AwD+/wAAAQD//wEA//8AAAEA//8BAP7/AgD//wEA//8AAAAAAQD//wAAAQD+/wIAAAD+/wMA/P8EAP7/AAABAP7/AgD//wEA/v8DAPz/BAD+/wAAAQD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP7/AgD/////AgD+/wEAAAAAAAAAAAAAAP//AgD9/wQA+/8FAPz/AgAAAP//AAABAAAA/v8DAPz/BAD+/wAAAQD+/wMA/f8CAAAA/v8DAP3/AgAAAP//AAABAP7/AwD9/wIA//8AAAAAAQD//wAAAQD+/wMA/f8CAP//AQAAAP7/AgD//wAAAgD8/wMA/////wMA/P8DAP////8CAP////8DAPz/BAD9/wIA/v8CAP//AQD+/wIA//8AAAIA/P8EAP3/AwD9/wMA/f8CAP//AAABAP//AQD+/wIA//8AAAEA/v8CAP7/AgD+/wEAAAD//wEAAAD//wEAAAD//wIA/v8CAP3/BAD8/wUA+/8DAP7/AgD//wAAAAAAAP//AgD/////AwD7/wUA/f8CAP7/AQAAAP//AgD+/wAAAgD+/wEAAAD+/wMA/v8BAP//AAABAP//AQD+/wMA/f8EAPv/BAD9/wMA/v8BAP7/AwD9/wMA/f8DAP3/AwD9/wMA/f8EAPv/BQD8/wMA/v8BAAAAAAD//wIA/v8CAP7/AQAAAAEA/v8CAP7/AgD+/wEAAAD//wIA/v8BAP//AQD//wEAAAD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAA//8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AQD//wEA//8BAP//AQD//wEAAAD+/wQA+/8FAP3/AQAAAAAA//8CAP7/AQAAAP//AQAAAP//AQD//wEA//8CAP3/AgAAAP//AgD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAQD+/wIA/v8CAP//AAABAP7/AgD+/wEAAQD+/wIA/////wIA/v8CAP//AAAAAP//AwD8/wQA/f8BAAEA//8AAAEA/v8CAP//AAAAAAEA/f8FAPr/BQD9/wEAAAAAAAAAAAD//wEAAAAAAAAA//8AAAEAAAAAAAAA//8AAAEAAAAAAAAA//8CAP7/AQABAP3/BQD6/wUA/f8BAAEA/f8DAP7/AQAAAP//AQD//wEAAAD//wEA//8BAAAAAAD//wEA//8BAAAA//8BAP//AQD//wAAAQD+/wMA/f8CAP//AQD//wEA//8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AQABAP3/BAD9/wIA/v8CAP7/AgAAAP7/AgD//wAAAQD//wAAAQD//wEA/v8DAPz/BAD+/wAAAQD+/wIA//8BAP//AAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wMA/P8EAP3/AgD//wAAAAABAP7/AgD+/wEAAQD+/wIA//8AAAEA//8BAP//AgD9/wMA/f8DAP7/AQAAAP//AgD9/wMA/v8BAAEA/f8DAP7/AAACAP3/AwD+/wAAAQD//wEA//8BAP//AQD//wAAAQD//wEA//8AAAEA/v8DAPz/BQD7/wQA/v8AAAEAAAD//wEA//8AAAIA/v8BAP//AQD//wIA/f8DAP7/AQD//wEA//8BAAAA/v8DAP3/AgAAAP//AQD//wEAAAAAAP//AQD//wEAAAD//wIA/f8CAAAA//8BAAAA/v8EAPz/AgD//wEAAAAAAP//AQAAAAAAAAAAAP//AgD9/wMA/v8BAAAA//8BAP//AQAAAP//AgD+/wEAAAD//wIA//8AAAEA/v8CAP//AQD//wEA//8AAAIA/P8FAPv/BAD+////BAD7/wQA/v8AAAIA/f8DAP3/AwD+/wEAAAD+/wMA/f8EAPv/BAD+/wEAAAD//wEA//8CAP7/AAACAP3/AwD+/wAAAQD//wEA/v8DAP3/AwD9/wMA/f8CAAAA/v8EAPv/BAD+/wEA//8BAP//AgD+/wEA//8BAAAAAAAAAP//AQAAAAAAAAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAABAP3/BAD8/wQA/f8BAAEA/v8DAP3/AQABAP//AQAAAP7/AwD9/wMA/v8BAP//AQD+/wQA+/8FAPv/BAD9/wMA/P8FAPr/BgD8/wEAAQD+/wEAAQD+/wIA/v8CAP7/AgD//wAAAAAAAAEA/v8DAP3/AgD//wEA//8BAP//AQAAAAAA//8BAAAAAAAAAAAA//8CAP3/BAD8/wMA/v8BAAAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAA//8BAAAAAAD//wIA/f8DAP7/AQAAAAAAAAD//wIA/v8CAP7/AQAAAP//AwD8/wMA/v8CAP7/AgD+/wEAAAAAAAAAAAAAAAAA//8CAP7/AQAAAAAA//8CAP3/AwD9/wMA/v8BAP//AAABAP//AgD9/wMA/f8DAP7/AQAAAP//AQAAAP//AgD+/wEA//8BAAAA//8CAPz/BQD8/wMA/f8DAP3/AwD+/wAAAgD9/wIAAAD//wEA//8BAAAA//8BAAAA//8CAP3/AwD+/wEAAAAAAAAA//8BAAAA//8CAP3/AwD+/wAAAgD9/wMA/v8BAP//AgD9/wMA/v8BAP//AgD+/wEAAAD//wIA/v8CAP7/AgD9/wQA/P8EAPz/AwD+/wIA/v8BAAAAAAAAAAEA/f8EAP3/AgD+/wEAAAAAAAEA/f8DAP3/AwD+/wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAAAAAAAAAP//AQAAAAAAAAAAAP7/BAD7/wUA/P8CAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wAAAQD//wEA/////wIA//8BAP//AAAAAAEA//8BAAAA//8BAAAA//8CAP7/AQAAAP//AgD9/wQA/P8EAPz/AwD+/wIA//8AAAAAAAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AgD+/wIA/f8EAPz/BAD9/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP//AAABAP//AAAAAAEA/v8DAPz/BAD9/wIA/v8CAP//AAABAP7/AgD//wAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD//wAAAAAAAAEA//8AAAAAAAABAP//AQD+/wMA/f8DAP3/AwD+/wEA//8AAAEAAAD//wAAAQD+/wMA/f8CAP//AQD+/wMA/P8EAP7/AAAAAAAAAQD//wAAAQD+/wMA/f8CAP//AAAAAAEA/v8CAP7/AQAAAAAA//8CAP7/AQD//wEA//8BAAAA//8BAP//AQD//wIA/f8DAP3/AwD9/wMA/f8DAP3/AwD8/wUA+/8FAPv/BAD8/wUA+/8EAP3/AgD//wEA/v8DAP3/AgD//wEA//8AAAEA/v8EAPv/BAD9/wMA/f8CAP//AAABAP7/AgD//wAAAAABAP3/BQD7/wQA/f8BAAAAAAABAP7/AgD+/wIA//8AAAEA/v8CAP//AAABAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP//AAAAAAAAAAABAP//AAABAP7/AwD9/wIA//8AAAEA/v8DAP3/AQAAAAAAAAAAAAAAAAABAP7/AgD+/wMA/f8DAP3/AgD//wEA//8BAP//AAABAP//AQAAAP//AQD//wAAAgD9/wMA/f8CAAAA//8BAP//AAACAP7/AQAAAP//AQABAP7/AgD/////AwD8/wQA/f8CAP////8CAP7/AgD//wAAAAAAAP//AgD+/wIA/v8BAAAA/v8EAPz/AwD+/wEAAAD//wEA//8BAAAA//8BAP//AQD+/wMA/f8DAP3/AgD//wAAAQD+/wMA/f8CAP//AAAAAAEA/v8CAP////8CAP7/AQAAAAAAAAD//wIA/f8EAPz/AgABAP7/AQAAAP//AgD+/wEAAAAAAP//AgD9/wQA/P8DAP3/BAD7/wQA/v8AAAIA/f8DAP3/AgAAAP//AgD9/wIA//8CAP3/AwD9/wMA/f8EAPv/BQD8/wIAAAD//wIA/f8DAP3/BAD8/wMA/f8CAAAA//8CAP3/AwD+/wEAAAAAAP//AgD9/wQA+/8GAPn/BgD7/wQA/v8BAP//AAAAAAEA//8BAP//AAABAP7/AwD8/wQA/f8CAP//AQD+/wIA//8AAAIA/f8BAAIA/f8DAP3/AgD//wEA//8AAAIA/P8FAPv/BAD+/wEAAAD//wEA//8BAAAAAAD//wEA//8BAAAA//8BAAAAAAD//wEA//8CAP7/AQD//wEAAAD//wIA/f8EAPv/BQD8/wIA//8BAP//AQD//wAAAAABAP7/AgD//wAAAQD//wAAAAAAAAEA//8BAP//AAAAAAEA//8BAP//AAABAP7/AwD9/wIA//8AAAAAAQD//wAAAQD+/wMA/f8CAP7/AgAAAP7/AgD+/wEAAQD+/wIA//8AAAAAAAAAAAAAAQD+/wIA/////wMA/P8EAP7///8DAPz/BAD+/wAAAQD+/wIA//8AAAEA/////wMA/P8EAP7///8CAP//AAABAP//AAAAAAAAAAAAAAAAAQD+/wIA/v8BAAEA/v8CAP//AQD//wEA/v8DAP7/AQAAAP//AQD//wIA/f8DAP3/AgAAAP//AQD//wAAAQD//wAAAQD//wEA//8BAP7/AwD9/wMA/f8DAP3/AgAAAP7/AwD9/wIAAAD+/wIA//8AAAAAAAD//wIA/////wMA+/8FAP3/AQACAPv/BQD8/wMA/v8CAP3/AgAAAP//AgD+/wAAAgD9/wMA/v8AAAIA/P8FAPv/BAD9/wIA//8BAP7/AgD//wAAAQD//wAAAgD8/wQA/v8AAAEAAAD+/wMA/f8BAAEA/v8CAP////8DAPz/AwD+/wIA//8AAAAA//8CAP7/AQAAAP//AgD9/wMA/f8DAP7/AgD9/wQA+/8GAPr/BQD9/wEAAAD//wEAAAAAAP//AgD9/wMA/v8BAAAAAAAAAAAAAAAAAAAAAAABAP//AAAAAAAAAQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAP7/AgAAAP//AQD+/wIAAAD//wAAAQD//wEA/v8CAP//AQD//wEA/v8CAP//AAABAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA//8BAP7/AwD9/wMA/v8BAP//AgD9/wMA/v8BAP//AQD//wEAAAD//wEA//8AAAIA/f8DAP7/AAABAP//AQAAAP7/AgD//wAAAQD+/wIA/v8CAP//AAABAP7/AgAAAP7/AgD//wAAAQD+/wEAAQD+/wMA/f8BAAEA/v8CAP//AAAAAAAAAAD//wIA/v8BAAEA/f8DAP7/AQAAAP//AQD//wIA/v8BAAAA//8CAP////8DAPv/BQD9/wEAAQD9/wQA/P8DAP7/AgD+/wMA/P8EAPz/AwD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/f8EAPz/AwD+/wEAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wIA/v8BAP//AgD+/wIA/f8DAP3/AwD+/wAAAQD+/wMA/f8DAP3/AgD+/wMA/f8DAP3/AgD//wEA//8AAAIA/v8AAAEA/v8DAP7/AAABAP7/AgD//wAAAQD+/wIA//8AAAAAAQD+/wIA//8AAAEA//8AAAEA//8BAP//AQD//wEA//8BAAAA/v8DAPz/BQD8/wIA//8BAP7/AwD9/wIAAAD+/wIA//8AAAEA//8AAAAAAAABAP//AQD+/wMA/f8DAP7/AAACAP3/AwD9/wMA/f8CAAAA/v8DAP3/AgD//wEA//8AAAEA/v8DAPz/BAD9/wEAAQD+/wIA//8AAAEA//8AAAEA//8BAP//AQD+/wMA/f8CAP7/AgD//wAAAQD+/wIA/v8CAP7/AwD8/wQA/P8DAP//AAAAAP//AgD//wAAAAD//wEAAAAAAAAA//8BAP7/AwD/////AQD+/wMA/f8DAP3/AwD9/wIA//8BAAAA//8BAP//AQAAAP//AgD9/wMA/f8DAP3/AgAAAP//AQD+/wIAAAD//wEA//8AAAEA//8BAP//AQD+/wMA/f8DAP3/AwD9/wMA/v8AAAIA/f8DAP7/AQD//wEA//8BAP//AQAAAP//AgD9/wMA/////wIA/v8BAAAAAAD//wIA/f8DAP7/AgD9/wMA/f8EAPz/AwD9/wQA/P8DAP7/AAACAP3/AwD+/wEA//8BAP//AgD9/wMA/f8DAP3/AwD9/wMA/f8CAP//AQD//wEA//8BAP//AQD//wEA//8CAP3/AwD9/wMA/v8BAAAA//8CAP3/AwD+/wAAAgD9/wMA/v8AAAEA/v8DAP3/AgD+/wEAAQD9/wQA/P8DAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA//8AAAAA//8DAPz/BQD6/wUA/P8EAP3/AQAAAAAAAAABAP7/AQABAP//AQD+/wIA//8BAP//AAABAP7/AwD9/wMA/f8CAP//AQAAAP//AQD+/wQA+/8FAPv/BAD9/wMA/P8FAPv/BAD+/wAAAQAAAP//AQAAAP//AgD+/wEAAAD//wEA//8CAP3/AwD9/wMA/v8BAP//AQD//wEAAAD+/wQA/P8DAP3/AgD//wEA//8AAAEA/v8CAP//AAABAP//AQD//wAAAQD//wEAAAD+/wIA//8BAP//AQD+/wMA/f8DAP3/AgD//wEAAAD//wEA//8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AgD9/wMA/v8CAP7/AQD//wEAAAAAAP//AQD//wIA/f8DAP3/AwD+/wAAAQD//wEA//8BAP//AAABAP//AQAAAP7/AwD9/wMA/v8BAP//AgD9/wQA+/8EAP///v8DAP3/AgAAAP//AAABAAAA//8CAP3/AwD+/wEA//8CAP3/AwD9/wMA/f8CAAAA/v8DAP3/AgAAAP//AAABAAAA/v8EAPv/BAD+/wAAAQD//wAAAQD//wEA//8AAAEA//8BAP//AAABAP//AAAAAAAAAQD+/wIA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAAAAAAAAP//AgD+/wIA/f8DAP3/AwD+/wAAAQD//wEA//8BAP//AQAAAAAAAAAAAP//AQAAAAAAAAD//wEA//8BAP//AQD//wEAAAD//wEA//8AAAIA/f8CAAAA/v8DAP3/AgD//wEA//8CAP3/AgD//wEA//8BAP7/AgD+/wIA/v8CAP7/AgD/////AgD+/wIA//8AAAAAAAAAAAAAAAABAP3/BAD8/wQA/P8EAPz/AwD+/wEAAAAAAAAAAAD//wIA/f8EAP3/AQABAP7/AQAAAAAAAAABAP7/AgD+/wIA//8AAAIA/P8EAP3/AgAAAP//AAABAP//AQD//wAAAQD+/wMA/f8CAP//AAAAAAAAAQD//wAAAQD+/wMA/v8AAAEA//8BAP//AAABAP//AQD//wAAAAABAP//AgD8/wQA/f8DAP3/AwD9/wIAAAD+/wQA+/8FAPv/BQD8/wIAAAD//wIA/v8CAP3/BAD9/wIA//8AAAEA//8BAP//AQAAAP//AQD//wEAAAD//wEA/v8CAAAA//8BAP//AQD//wIA/f8DAP7/AQAAAP//AgD+/wEA//8BAAAAAAD//wEAAAAAAP//AQD//wMA+/8GAPr/BAD+/wAAAgD9/wQA+/8EAP7/AAACAP7/AAABAAAA//8CAP7/AAACAP3/AwD///7/AwD+/wEAAAD//wEA//8CAP7/AQAAAP//AgD+/wEAAAD//wEAAAD//wIA/v8BAAAA//8CAP7/AQABAP3/BAD8/wIAAAAAAAAA//8BAP//AQAAAP//AQD//wEAAAAAAP//AQD//wEAAAAAAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wEAAAAAAAAA//8BAAAA//8BAP//AQD//wEA/v8DAP3/AgD//wEA//8BAP7/AwD9/wMA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEA//8BAP//AQD//wIA/v8BAP//AQD//wIA/f8DAP7/AAABAP//AAABAP//AQD//wAAAQD//wEA//8AAAIA/P8FAPv/BAD9/wIA/v8DAP3/AgD//wAAAQAAAP7/AwD+/wEAAAD//wEAAAAAAP//AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AQAAAP//AgD+/wIA/v8BAAAA//8CAP7/AgD+/wEAAAD//wIA/v8CAP////8BAAAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAAAAAD//wIA/f8DAP3/AwD+/wIA/f8DAP3/AwD+/wEA//8BAP//AQD//wAAAQD//wEA//8BAP//AgD9/wMA/v8CAP7/AgD+/wIA/v8BAAEA/v8CAP7/AQAAAAAA//8CAP7/AgD/////AwD8/wQA/v8AAAEA/v8CAP//AAAAAAEA/v8CAP7/AgD//wAAAQD+/wMA/f8CAP//AQD//wIA/f8EAPv/BQD7/wUA/P8CAAAA/v8DAP3/AgAAAP//AQD//wAAAQD//wEA//8BAP7/AgD//wIA/f8DAP3/AwD+/wEA//8CAP3/BAD8/wIAAAAAAAAAAAD//wEAAAD//wIA/f8DAP7/AAACAP3/AwD9/wIA//8AAAAAAAAAAP//AgD+/wEAAAAAAAAAAQD9/wQA/P8EAP3/AQAAAP//AgD+/wIA/v8CAP3/BAD8/wQA/f8BAP//AgD/////AQD//wEAAAD//wEA//8BAP//AAABAP//AQD//wAAAQD//wEAAAD+/wQA+/8FAP3/AQAAAP//AQAAAAAA//8BAP//AQAAAP//AgD9/wQA/P8EAPz/BAD9/wIA/v8BAAAAAAAAAAAA//8BAP//AgD+/wEA//8BAP//AQAAAP//AgD9/wIA//8BAAAAAAD+/wMA/f8DAP3/AwD9/wMA/v8AAAEA/v8CAP//AQD+/wIA/f8EAPz/BAD8/wMA/v8BAAAA//8CAP3/AwD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AgD9/wQA/P8DAP7/AQABAP3/BAD8/wMA/////wIA/v8BAAAA//8CAP////8CAP7/AgD//wAAAAABAP//AAAAAAEA/v8DAPz/BAD9/wMA/f8CAP//AAABAP//AQD//wAAAAABAP7/BAD6/wYA/P8CAAAA//8BAP//AQD//wIA/f8DAP3/AgD//wEA//8BAP7/AwD9/wMA/f8CAP//AQAAAP//AAABAP7/AwD9/wMA/v8AAAEA//8CAP7/AQD//wIA/f8EAPz/AgABAP3/AwD/////AgD+/wEAAQD+/wIA//8AAAEA/v8DAP3/AgD//wEA//8BAP//AAACAP3/AwD9/wMA/v8AAAIA/f8EAPv/BQD8/wQA/P8DAP7/AgD//wAA//8CAP7/AwD8/wMA/v8CAP//AAAAAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8DAPz/BQD7/wQA/f8CAP//AQD//wEA//8BAP//AgD9/wMA/f8EAPz/AwD9/wMA/v8BAP//AgD+/wIA/v8AAAIA/v8CAP////8CAP7/AgD//wAAAAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD+/wIA/f8DAP7/AQABAP3/AwD+/wEAAAAAAAAAAAAAAP//AQAAAAAAAAAAAAAA//8CAP7/AQAAAP//AgD/////AgD9/wMA//8AAAAAAAD//wIA//8AAP//AQD//wMA/f8BAP//AQAAAAAAAAD//wIA/f8DAP3/AwD+/wEAAAD//wEA//8CAP7/AgD9/wMA//8AAAAAAAD//wIA/v8CAP7/AgD+/wEAAQD+/wIA//8AAAEA//8AAAIA/P8FAPz/AgAAAP//AQAAAP7/AwD9/wMA/v8AAAAAAAABAP//AQD+/wMA/f8CAAAA/v8DAP3/AwD9/wMA/f8CAAAA//8BAAAA//8BAAAA//8CAP3/AwD+/wEAAAAAAP//AQAAAAAAAAAAAP//AgD+/wEAAAD//wIA/v8BAAAA//8BAAAA//8CAP7/AQAAAP//AQAAAAAAAAD//wEAAAD//wMA+/8FAP3/AQAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AgD//wAAAQD+/wEAAQD+/wMA/f8BAAAAAQD+/wIA/v8BAAEA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP////8CAP7/AgD/////AwD8/wQA/P8EAP3/AgD//wAAAQD//wAAAAACAP3/AwD8/wQA/f8DAP3/AgD//wEA//8BAP//AQD//wEAAAD+/wMA/f8CAAAA/v8CAP//AAABAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA//8AAAEA//8CAP3/AwD8/wUA/P8DAP3/AgD+/wMA/f8CAP7/AwD8/wQA/f8BAAIA/f8CAP7/AgD//wEA/v8BAAAAAQD+/wEAAAAAAAEA//8AAAAAAQD//wEAAAD+/wMA/f8DAP7/AAABAP//AgD+/wEA//8CAP7/AgD+/wEAAAAAAP//AgD9/wMA/v8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wMA/f8CAAAA//8BAP//AAABAP//AQD//wEA//8BAP//AQAAAP//AAABAP//AgD9/wIA//8BAP//AgD8/wUA+/8EAP///v8EAPv/BQD7/wQA/v8AAAEA//8BAP7/AgD//wEA//8BAP7/BAD7/wQA/v8BAP//AQD//wEAAAD//wEA//8BAAAAAAD//wEA//8CAP7/AgD9/wQA/P8DAP7/AgD+/wIA/f8DAP7/AgD+/wEAAAD//wIA/v8BAAAAAAAAAP//AQAAAAAA//8BAAAA//8CAP3/AwD+/wEAAAAAAAAAAAD//wEAAQD+/wIA/v8BAAAAAQD+/wIA/v8CAP//AAABAP7/AgD/////AwD8/wQA/f8BAAEA/v8CAP7/AgD+/wMA/f8CAP7/AgD+/wMA/f8CAP////8DAPz/BAD9/wEAAQD9/wMA/v8CAP7/AgD+/wIA//8AAAAAAQD+/wMA/P8EAP3/AgD+/wIA/v8DAP3/AgD+/wIA/v8DAPz/AwD+/wIA/v8CAP3/AwD//wAAAAD//wEA//8CAP7/AgD9/wMA/f8EAPz/AwD/////AgD+/wEAAAAAAP//AQAAAP//AgD9/wMA/v8CAP7/AQAAAAAAAQD+/wIA/v8CAP//AAABAP3/BAD8/wQA/f8BAAAAAAAAAAAAAQD+/wMA/P8FAPv/BAD+////BAD6/wYA/P8BAAIA/P8FAPv/BAD+/wEA//8AAAEA//8CAP3/AQABAP7/AwD9/wEAAAAAAAAAAQD9/wQA/f8BAAIA+/8GAPz/AgAAAP7/AwD9/wQA/P8CAAAA//8BAP//AQD//wIA/f8CAP//AQD//wEA//8AAAEA/v8CAP//AAABAP//AAAAAAEA//8BAAAA/v8DAP7/AQAAAP//AQAAAAAA//8BAAAAAAD//wEAAAAAAAAAAAAAAAEA/v8BAAEA/v8DAP3/AgD//wAAAQD+/wMA/f8CAAAA//8BAP//AQAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wEAAAD//wEA//8AAAIA/f8CAP//AAABAP7/AgD//wAAAQD+/wIA/////wMA/f8CAP////8DAP3/AgD//wAAAQD//wAAAQD+/wMA/P8EAPz/BAD8/wQA/P8EAPz/BAD8/wQA/P8EAPz/BAD8/wQA/P8EAP3/AgD//wAAAQD//wEA//8AAAEA//8AAAEA/v8BAAEA/f8EAPz/AwD//wAA//8DAPz/BAD8/wMA/v8DAPz/AgABAP3/BAD9/wAAAwD8/wQA/f8BAAEA/f8EAP3/AQAAAP//AQAAAP//AQAAAP7/AwD+/wAAAgD9/wMA/v8BAP//AQAAAAAA//8BAP//AgD/////AgD9/wUA+v8GAPv/AwD/////AQABAP3/BAD8/wIAAAD//wIA/v8BAAAA//8BAAAAAAD//wEA//8BAAAA//8AAAEA//8AAAEA/v8DAP3/AgD+/wIA//8AAAEA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAEA//8AAAAAAAABAP7/AwD8/wMA/v8BAAEA//8AAP//AgD//wEA//8BAP//AgD9/wMA/v8BAP//AQD//wEA//8BAP7/AwD9/wIA//8BAP//AQD//wEAAAD//wIA/v8CAP7/AgD9/wQA/P8DAP7/AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8AAAEA//8AAAIA/P8EAP7/AAACAPz/BQD7/wUA/P8CAAAA//8BAAAA//8CAP7/AgD+/wIA//8AAAAAAQD+/wMA/f8CAP//AAABAP7/AwD9/wIA/v8CAP//AAABAP7/AwD9/wIA//8BAAAAAAD//wIA/v8BAAEA/f8EAPz/AwD+/wIA/v8BAAAA/v8EAPz/AwD9/wIA//8AAAEA//8AAAAAAQD+/wMA/f8CAAAA//8BAP//AgD9/wQA/P8CAAEA/f8EAP3/AQAAAAAAAAAAAAEA/v8CAP////8DAPz/BAD9/wIA/v8CAP7/AgD/////AgD+/wIA/v8BAAAA//8BAP//AQD//wAAAAAAAAEA/v8BAAAAAAABAP7/AQAAAAAAAQD+/wIA/v8CAP7/AgD/////AgD+/wIA/v8CAP3/BAD8/wMA/v8CAP3/AwD9/wQA/P8DAP3/AwD+/wEA//8CAP3/BAD7/wUA/P8DAP////8CAP7/AQABAP7/AgD+/wEAAAAAAAAA//8BAP//AQAAAP//AgD8/wUA/P8DAP7/AQD//wIA/f8DAP3/AgD//wAAAQD+/wMA/P8DAP7/AgD//wAA//8BAAAAAAAAAAAA//8CAP3/BAD9/wIA/////wIA/v8DAP3/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAQD+/wEAAAAAAAAAAAD//wIA/v8BAAAA//8CAP3/AwD+/wEA//8AAAEA//8BAP//AQD//wEA//8BAAAA//8BAP//AAABAAAA/v8DAP3/AgAAAP//AQD//wEAAAD//wEA/v8EAPv/BAD9/wIAAAD//wEA//8AAAIA/P8GAPn/BwD6/wUA+/8FAPz/AwD/////AQD//wEAAAAAAP//AAACAP7/AgD+/wEAAAABAP7/AgD+/wIA//8AAAAAAAAAAAEA//8AAAAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD//wAAAQD+/wIA//8AAAIA/P8EAP3/AwD9/wIA/////wQA+/8EAP7/AAABAP//AQD//wEA//8AAAEA//8BAP//AAABAP//AQAAAP//AQAAAP//AgD+/wEAAAD//wIA/v8CAP3/AwD9/wMA/v8AAAEA//8AAAAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AQD//wIA/f8DAP7/AAABAP//AQAAAP//AQD//wIA/f8EAPz/AwD+/wEAAAAAAP//AQAAAAAAAAD//wEAAAAAAAAAAAAAAP//AwD8/wUA+/8DAAAA/v8DAP3/AgD//wAAAQD//wAAAAABAP7/BAD7/wQA/f8CAAAA//8BAP//AAABAP7/AwD9/wIA//8AAAEA//8AAAAAAQD//wAAAQD+/wIA//8AAAEA//8AAAAAAQD+/wMA/f8CAAAA/v8DAP3/AwD+/wAAAgD9/wMA/v8BAP//AQD//wEAAAD//wEA//8BAP//AQD//wEA//8CAP3/AwD9/wMA/v8BAAAA//8CAP7/AgD+/wEAAAABAP7/AgD/////AwD8/wQA/f8CAP7/AgD+/wMA/P8EAPz/BAD+/wAAAAABAP//AQD//wEA//8CAP3/AgAAAP//AgD9/wIA//8BAP//AAABAP//AgD8/wUA+/8FAPz/AwD9/wMA/v8AAAEA//8AAAEA//8AAAEA//8AAAAAAQD+/wIA/////wIA//8AAAAAAAAAAAAAAQD+/wEAAAD//wMA+/8EAP3/AwD+/wIA/P8FAPv/BQD8/wMA/v8AAAEA//8AAAIA/P8EAP3/AQABAP7/AwD9/wIA//8AAAEA//8AAAEA/v8DAP3/AwD9/wIA//8BAP//AgD9/wMA/f8CAAAA//8CAP3/AgD//wEA//8CAP3/AwD9/wIA//8BAAAA/v8DAPz/BAD+/wAAAQD/////AwD9/wIA//8AAAAAAAAAAAEA/v8CAP////8CAP7/AgD//wAAAAAAAAAAAAAAAAEA/v8DAPz/AwD+/wIA/v8CAP7/AgD9/wQA+/8FAP3/AAACAP3/AwD+/wEA//8BAAAA//8BAP//AQD//wAAAQD+/wMA/f8CAP7/AgD//wEA/v8CAP7/AgD//wAAAQD+/wEAAAD//wMA/f8AAAIA/f8EAPz/AwD+/wIA/v8BAAEA/v8CAP7/AQABAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAP//AQAAAAAAAAD//wEA//8BAAAA/v8DAP3/AwD+/wEA//8BAAAA//8CAP7/AQAAAP//AQAAAAAAAAAAAP//AgD//wEA/////wIA//8AAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAD//wEA//8CAP7/AQD+/wMA/v8AAAEA/v8DAP////8AAAIA/v8BAAAA//8CAP7/AQD//wIA/v8AAAIA/f8EAPz/AwD+/wEAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8BAAAA//8BAAAA//8CAP7/AAACAP3/BAD8/wMA/v8BAAEA/f8FAPr/BQD9/wIA//8AAAAAAAAAAAEA//8AAAAAAAABAP//AQD+/wMA/v8AAAEA//8BAP//AQD//wIA/P8EAP3/AwD+/wAAAAAAAAIA/P8FAPv/BAD+/wEA//8BAP//AQD//wEA//8BAP//AQD+/wMA/f8DAP7/AQD//wEA//8BAAAA//8CAP3/AwD+/wIA/v8BAAAA//8CAP7/AgD+/wAAAgD9/wQA/f8BAAAA//8CAP7/AgD//wAAAAAAAAEA//8BAP//AQD//wEA//8BAP//AQD//wEA/v8DAP3/AwD9/wIA//8BAP//AAAAAAAAAAABAP3/BQD7/wMA//8AAAEA//8AAAAAAQD/////AgD+/wEAAQD8/wYA+v8FAPz/AwD+/wIA/v8BAAAA//8DAPz/BAD8/wQA/P8EAP7/AAABAP7/AgD//wEA/v8CAP7/AgD+/wIA/v8BAAAAAAAAAAEA/v8CAP//AAABAP//AAABAP7/AwD9/wEAAQD+/wIA/////wIA/////wIA/v8BAAAA//8CAP7/AgD9/wQA/P8DAP7/AQAAAAEA/v8BAAAA//8DAP3/AQAAAP//AgD+/wIA/f8EAPz/AwD+/wEA//8CAP3/AwD+/wAAAgD9/wMA/f8DAP3/AwD9/wIA//8AAAEA//8AAAEA/v8DAP3/AgD//wAAAQD//wEA/v8CAP//AQD//wEA//8BAP//AAACAP3/AgD//wAAAgD9/wIA//8AAAEAAAD//wEA//8AAAIA/f8DAP3/AwD9/wMA/f8CAAAAAAD+/wQA+/8FAP3/AQD//wIA/f8EAPz/AwD9/wMA/v8BAAAA//8BAAAA//8CAP3/AwD9/wQA/P8CAP//AQD//wIA/f8CAAAA/v8EAPz/AgD//wEAAAAAAP//AQD//wEAAAD//wIA/f8CAP//AAACAP3/AwD9/wIA//8BAP//AQD//wEA//8AAAEA/v8DAP3/AgD/////AgD//wAAAQD+/wIA//8AAAEA//8BAP//AAABAP7/AwD9/wIA//8BAP7/AwD9/wIAAAD//wEA//8BAP7/AwD9/wMA/v///wMA/P8FAPz/AgD//wAAAQD//wEA//8BAP7/AwD9/wIA//8AAAAAAQD+/wIA/////wMA/P8EAP3/AgD+/wIA/v8CAP//AAD//wIA/v8DAP3/AQAAAAAAAQAAAP7/AwD9/wMA/v8AAAIA/f8DAP3/AwD9/wMA/f8CAP7/AwD8/wQA/f8BAAAAAAAAAAAAAAD//wIA/v8BAAEA/f8EAPz/AwD/////AgD9/wQA/P8CAAAA/v8DAP3/AwD8/wQA/P8EAP3/AgD9/wQA/P8DAP////8CAP7/AQD//wEAAAAAAAAA//8BAAAAAAAAAP//AQAAAAAA//8BAP//AAACAPz/BQD7/wUA/P8CAAAA//8CAP7/AAACAP7/AQAAAP7/AwD+/wEA//8AAAEA//8AAAEA/v8CAP//AAABAP//AAAAAAEA//8BAP//AAABAP//AQD//wEAAAD//wIA/f8CAAAAAAAAAP//AQD+/wMA///+/wMA/f8CAAAA/v8DAP3/AwD9/wMA/f8EAPz/AwD9/wMA/v8CAP3/AwD9/wIA//8BAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8BAAAAAAAAAAEA/f8EAPz/BAD8/wMA/////wIA/v8CAP7/AgD+/wIA/v8CAP7/AwD8/wQA/f8BAAEA/v8DAP3/AgD+/wIA//8BAP////8CAP//AAABAP7/AQABAP7/AgD/////AwD8/wQA/f8BAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP7/AgD//wAAAQD9/wUA+/8EAP3/AgD+/wMA/P8EAP3/AgD//wAAAAAAAAEA/v8CAP//AAABAP7/AQABAP7/AgD/////AgD+/wEAAAAAAP//AgD+/wAAAwD7/wUA/P8DAP7/AQAAAAAAAAAAAP//AgD+/wIA/f8EAPz/AwD9/wMA/f8DAP3/AwD9/wMA/P8FAPv/BAD9/wIAAAD//wAAAAAAAAEA//8BAP7/AgD//wAAAQD//wAAAAAAAAAAAQD//wAAAQD+/wMA/f8CAAAA//8BAP//AAABAP//AAABAP//AAABAP7/AgD//wEA//8BAP7/AgD//wEA//8BAP7/AgD//wEAAAD//wAAAQAAAP//AgD+/wEAAAD//wEAAQD9/wMA/v8BAAAA//8CAP7/AQAAAP//AQAAAP//AgD9/wIA//8BAP//AQD//wEA//8BAAAA//8BAP7/AwD+/wIA/P8FAPv/BAD+/wAAAQAAAP7/BAD7/wQA/f8CAP//AQD//wEA//8BAP//AAACAP7/AQD//wEA//8BAP//AQD//wEA//8AAAEA//8CAP3/AwD9/wIAAAAAAP//AgD9/wIAAQD9/wMA/f8CAP//AgD9/wMA/f8CAAAA//8CAP3/AwD+/wEAAAD+/wQA/P8DAP7/AAABAAEA/P8FAPv/BAD+/wEA/v8DAP3/AgD//wEA//8BAP////8DAP3/AgD//wAAAAABAP7/AwD9/wMA/f8CAP//AQD//wEA/v8CAP//AAABAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAAAAD//wEAAAAAAP//AQD//wEA//8BAP//AQD+/wMA/f8DAP3/AgD//wEAAAD//wEA//8BAAAAAAD//wEA//8BAAAA//8AAAEA/v8DAP3/AgD+/wIA//8AAAEA/v8CAP//AAAAAAAAAAD//wIA/f8DAP3/AwD+/wEA//8AAAAAAgD9/wMA/f8CAAAA//8BAP//AQAAAP//AQD//wIA/f8DAP3/BAD8/wMA/f8DAP////8BAP7/BAD7/wQA/f8CAAAA//8BAP//AQAAAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAAAAAAAAAP//AQAAAAAAAAD+/wMA/v8BAP//AQD//wEA//8BAP//AgD9/wMA/f8DAP7/AAABAAAA//8BAP//AQAAAP//AgD9/wQA/P8DAP7/AQAAAAAAAAAAAP//AgD+/wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAEA/v8CAP////8DAPz/BAD8/wUA+/8EAP3/AgD//wEA//8BAAAA//8BAP//AgD9/wQA/P8DAP///v8EAPz/AwD+/wEA//8CAP7/AQAAAP//AgD+/wIA/f8EAPz/AwD+/wEAAAAAAP//AgD9/wQA/P8DAP7/AQAAAP//AQD//wEAAAD//wEA//8BAP//AAABAP//AQD//wAAAAAAAAEA//8BAP//AAABAAAA/v8DAPz/BAD+/wAAAAAAAP//AwD9/wIA/v8CAP7/AgD/////AgD9/wMA/////wIA/P8FAP3/AAACAP3/AwD+/wEAAAD//wIA/v8CAP7/AgD+/wMA/P8DAP//AAABAP7/AgD//wAAAQD+/wIAAAD+/wMA/f8BAAEA//8AAAIA/P8EAP3/AgD//wAAAQD//wEA//8AAAEAAAD//wEA//8BAP//AgD9/wMA/f8DAP7/AQD//wEA//8CAP3/AwD8/wQA/f8CAP////8CAP7/AQABAP7/AgD//wAAAQD+/wMA/f8DAP7/AAABAP//AQD//wEA//8BAP7/AwD9/wMA/f8BAAIA/f8CAP////8DAP3/AQABAP7/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/P8EAPz/BAD8/wQA/f8CAP////8CAP//AAAAAAAAAAAAAAAAAAD//wMA/f8CAP//AAABAP//AAABAP//AAABAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AgD/////AgD+/wIA/v8BAP//AgD+/wEA//8BAP//AQAAAP7/BAD7/wQA/v8AAAIA/f8DAP3/AgAAAP//AgD9/wIAAAD//wEA//8BAAAA//8BAP//AgD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AQD//wAAAAAAAAIA/v8AAAEA//8BAAAA//8BAAAA/v8DAP3/AwD+/wAAAgD9/wIAAAD//wIA/v8AAAIA/f8EAPz/AwD//wAAAAAAAAAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP//AAABAP7/AgD//wAAAAABAP7/AgD+/wIA//8AAAEA/v8CAP//AAABAP//AAAAAAAAAQD+/wMA/P8EAPz/AwD/////AgD9/wMA/v8CAP3/AwD+/wIA//8AAP//AwD8/wQA/v///wMA/P8EAP3/AgD+/wIA//8AAAAAAAABAP7/AwD9/wIA//8AAAEA//8AAAAAAAAAAAAAAAD//wIA/v8CAP////8BAAAAAQD+/wIA/v8BAAEA/v8BAAEA/v8CAP//AAAAAAEA//8BAAAA//8BAAAA//8DAPv/BQD8/wMA/v8CAP7/AQAAAP//AQAAAP//AQAAAP//AQAAAP//AgD+/wEAAQD+/wIA/v8BAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP////8DAPz/BAD9/wEAAQD9/wQA/P8EAPz/AwD+/wEAAQD+/wIA/////wIA/v8CAP7/AQD//wEAAAD+/wQA+/8FAPv/BQD8/wMA/f8CAAAA//8CAP3/AgD//wEAAAD//wEA//8BAP//AQD//wIA/v8BAP//AQAAAP//AgD+/wEAAAD//wEAAAAAAAAAAAD//wIA/v8BAAAA//8BAP//AQD//wIA/f8DAP7/AQAAAP//AgD//wAAAAD//wIA/v8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AQD//wIA/f8DAP3/AgD//wEA/v8DAPz/BAD+/wAAAgD9/wMA/f8CAAAA//8CAP7/AQD//wEAAAD//wIA/f8EAPz/AgD//wIA/v8BAP//AQAAAAAA//8BAAAA//8CAP7/AgD+/wIA/v8BAAEA/v8DAPz/AwD//wAAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAAA//8BAAAA//8CAP3/AgD//wAAAQAAAP7/AgD+/wIA//8AAAAAAAAAAAAAAAABAP7/AgD/////AwD9/wEAAQD9/wUA+/8DAP//AAAAAAAAAAAAAAEA/v8BAAEA/f8EAPz/AwD+/wEA//8BAP//AQD//wAAAQD//wEAAAD+/wMA/f8CAAAA//8BAP//AAACAP3/AwD9/wIAAAD//wEA//8BAP//AQD//wEA//8BAP7/AwD9/wMA/v8AAAEA//8CAP7/AQD//wIA/v8BAP//AQAAAP//AgD9/wQA/P8DAP//AAAAAAAAAAAAAAEA/v8BAAEA/v8CAP//AAAAAAAAAAAAAAAAAAD//wMA/P8DAP//AAAAAAEA/f8FAPv/BAD9/wIA//8BAP7/AwD9/wMA/f8CAP7/AwD9/wIA//8AAAEA//8BAP//AQD//wEA//8AAAIA/P8EAP3/AgD//wAAAAABAP//AQD//wEA//8BAP7/BAD7/wQA/f8CAP//AQD+/wIA//8BAP7/AwD8/wUA+/8DAP//AAABAP//AAABAP//AAABAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8BAAEA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wIA/f8EAPz/AgAAAAAAAAD//wEA//8CAP7/AAABAAAA//8BAP//AQAAAP7/AgD//wEA//8AAAEA//8AAAIA/P8GAPr/BAD/////AgD+/wEAAAAAAP//AgD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD//wAAAAD//wIA/v8CAP7/AQAAAAAA//8CAP7/AgD/////AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD//wAA//8BAAAAAAAAAP//AQD//wIA/f8EAPz/AwD+/wEAAAAAAP//AgD+/wIA/v8AAAIA/v8CAP3/AgAAAAAA//8BAP7/BAD8/wIA//8BAP//AgD9/wIAAAD+/wMA/v8AAAEA/v8DAP3/AwD9/wIA//8BAP7/BAD6/wYA+/8EAP7/AAAAAAAAAQD+/wMA/P8EAP3/AQABAP7/AgD+/wEAAAABAP7/AgD+/wEAAQD+/wEAAAAAAAEA/v8BAAAAAAABAP7/AwD9/wMA/f8CAAAAAAD//wEA//8BAAAAAAD+/wQA+/8FAP3/AAACAP3/AwD9/wMA/v8BAAAA/v8EAPv/BQD8/wMA/v8BAP//AQAAAP//AQAAAP//AgD9/wIAAAD//wEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wIA/v8BAP//AQAAAAAA//8BAP//AQAAAP7/AwD9/wMA/v8AAAIA/P8FAPz/AwD+/wEA/v8DAP7/AQAAAP//AQAAAP7/BAD7/wUA/P8BAAIA/P8EAP3/AgD+/wMA+/8GAPr/BQD9/wEAAQD9/wMA/v8CAP7/AgD+/wEAAAAAAAAA//8CAP3/BAD9/wEAAAAAAAAAAAABAP7/AgD/////AwD9/wIA//8AAAEA/v8CAP//AAACAPz/BAD9/wEAAgD8/wQA/f8CAP//AAAAAAAAAAABAP//AQD//wAAAgD9/wQA+/8FAPz/AgAAAP//AgD+/wEA//8CAP7/AgD+/wEAAQD9/wQA/P8DAP////8CAP7/AgD+/wIA/v8DAP3/AgD//wAAAQD//wEA//8BAP//AAABAP//AQD//wEA//8BAP//AQAAAP//AQD//wIA/v8CAP3/AwD+/wEAAQD+/wIA/f8DAP7/AgD+/wIA/f8DAP7/AQAAAAAA//8BAAAA//8BAAAA//8BAP//AQAAAP//AgD9/wMA/v8BAP//AgD9/wMA/f8DAP3/AwD9/wMA/v8BAAAA//8CAP7/AgD//wAAAAABAP//AAAAAP//AwD9/wIA/v8BAAAAAAABAP//AAAAAAAAAAACAP3/AgD//wEA//8CAP3/AgAAAP7/AwD+/wAAAgD8/wQA/f8CAP//AQD+/wMA/P8EAPz/BAD9/wIA/v8CAP//AAAAAAAAAAACAP3/AwD9/wIA//8BAP//AQD+/wIA/v8DAPz/BAD8/wMA/////wIA/v8CAP7/AgD+/wIA/v8BAAEA/f8EAPz/AwD+/wIA/v8CAP7/AQAAAAAAAAAAAAAA//8CAP7/AgD//wAA//8DAPz/BAD9/wEAAAAAAAAAAAABAP7/AgD//wAAAAABAP7/AwD9/wIA/v8DAP3/AwD+/wAAAQAAAP//AgD+/wEAAAD//wEA//8CAP3/AwD9/wMA/f8DAP3/AwD+/wEA//8BAAAA//8CAP7/AQAAAP//AwD8/wMA/f8DAP////8BAAAA/v8EAPz/AwD/////AgD+/wIA/v8BAAAAAAAAAP//AQD//wEA//8BAP//AQD//wAAAQD+/wMA/f8DAP3/AgD//wEAAAD//wAAAQD//wIA/f8DAP3/AwD9/wMA/v8AAAEA/v8DAP3/AgD+/wIA/v8DAP3/AgD+/wIA/v8CAP////8CAP////8CAP3/AwD+/wIA/f8EAPz/AwD+/wEAAAAAAAAA//8CAP7/AQD//wEAAAAAAP//AQD//wEAAAD//wIA/v8BAAAA//8CAP7/AgD//wAA//8CAP7/AgD+/wEAAQD+/wIA/f8DAP7/AgD//wAA//8CAP7/AgD+/wEAAAAAAAAA//8BAAAAAAAAAAAAAAAAAAEA/v8CAP7/AwD9/wIA/v8CAP//AQD+/wMA/P8EAP3/AgD//wAAAAABAP7/AgD+/wEAAQD+/wIA//8AAAAAAAABAP//AQD+/wIA//8AAAAAAQD+/wMA/P8EAP7/AQD//wEA//8CAP7/AQAAAP//AgD9/wMA/f8DAP7/AAABAP//AAABAP//AAACAP3/AgD//wAAAQD//wEA//8BAP//AQD//wEAAAD//wEAAAD//wIA/f8DAP7/AgD+/wEAAAAAAAAAAAAAAAAAAQD//wAAAQD+/wMA/f8DAP3/AgD//wAAAQD//wAAAQD+/wIA//8AAAAAAAABAP3/BQD6/wUA/f8CAP7/AwD9/wIA//8AAAEA//8BAP//AAABAP//AAABAP7/AgD//wAAAAAAAAAAAQD+/wEAAQD+/wMA/f8BAAEA/v8CAP//AAABAP7/AwD9/wIA//8AAAEA//8AAAEA//8AAAEA/v8DAP3/AwD9/wIA/v8CAP7/AgD//wAAAAD//wEAAAAAAAAA//8CAP3/AwD9/wMA/v8BAP//AgD9/wMA/v8AAAMA+/8FAPz/AwD+/wEA//8CAP3/BAD8/wIAAQD+/wIA/////wIA//8AAAAAAAAAAAAAAAD//wIA/v8BAAAA//8CAP7/AQD//wIA/v8CAP7/AAACAP3/BAD7/wUA+/8EAP3/AgD//wAAAQD+/wMA/f8CAP7/AwD9/wMA/f8CAAAA//8BAP//AQAAAAAA//8CAPz/BQD7/wUA+/8EAPz/AwD//wAAAAAAAAAAAAABAP7/AgD+/wMA/P8FAPr/BQD9/wIA//8AAAAAAAAAAAAAAQD+/wIA//8AAAEA//8AAAIA/f8DAP3/AgD//wEA//8AAAAAAQD//wAAAAAAAAAAAQD+/wIA//8AAAAAAAAAAAEA/v8CAP//AAABAP//AAACAP3/AwD+/wEA//8CAP3/AwD+/wAAAQD//wAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP//AAAAAAEA/v8CAP7/AgD//wAA//8CAP//AAAAAP//AgD//wAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAAA//8CAP7/AgD9/wMA/v8BAAEA/f8DAP7/AQAAAAAA//8BAAAAAAAAAP//AQAAAAAAAAAAAP//AgD+/wEAAAD//wEA//8BAP//AQD//wAAAQD//wAAAQD//wEA//8BAP7/AwD9/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AAABAP//AAABAP//AgD9/wIA//8AAAEA/////wMA/P8DAP7/AQAAAAAA//8CAP7/AQAAAP//AgD//wAAAAAAAP//AgD//wAAAQD+/wIA//8AAAAAAQD//wEA//8AAAAAAAABAP//AAAAAAEA/v8DAPz/BAD9/wIA//8BAP//AQD//wEAAAD//wIA/v8CAP3/AwD+/wEAAAD//wEAAAD//wEAAAD//wIA/f8DAP7/AQAAAP7/AwD9/wMA/v8BAP7/AwD9/wQA+/8FAPv/BAD+/wAAAgD8/wUA+/8EAP3/AwD+/wEA//8AAAIA/v8BAP//AQD//wIA/f8CAAAA/v8EAPv/BAD9/wIA//8BAP//AQD//wEA//8BAP//AQAAAP//AQD//wAAAQD//wEA//8BAP//AAACAP3/AwD9/wIAAAAAAP//AQD//wEAAAAAAP//AQAAAAAAAAAAAP//AgD+/wIA/////wIA/v8BAAEA/v8BAAEA/v8BAAAA//8CAP7/AQD//wEAAAD//wEAAAD//wIA/f8EAPz/AwD+/wEAAAAAAP//AgD+/wIA/v8CAP7/AwD9/wIA//8AAAEA//8BAP//AAABAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQAAAP//AQD//wIA/f8DAP3/AwD+/wAAAQD+/wMA/f8CAP////8DAP3/AgD//wAAAQD//wEA/v8DAP3/AgD//wEA//8AAAAAAQD//wIA/P8FAPv/BQD8/wIAAAD//wIA/f8DAP3/AwD+/wEA//8BAP//AQD//wAAAQD//wAAAAAAAAEA/v8CAP3/BAD8/wQA/P8DAP7/AgD+/wIA/v8BAAEA/v8DAPz/BAD9/wIAAAD+/wMA/f8CAP//AAABAP7/AgD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8CAP7/AgD+/wIA/v8DAPz/AwD//wAAAQD+/wEAAQD+/wIA/////wMA/P8EAPz/BAD8/wUA+/8DAP7/AgD//wAAAAAAAAAAAQD9/wQA/f8CAP////8DAP3/AgD//wAAAQD//wAAAAABAP//AQD+/wEAAAABAP7/AgD9/wMA//8AAAAAAAD//wMA/P8EAP3/AgD+/wIA/v8CAP//AAAAAAAAAAABAP7/AwD8/wQA/f8BAAEA/v8DAPz/BAD8/wQA/f8CAP7/AgD+/wIA/v8CAP7/AQABAP3/BAD8/wMA/////wIA/v8BAAAAAAD//wIA/v8BAAAA//8BAAAAAAAAAAAA//8CAP7/AgD/////AgD+/wEAAQD+/wIA/v8BAAAAAAABAP7/AQAAAAAAAAABAP3/BAD9/wEAAQD9/wQA/P8DAP//AAD//wIA/v8CAP////8DAPz/BAD8/wQA/f8DAPz/BAD9/wIA//8AAAAAAQD//wAAAAAAAAEA//8BAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wEAAQD+/wIA/v8CAP7/AgD+/wEAAQD+/wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAEA//8AAAAAAAABAP//AAAAAP//AgD+/wEAAAD//wIA/f8DAP3/BAD8/wMA/v8BAAAAAAD//wIA/v8CAP7/AQABAP7/AQAAAP//AwD8/wMA/v8BAAEA/v8BAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAAAAAAAA//8BAAAAAAAAAP//AgD+/wIA/v8BAAAAAQD+/wIA/f8EAP3/AgD/////AgD+/wMA/P8FAPn/BwD7/wMAAAD+/wIA/v8CAP//AAABAP7/AgD+/wIA//8AAAAAAQD+/wIA/////wMA/f8BAAAA//8CAP7/AgD9/wQA+/8FAPz/AwD+/wEA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AgD9/wMA/f8CAAAAAAD//wEA/v8DAP////8CAP3/AwD+/wEAAAD//wIA/f8DAP3/AwD+/wEAAAD//wEA//8CAP7/AQAAAP//AQD//wIA/f8EAPz/AgAAAP//AQAAAP7/BAD7/wUA/P8CAAAA//8BAP//AQD//wIA/f8CAAAA/v8DAP3/AwD9/wMA/f8CAAAA//8BAAAA//8BAP//AQAAAAAA//8AAAEA//8BAP//AAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA//8AAP//AgD+/wIA//8AAAAAAQD9/wUA+/8EAP7/AAABAP//AAABAP//AQD//wAAAQD//wEA//8AAAEA//8BAP7/AgD//wAAAQD+/wIA//8AAAAAAAAAAAEA/////wMA/P8EAP3/AgD//wEA/v8BAAIA/P8FAPr/BgD8/wIA//8AAAAAAQD//wAAAQD+/wMA/f8BAAAAAAABAP7/AgD+/wIA//8AAAAAAQD+/wMA/f8CAP//AAAAAAAAAAABAP7/AQAAAAAAAQD//wAAAAAAAAAAAAABAP////8CAP7/AQABAP3/AwD//wAAAAAAAAAAAQD+/wMA/P8EAP7/AAABAP7/AwD8/wQA/f8CAP//AAD//wIA//8AAAAAAQD+/wIA//8AAAEA//8AAAEA//8AAAAAAQD//wEA/v8CAP//AAABAP7/AwD8/wQA/P8EAP3/AgD//wAAAQD//wEA//8BAP//AQD//wEA//8AAAAAAQD+/wMA/P8EAP3/AgD//wAAAAABAP7/AwD9/wIA/v8CAP//AQD//wAAAAAAAAEA/v8DAPz/BQD7/wQA/P8FAPv/BAD9/wIA//8AAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAD//wMA/P8DAP7/AQAAAAAAAAD//wIA/v8BAAEA/f8DAP//AAABAP3/AwD+/wMA/P8EAPz/AwD+/wEAAAAAAAEA/f8DAP7/AgD//wEA/v8CAP////8DAP3/AgD/////AgD//wAAAAABAP7/AgD/////AwD9/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP7/AQAAAP//AQAAAP//AgD+/wEAAAD//wEAAQD+/wEA//8AAAIA/v8BAP//AAABAP//AgD9/wMA/v8AAAIA/f8DAP7/AQD+/wMA/f8CAP//AQD+/wMA/f8CAP//AQD//wEAAAD//wEAAAD//wIA/v8BAAAAAAAAAAAA//8CAP7/AgD/////AgD//wAAAAABAP3/BQD6/wYA+/8DAP//AAAAAAAA//8CAP7/AgD+/wEA//8CAP3/BAD8/wQA/f8BAAAAAAAAAAEA/v8DAP3/AgD//wEA//8BAAAA//8CAP3/AwD9/wQA/P8CAP//AQD//wIA/P8FAPv/BAD+/wEA//8CAPz/BgD6/wQA/////wIA/v8CAP7/AgD+/wEAAAAAAP//AgD9/wMA/f8DAP7/AQD//wIA/f8EAPz/AwD+/wIA/v8CAP////8CAP7/AgD+/wIA/v8BAAAA//8CAP////8CAP7/AQABAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/v8CAP//AQD+/wIA//8AAAEA/v8DAPz/BAD9/wEAAQD+/wIA//8AAAAAAAD//wIA//8AAAAA//8CAP7/AgD//wAAAAAAAAAAAQD//wAAAQD+/wMA/f8CAP//AQD+/wMA/f8CAAAA/v8CAP//AQD//wEA/v8DAP3/AwD+/wEA//8BAP//AQAAAP//AQD//wEA//8BAP//AQD//wEA//8BAP7/BAD7/wQA/f8BAAEA//8AAAAA//8BAAEA/v8CAP7/AgD//wAAAAAAAAEA//8BAP//AAAAAAAAAgD9/wIA//8AAAIA/f8DAP7/AQD//wEAAAAAAP//AQD//wEA//8BAAAA//8BAP//AgD+/wIA/v8BAAEA/f8FAPr/BQD9/wEAAQD+/wEAAAD//wIA/v8CAP3/AwD+/wIA/v8CAP3/AwD/////AgD9/wMA/v8BAP//AQAAAAAAAAAAAAAAAAABAP7/AgD//wAAAAABAP7/AgD/////AwD8/wQA/f8CAP////8DAPz/BAD9/wEAAAABAP3/AwD///7/BQD6/wUA/f8BAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP//AAABAP//AAACAPz/BQD8/wIAAAD+/wMA/f8DAP3/AwD+/wAAAQD//wEAAAD//wEAAAD//wEAAAD//wIA/v8BAP//AQD//wIA/v8BAP7/AgD//wEA//8AAAAA//8DAP3/AgD+/wIA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP////8CAP7/AQAAAP//AQAAAAAA//8CAP3/AwD+/wEAAAD//wIA/f8DAP7/AQAAAAAAAAAAAAAA//8CAP7/AQAAAAAA//8BAP//AQAAAP//AQAAAAAA//8CAP7/AQABAP7/AgD/////AgD+/wIA//8AAAEA/v8BAAAAAAAAAAAAAAD//wEA//8BAP//AQD//wAAAAABAP7/AwD8/wMA//8AAAAAAAAAAAAAAQD+/wIA//8AAAAAAQD+/wMA/f8CAP7/AgD//wAAAQD+/wIA/v8CAP//AAAAAAAAAAABAP7/AQAAAAAAAQD+/wEAAQD9/wUA+v8GAPv/AwD+/wMA/P8EAP3/AQAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8BAAAAAAD//wIA/f8EAPz/BAD8/wMA/v8BAAAAAAAAAP//AgD+/wEAAAAAAAAAAAAAAP//AgD/////AgD+/wEAAQD9/wQA/P8EAPz/BAD8/wMA/v8BAAAA//8BAP//AQD//wEA/v8DAP3/AwD9/wMA/f8DAP7/AQD//wEA//8CAP3/AgD//wEA//8AAAAAAQD//wAAAQD+/wMA/f8CAP7/AwD9/wIA//8AAAEA//8BAP//AQD//wAAAQD//wAAAAAAAAAAAAAAAP//AgD+/wEAAQD9/wQA/P8DAP7/AQD//wIA/v8BAP//AQD//wIA/v8BAP//AgD+/wIA/v8AAAIA/v8BAAAA//8BAP//AQD//wIA/f8DAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAA//8CAP7/AgD+/wEAAAAAAAEA/v8BAAAAAAABAP////8BAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8BAAEA/v8CAP3/AwD+/wIA/v8CAP3/BAD7/wUA/P8DAP7/AAACAP3/AgAAAP7/BAD8/wMA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wEAAAD+/wMA/f8CAAAA/v8CAP7/AQABAP//AAAAAAAAAAABAP7/AgD//wEA//8BAP//AQD+/wMA/v8AAAEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAQD//wAAAQD+/wIAAAD+/wMA/P8DAP////8DAPv/BgD6/wUA/P8DAP7/AgD9/wMA/v8AAAIA/f8CAP//AQD//wIA/f8CAAAA//8BAAAA//8CAP7/AAABAP//AgD+/wEA//8AAAEA//8BAAAA/v8DAP3/AwD9/wMA/f8DAP7/AQD//wEA//8CAP7/AQD//wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD9/wMA/v8BAP//AgD9/wQA/P8CAAAA//8BAAAA//8AAAEA//8BAP//AAAAAAAAAQD//wAAAAD//wIA/v8DAPz/AwD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8CAP7/AQABAP7/AgD+/wIA/v8CAP//AAAAAAAAAAABAP//AAAAAAEA/v8DAP3/AgD//wAAAAAAAAEA//8AAAAAAAAAAAEA//8AAAAAAQD+/wIA/v8CAP//AAABAP3/BAD9/wIAAAD+/wIA/v8CAP//AQD+/wIA/v8BAAEA/v8DAPz/AwD+/wIA//8AAAAA//8CAP7/AQAAAAAA//8CAPz/BQD8/wIAAAD//wEAAAD+/wMA/v8BAAAAAAD//wIA/f8DAP7/AgD+/wAAAQD//wIA/v8BAP//AQD//wIA/v8BAP//AQAAAP//AQAAAAAAAAAAAP//AQABAP7/AgD/////AwD8/wQA/f8DAP7/AQD+/wMA/f8DAP7/AAABAP//AQAAAP//AQD//wIA/f8DAP7/AQAAAP7/AwD9/wMA/v8BAP//AQD//wEAAAAAAP//AgD8/wUA/P8DAP3/AgD//wAAAQD//wAAAAAAAAAAAgD8/wMA//8BAP//AAAAAAAAAQD+/wEAAAAAAAEA/f8DAP7/AgD+/wIA/v8CAP////8CAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP////8CAP7/AgD/////AwD8/wUA+/8DAAAA/v8DAP3/AgD//wEA//8AAAEA//8BAAAA/v8DAP3/AgAAAP7/AwD9/wIA//8BAP7/AwD9/wIA//8AAAAAAQD+/wMA/P8DAP7/AgD+/wMA/P8DAP//AAABAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQD+/wMA/f8CAAAA/v8DAP3/AgD//wAAAQD+/wMA/f8CAP//AAAAAAEA//8BAP//AAABAP//AgD9/wIA//8BAP//AgD8/wUA/P8CAP//AQD//wIA/v8BAAAA//8CAP//AAAAAP//AgD//wAAAAAAAAAAAQD+/wIA//8AAAEA/v8BAAEA//8AAAEA/f8DAP//AAABAP3/BAD7/wYA+v8FAPz/AwD9/wMA/v8BAP//AAABAP//AAABAP//AAABAP7/AwD9/wMA/f8CAP//AAABAP//AAABAP3/BAD9/wMA/f8CAP7/AgD//wEA/v8DAP3/AgD//wAAAAABAP7/AwD9/wIA/////wMA/P8EAP3/AgD+/wIA/f8DAP////8CAP3/AwD+/wEAAAD//wIA/f8DAP7/AQAAAP//AQD//wEA//8BAP//AQD//wEA/v8DAP7/AQAAAP7/AwD9/wQA+/8FAPz/AwD9/wMA/v8BAAEA/P8FAPz/AwD+/wEAAAD//wEA//8BAP//AQD//wEA//8AAAAAAQD//wEA/v8BAAEA//8BAP7/AQABAP//AQD//wAAAQD//wEA/v8DAP3/AgD//wAAAQD//wAAAAABAP7/AgD//wAAAQD+/wIA//8BAP7/AwD9/wMA/f8CAP//AAABAP//AAABAP7/AwD9/wIA//8AAAEA/v8DAP3/AwD9/wMA/v8BAP//AQD//wIA/f8DAP3/AgD//wEA//8BAP7/AwD9/wMA/f8DAP3/AgD//wAAAgD9/wIA//8BAAAA//8BAP//AgD+/wIA/f8DAP7/AQD//wIA/f8DAP7/AAACAP7/AQAAAP//AQAAAAAA//8CAP7/AgD//wAAAAABAP7/AwD8/wQA/f8CAP//AAAAAAEA/v8DAPz/BAD8/wMA/////wIA/f8DAP7/AgD+/wEAAAD//wIA/v8BAAAA//8BAP//AQAAAP//AQAAAP7/BAD7/wUA/P8CAAAA//8BAP//AAABAP//AAABAP3/BQD6/wYA+v8GAPv/AwD/////AwD9/wIA/v8CAP7/AwD8/wQA/P8EAPz/BAD8/wQA/f8BAAAA//8CAP//AAAAAP//AgD//wAAAAAAAAAAAAD//wIA/v8BAAAA//8BAAAAAAAAAAAA//8BAAEA/f8DAP7/AQAAAP//AQAAAP//AgD9/wMA/v8AAAIA/f8DAP7/AAACAP3/AwD+/wEAAAD//wEAAAD//wIA/f8CAAEA/f8DAP3/AwD+/wEAAAD+/wMA/f8CAP//AAAAAAAAAAAAAP//AgD+/wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/v8BAAAA//8DAPz/AwD+/wEAAAAAAP//AQAAAP//AgD+/wEA//8BAP//AQAAAP//AQD//wEA//8CAP3/AgAAAP//AQD//wAAAAABAP7/AwD8/wMA//8AAAAAAQD+/wIA//8BAP7/AwD8/wQA/f8CAP7/AgD+/wIA/////wIA//8AAAEA/////wMA/f8CAP//AAAAAAEA/v8CAP//AQD//wAAAAABAAAA//8BAP7/AwD9/wIAAAD+/wMA/f8CAP//AQD//wEA//8AAAIA/f8DAP7/AAACAP3/AwD+/wEA//8BAP//AgD9/wMA/v8BAAAA//8CAP7/AgD+/wIA//8AAAAAAQD//wAAAAAAAAEA/v8DAPz/BAD9/wEAAQD//wEA/////wIA//8BAP////8DAPz/BQD6/wYA/P8CAP//AAABAAAA//8AAAEA//8BAAAA/v8CAAAA/v8DAP3/AgAAAP7/AwD8/wUA+/8EAP3/AQABAP//AAABAP7/AgD//wAAAAAAAP//AgD9/wQA+/8FAPz/AwD+/wEAAAAAAAAAAAAAAAAAAQD9/wQA/P8DAP///v8EAPz/AwD+/wAAAgD+/wEAAAD//wIA/v8BAAAAAAAAAP//AgD+/wIA/v8CAP3/BAD8/wMA/////wEAAAAAAP//AgD+/wEAAQD9/wQA/f8BAAEA/f8FAPr/BQD9/wEAAQD9/wMA/v8BAAAA//8BAAAA//8BAP//AQD//wEA//8BAP//AAAAAAEA//8BAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wAAAAABAP//AAAAAAAAAQD/////AgD//wAAAAAAAP//AgD9/wMA/f8EAPv/BQD8/wMA/v8BAP//AgD9/wQA/P8DAP7/AAABAAAA//8CAP3/AgAAAP//AQAAAP//AQAAAP//AQAAAP7/BAD7/wQA/f8DAP3/AwD9/wMA/v8CAP3/BAD8/wQA/f8BAAAAAAABAP7/AgD+/wEAAQD+/wIA//8AAAAAAQD+/wIA/v8DAP3/AwD9/wIAAAD//wEAAAD//wEA//8BAAAA//8BAP//AAACAP3/AwD9/wIAAAD//wEA/v8DAP3/AwD9/wIA//8BAP//AQD+/wMA/f8EAPv/BAD9/wMA/v8AAAAAAAAAAAAA//8CAP7/AQAAAP//AgD+/wEAAAAAAAAA//8CAP3/AwD+/wIA/v8BAP//AgD//wAA//8CAP7/AgD+/wEAAQD+/wIA/v8BAAAAAAD//wIA/v8CAP7/AAACAP3/BAD9/wAAAgD9/wIAAQD9/wMA/v8AAAIA/v8BAAAA//8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAQD9/wQA/P8EAPz/AwD+/wEAAQD+/wIA/v8CAP7/AwD+/wAAAAAAAAEAAAD//wAAAQD+/wMA/f8CAP//AAABAP7/AgD+/wIA//8BAP//AAAAAAEA//8CAP3/AwD+/wAAAgD+/wEAAAD//wEAAAD//wEA//8BAP//AQD+/wIA//8AAAEA/v8CAP////8DAPz/BAD9/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAA//8CAP7/AQAAAP//AgD9/wMA/v8AAAEA/v8CAAAA/v8CAP7/AgD//wEA//8AAAIA/P8EAP3/AgAAAP//AAABAP//AQAAAP//AQD//wIA/f8DAP3/AwD9/wMA/f8DAP7/AAABAP//AQAAAP//AQD//wEAAAAAAP//AQD//wIA/v8BAAAA//8CAP3/AwD9/wQA+/8EAP7/AAABAP//AQD//wEA//8BAP//AQD//wIA/P8GAPj/CQD4/wYA/P8CAAAA//8BAP//AQD//wIA/f8DAP7/AQD//wEAAAD//wIA/f8CAAAA//8BAP//AQD+/wMA/P8EAP3/AgD//wAAAAAAAAAAAAAAAAAAAAD//wEAAAAAAP//AgD9/wQA/f8CAP7/AgD+/wIA/////wIA/v8BAAAA//8BAAAAAAD//wIA/f8DAP7/AQD//wIA/f8CAAAA//8CAP7/AQAAAAEA/v8CAP//AQD+/wIA/v8CAP////8CAP7/AgD9/wMA/v8BAAAA//8AAAEA//8BAAAA//8BAP//AAACAP3/AwD+/wAAAQD+/wMA/f8DAP3/AgD//wAAAQD//wEA//8BAP//AQAAAP//AQAAAAAAAAAAAAAAAAAAAAEA//8BAP7/AwD8/wUA+/8EAP3/AwD8/wQA/f8CAP//AAD//wMA/P8EAPz/AwD//wAA//8CAP7/AwD8/wMA/v8CAP//AAAAAAEA/v8DAP3/AgD//wAAAAABAP7/AgD+/wEAAAD//wIA/v8BAAAAAAAAAP//AgD+/wMA/f8BAAAAAQD//wAAAAAAAAEA//8AAAEA/v8DAP3/AgAAAP7/AwD9/wMA/v8AAAEA//8BAAAA/v8DAP3/AgD//wEA//8BAP7/AgD//wEA//8AAAEA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP7/AgD9/wMA//8AAAAA//8CAP7/AgD9/wMA/v8CAP7/AQD//wIA/v8CAP7/AgD+/wMA/P8EAPz/AwD//wAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEA//8CAP7/AgD9/wMA/v8CAP7/AQD//wEAAAAAAP//AQD//wIA/v8BAP//AQD//wEAAAD+/wMA/f8CAP//AAAAAAAAAAABAP//AAAAAAEA//8BAP//AAACAP7/AQD//wAAAAABAAAA/v8DAPz/BAD9/wIA//8AAAEA/v8CAP//AAAAAAAAAAAAAAEA/v8CAP//AAABAP//AAABAP7/AwD9/wMA/f8CAP//AQAAAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AAACAP7/AAACAPz/BQD8/wIAAAD//wEA//8BAP//AgD9/wMA/f8CAP//AQAAAP//AQD//wAAAgD+/wEA//8BAAAA//8BAP7/AwD+/wEA//8AAAEA//8CAP3/AwD9/wMA/////wEA//8BAAAA//8AAAEA//8BAP7/AgD+/wMA/f8CAP//AAAAAAEA/v8DAPz/AwD+/wIA/////wEA//8CAP7/AQAAAP7/BAD8/wIAAAD//wEA//8BAP//AQAAAP//AQAAAP//AQAAAAAA//8CAP3/AwD/////AgD9/wQA/P8EAP3/AQAAAAAA//8DAPv/BgD6/wUA/f8AAAMA/P8EAP3/AQABAP//AAABAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP//AAABAP////8CAP//AAABAP7/AQABAP7/AgD//wAAAAABAP3/BAD9/wIA/v8BAAAA//8DAPz/AwD//wAAAAABAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AgD+/wAAAgD+/wIA/v8BAAAA//8CAP7/AgD/////AQABAP7/AgD/////AgD+/wEAAQD9/wQA/P8DAP7/AgD//wAA//8BAAEA//8AAAAAAAAAAAEA/v8CAP//AAAAAAAAAQD9/wQA/f8BAAEA/v8CAP7/AgD+/wMA/f8BAAAA//8DAPz/BAD8/wMA/v8BAAAAAAD//wIA/f8DAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAP//AgD9/wQA/P8DAP3/AwD+/wEAAAD//wIA/v8BAAAAAAAAAP//AQABAP3/BAD7/wUA/P8EAPz/AwD+/wEAAAAAAP//AgD+/wIA/f8DAP7/AgD/////AQD//wIA/f8EAPv/BAD///7/BAD7/wUA/P8EAPv/BQD7/wUA/f8BAP//AQD//wIA/v8AAAIA/v8CAP3/AwD9/wMA/v8AAAEA//8BAP//AAAAAAEAAAD//wEA//8AAAIA/f8DAP7/AQAAAP//AQAAAAAA//8CAP3/AwD+/wEA//8BAP//AgD+/wEAAAD//wIA/v8CAP7/AgD+/wIA/v8CAP//AQD+/wMA/P8FAPz/AwD9/wIA//8AAAEA/v8CAP7/AgD+/wIA/v8CAP7/AgD//wAAAQD9/wQA/P8EAP3/AQAAAP//AQAAAP//AgD9/wQA/P8DAP7/AQABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAD//wIA/v8BAAAA//8BAAAA//8CAP7/AgD+/wEAAAD//wIA/v8BAAAAAAD//wIA/f8DAP7/AQAAAAAA//8BAAAA//8CAP3/AwD+/wEA//8BAAAA//8BAP//AQAAAP//AQAAAP//AgD9/wIAAAD//wEA//8AAAEA//8AAAEA/v8CAP////8DAPz/BAD8/wMA/v8CAP7/AgD9/wMA/v8BAAAAAAD//wEAAAD//wIA/v8CAP////8CAP7/AwD9/wIA/v8BAAAAAAAAAAAAAAD//wIA/v8BAAEA/v8CAP7/AQAAAAAAAAAAAAAA//8CAP3/BAD8/wQA/f8BAAAAAAAAAAEA//8AAAAAAAABAP//AAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AQABAP7/AgD+/wIA/v8CAP//AAAAAAAAAAABAP//AAAAAAAAAQD//wEA/v8CAP//AAABAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAAAAP//AQAAAAAAAAD//wEAAAD//wEAAAD//wIA/f8DAP7/AQAAAAAAAAAAAAAAAAAAAAEA/v8DAPz/AwD//wAAAQD9/wQA/P8EAP3/AQABAP7/AgD//wAAAAAAAAEA//8AAAAAAAABAAAA//8AAAEAAAD//wEA//8BAAAA//8AAAIA/f8DAP7/AQAAAAAAAAAAAP//AgD9/wQA/P8CAAAA//8CAP7/AQD//wEAAAAAAAAA//8CAP3/AwD+/wAAAgD9/wMA/f8DAP3/AgD//wAAAQD//wAAAQD//wAAAQD//wAAAgD9/wMA/v8AAAIA/v8BAP//AQD//wIA/v8AAAEA//8AAAEA/v8CAP////8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8BAAAA//8BAAAA//8CAP7/AQAAAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8DAPz/BQD7/wQA/v8AAAIA/f8DAP3/AwD+/wEAAAD//wEAAAD//wIA/v8BAP//AQAAAP//AQD//wIA/v8BAP//AQABAP7/AQAAAAAAAAAAAP//AgD/////AwD8/wQA/f8BAAAAAAAAAAAAAAD//wEAAAD//wIA/v8BAAEA/f8EAP3/AgD+/wIA/v8DAP3/AgD//wAAAQD//wEA//8BAP//AAACAPz/BQD7/wQA/f8CAP//AAABAP7/AgAAAP7/AwD8/wQA/v8AAAEA//8AAAEA/v8CAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8CAP7/AgD+/wIA/////wIA/f8EAP3/AQABAP3/BAD8/wQA/f8BAAEA/v8CAP//AAAAAAAAAAAAAAEA/v8BAAAAAAAAAAAAAAAAAAAAAAD//wIA//8AAP//AgD9/wQA/P8DAP////8BAP//AgD+/wIA/v8BAAEA/v8CAP7/AQAAAAAAAAD//wEA//8BAAAA//8BAP//AQAAAP//AQD//wEAAAD//wAAAQD//wIA/v8BAP//AQD//wIA/f8EAPv/BQD8/wIAAQD9/wMA/v8AAAIA/f8DAP3/AgAAAP//AAABAP7/AwD9/wIA//8BAP//AAABAP//AQAAAP//AgD9/wMA/f8DAP7/AQD//wEA/v8DAPz/BAD9/wIA/v8CAP7/AwD8/wMA/v8CAP//AAAAAAAAAAD//wIA/v8DAP3/AQD//wIA/v8CAP//AAAAAAAAAAAAAAEA/v8CAP//AAABAP7/AwD8/wUA+v8HAPn/BgD7/wMA//8AAAEA/v8CAP7/AgD+/wMA/P8FAPr/BQD+////AwD9/wIA//8AAAAAAQD+/wMA/f8CAP//AAAAAAAAAAAAAAEA//8AAAEA//8AAAEAAAD//wEA//8AAAEA//8BAP7/BAD6/wYA+/8DAP//AAABAP7/AQABAP//AAABAP7/AwD+/wEA//8BAP//AAABAP//AAABAP7/AgD//wAAAAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAAAAAQD+/wIA/////wMA/P8EAP3/AQAAAAAA//8BAP//AAABAP7/AwD8/wQA/P8DAP//AAAAAAAA//8CAP7/AgD+/wIA/v8CAP//AAABAP7/AgAAAP7/AwD9/wIA//8AAAEA//8BAP7/AgD//wEAAAD//wAAAQD+/wQA+/8EAP3/AgD//wEA//8AAAEA//8BAP//AAABAAAA/v8DAPz/BQD7/wUA+/8FAPz/AgAAAP//AgD+/wEAAAD//wIA/v8CAP////8CAP7/AQABAP3/BAD8/wIAAAD//wEA//8AAAEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAEA/v8BAAEA/v8DAP3/AgD//wAAAQD//wEA//8AAAEAAAD+/wMA/P8FAPv/BAD9/wIA//8AAAAAAAABAP7/AwD8/wQA/P8DAAAA/v8CAP7/AQABAP7/AQAAAP//AQAAAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8CAP//AQD//wIA/f8DAP7/AQD//wIA/f8EAPz/AgAAAP//AgD9/wMA/f8DAP7/AAABAP//AQD//wEA/v8EAPv/BAD+/wAAAQD//wAAAQD//wAAAAAAAAAAAQD//wAAAAAAAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wQA+/8EAP3/AgAAAAAA//8BAAAA//8CAP//AAAAAAEA/v8DAP3/AgD//wEA//8AAAAAAQD//wEA//8AAAEA//8BAP//AQAAAP7/AwD8/wUA/P8CAP//AAAAAAIA/P8FAPv/BQD7/wUA+/8EAP7/AQAAAP//AQD//wEAAQD+/wEA//8BAAAAAAD//wEAAAD//wIA/f8DAP7/AQD//wEA//8BAP//AQD//wAAAgD9/wMA/v8BAP//AgD9/wQA/P8DAP7/AQABAP7/AgD+/wEAAQD//wAAAAAAAAEA//8BAP7/AgAAAP//AgD9/wIAAAD//wIA/v8AAAIA/f8DAP7/AAACAP7/AQAAAP//AgD+/wEAAAD//wIA/v8BAP//AgD9/wQA/P8DAP7/AQD//wEA//8BAP//AQD+/wIA//8BAAAA/v8DAP3/BAD8/wMA/f8EAPz/AwD+/wEAAAAAAP//AQAAAP//AgD+/wEAAAD//wEAAQD+/wEA//8BAP//AQAAAP7/AwD9/wIA//8BAP//AAABAP//AQD//wAAAQD+/wMA/f8CAP//AAAAAAIA/f8CAP//AAABAP//AAABAP7/AwD9/wEAAgD8/wUA+/8EAP3/AgAAAP7/AwD9/wIA//8BAP7/AgD//wAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8DAP3/AwD9/wEAAQD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAA//8AAAEA/v8EAPz/AgAAAP7/BAD8/wIAAAD//wIA/f8CAP//AQAAAP//AQD//wEA//8BAP//AQD//wAAAQD+/wMA/f8CAP7/AgD//wAAAQD9/wQA/f8CAP7/AgD+/wIA/////wMA/P8EAPz/BAD8/wUA+v8GAPv/AwAAAP7/AwD9/wIA//8AAAEA//8BAP7/AgD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAAABAP7/AwD9/wIAAAD//wEA//8AAAEA//8AAAEA/f8EAPz/AwD/////AgD+/wIA/v8CAP////8CAP7/AgD/////AQAAAAEA/v8CAP7/AgD+/wMA/f8DAP3/AgAAAP7/BAD8/wMA/v8AAAEAAAD//wEA//8BAP//AgD9/wMA/f8DAP7/AQD//wEA//8BAP//AQD//wEA//8BAAAA//8CAP3/AwD+/wEAAAD//wEA//8AAAEA//8BAP7/AgD//wEA//8AAAEA//8BAP7/AwD9/wIAAAD+/wIA//8AAAIA/f8CAP//AAACAPz/BQD8/wMA/f8DAP7/AQAAAP//AQAAAP//AQAAAP7/AwD9/wIA//8BAP7/AwD8/wQA/f8DAPz/BAD9/wIA//8AAAAAAAABAP3/BAD9/wEAAQD+/wIA/v8CAP7/AQABAP3/AwD+/wEAAAD//wEAAAD//wEA//8BAAAA//8BAP//AAACAP3/AwD9/wEAAgD9/wMA/f8CAP//AQD//wEA//8AAAEA//8BAP//AAABAP//AQD+/wMA/P8FAPv/BAD9/wMA/f8CAP//AAACAP3/AgD//wAAAQD//wEA/v8DAP3/AwD9/wMA/v8BAP//AQD//wIA/f8CAP//AQD+/wMA/f8CAP//AAABAP//AQD//wAAAQD//wEAAAD+/wIA//8BAAAA//8BAP//AgD9/wQA/P8DAP7/AQAAAAAA//8BAP//AgD9/wMA/f8DAP7/AQD//wAAAgD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAP//AQAAAP//AAABAP//AAACAPz/BQD8/wEAAQD//wEA//8AAAEA/v8DAP3/AgD//wAAAAABAP7/AgD+/wIA//8BAP////8DAP3/AwD+/wAAAQD+/wMA/f8DAP7/AAABAP//AQD//wIA/f8DAP7/AAACAP3/AwD+/wEAAAD//wEA//8BAP//AQD//wEA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAAAAAAEA/v8DAPz/AwD/////AwD8/wQA/P8DAP7/AQABAP7/AgD+/wEAAQD+/wMA/P8EAPz/BAD9/wEAAAAAAAAAAAD//wIA//8AAAAAAAAAAAAAAAAAAAAAAAD//wMA+/8GAPr/BgD7/wQA/f8CAP//AAAAAAEA/v8CAP7/AgD+/wIA/v8BAAEA/f8EAP3/AgD+/wIA/f8FAPv/BAD8/wMA/v8BAAAA//8BAP//AAABAP7/AwD9/wIA//8AAAEA//8AAAAAAQD//wAAAAAAAAAAAQD+/wIA//8AAAAAAQD+/wIA/v8DAPz/BQD6/wUA/f8BAAEA/v8CAP7/AgD+/wIA/v8CAP7/AwD9/wIA/////wQA+/8FAPz/AgD//wAAAQAAAP7/AgD//wAAAgD8/wQA/f8DAP3/AwD8/wUA+/8FAPz/AgD//wAAAQAAAP7/AwD8/wMAAAD9/wUA+/8DAP7/AQABAP//AAD//wEAAAAAAAAAAAD//wIA/v8CAP7/AgD//wEA//8AAAEA/v8DAP7/AAACAP3/AgAAAP//AQAAAP//AQAAAP//AQD//wEA//8BAP7/AgD//wAAAQD+/wIA//8AAAEA//8AAAEA//8AAAIA/P8EAP3/AgD//wAAAQD//wAAAQD+/wMA/f8DAP3/AwD9/wIAAAD//wEAAAD//wEA//8BAAAAAAAAAP7/AwD+/wEAAQD9/wMA/f8DAP7/AgD+/wAAAQAAAAAAAAD//wAAAQAAAP//AQD//wEA//8BAP//AQAAAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8CAP7/AQAAAAAAAAAAAP//AQAAAP//AgD+/wAAAQD+/wMA/////wEA//8BAAAAAAAAAP//AgD9/wMA/v8BAAAA//8BAAAA/v8EAPv/BgD6/wUA/P8DAP7/AQAAAAAAAAD//wEAAAD//wIA/f8DAP////8BAAAA//8CAP7/AQAAAAAAAAAAAP//AgD//wAAAQD+/wEAAQD+/wIA/v8CAP7/AgD/////AgD+/wIA/////wIA/v8BAAEA/f8EAP3/AAACAP3/AwD///7/AwD8/wQA/f8CAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8CAP7/AgD//wAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAAAAAAAA//8BAAEA/f8FAPn/BwD7/wMA//8AAP//AwD9/wIA//8AAAAAAgD9/wIA//8AAAIA/f8CAP//AQD//wEA//8AAAEA//8BAAAA/v8CAAAA/v8EAPv/BAD+/wAAAgD9/wMA/f8DAP3/AwD+/wEAAAD//wAAAQAAAP//AgD9/wMA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP////8BAAEA/v8DAP3/AgD//wAAAQD+/wMA/f8CAP//AAAAAAEA//8AAAAAAAABAP//AQD9/wQA/v8BAAAA/v8DAP3/AwD+/wAAAQD//wAAAQD+/wIA//8AAAEA/f8FAPv/BQD8/wEAAQD//wEA//8BAP7/AgD//wAAAQD+/wIA/v8CAP//AAABAP7/AgD//wAAAQD+/wMA/P8FAPv/BAD9/wMA/f8CAP//AAABAP//AAAAAAAAAQD+/wIA/v8CAP//AAD//wIA/v8CAP7/AQAAAAAA//8CAP7/AgD+/wEAAQD+/wIA/v8CAP//AAAAAAAA//8CAP////8CAP3/AwD+/wEAAAAAAAAAAAD//wIA/v8CAP////8DAPv/BgD7/wMA/////wIA//8AAP//AgD+/wIA///+/wQA/P8EAPz/BAD8/wMA/////wIA/v8BAAAAAAD//wEAAAD//wIA/f8CAP//AQD//wEA/v8CAP//AQD//wAAAAABAP//AAABAP7/AgD//wAAAQD//wAAAQD+/wMA/f8CAP//AQD+/wIA/v8CAP//AQD+/wIA/v8DAP7/AQD//wAAAgD+/wEA//8AAAEA//8BAP//AAAAAAAAAAABAP//AAABAP7/AwD9/wMA/f8DAP7/AAACAP3/AgD//wAAAQD+/wIA/v8BAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP//AAABAP7/AgD+/wIA/v8CAP7/AQD//wEAAAAAAP//AAABAP//AQAAAP7/BAD6/wYA/P8CAAAA/v8CAP//AQD//wAAAAAAAAEA//8AAAAAAAAAAAEA/v8CAP////8DAPz/BAD8/wQA/P8EAPz/AwD+/wIA/v8CAP7/AQABAP7/AwD8/wQA/P8FAPr/BQD9/wEAAQD+/wEAAAAAAAEA/v8CAP7/AwD8/wQA/f8CAP//AAD//wMA/P8EAPz/AwD+/wIA/f8EAPz/AwD///7/BAD8/wMA/////wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/f8DAP3/AgD//wAAAQD//wAAAAAAAP//AwD8/wMA/v8CAP7/AgD9/wQA/f8BAAAA//8CAP7/AQAAAAAA//8CAP7/AgD+/wIA/f8FAPv/AwD/////AgD//wAAAQD+/wIA//8BAP//AQD+/wQA+/8FAPz/AgAAAP//AgD9/wMA/f8DAP7/AQAAAP//AQAAAP//AQAAAP//AgD+/wEAAAD//wEAAAAAAP//AQD//wEA//8AAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8DAP3/AwD9/wIA//8CAP7/AgD9/wMA/v8CAP7/AQD//wIA/f8EAPv/BQD8/wMA/v8BAAAA//8BAP//AQAAAP7/AgD//wEAAAD+/wMA/P8FAPz/AgD//wAAAQD+/wIA//8AAAIA/P8EAP3/AgD//wAAAAAAAAEA/v8DAPz/BAD+/wAAAgD8/wQA/v8AAAIA/f8CAP//AAABAAAA//8BAP//AQD//wEA//8CAP7/AQD+/wQA+/8FAPv/AwAAAP//AAAAAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8CAP7/AgD+/wIA/v8CAP////8CAP7/AgD/////AgD+/wIA/////wIA//8AAAEA/v8CAP7/AwD8/wQA/P8DAP////8CAP3/AwD//wAA//8BAAAAAAABAP7/AgD+/wEAAAABAP7/AwD7/wUA/f8BAAEA/v8BAAAAAAABAP7/AgD9/wQA/P8EAP3/AQABAP3/AwD/////AwD8/wMA//8AAAAAAAAAAAAAAQD+/wIA//8AAAEA//8AAAEA//8BAAAA//8CAP3/AwD+/wIA/v8BAP//AgD+/wEAAAAAAAAAAAD//wIA//8AAAAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAEA/v8DAPz/BAD9/wMA/f8DAP3/AgD//wAAAgD9/wIA//8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AAACAP3/AwD9/wMA/v8AAAEA/v8DAP3/AgD+/wEAAQD+/wMA/P8EAPz/BAD9/wIAAAD+/wMA/f8CAP//AQD//wEA/////wIA//8BAP//AAABAP//AQD//wEAAAD//wEA//8BAP//AQD//wIA/f8CAP//AgD+/wEA//8AAAEA//8BAAAA//8BAP//AQAAAAAAAAD//wIA/v8BAAAA//8CAP7/AQD//wIA/v8CAP7/AQAAAAAA//8DAPz/BAD8/wMA/v8DAPz/BAD8/wQA/f8BAAAA//8CAP7/AgD+/wEAAAAAAAEA/v8CAP7/AgD//wAAAAABAP7/AgD+/wIA//8AAP//AgD+/wIA/v8CAP3/BAD8/wMA/////wIA/////wIA//8AAAEA/v8CAAAA/v8CAP7/AgD/////AgD+/wIA/////wIA//8AAAEA/v8CAP7/AgD//wAAAAD//wIA//8AAAAAAAAAAAAA//8CAP7/AgD9/wMA/v8CAP7/AgD9/wQA/P8DAP////8CAP3/AwD/////AQD//wEAAQD9/wIA//8BAAAAAAD+/wMA/f8CAAAA//8BAP//AAACAP3/AwD9/wMA/v8BAP//AQAAAP//AAABAP//AQAAAP3/BAD9/wIAAAD+/wIA//8AAAIA/P8FAPv/BAD9/wIA//8BAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAABAP//AQD+/wIA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8BAAAAAAD//wIA/f8EAPz/AwD+/wIA/v8BAAAA//8CAP7/AQAAAAAA//8CAP7/AQAAAAAAAAAAAAAA//8CAP////8CAP7/AQABAP3/BAD8/wMA/v8BAAEA/f8EAPz/AwD/////AgD//wAAAAAAAAAAAQD+/wIA//8AAAEA/v8CAP//AAABAP7/AwD9/wIA//8BAP//AgD8/wUA/P8CAAAA//8AAAIA/P8FAPz/AgAAAP//AQAAAP//AgD+/wEAAAD//wIA/v8BAAAA/v8EAPv/BQD7/wUA/P8DAP7/AAACAP7/AgD9/wMA/v8BAAAA//8BAAAAAAD//wIA/f8DAP7/AQAAAP//AQD//wEA//8AAAIA/P8FAPv/BAD9/wMA/P8FAPv/BAD9/wIA//8BAP//AAABAP7/AwD9/wMA/v8AAAEA//8CAP7/AQD//wEAAQD9/wMA/v8AAAIA/f8CAAAA/v8DAP7/AAACAP3/AwD+/wEA//8BAP//AQAAAP7/BAD7/wUA/P8CAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD+/wAAAgD9/wMA/v8AAAEA//8BAP//AAABAP//AgD9/wIA//8BAP//AgD8/wUA/P8CAAAA//8BAAAAAAD//wEA//8CAP7/AQAAAP//AgD9/wQA/P8EAPz/AwD9/wMA/f8DAP3/AgD//wAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAAEA/v8CAP7/AQABAP7/AQAAAP//AgD9/wMA/f8DAP7/AQD//wEA//8CAP7/AQD//wEA//8CAP7/AQD//wEA//8BAP//AQD//wEA/v8CAP//AAABAP7/AgD//wAAAAAAAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/f8FAPr/BgD7/wMA//8BAP7/AgD//wAAAQD+/wIA/v8DAP3/AwD8/wQA/P8FAPv/AwD+/wIA/v8CAP3/BAD8/wQA/f8CAP//AAABAP//AQD//wAAAQAAAP//AQD+/wMA/f8EAPv/BAD+/wAAAgD8/wUA+/8FAPz/AgD//wEA//8CAP3/AgAAAAAA//8BAP//AQAAAP//AAACAP3/AwD9/wIA//8BAP//AQD//wEA//8BAAAA/v8EAPv/BQD8/wMA/f8DAP7/AQAAAP7/BAD8/wMA/v8AAAIA/f8DAP7/AQD//wIA/v8BAAAA//8DAPz/BAD8/wMA//8AAAAAAQD+/wIA/v8DAPz/BQD7/wMAAAD+/wMA/f8BAAEA/v8DAP3/AQAAAAAAAQD+/wIA//8AAAEA/v8CAAAA/v8CAP7/AgD/////AgD9/wQA/P8DAP7/AQAAAP//AwD7/wYA+v8FAP3/AQAAAAAAAAD//wEAAAD//wEAAAD+/wMA/f8CAP//AQD+/wMA/f8CAP//AAABAP//AAABAP//AQD//wAAAQD//wIA/f8DAP3/AgD//wEA//8BAP7/AgD+/wMA/P8DAP7/AgD/////AQD//wEAAAD//wEA//8AAAEA//8AAAEA//8BAP7/AwD8/wUA+/8EAP3/AwD9/wIAAAD//wEAAAD//wEAAQD9/wMA/v8BAAAA//8BAAAA//8BAP//AQAAAP//AgD9/wMA/v8CAP7/AgD+/wIA/v8DAP3/AgD//wAAAQD//wEA//8BAP7/AgD//wEA//8AAAAAAAABAP7/AwD8/wUA+/8EAP7/AAACAP3/AwD9/wMA/v8BAAAA//8BAAAA//8BAP//AgD+/wEA//8BAP//AgD9/wMA/f8DAP3/AwD9/wMA/f8DAP7/AQAAAP//AgD+/wEAAQD+/wIA/f8DAP7/AgD+/wEA//8BAAAA//8CAP3/AwD+/wEAAAD//wIA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP////8BAAAAAAABAP7/AQAAAAAAAAAAAAAA//8CAP7/AgD9/wMA/v8CAP////8CAP7/AgD//wAAAAAAAAAAAQD+/wEAAAD//wMA/P8EAPz/AwD//wAAAQD+/wIA/v8DAP3/AQABAP7/AwD9/wEAAQD+/wIA//8AAAAAAAAAAAEA//8AAAAAAQD//wEA/v8CAP//AQD//wAAAQD+/wMA/P8EAP7/AAAAAAAAAAABAP//AAABAP7/AwD9/wIAAAD+/wMA/f8CAAAA//8BAAAA//8BAP//AgD9/wMA/f8CAP//AQD//wAAAQD+/wMA/f8CAP//AAABAP//AAABAP//AQD//wAAAQAAAP//AQD//wIA/v8BAP//AgD+/wIA/v8BAAAAAAAAAAAAAAD//wMA/P8DAP////8CAP////8CAP7/AgD//wEA/v8CAP//AQD//wEA/v8DAP7/AQD//wAAAQD//wEA//8BAP7/AgD//wEA//8BAP7/AgD//wAAAAABAP//AAAAAAAAAAACAP3/AgD+/wMA/f8CAP//AAABAP//AAABAP7/AwD9/wIA//8BAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wEA//8BAAAA/v8DAP3/AwD9/wIA//8BAP//AAABAP7/AwD9/wMA/f8CAP//AQD//wEA/v8CAAAA/v8DAPz/BAD+/wAAAQD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8DAPz/AwD//wAAAQD+/wIA/v8CAP7/AQABAP7/AgD+/wEAAQD+/wIA/////wMA/P8EAP3/AQABAP7/AgD+/wEAAQD+/wIA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD/////AgD+/wIA//8AAAAAAAAAAAEA/v8CAP//AQD+/wIA/v8DAP3/AgD+/wIA//8AAAAAAQD+/wIA/v8CAP//AAAAAP//AgD+/wIA/v8CAP7/AQAAAAAA//8CAP3/BAD8/wIA//8AAAIA/f8CAP//AQD//wAAAAAAAAEA//8AAAAAAAAAAAEA/v8DAP3/AwD9/wMA/v8BAAAA//8CAP7/AgD9/wQA/f8BAAEA/f8EAP3/AQAAAP//AgD+/wIA/v8BAAAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AQABAP//AAAAAAAAAAAAAAEA/v8CAP7/AgD+/wIA/f8DAP7/AQAAAP//AQD//wEAAAAAAP//AgD9/wQA/P8EAP3/AQAAAAAAAAAAAAAA//8CAP3/BAD7/wUA/P8CAAAA//8BAAAA//8BAAAA//8CAP7/AQABAP3/BAD9/wIA/////wIA//8AAAEA/v8BAAEA/f8FAPr/BgD7/wMA//8AAAAAAAAAAAAAAAAAAAAAAAABAP////8DAP3/AwD+/wAAAAACAP7/AAABAP7/BAD7/wQA/P8EAP7/AAAAAAAAAQD//wAAAQD//wEA//8AAAEAAAD+/wMA/f8CAAAA//8AAAIA/P8FAPz/AgAAAP//AQAAAP//AQD//wIA/v8BAAAA/v8EAPz/AgAAAP//AQAAAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AgD+/wEAAAD//wIA/v8CAP////8CAP7/AwD9/wIA/v8CAP//AAAAAAAA//8CAP7/AgD+/wEAAAAAAAEA/////wIA//8BAP////8CAP7/AwD8/wMA/v8BAAAAAAAAAP//AgD+/wEAAAD//wEAAAD//wEAAAD//wEA//8CAP7/AgD+/wEAAAABAP7/AgD/////AgD+/wIA/////wIA/f8EAP3/AgD+/wIA/v8CAP//AAAAAAEA/v8CAP7/AQAAAAAA//8CAP7/AQABAP3/AwD//wAAAAABAP7/AgD//wAAAQD//wEA/v8DAP3/AgD//wAAAQD+/wIA/f8EAPz/AwD+/wEAAAD//wEAAAAAAAAAAAD//wIA/v8CAP7/AQAAAP//AQD//wEA//8BAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD//wAAAAAAAAAAAAAAAP//AQAAAAAA//8CAP3/BAD9/wEAAAD//wIA//8AAP//AQD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD9/wMA/v8AAAIA/v8BAAAAAAD//wMA/P8EAPz/BAD8/wQA/f8CAP7/AgD//wAAAQD//wAAAgD9/wIA//8AAAEAAAD//wAAAQD+/wMA/f8CAP//AQD+/wIA/v8DAP3/AgD+/wIA//8BAP//AAABAP//AAABAP//AQD//wAAAAABAP//AAAAAAAAAAABAP7/AgD+/wIA//8BAP7/AgD//wEA//8AAAEA//8BAP//AAAAAAEA/v8CAP7/AgD+/wIA/f8DAP7/AQAAAP//AQD//wIA/f8DAP7/AQABAP3/AgAAAP//AwD8/wMA/v8BAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAA//8DAPv/BQD8/wMA///+/wMA/f8DAP7/AQD//wIA/f8DAP3/AwD+/wEA//8BAP7/BAD7/wUA/P8CAP//AQD//wIA/f8DAP7/AAABAP//AAACAPz/BQD7/wQA/f8CAP//AQD//wAAAAABAP//AAABAP3/BQD7/wMA/////wIA/v8BAAAA//8BAAAAAAD//wIA/f8EAPz/AwD+/wEAAAAAAAAAAAD//wIA//8BAP7/AgD+/wMA/v8AAAAAAAAAAAEA//8AAAEA/v8CAP//AAABAP7/AgD+/wMA/P8EAP3/AgD//wAAAQD+/wMA/P8EAP7/AQD//wEA/v8EAPz/BAD8/wMA/v8BAP//AgD+/wEA//8AAAEAAAD//wIA/f8CAAAAAAAAAAAA//8CAP//AAAAAP//AwD9/wIA/////wMA/P8EAP3/AQABAP3/AwD+/wEAAAAAAP//AQD//wEAAAAAAP//AQAAAP//AgD9/wQA/P8DAP7/AQAAAAAA//8BAAAA/v8EAPv/BQD8/wIA//8BAP//AgD9/wMA/f8DAP7/AQD//wEA//8BAAAA/v8DAP3/AgAAAP7/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/f8CAAAA/v8DAPz/BAD+/wAAAgD7/wcA+f8GAPv/BAD9/wIA//8AAAEA//8BAP//AQD//wIA/f8DAP7/AgD+/wEA//8BAAAA//8BAP//AQD//wEA//8BAP//AQD//wIA/f8DAP3/AgAAAP7/AwD9/wIA//8AAAEA//8AAAEA//8AAAEA//8AAAIA/P8EAP3/AgAAAP//AQD+/wIA//8BAP//AAAAAAEA//8AAAEA/v8DAP7/AAABAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8AAAIA/f8DAP3/AgAAAP//AQD//wEAAAD//wEA//8BAP//AgD9/wMA/f8DAP7/AQAAAP7/AwD+/wAAAQD+/wMA/P8FAPv/BAD9/wIA/v8DAP3/AgD//wAAAAABAP//AQD+/wIA//8AAAEA/v8CAP//AAAAAAAAAQD+/wMA/f8CAP//AAABAP//AQD//wAAAQD+/wMA/v8AAAEA//8BAP//AAABAP//AQD//wAAAQD//wEA/v8CAP//AQD//wAAAAAAAAIA/P8EAP3/AgD//wEA/v8DAP3/AgD//wAAAQD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP////8DAPz/BAD9/wIA/v8DAP3/AwD8/wQA/P8FAPv/BAD9/wIAAAD//wEA//8CAP7/AgD+/wEAAAD//wIA/v8BAAAA//8BAP//AQAAAAAA//8BAP//AQAAAP//AgD9/wMA/v8AAAIA/f8CAP//AAABAP//AQD+/wMA/P8FAPv/BAD9/wIA/v8CAP7/AQAAAP//AgD9/wQA+/8FAPz/AwD+/wIA/f8DAP7/AQABAP7/AQABAP7/AgD+/wIA/v8CAP7/AQAAAP//AQD//wIA/v8CAP3/AwD//wAAAAAAAAAAAAAAAP//AgD//wAAAAD//wIA//8AAAAAAAAAAAAAAQD9/wQA/f8CAP////8CAP//AAABAP7/AQABAP7/AgD/////AgD//wEA//8AAAAAAQAAAP7/AwD9/wMA/f8DAP3/AwD+/wAAAgD9/wQA/P8DAP3/AwD+/wEAAAD//wEAAAD//wEAAAD//wEAAAD//wIA/v8BAAAA//8CAP7/AQABAP3/BAD8/wIAAQD9/wMA/f8EAPz/AwD9/wIAAQD9/wQA/P8DAP7/AgD+/wMA/P8DAP7/AgD//wAAAAD//wIA/////wMA/f8BAAEA/v8DAP3/AgD//wAAAgD8/wQA/v8AAAEA//8AAAEA//8BAP//AQD//wEAAAD//wEA//8BAP//AgD9/wMA/v8BAP//AQD//wIA/v8AAAEA//8BAAAA//8CAP3/AwD+/wIA/v8CAP7/AQAAAAAAAAAAAAAA//8DAPz/BAD8/wMA/////wMA/P8EAPz/BAD8/wQA/f8CAP7/AgD+/wIA/v8BAAAAAAAAAP//AQD//wEA//8BAP//AQD+/wIA/v8DAP3/AgD+/wMA/P8FAPv/BAD+/wEA/v8DAP3/AwD9/wIA//8BAP//AAABAP7/AwD9/wIA//8AAAEA//8AAAEA//8AAAEA//8AAAIA/P8EAP3/AgD//wAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAEA//8AAAAAAAABAP//AQD//wAAAgD8/wUA/P8CAAAA//8BAP//AAABAP//AQD//wAAAQD+/wMA/P8FAPv/BAD9/wEAAQD//wAAAAAAAAEA//8AAAEA/v8DAP3/AgD//wEA//8AAAEA/v8DAP7/AAABAP7/AwD+/wEA//8AAAIA/v8CAP7/AQAAAAAAAAABAP7/AwD7/wYA+/8DAAAA/v8CAP//AAAAAAAAAQD//wEA/f8EAPz/BAD9/wEAAQD9/wQA/P8EAP3/AgD+/wEAAQD+/wMA/P8EAP3/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/f8BAAEA/v8CAP//AAAAAAAA//8CAP//AAD//wIA/v8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AgD+/wEAAAAAAAAAAQD+/wEAAAD//wIA/v8CAP7/AQAAAP7/BAD8/wQA/P8DAP3/AwD+/wEAAAAAAP//AQD//wIA/v8CAP3/AwD+/wEAAAD//wEA//8BAP//AAAAAAAAAAAAAP//AgD9/wMA/v8AAAIA/f8CAAAA/v8EAPv/BQD7/wUA/f8BAAAAAAD//wIA/v8BAAEA/f8DAP7/AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AgD+/wMA/P8FAPv/BAD9/wMA/f8DAP3/AgAAAP//AQD//wEA//8CAP3/AwD9/wMA/v8BAAAA//8BAAAAAAAAAAAA//8CAP7/AQAAAAAA//8DAPv/BgD7/wQA/v///wMA/f8DAP7/AQD+/wMA/f8CAP//AAABAP7/AgD+/wIA/v8CAP3/BAD8/wMA/////wEAAAD//wEAAAAAAAAAAAD//wIA//8AAAAAAAAAAAEA/v8CAP3/BAD8/wQA/P8DAP////8CAP7/AQABAP7/AgD+/wIA/v8CAP////8DAPz/BAD9/wEAAQD+/wMA/P8EAP3/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/P8EAPz/BAD8/wMA/v8CAP////8CAP//AAABAP7/AgD//wEA//8BAP7/AgD//wAAAQD//wAAAQD+/wIA//8BAP//AAABAP//AAABAP7/AwD+/wAAAQD//wAAAQD+/wMA/f8DAP3/AgD//wAAAQD//wEA//8BAP7/AwD9/wMA/v8AAAEA//8CAP7/AgD+/wIA/v8CAP7/AwD9/wIA//8AAAEA/v8CAP//AAABAP7/AwD8/wQA/P8EAP3/AwD8/wUA+/8EAP7/AAABAAAA/v8EAPv/BAD+/wEA//8BAP//AQAAAP//AQAAAP//AgD9/wQA/f8BAAAA//8CAP7/AgD+/wEAAAD//wIA/v8CAP////8CAP7/AgD//wAA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAQD//wAAAQD+/wIA//8BAP//AAAAAP//AwD9/wIA//8AAAAAAQD//wEA//8AAAEA//8BAP7/AwD8/wUA+v8GAPv/BAD8/wQA/f8CAP//AAAAAAEA//8AAAEA/v8DAPz/BAD9/wEAAQD+/wEAAAD//wEAAQD9/wMA/f8DAP7/AQD//wEAAAAAAP//AgD+/wIA/v8CAP7/AgD//wAAAAAAAAAAAAAAAP//AgD+/wIA/////wIA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AwD9/wIA/v8CAP//AQD//wEA//8BAP//AAABAP//AQD//wEA/v8DAP3/AwD9/wMA/f8CAAAA//8CAP3/AgAAAP//AgD9/wIAAAD//wEA//8BAAAA//8BAP//AQABAP7/AgD+/wEAAQD+/wIA/////wMA/P8EAPz/BAD8/wMA/////wIA/v8CAP7/AgD+/wEAAQD+/wMA/P8EAPz/BAD9/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP//AAAAAAAA//8DAPz/BAD9/wEAAAABAP7/AgD/////AwD9/wIA/v8CAP7/AgD+/wEAAAAAAP//AgD+/wEAAAD//wIA/////wEAAAAAAP//AgD9/wQA/f8AAAIA/v8CAP//AAAAAAAA//8DAP3/AgD+/wEAAAAAAAAAAAAAAAAAAAD//wMA/f8CAP7/AgD+/wMA/f8CAP//AAABAP//AQD//wEA//8AAAEA//8BAP7/AgD+/wMA/f8BAAEA//8AAAEA/v8DAP7/AAABAP//AgD+/wEA//8BAAAAAAAAAAAA//8CAP7/AgD/////AgD+/wIA/v8CAP//AAAAAAAAAAAAAAEA//8AAAAAAAAAAAEA//8AAAEA/v8CAP//AAABAP7/AwD8/wQA/f8CAP//AAABAP7/AwD9/wIAAAD//wEA//8BAAAA//8BAP//AAABAP//AAAAAAAAAAAAAAAA//8DAPz/BQD6/wUA/f8BAAEA/v8BAAEA/f8EAP3/AAADAPz/AwD+/wEAAAD//wIA/f8DAP7/AQAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAP//AgD9/wMA/v8AAAIA/f8CAP//AAABAP//AAAAAAEA//8AAAEA/v8DAP3/AgD//wAAAQD+/wMA/P8EAP3/AgAAAP7/AgD+/wMA/v8BAP//AAABAP//AQD//wAAAQD+/wIA/v8CAP7/AQABAP7/AwD8/wQA/f8CAP//AAABAP7/AwD8/wQA/f8CAP//AAAAAAAAAAAAAAAAAAD//wIA/f8EAPv/BQD8/wQA/P8DAP3/BAD8/wQA/P8EAPz/AwD+/wIA/v8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8CAP7/AgD9/wUA+v8GAPr/BgD6/wYA+v8FAP3/AQAAAAAA//8DAPz/BAD9/wEAAAAAAAEA/v8CAP3/BAD8/wQA/P8EAPz/AwD+/wIA/////wEAAAAAAAAA//8BAP//AgD9/wQA+/8EAP3/AwD+/wEA/v8DAP3/AwD9/wMA/f8CAP//AAABAP//AAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAQD+/wIA//8AAAEA//8BAP//AAAAAAEA/v8DAP3/AgD+/wIA/v8DAP3/AgD//wAAAQD+/wMA/f8CAP//AAAAAAEA/v8DAP3/AQABAP7/AwD9/wIA/v8CAP//AQD//wAAAAABAP//AQD//wEA//8BAP//AQAAAP//AQD//wEAAAAAAP//AQAAAP//AwD7/wUA/f8BAAAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA//8AAP//AQAAAAAAAAD//wEAAAAAAP//AQAAAAAAAAAAAAAAAAAAAAAAAAABAP3/BAD8/wMA/v8AAAIA/v8BAP//AQD//wIA/f8DAP3/AwD+/wEA//8BAP//AgD+/wEAAAD//wEAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAAAAAAAAAAA//8CAP////8CAP7/AwD8/wQA/P8EAP3/AgD+/wIA/v8CAP//AAAAAAAAAQD//wAAAQD+/wMA/v8AAAIA/P8FAPz/AgAAAP//AQD//wIA/f8DAP7/AAACAP3/AgAAAP//AAACAP3/AwD+/wAAAgD+/wEAAAAAAP//AQAAAAAAAAD//wEAAAAAAP//AQAAAAAA//8BAAAA//8CAP3/AwD+/wEAAAD//wEAAAAAAAAA//8BAAAAAAAAAP//AQAAAP//AgD9/wQA/P8CAAAA//8CAP7/AQD//wAAAgD9/wMA/v8AAAIA/f8DAP7/AQAAAP//AgD9/wQA/P8DAP7/AAADAPv/BgD6/wUA/f8BAAEA/f8FAPr/BgD7/wMA/v8CAP3/BAD9/wEAAAD//wEAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP////8CAP7/AwD9/wIA/v8DAP3/AwD9/wIA//8AAAIA/P8FAPv/BQD8/wMA/v8BAP//AgD+/wEAAAD//wIA/f8DAP7/AgD+/wEA//8CAP7/AgD+/wEA//8CAP7/AgD9/wIAAAAAAAAAAAD//wEAAAD//wIA/v8BAAAA//8BAP//AQD//wEA//8AAAAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD/////AgD+/wIA/////wMA+/8GAPv/AwD//wAAAAAAAAAAAAABAP7/AgD+/wIA//8AAAEA/v8CAP//AAAAAAEA/v8DAPz/AwD+/wIA/v8BAAAA/v8EAPv/BQD9/wAAAgD8/wYA+v8FAPv/BAD9/wIA//8AAAEA/v8DAP3/AwD9/wMA/v8CAP7/AQAAAP//AgD+/wEA//8BAAAA//8BAP7/AwD+/wAAAQD+/wMA/f8DAPz/BAD9/wMA/f8CAP//AQD//wEA/v8DAP7/AAABAP//AAACAPz/BQD7/wUA+/8EAP3/AgAAAP//AAAAAAAAAQAAAP7/AwD9/wIA//8BAP//AQD+/wIAAAD//wEA/v8CAP//AQD//wAAAQD+/wMA/f8CAP//AAACAPz/BQD7/wUA+/8FAPv/BAD+/wEAAAAAAP//AQD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP7/AgD9/wQA/P8EAPv/BQD9/wEAAQD+/wIA//8AAAEA//8AAAIA/P8FAPz/AQACAP3/AwD+/wEA/v8EAPv/BQD7/wUA+/8EAP3/AgD//wEA/v8DAPz/BAD9/wIAAAD+/wIA/v8CAP//AQD+/wEAAAAAAAEA/f8DAP7/AgD//wAAAAAAAAEA//8AAAEA/v8DAP3/AwD9/wIA//8AAAEA//8AAAAAAAABAP7/AwD8/wQA/v8AAAIA/f8DAP7/AQAAAP//AgD9/wMA/f8DAP3/AwD9/wIA//8AAAEA//8BAP//AAABAP7/AwD8/wQA/P8EAPz/AwD+/wEAAQD+/wIA/v8BAAEA/v8DAPz/AwD//wAAAQD9/wQA/f8CAP////8CAP//AAAAAAAAAAAAAAEA/f8EAPz/BAD8/wMA/v8CAP7/AQD//wIA/v8CAP7/AgD+/wIA/v8BAAEA/v8CAP7/AQAAAP//AgD+/wIA/f8DAP7/AQABAP3/AwD+/wEA//8BAAAA//8BAP//AAACAP3/AwD9/wIAAAD+/wQA+/8EAP3/AgAAAP//AQD+/wMA/f8DAP3/AgD//wEA/v8DAP3/AgD//wEA//8AAAAAAQD//wIA/P8EAP7/AQAAAP//AQAAAAAAAAD//wEAAAD//wEAAAD+/wQA+/8EAP7/AAACAP7/AQD//wEAAAD//wIA/v8BAAAA//8CAP////8BAAAAAAAAAP//AQAAAAAAAAD//wEAAAAAAAAA//8CAP7/AgD9/wMA/v8CAP7/AQAAAP//AQAAAAAA//8BAP//AQD//wEA/v8DAP7/AAABAP//AAACAPz/BQD8/wMA/v8BAP//AQAAAP//AgD+/wEAAAD//wIA/f8EAPz/AwD///7/AwD+/wEAAAD//wEA//8BAP//AQD//wEA/v8CAP//AQD//wAAAAAAAAEA/v8CAP////8DAPz/BAD9/wIA/v8DAP3/AgD//wAAAQD//wEA/v8DAPz/BQD7/wUA+/8EAP7///8EAPv/BAD9/wIA//8BAP//AAAAAAAAAQD+/wIA/v8CAP//AAD//wEAAQD+/wMA+/8FAP3/AgD+/wEA//8CAP7/AQAAAP7/BAD8/wMA/v8BAP//AgD+/wEAAAD//wIA/v8CAP7/AgD//wAAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD//wEA/v8DAPz/BQD8/wIA//8AAAEAAAAAAP//AAAAAAIA/v8BAP//AAACAP3/AwD+/wEA//8BAP//AQD//wEA//8BAP//AAAAAAEA//8BAP//AAABAP//AAABAP//AQD//wEA//8BAP7/AwD9/wMA/v8BAP7/AgAAAP//AQD/////BAD7/wQA/v8AAAEA//8AAAEA/v8DAP3/AgD//wAAAQD+/wMA/P8FAPv/BAD9/wIA//8AAAEA/v8DAP3/AwD9/wIA//8BAP//AQD+/wMA/f8CAP//AAABAP7/AgD+/wMA/P8EAP3/AQABAP7/AQABAP3/BAD9/wEAAAD//wIA/f8EAPz/AgAAAP7/AwD+/wEAAAD//wEAAAD//wIA/v8BAAEA/v8BAAEA/f8EAP3/AgD+/wIA/f8FAPv/AwD/////AwD9/wIA/v8DAPz/BAD9/wEAAQD+/wIA/v8CAP3/BAD8/wQA/f8BAAEA/f8FAPv/BAD9/wEAAQD+/wIA/v8BAAAA//8CAP7/AgD+/wAAAwD8/wMA/////wIA/////wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAAAAQD//wEA//8BAP//AQD//wEAAAD//wAAAQAAAP//AQD+/wMA/f8DAP3/AgD//wEA//8BAP//AQD//wIA/f8DAP7/AAACAP3/BAD7/wUA/P8DAP3/AwD9/wMA/f8CAP//AAABAP//AAABAP7/AwD9/wMA/f8DAP3/AwD9/wMA/f8DAP7/AQD//wEA//8CAP3/AwD9/wIAAAD//wAAAAAAAAEAAAD+/wIA/v8DAP7/AQD//wEA//8BAAAA//8BAP//AQD//wEA/v8DAP3/AwD9/wIA//8AAAEA//8BAP//AAABAP//AAACAP3/AwD9/wIAAAD//wEA/v8DAP3/AwD8/wQA/f8CAP//AAABAP7/AwD9/wMA/f8CAP//AgD9/wMA/f8CAAAA/v8DAPz/BQD7/wMA/////wIA/v8BAP//AgD+/wEAAAD+/wQA+/8GAPr/BAD///7/BAD9/wAAAgD+/wEAAQD+/wEAAAAAAAAAAAAAAAAAAAABAP3/BQD7/wMA/////wMA/f8CAP//AAABAP//AAABAP//AQD//wAAAQD+/wMA/f8CAP//AAAAAAEA//8BAP//AAABAAAA//8CAP3/AwD+/wIA/f8DAP3/AwD9/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAAAAAAAAAAA//8CAP3/BAD8/wIAAAAAAAAAAAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AQD//wIA/f8DAP3/AgD//wEA/v8CAP//AAABAP7/AgD//wAAAAAAAAAAAAABAP3/BAD8/wQA/f8CAP7/AgD//wAAAQD+/wMA/P8EAPz/BAD9/wIA/v8CAP3/BAD8/wMA/v8BAP//AgD9/wMA/f8DAP3/AwD+/wEAAAD+/wMA/f8EAPz/BAD8/wMA/v8CAP//AQD9/wQA/P8EAPz/AwD+/wIA/v8CAP3/AwD+/wIA/////wIA/f8EAPz/BAD8/wQA/P8EAPz/AwD+/wIA/f8EAPz/AwD+/wEAAAABAP3/AwD//wAAAAAAAP//AgD+/wEAAQD+/wIA/f8DAP//AQD/////AgD//wAAAgD8/wQA/f8CAP//AQD+/wMA/P8FAPv/BAD+/wAAAQD//wAAAgD9/wIA//8BAP//AgD8/wUA+/8EAP///v8DAP3/AgD//wEA/v8CAP7/AgD/////AgD+/wIA/////wIA//8AAAEA/v8CAP//AAABAP7/AgD+/wMA/P8FAPr/BQD9/wEAAQD+/wEA//8BAAAAAAD//wEAAAD//wEAAAD+/wUA+f8HAPr/BAD9/wMA/f8CAAAA/v8CAP////8EAPv/AwD//wAAAQD//wEA/v8DAPz/BAD+/wAAAAAAAAAAAQD//wAAAAAAAAEA//8AAAEA/v8DAPz/BAD8/wQA/f8BAAAA//8CAP7/AQD//wIA/f8EAPv/BQD8/wMA/v8CAP7/AgD+/wIA/v8CAP7/AwD9/wIA/////wMA/f8DAP7/AAABAP//AQD//wEA//8BAAAA/v8DAP3/AwD9/wMA/f8CAAAA/f8GAPn/BQD9/wIA//8BAP3/BAD8/wQA/f8BAAEA/f8EAPz/BAD8/wMA/v8BAAAA//8CAP3/AwD9/wIAAAD//wAAAQD+/wMA/f8CAP//AAABAP7/AwD8/wQA/f8CAP7/AgD+/wIA//8AAAAAAAAAAAEA//8AAAAAAAAAAAAAAAAAAAEA/v8CAP7/AQABAP7/AgD/////AgD+/wEAAQD+/wIA/v8BAAAAAAAAAAAA//8BAAAA//8CAP3/AwD9/wMA/v8BAP//AQD//wIA/v8AAAIA/v8CAP7/AgD+/wIA/v8CAP//AAAAAAAAAQD+/wIA//8AAAEA/v8CAP//AQD//wAAAQD+/wMA/f8DAP3/AwD8/wQA/f8DAP3/AwD9/wMA/f8CAP//AgD9/wMA/f8CAAAA/v8CAP//AQD//wEA/v8CAP//AQD//wEA//8BAP//AQD//wEAAAD//wEA//8CAP7/AgD+/wEAAAABAP7/AwD8/wQA/f8DAP3/AgAAAP7/BAD7/wUA/P8DAP7/AgD+/wIA/v8CAP7/AgD//wAAAAAAAAAAAAAAAP//AgD+/wIA/f8DAP7/AQAAAP//AQAAAAAA//8CAP7/AgD+/wEAAAABAP7/AgD+/wEAAQD+/wIA/v8CAP7/AgD+/wEAAQD+/wIA/f8DAP7/AQAAAAAA//8BAP//AQAAAAAAAAD+/wQA/P8DAP7/AQAAAAAA//8BAAAA//8CAP7/AQAAAP//AQAAAP//AQD//wEA//8BAP//AAABAP7/AwD+////AwD8/wQA/f8CAP7/AgD//wEA//8AAAEA//8BAAAA/v8DAP3/AwD9/wIA//8BAP//AQD//wAAAQD//wAAAQD//wAAAQD//wAAAQD+/wIA//8AAAAAAAD//wEAAAAAAAAA//8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAD//wIA/f8DAP3/AwD9/wMA/v8AAAEA//8BAAAA//8BAP//AQAAAP//AQAAAAAAAAAAAP//AgD+/wIA/////wMA/P8EAP3/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAQD9/wQA/f8CAP//AAAAAAEA//8BAP//AQD//wEAAAD//wEA//8BAP//AgD+/wEAAAD//wEAAAAAAAAA//8BAP//AQD//wEA//8BAP//AAAAAAEA//8BAP//AAAAAAAAAQD+/wMA/P8EAP3/AgD+/wMA/f8DAP3/AgD//wEAAAD+/wMA/f8DAP7/AQD//wEA//8BAAAA//8BAP7/BAD8/wMA/f8CAAAAAAAAAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wMA/f8DAP7/AQD//wAAAgD9/wMA/v8BAP//AQD+/wQA/P8CAAAA/f8GAPn/BQD+////BAD7/wMA//8BAP//AQD//wEAAAD//wEA//8CAP3/BAD7/wUA/P8DAP7/AQD//wEA//8CAP3/AgD//wAAAQD//wAAAQD+/wIA//8AAAEA/v8CAP7/AwD8/wQA/f8BAAEA/v8CAP//AAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAQD+/wIA//8AAAAAAQD//wEA/v8DAPz/BgD5/wYA/P8CAAAA//8BAP//AQD//wEA//8BAP//AQD//wAAAQAAAP7/AwD9/wMA/v8BAP//AQAAAP//AgD9/wMA/v8AAAIA/f8DAP7/AAABAP//AgD9/wMA/v8BAAAA//8CAP//AAAAAAAAAQD+/wIA/v8CAP7/AgD+/wIA/f8DAP7/AgD+/wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wMA/v8BAAAA//8BAP//AQAAAAAAAAD//wEAAQD//wAAAAAAAAEA/v8CAP7/AgD/////AgD+/wEAAQD+/wIA//8AAAAAAQD//wAAAgD8/wUA/P8DAP3/AgD//wEA//8AAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8BAAAA//8CAP7/AQAAAP//AQAAAP//AQD//wEA//8BAP//AQD+/wMA/P8GAPr/BAD+/wEAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAEA/f8EAPz/BAD9/wIA/v8BAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD//wAAAAAAAAAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wEAAAD//wEAAAD//wEA//8BAAAAAAAAAAAAAAAAAAAAAAAAAAEA/f8EAPv/BgD7/wIAAAD//wEAAAAAAP//AgD9/wMA/////wIA/v8BAAEA/f8DAP////8CAP3/BAD8/wMA/v8BAAAAAAD//wEAAAAAAP//AgD9/wMA/v8AAAIA/f8DAP3/AgAAAP7/AwD9/wMA/f8CAP//AQD//wEA/v8DAP3/AgD//wAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAAAAAAAAAP//AQD//wEAAAD//wAAAgD+/wEA//8AAAIA/v8CAP7/AAACAP3/AwD+/wEAAAAAAP7/AwD9/wMA/v8BAAAA//8BAAAA//8BAAAAAAABAP7/AgD+/wIA//8AAAEA/////wMA/P8EAPz/BAD8/wQA/f8BAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wEAAAAAAAAAAAD//wIA/v8BAAEA/f8EAPz/BAD9/wEAAAAAAAAAAAD//wIA/v8BAAAA//8CAP7/AgD9/wQA/f8CAP////8CAP//AAAAAAEA/f8FAPv/AwD//wAAAAABAP//AAAAAAEA/v8DAPz/BAD9/wIA/v8BAAEA/v8CAP7/AQD//wIA/f8EAPz/AgD//wAAAQD//wEA//8BAP//AAABAP//AQD//wEA//8BAP//AQAAAAAA//8CAP7/AgD//wAAAAAAAP//AgD+/wIA/f8DAP7/AgD+/wAAAgD+/wMA+/8GAPr/BgD6/wUA/P8DAP//AAAAAAAA//8CAP//AAAAAAAAAAD//wIA/f8EAPv/BQD7/wQA///+/wMA/f8CAAAA//8BAP//AQAAAP//AQD//wIA/f8EAPv/BQD8/wMA/v8BAAAAAAAAAAAAAAABAP7/AgD+/wEAAQD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEA//8CAP7/AgD9/wQA/P8DAP////8CAP7/AAACAP7/AQAAAP7/BAD8/wMA/v8AAAIA/v8CAP7/AQD//wEAAAAAAAAAAAD//wIA/f8EAPz/AwD+/wEA//8CAP3/AwD9/wIAAAD+/wMA/P8EAP3/AgD/////AgD+/wIA//8AAP//AwD8/wQA/f8BAAEA//8AAAEA/v8DAP3/AgD//wEA//8BAP7/AwD9/wMA/f8CAP//AQD//wEA//8AAAEA//8AAAIA/P8EAP3/AgD+/wIA/v8DAPz/AwD+/wIA/v8CAP7/AgD+/wEA//8BAAEA/v8BAAAA//8BAAAA//8CAP7/AQD//wIA/v8CAP7/AAACAP7/AgD+/wEA//8CAP3/AwD+/wAAAgD9/wMA/f8DAP3/AwD+/wEAAAD//wIA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAAAAAABAP7/AgD//wAAAQD//wAAAQD//wAAAQD//wAAAAAAAAEA//8AAAAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AgD/////AwD8/wMA/////wIA/v8BAAAA//8CAP3/AwD//wAA//8CAP7/AgD/////AQAAAAAAAAAAAP//AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD9/wQA/P8DAP3/AgAAAP//AgD9/wMA/v8BAAAA//8BAAAA//8BAP//AQAAAAAA//8CAP7/AgD//wAAAAABAP7/AwD9/wIA/v8CAP7/AwD9/wIA/v8BAAAAAAAAAAAA//8BAAAA//8CAP3/AwD+/wEAAAD//wIA/v8CAP7/AgD+/wIA//8AAAEA/v8CAP//AQD//wAAAAAAAAEA//8AAAAAAQD//wEA//8BAP//AQD//wEAAAD+/wIAAAD+/wMA/P8EAP7/AAAAAAEA/v8DAPz/BAD9/wIA//8AAAEA//8BAP7/AgD//wEA//8AAAAAAAABAP7/AwD8/wQA/f8DAP3/AwD8/wQA/v8BAP//AQD+/wMA/v8BAAAA/v8DAP3/AwD+/wAAAQD//wEA//8BAAAAAAD//wEA//8CAP7/AQD//wEAAAD//wEA//8CAP7/AQAAAP7/BAD8/wMA/v8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AQD//wIA/f8EAP3/AAADAPz/AwAAAP3/BAD9/wEAAQD9/wQA/f8CAP7/AAACAP//AAABAP3/BAD9/wIA//8AAAAAAQD+/wMA/P8DAP7/AgD+/wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wIA/f8DAP7/AQABAP3/AwD+/wIA/v8BAP//AgD//wAA//8BAAAAAAAAAAAA//8CAP7/AgD//wAAAAABAP7/AwD9/wIA//8AAAAAAAAAAAAAAAD//wIA/v8BAAAA/v8DAP7/AQAAAP//AQD//wEAAAAAAP//AgD+/wIA/v8BAAAAAQD//wAAAAAAAAAAAQD+/wIA/////wMA/P8DAP////8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AQAAAAEA/v8BAAAAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AgD9/wQA/f8CAP7/AgD+/wIA/v8BAAAAAQD9/wMA/f8EAP3/AQAAAP//AgD+/wIA/v8BAAAA//8CAP7/AAABAP//AQD//wEA//8AAAAAAAABAP//AAAAAP//AwD8/wQA/P8DAP7/AgD+/wIA/v8BAAEA/v8DAPz/BAD9/wIA//8AAAAAAAAAAAAAAAAAAAAA//8CAP7/AwD9/wEAAAD//wMA/f8CAP7/AQABAP7/AgD//wAAAQD+/wIA//8AAAEA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wIA//8AAAEA/v8CAP7/AgD/////AwD8/wUA+/8DAP//AAACAPz/BAD9/wIA//8AAAAAAQD+/wIA/v8CAP7/AgD9/wQA/P8DAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAP//AwD7/wYA+v8GAPv/AwD+/wIA//8AAAEA/f8DAP//AAABAP////8CAP//AQD//wAAAAABAAAA/v8CAP//AAABAP7/AgD+/wEAAAAAAAAA//8BAAAAAAD//wEAAAAAAAAA//8BAP//AQAAAP//AQD//wEA//8BAP//AAACAPz/BQD7/wQA/f8CAP//AQD+/wIA/v8DAP3/AgD+/wEAAQD+/wIA/////wMA/P8DAAAA/v8DAPz/AwD//wAAAAAAAP//AgD+/wEAAQD+/wIA/v8CAP7/AwD9/wEAAQD+/wMA/f8CAP//AAABAP//AQD//wAAAAAAAAEA//8AAAEA/v8DAP3/AgAAAP7/AwD+/wAAAQD+/wIA//8AAAAAAAAAAAEA/f8EAPz/BAD9/wIA/v8CAP////8DAPz/BAD9/wEAAAAAAAEA/v8CAP7/AgD+/wMA/f8DAP3/AgD//wEA//8BAAAA//8BAP7/AwD+/wEA//8AAAIA/f8DAP3/AgD//wEA//8CAPz/BAD9/wIAAAD+/wIA//8AAAEA//8AAAAAAQD//wEA//8AAAEA//8BAP//AQD//wEA//8CAP3/AwD9/wMA/v8CAP7/AQAAAP//AgD+/wIA/v8CAP3/BAD8/wMA/v8BAAAA//8BAAAAAAAAAP//AQAAAAAAAQD9/wMA/v8CAP7/AgD+/wEAAAD//wIA/v8BAAAA//8BAAAA/v8EAPv/BQD8/wIAAAD//wEAAAD//wIA/v8AAAIA/f8DAP7/AQD//wEA//8CAP3/AwD9/wMA/v8BAP//AQAAAP//AQAAAP//AgD+/wEA//8CAP7/AQABAP3/AwD/////AgD+/wEAAQD+/wEA//8CAP////8CAP3/BAD9/wIA/v8CAP//AAABAP//AAABAP//AQD//wEA/v8DAP7/AQD//wAAAQD//wIA/f8CAP//AQAAAP//AQD//wEA//8CAP3/BAD8/wMA/v8BAP//AgD/////AgD9/wMA/////wIA/v8BAAAAAAD//wIA/v8BAAEA/v8CAP7/AgD//wEA//8BAP7/AwD9/wIA//8AAAEA//8AAAAAAAABAP7/AgD//wAAAQD+/wIA/v8CAP//AAAAAAAAAAABAP////8CAP//AAABAP7/AgD/////AwD8/wUA+v8GAPv/BAD9/wIA//8AAAEA/v8DAPz/BAD9/wIAAAD+/wIA//8BAAAA//8AAAEAAAAAAP//AQD//wEAAAD//wEAAAD//wEAAAD//wIA/v8BAAAAAAAAAAAAAAAAAAAAAQD+/wMA/P8DAP//AAABAP7/AQAAAAAAAQD+/wIA/v8CAP//AAABAP7/AgD//wAAAQD//wAAAQD+/wMA/v8BAAAA//8BAAAA//8CAP3/BAD8/wMA/f8CAP//AQD//wEA/v8DAP3/AgAAAP//AQD//wAAAQD//wEA//8BAP//AAABAP7/AwD9/wIA//8AAAAAAAABAP7/AgD/////AwD9/wIA//8AAAAAAAABAP//AAAAAP//AgD//wAAAAAAAAAAAQD+/wIA/v8DAP3/AgD//wAAAQD+/wIA//8BAP7/AgD//wAAAAABAP7/AgD+/wIA//8AAP//AgD+/wIA/v8AAAIA/f8DAP7/AQAAAP//AQAAAAAAAAD//wEA//8CAP3/AgAAAP7/AwD+/wAAAQD//wAAAQD//wEA/v8DAPz/BAD+////BAD7/wQA/f8CAAAAAAD//wAAAQAAAAAAAAD+/wMA/v8BAAAA//8BAP//AQD//wEA//8BAP//AQAAAP//AgD9/wIAAAD//wEAAAD+/wMA/P8FAPv/BAD9/wIAAAD//wEA//8BAP//AgD+/wEA//8CAP3/BAD7/wUA/P8DAP3/AwD+/wEAAAD+/wMA/f8DAP3/AgD//wAAAQD+/wMA/f8CAP//AQD//wEA//8AAAEA//8BAP//AAABAP//AQD//wEAAAD//wEA//8BAAAA//8BAAAA/v8DAPz/BQD8/wMA/f8BAAEA//8BAP7/AgD//wEA/v8CAP7/AwD9/wIA/v8DAP7/AAACAPz/BQD8/wMA/v8BAAAA//8BAP//AQAAAP//AQD//wEA//8BAAAA//8BAP//AQAAAAAA//8BAAAAAAAAAAAA//8CAP7/AQAAAAAA//8BAP//AQAAAP//AQD//wEA//8BAP//AQD+/wMA/f8CAAAA/v8DAP3/AgD//wEA//8BAP//AAABAP//AQD//wEA//8CAP3/AwD9/wMA/v8BAP//AQD//wEAAAD//wEAAAD//wIA/////wIA/f8EAP3/AgD+/wEAAQD9/wQA/f8CAP////8CAP//AQD+/wIA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAQD9/wUA+/8DAAAA/v8DAP7/AQD//wIA/f8EAP3/AgD+/wIA//8AAAEA//8BAP//AQD+/wQA+/8EAP3/AgD//wEA/v8CAP//AAAAAAEA//8BAP7/AgD+/wMA/f8CAP//AAAAAAAAAAAAAAAAAQD9/wQA/P8EAP3/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAA//8CAP7/AgD+/wEAAAAAAAAAAAD//wIA/f8FAPr/BQD9/wAAAwD8/wMA/v8CAP7/AgD+/wEAAQD+/wMA/f8CAP//AAABAAAA//8BAP//AAACAP3/AwD+/wEA//8BAAAA//8CAP3/AwD9/wMA/f8CAAAA/v8CAP//AAABAP7/AgD+/wMA/f8CAP//AAABAP//AQD+/wMA/P8FAPv/AwD/////AgD//wAAAAAAAAAAAAAAAAAA//8CAP7/AQAAAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wEA//8BAAAA//8BAAAA//8BAAAA/v8EAPv/BQD9/wAAAgD8/wUA/P8DAP3/AgD//wAAAQD+/wIA//8AAAAAAAAAAAAAAAAAAP//AQD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wAAAQAAAP//AQD//wEAAAAAAAAA//8CAP7/AgD//wAAAQD//wAAAgD9/wMA/f8CAAAA//8AAAAAAQD+/wIA/v8BAAEA/v8BAAAA//8CAP7/AgD+/wEAAAD//wIA/v8BAP//AgD+/wEAAAD//wIA/v8CAP7/AgD+/wEAAAD//wEA//8BAP//AQD+/wMA/f8DAP3/AgD//wEAAAD//wEA//8CAP3/BAD7/wUA/P8CAAAA//8BAP//AQD//wEAAAD//wIA/v8BAAAA//8CAP3/BAD8/wQA/P8DAP7/AgD//wAAAQD+/wIA/v8CAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8CAP//AAABAP//AAABAP//AQD//wEA//8BAP//AQAAAP7/AwD9/wMA/v8BAP7/AwD+/wIA/v8AAAEAAAAAAAEA/v8BAAAAAAAAAAEA/v8CAP//AAABAP//AQAAAP7/BAD8/wMA/v8AAAEAAAD//wAAAQD+/wQA+/8EAP3/AgAAAP7/AwD9/wIA//8AAAEA//8AAAAAAQD//wAAAAABAP7/AwD7/wUA/f8CAP7/AgD9/wQA/P8EAP3/AQAAAAAAAAABAP7/AwD8/wUA+v8GAPv/AwD//wAAAAD//wEAAAAAAP//AQD//wIA/f8DAP3/AgAAAP7/AwD9/wIA//8BAP//AQAAAP7/BAD6/wcA+v8EAP3/AQABAP7/AgD/////AwD8/wMA//8AAAEA//8AAAAAAAABAP//AQD+/wMA/f8DAP7/AAACAP3/AwD+/wEAAAD+/wMA/f8DAP7/AAABAP//AQAAAP7/BAD6/wcA+v8EAP7/AAABAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AAACAP3/AwD9/wIA//8BAP//AQD//wEA//8AAAEA//8AAAEA/v8CAP//AQD+/wIA/v8CAAAA/v8DAPz/BAD8/wQA/P8EAPz/AwD+/wEAAAD//wIA/f8DAP3/AwD+/wEA/v8CAP//AAABAP////8DAPz/BAD9/wIA/v8DAPz/BAD9/wIA/////wIA/v8DAP3/AQAAAAAAAQD//wEA/v8DAP3/AwD9/wIAAAD//wEA/v8CAP//AQD//wAAAQD+/wMA/P8EAP3/AwD9/wIA/v8CAP//AQD+/wIA/v8DAP3/AgD+/wIA//8BAP7/AwD9/wIAAAD9/wYA+v8EAP3/AgD//wEA//8AAAEA/v8CAP7/AgD//wAA//8CAP7/AgD+/wIA/v8CAP//AAAAAAEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAAAAAAAAEA//8AAAEA//8BAP//AQD//wEAAAD+/wMA/f8DAP3/AwD9/wMA/v8AAAIA/P8FAPv/BAD+/wEA//8BAP//AQAAAP//AQAAAP//AQD//wEA//8BAP//AQD//wEA/v8DAP3/AwD8/wQA/f8CAP//AAAAAAEA//8AAAAAAAABAP//AAAAAAAAAQD//wAAAQD+/wMA/v8BAP//AQD//wIA/v8BAP//AQAAAP//AQD//wAAAQD//wEA/v8DAPz/BQD6/wYA+/8EAP3/AgD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAAABAP7/AQABAP7/AgD/////AgD+/wIA/v8BAAAA//8CAP3/AwD+/wEAAAAAAP//AQAAAP//AwD8/wMA/v8BAP//AgD9/wQA/P8DAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8BAAAAAAABAP3/BAD7/wYA+v8FAPz/AwD+/wEAAAAAAP//AQAAAAAAAAD//wAAAgD+/wEA//8AAAEA//8BAP7/AwD8/wQA/f8BAAEA/v8CAP7/AgD+/wIA/v8CAP////8CAP3/BQD7/wMA/v8BAAAAAAAAAP//AgD+/wEAAAAAAAAAAQD9/wQA/f8CAP////8CAP7/AgD+/wIA/f8DAP7/AQABAP3/AwD+/wEAAQD9/wMA/v8BAAAA//8BAP//AAACAP3/AgD//wEA//8BAP7/AgD//wEA/v8DAP3/AgD+/wIA//8BAP//AAABAP7/AwD8/wQA/f8CAP7/AgD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAEA/f8EAPv/BgD7/wMA/v8BAAEA/v8BAP//AgD//wAAAAD//wIA//8AAAAA//8CAP7/AQAAAP//AgD+/wEAAQD9/wUA+v8FAP3/AQABAP7/AgD9/wQA/P8EAP3/AQAAAAAAAAAAAAAAAAAAAAEA/f8EAPz/BAD9/wEA//8BAAAA//8BAP7/AwD+/wAAAQD//wAAAQD//wEA//8BAP//AQD//wEA/v8EAPv/BAD9/wIAAAD+/wIA/v8DAP3/AwD9/wIA//8BAP//AgD9/wMA/f8EAPz/AwD+/wEAAQD9/wMA//8AAAAAAAD//wIA/////wIA/v8BAAAA//8BAAAA//8BAP//AQD//wIA/P8EAP3/AgAAAP//AAABAP//AQAAAP//AQAAAP//AQD//wIA/v8CAP7/AQD//wMA/P8FAPr/BAD+/wIA//8AAP//AQAAAAAAAAAAAAAAAAD//wEAAQD+/wIA/v8BAAAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAAAAAABAP3/BAD8/wQA/f8CAP7/AgD//wAAAQD+/wIA//8AAAAAAAD//wIA/v8BAAAA//8BAAAA//8BAAAA//8CAP3/AgAAAP//AgD8/wUA+/8EAP7/AAABAP//AAABAP//AQD+/wIA/v8DAPz/BAD8/wQA/P8EAPz/AwD//wAAAQD9/wQA/f8CAAAA/v8DAP7/AQD//wEAAAD//wEAAAD//wEA//8BAAAAAAD//wEA//8BAAAA//8CAP3/AwD9/wIAAAAAAAAA//8AAAIA/v8DAPv/BAD+/wIA/v8BAP7/AgAAAP7/BAD6/wcA+v8EAP3/AwD+/wIA/v8BAP//AQAAAAAAAAD//wEA//8BAAAAAAD//wIA/P8FAP3/AQAAAP//AQAAAP//AgD+/wEAAAAAAAAAAAD//wIA//8AAAAA//8CAP//AAAAAP//AgD//wAAAAD//wIA/v8CAP7/AQAAAAAA//8CAP3/AwD+/wEAAAD//wAAAQD//wEAAAD//wEA//8BAAAAAAD//wEAAAAAAAAA//8CAP3/BAD8/wMA/v8BAP//AQD//wAAAQD//wEA//8BAP//AQAAAP//AgD+/wEAAAD//wEAAAD//wIA/v8AAAIA/f8DAP7/AQAAAP//AQD//wEAAAD//wEA//8BAP7/BAD7/wQA/v8AAAIA/f8DAP7/AQAAAP//AgD9/wQA+/8FAPz/AgAAAP//AQD//wEA//8CAP3/AwD+/wEAAAD//wEA//8BAAAA//8AAAEA//8CAP3/AwD9/wMA/f8CAAAA//8BAP//AAABAP//AQD//wEA//8BAAAA//8BAAAAAAD//wIA/f8EAPz/AwD+/wEAAAAAAP//AQD//wEAAAD//wEAAAD//wIA/f8DAP////8CAP3/AwD/////AgD9/wMA/v8CAP3/AwD9/wMA/v8AAAEA//8BAAAA//8BAAAA//8CAP3/AwD//wAA//8CAP3/BQD7/wQA/P8FAPv/BAD+/wAAAgD9/wMA/P8EAP7/AQAAAP7/AgD//wEA//8BAP7/AwD9/wMA/P8EAP3/AwD9/wIA//8AAAEA//8AAAEA//8BAP//AAABAP//AQD//wAAAAABAP//AAAAAP//AwD9/wIA/v8CAP//AQD+/wIA//8AAAIA/P8EAP7/AAACAP3/AwD+/wAAAgD9/wMA/v8BAP7/AwD9/wIAAAD//wEAAAD+/wMA/v8BAAAAAAD//wIA/f8EAP3/AQABAP7/AgD//wAAAAABAP7/AgD//wAAAQD//wAAAQD//wEAAAD//wEA//8CAP7/AgD+/wEAAQD+/wIA/v8CAP7/AgD9/wMA/v8BAP//AQAAAP//AQD//wEAAAD//wEA//8BAP//AQD//wAAAgD9/wMA/v8AAAIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP//AAAAAAEA//8BAP//AAACAP3/BAD7/wUA/f8BAAEA/f8DAP//AAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAD//wIA/v8CAP7/AQABAP7/AgD//wAAAQD//wAAAQD//wEAAAD+/wIA//8AAAIA/f8CAP//AAABAP//AQD//wAAAgD8/wUA+/8EAP7/AQD+/wIAAAD+/wQA+/8DAP//AQD+/wIA/v8CAAAA/v8CAP3/BAD9/wIAAAD+/wIA//8AAAEA//8AAAIA/P8FAPv/BAD+////AwD8/wQA/f8BAAAAAAD//wIA/v8CAP7/AQD//wEAAAAAAAAA/v8DAP7/AQAAAP//AQAAAAAA//8CAP7/AQAAAAAAAAAAAAAA//8BAAAAAAAAAAAA/v8DAP////8CAP3/AwD+/wEA//8BAP//AAABAP7/AwD9/wIA//8AAAEAAAD//wEA//8CAP7/AQAAAP//AgD/////AgD+/wEAAQD9/wQA/P8DAP////8CAP7/AQAAAAAAAAAAAP//AQD//wIA/v8BAAAA//8BAAAA//8DAPz/AwD+/wEAAAAAAP//AgD9/wQA+/8FAPv/BQD8/wMA/f8DAP3/AwD+/wEA//8BAP//AgD+/wEA//8BAAAAAAAAAP//AQD//wIA/f8DAP7/AAACAP3/AgD//wEA//8CAP3/AgAAAP//AQAAAP//AQD//wEA//8BAP7/AgD//wEA//8BAP//AQD//wEAAAD//wIA/v8BAAAAAAD//wMA/f8CAP////8DAP3/AwD9/wIA//8BAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wEA//8BAAAA//8BAP7/BAD8/wMA/v8AAAEAAAD//wEA//8AAAEA//8BAP//AAABAP//AQAAAP7/AwD9/wMA/v8BAP//AQD//wEAAAD//wEA//8AAAIA/v8BAP//AAACAP7/AgD+/wEAAAAAAAAAAAD//wIA/////wIA/f8DAP//AAAAAAAAAAAAAAAAAAABAP//AAAAAAAAAQD+/wIA/////wMA/P8DAP////8DAPz/BAD8/wQA/f8CAP//AAABAP//AQD//wAAAgD9/wMA/f8CAAAA//8AAAEA//8BAP//AAABAP//AQD//wEA//8AAAAAAQD+/wMA/P8DAP7/AgD9/wQA+/8EAP///v8EAPz/AwD+/wAAAgD+/wIA/v8AAAEAAAD//wEAAAD+/wQA/P8DAP7/AQAAAAAAAAD//wEAAAD//wIA/f8DAP7/AAACAP7/AQAAAP//AgD+/wEAAAAAAP//AgD9/wQA/f8BAAAA//8DAPz/BAD8/wQA/P8DAP7/AQABAP3/AwD9/wMA/////wEA//8BAP//AQD//wEA//8BAP7/AgAAAP7/BAD7/wQA/v8BAP//AgD9/wMA/v8BAP//AgD9/wMA/v8BAP//AQAAAAAA//8CAP3/BAD8/wMA//8AAAEA/v8BAAEA/v8DAP3/AgD//wAAAAAAAAEA//8BAP7/AgD//wEAAAD+/wMA/f8DAP3/AwD9/wIA//8AAAEA//8AAAEA/v8DAP3/AgD//wEA//8BAP//AAABAP//AQD//wAAAQD+/wMA/P8EAP3/AgD//wAAAAABAP7/AwD9/wIA//8AAAAAAQD+/wIA/////wMA/P8EAP3/AgD//wEA//8BAP//AQD//wIA/v8BAAAA/v8DAP7/AQAAAP//AAABAP//AgD9/wMA/f8DAP7/AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAAAA//8CAP3/AwD9/wMA/v8BAAAA/v8CAP//AgD+/wEA//8BAAAAAAAAAAAA//8DAPz/BQD6/wUA/f8CAP////8CAP7/AgD+/wEAAAD//wIA/f8DAP3/AgD//wEA//8AAAEA/v8DAP7/AAACAP7/AQABAP3/BAD9/wEAAQD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAQD+/wIA/v8BAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD+/wEAAQD+/wEAAQD9/wQA/f8CAP//AAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD//wAAAQD+/wMA/f8DAP3/AwD9/wMA/v8AAAEAAAD//wEA//8AAAIA/v8BAAAA//8BAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/P8FAPv/BAD9/wEAAgD8/wUA+/8DAP//AQD+/wMA/f8CAP//AQD//wIA/f8DAP7/AQABAP7/AgD+/wIA//8AAAEA/f8FAPr/BgD7/wQA/f8CAP7/AgD//wAAAQD+/wEAAAAAAAEA/v8BAAAAAQD+/wEA//8BAAAAAAD+/wMA/f8DAP7/AQD//wEAAAAAAAAA//8CAP7/AgD+/wIA//8AAAAAAAABAP//AAABAP7/AwD9/wIAAAD+/wMA/v8AAAIA/f8CAAAA//8BAP//AAABAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wAAAQD+/wIA//8AAAEA//8AAAAAAAABAP//AAAAAAAAAAAAAAAAAAAAAAEA/f8EAPz/BAD9/wEA//8CAP7/AgD9/wMA/v8BAAAA//8BAAAA/v8DAP7/AAABAP//AAABAP//AAABAP//AAAAAAEA/v8CAP7/AgD+/wIA/v8BAAEA/v8BAAEA/v8CAP////8CAP//AAABAP7/AgD+/wIA/v8DAPz/BAD8/wQA/f8CAP////8DAP3/AgD//wAAAAAAAAEA/v8CAP7/AgD//wEA/v8CAP//AAACAP3/AgD/////AwD9/wIA/////wIA/v8DAP3/AQAAAAAAAAABAP3/BAD8/wMA/////wIA/v8BAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8BAP//AgD9/wQA+/8EAP7/AQAAAAAA//8CAP7/AgD//wAAAQD//wAAAQD+/wIA/v8BAAAAAAD//wEA/v8DAP3/AwD9/wIA/v8DAP3/AgD+/wIA//8BAP7/AQAAAAEA/v8DAPv/BQD9/wIA/v8CAP7/AgD+/wIA/v8CAP////8CAP7/AQAAAAAAAAAAAAAA//8BAAAAAAAAAAAA//8CAP//AAAAAAAAAQD//wAAAQD+/wMA/f8BAAEA/v8BAAEA/f8EAPz/AwD+/wEAAAD//wEA//8BAAAA//8AAAEA//8BAP//AAACAP3/AwD9/wIAAAAAAP//AQD//wEAAAD//wEA//8BAAAAAAD//wEAAAD//wMA+/8FAP3/AQAAAP//AQAAAAAA//8CAP3/BAD8/wMA/v8BAAAA//8CAP3/AwD9/wIA//8BAP//AAAAAAAAAQD//wAAAAAAAAAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wEAAAD//wEA//8AAAIA/f8DAP3/AwD+/wEAAAD//wEAAQD9/wQA/P8DAP//AAAAAAAAAAAAAAAAAQD9/wQA/P8EAPz/AwD9/wMA/v8CAP3/AwD9/wIAAAD//wEA/v8CAP//AQD+/wMA/P8EAP3/AQAAAAAAAAAAAP//AQAAAAAAAAD//wEAAAAAAAEA/v8CAP7/AgD+/wMA/f8CAP//AAABAAAA/v8DAP7/AAACAP3/AwD+/wEA//8BAP//AQAAAP7/AwD9/wMA/f8CAP7/AgD//wAAAAABAP7/AgD//wAAAAABAP7/AwD9/wEAAAABAP//AQD+/wIA//8BAP//AAABAP7/AgD//wAAAAABAP7/AgD//wAAAAACAP3/AwD9/wIAAAAAAAAA//8BAP//AQD//wIA/f8DAP3/AgAAAP//AgD9/wMA/f8DAP7/AAABAP//AQD//wAAAAABAP//AAABAP3/BQD7/wQA/v8AAAEA//8AAAIA/f8DAP3/AgD//wEA//8BAP7/AwD9/wMA/f8CAP//AQD//wAAAQD+/wIA/v8CAP//AAAAAAAA//8CAP7/AQAAAP//AQAAAAAA//8BAAAA//8CAP7/AQAAAP//AQAAAP//AgD9/wIAAAD//wIA/f8DAP3/BAD8/wMA/v8BAP//AQD//wEA//8BAP//AQD//wAAAQD+/wQA+v8HAPn/BQD9/wEAAQD//wAAAAD//wIA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8DAPz/BAD9/wIA/v8CAP7/AgD//wAAAAAAAAEA//8BAP7/AwD9/wIAAAD//wEAAAD+/wMA/v8BAAAAAAD//wIA/f8DAP7/AgD+/wEA//8AAAEA//8AAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8CAP//AQD//wEA//8BAP//AgD9/wMA/v8AAAIA/f8DAP7/AQD//wEAAAAAAP//AQD//wIA/v8BAAAA//8BAAAA//8CAP3/AwD+/wEAAAD//wIA/v8BAAAA//8CAP3/AwD9/wQA+/8EAP3/AgAAAP//AQD+/wQA+/8EAP7/AAABAAAA/v8DAP3/AwD9/wMA/f8DAP7/AQD//wEAAAD//wEA//8BAAAA//8BAP//AAACAP7/AgD9/wMA/f8EAPz/BAD8/wMA/v8BAAAAAAAAAAAAAAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAAAAAAEA/v8CAP//AAAAAAEA/v8DAPz/BAD8/wQA/f8BAAAAAAAAAAAAAAD//wEAAAAAAP//AQD//wIA/v8AAAIA/f8EAPz/AwD+/wEAAAAAAAAAAAAAAAAAAQD+/wIA//8AAAEA//8BAP//AAABAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQD+/wMA/v8BAAAA//8BAAAAAAD//wIA/v8CAP////8BAP//AQABAP3/AwD+/wAAAgD9/wMA/v8BAAAA//8BAAAA//8CAP7/AQAAAAAAAAD//wIA/f8DAP////8BAAAA//8CAP7/AQAAAAAAAAAAAAAAAAD//wIA/v8CAP7/AQAAAP//AgD+/wIA/v8CAP7/AQABAP7/AQAAAP7/AwD+/wEAAAD//wEA//8CAP7/AgD+/wEAAAAAAP//AgD9/wQA/P8DAP3/AwD9/wQA/P8CAAAA//8CAP7/AQD//wEA//8CAP7/AQD//wEA//8CAP7/AQAAAP//AgD+/wIA/f8EAPz/AwD/////AQD//wEAAAAAAP//AQD//wIA/v8BAAAAAAABAP7/AQAAAAAAAQD+/wEAAQD9/wQA+/8GAPr/BQD8/wIAAAAAAAAA//8BAP//AQAAAAAA//8CAP3/AwD+/wEAAAD//wIA/f8DAP7/AQAAAP//AgD9/wMA/v8AAAIA/f8CAAAA/v8EAPz/AgD//wEAAAAAAP//AAACAP3/BAD7/wQA/v8BAP//AQD//wAAAgD8/wQA/f8CAP//AAABAP7/AgD//wAAAAAAAAAAAQD+/wIA/f8EAPz/BAD8/wQA/P8DAP7/AgD+/wIA/v8BAAEA/f8EAPz/AwD+/wIA/f8EAPz/AwD+/wEA//8CAP7/AQD//wEA//8BAAAA/v8DAP3/AwD9/wMA/f8DAP7/AAACAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP7/AgD//wAAAQD//wAAAgD9/wMA/f8CAAAA//8CAP3/AgAAAP7/BAD8/wIAAAD//wIA/v8BAP//AgD+/wIA/f8DAP3/AwD9/wIA//8BAP//AAABAP7/AwD9/wIA//8AAAEA//8BAP//AQD//wIA/v8CAP7/AQD//wEAAAD//wEA//8AAAEA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8AAAEA//8BAP//AAAAAAEA/v8CAP//AAAAAAAA//8CAP////8CAP7/AgD9/wMA/v8BAAAA//8AAAEA//8BAP//AQD+/wIAAAD+/wIA//8AAAIA/P8DAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAEA/v8DAPz/AwAAAP7/AgD/////AwD9/wIA//8AAAEA/v8DAP3/AgD//wAAAAAAAAAAAQD+/wIA/v8CAAAA/v8CAP//AAACAP3/AwD+/wEA//8CAP7/AQAAAP//AgD9/wMA/f8DAP7/AQAAAP//AQD//wIA/v8BAAAA//8BAAAA//8BAP//AQD//wEA/v8CAP7/AwD9/wIA/////wIA//8BAP7/AgD+/wMA/f8CAP7/AgAAAP//AQD//wEA//8BAP//AQAAAP//AAABAP7/AwD9/wIAAAD+/wMA/f8CAAAA/v8DAP7/AAACAPz/BAD+/wAAAgD9/wIAAAD//wEAAAD+/wQA+/8FAPz/AgAAAP7/AwD9/wMA/v8AAAIA/f8DAP//AAABAP7/AQABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAP//AQD//wAAAQD+/wMA/f8CAP7/AgD//wAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAEA/f8EAP3/AQABAP3/AwD+/wEA//8BAP//AQAAAP//AQD//wIA/v8CAP7/AgD+/wEAAAAAAAAA//8BAAAAAAAAAP//AQAAAAEA/v8BAAAAAAABAP7/AgD+/wMA/f8CAP//AAABAP//AQAAAP//AQD//wEAAAAAAP//AQD//wIA/v8BAAAA//8CAP7/AQAAAAAA//8CAP3/AwD+/wAAAQD//wAAAQD//wEA//8BAP//AQD//wIA/f8EAPz/AwD+/wIA/v8BAAAA//8CAP7/AQD//wEA//8BAAAA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AgD9/wQA/P8DAP7/AQAAAAAA//8CAP3/BAD8/wMA/v8BAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAAAAAAABAP7/AwD9/wIAAAD+/wMA/v8BAAAA//8BAP//AQD//wEAAAD+/wMA/P8FAPz/AgD//wAAAQD//wAAAQD//wEA//8AAAEA//8CAP3/AgD//wEAAAD//wEA//8BAAAA//8BAP//AgD+/wEA//8BAAAAAAD//wIA/f8DAP7/AQAAAP//AQD//wEAAAD+/wMA/f8DAP7/AQD//wEAAAAAAP//AgD+/wIA/////wIA//8AAAEA/v8DAP3/AgD//wEAAAD//wEA/v8DAP7/AQAAAP//AQAAAP//AgD+/wEAAAAAAAAAAAD//wEAAAD//wIA/f8EAPv/BQD8/wIAAQD9/wMA/f8DAP7/AQAAAP//AQAAAP//AgD+/wEA//8CAP3/AwD9/wIA//8BAP//AAABAP7/AgD//wAAAAABAP7/AwD8/wQA/f8DAP3/AgD//wEA//8AAAEA//8BAP//AAABAP//AAABAP//AQD//wEA//8CAP7/AQD//wIA/v8DAPz/AwD+/wIA/v8CAP7/AgD+/wEAAAD//wEA//8BAAAA//8BAP7/AwD+/wEAAAD+/wMA/f8DAP7/AAABAP//AAABAP7/AwD9/wIA/v8BAAEA//8BAP7/AQABAP//AQD+/wIA//8BAP//AAABAP//AQD+/wIA//8BAP//AAAAAAEA//8BAP//AQD//wEA/v8DAP7/AQD//wEA//8BAP//AQD//wEA//8AAAEA//8AAAEA/v8CAP//AAABAP7/AwD9/wIA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AAABAP//AQD//wAAAAABAP//AQD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AwD9/wIAAAD+/wMA/v8BAAAAAAD+/wQA/P8EAP3/AAACAP7/AgD+/wEAAAAAAAAA//8CAP7/AgD+/wEAAQD9/wQA+/8FAP3/AAABAP//AQD//wEA/v8CAP////8DAP3/AgD+/wEAAQD//wIA/P8EAP3/AgAAAP7/AwD9/wIA//8AAAEA/v8DAPz/BAD9/wEAAQD+/wIA/v8CAP7/AgD//wEA//8AAAEA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP//AQD+/wIA/v8DAP3/AgD//wAAAQD//wAAAAABAP//AQD+/wEAAQD//wAAAAAAAAAAAAAAAAAAAAD//wEAAAAAAAEA/P8FAPz/AwD/////AQAAAP//AQAAAAAA//8BAP//AgD+/wIA/f8DAP//AAAAAAEA/f8FAPv/BAD+/wAAAQD//wEA//8BAP//AQD//wAAAQD+/wIA//8AAAEA//8AAAIA/P8FAPv/BQD8/wIA//8AAAIA/f8DAP3/AwD+/wEAAAD//wEAAAD//wEAAAD+/wQA/P8DAP7/AQD//wIA/v8BAAAA//8CAP3/AwD+/wEAAAD//wIA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wEAAAD//wIA/v8BAP//AgD9/wQA+/8FAPz/BAD8/wMA/////wIA/////wMA/P8EAP3/AQABAP//AQD+/wIA/v8DAPz/BAD8/wQA/f8CAP7/AgD+/wIA/v8CAP7/AQABAP3/BAD8/wMA//8AAAEA/f8EAP3/AgD//wAAAAABAP//AQD//wEA//8CAP3/BAD7/wUA/f8BAAEA/v8BAAAAAAAAAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAAAAAAAA//8CAP3/BAD8/wMA/v8CAP3/AwD9/wMA/v8BAAAA//8BAP//AgD+/wEAAAD//wEA//8BAP//AgD9/wEAAQD//wAAAQD+/wIA/////wMA/f8CAP7/AgD//wEA//8AAAEA/v8DAP3/AgD+/wIA//8BAP//AAABAP7/AwD8/wUA+/8EAP3/AQABAP7/AgD//wAAAAABAP7/AwD+/wAAAgD9/wMA/v8BAAAAAAD//wEAAAD//wIA/f8DAP7/AAACAP3/AwD+/wAAAgD+/wAAAQAAAP//AgD+/wAAAQD//wEAAAAAAP//AQD//wIA/v8CAP7/AgD+/wEAAQD+/wIA///+/wQA/P8DAP////8BAAAAAAAAAAAAAAAAAAEA//8AAAAAAQD+/wIA/v8CAP7/AwD8/wQA/f8CAP//AQD//wEA//8BAAAA//8BAP//AAACAP7/AAABAP//AAACAPz/BAD+/wAAAQD//wAAAQD+/wMA/f8CAP//AAABAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wIAAAD//wAAAQD+/wMA/v8BAP7/AwD8/wQA/f8CAP//AAAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AAABAP7/AwD8/wUA/P8DAP3/AgD//wEAAAD//wEA/v8DAP3/AwD+/wAAAgD9/wMA/v8BAAAAAAD//wIA/v8BAAAA//8BAAEA/v8CAP3/AwD+/wIA/v8BAAAA//8CAP3/AwD/////AwD8/wMA/v8CAP7/AgD+/wEAAAD//wIA/v8CAP3/AwD+/wIA/f8DAP3/AwD+/wEA//8BAP7/AwD9/wIA//8AAAEA//8AAAEA//8AAAIA/f8DAP3/AgAAAP//AQD//wAAAQD//wEA/v8DAPz/BAD9/wEAAAAAAAAAAAAAAAAAAAABAP3/BAD9/wIA/////wEAAAAAAAAA//8BAP//AQAAAP//AQAAAP//AgD+/wEAAQD9/wQA/P8DAP7/AQD//wEA//8BAP//AQD//wEA//8BAAAA//8CAP7/AQAAAP//AQABAP3/AwD9/wMA/f8DAP3/AgAAAP//AQD//wEA//8CAP3/AwD+/wEAAAD//wAAAgD9/wMA/v8BAP//AgD9/wMA/////wEA//8BAAAA//8BAP//AQAAAP7/AwD+/wEAAAD+/wMA/v8BAP//AAAAAAIA/f8CAP//AAABAAAA/v8DAP7/AAABAP//AQD//wEA/v8CAP//AAAAAAAAAAAAAAAAAQD9/wQA/f8CAAAA/v8CAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQD//wEAAAAAAP7/AwD9/wQA/P8CAAAA//8CAP3/AwD+/wEA//8CAP3/BAD8/wIAAAAAAAAAAQD9/wMA//8AAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAA//8CAP3/BAD9/wEAAQD9/wQA/f8BAAIA/f8CAP//AAABAP//AQD+/wMA/f8CAP////8CAP//AAAAAAAAAAABAP7/AgD//wAAAQD//wAAAQD//wAAAQD//wAAAgD9/wMA/f8DAP7/AgD+/wEAAAAAAAAAAAD//wIA/f8DAP7/AQD//wAAAQD//wEA//8AAAAAAQD//wAAAQD//wEA/v8CAP7/AwD9/wIA/v8BAAAA//8DAPz/BAD8/wMAAAD+/wMA/f8DAP3/AwD8/wQA/v8BAP//AAAAAAEAAAD//wAAAQD//wEA//8AAAEA//8AAAAAAAABAP7/AgD+/wEAAQD+/wEAAAD//wIA/v8BAAAAAAAAAP//AQAAAAAAAAD//wEAAAD//wIA/v8BAAAAAAD//wIA/f8DAP7/AQD//wEA//8BAP//AAABAP//AQD//wAAAQD//wAAAQD+/wMA/f8BAAEA/v8CAP7/AQD//wEAAAD//wEA//8BAP//AgD9/wQA/P8DAP7/AQAAAP//AgD+/wAAAgD9/wQA/P8DAP7/AgD+/wIA/v8CAP//AAAAAAAAAAAAAAAA//8CAP7/AgD9/wQA/P8DAP7/AgD+/wIA/v8BAAAAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD+/wEAAAD//wEAAAD//wEAAAD+/wQA/P8CAAAA//8BAAAAAAAAAAAA//8CAP7/AwD8/wQA/P8DAP//AAAAAP//AgD+/wEA//8BAAAA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8AAAEA//8AAAEA/v8CAP//AAAAAAAAAQD//wAAAAD//wQA+/8EAP3/AQABAP//AQD//wAAAAABAP//AQD+/wMA/f8DAP3/AwD+/wEA//8BAP//AgD9/wIA//8AAAEA//8AAAAAAQD//wAAAAAAAAAAAQD+/wEAAQD9/wQA/f8AAAIA/v8BAAAA//8BAAAAAAAAAAAAAAD//wMA/P8EAPz/AwD+/wEAAAD//wIA/v8AAAIA/v8CAP7/AQAAAAEA//8AAAAAAQD//wEAAAD//wEAAAD+/wQA/P8DAP7/AAACAP3/AwD9/wMA/v8BAP7/AwD+/wIA/f8DAP3/BAD8/wMA/v8BAAAA//8BAP//AQAAAP//AQAAAP//AgD+/wIA/////wMA/P8EAP3/AQABAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AgD+/wEAAAD//wMA/P8DAP//AAAAAAEA/v8CAP7/AwD8/wUA+v8FAP3/AgD//wAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAAAAAAAAAAAAAP//AgD9/wQA/P8DAP7/AQD//wIA/v8CAP7/AQAAAP//AgD+/wIA/f8EAPv/BQD8/wIAAAD//wEA//8BAP//AAABAP//AQD//wAAAAABAP//AQD+/wMA/f8DAP7/AAABAAAA/v8EAPv/BQD8/wMA/v8BAP//AgD+/wEAAAD+/wQA/P8DAP7/AQAAAP//AgD9/wQA+/8FAPz/AgAAAP7/BAD8/wMA/v8BAP//AgD+/wIA/v8AAAMA/P8EAP3/AQABAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAAAAAAAAAABAP7/AgD+/wMA/P8EAPz/AwD/////AgD+/wIA/f8EAPv/BQD8/wMA/f8DAP3/AwD9/wIA//8BAAAA//8AAAEAAAD//wEA/v8DAP7/AQAAAP//AQAAAP//AgD+/wIA/v8BAAAA//8CAP3/BAD8/wQA/P8DAP3/AwD+/wIA/f8DAP3/AwD+/wIA/f8DAP3/BAD9/wIA/v8CAP7/AgD+/wIA//8AAP//AgD+/wEAAQD8/wYA+/8EAPz/AwD+/wMA/f8CAP7/AgD//wAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AQD+/wMA/f8CAP//AAABAP//AAAAAAAAAQD+/wIA/v8BAAEA/v8CAP7/AQAAAAAA//8CAP3/BAD9/wEAAAD//wEAAQD+/wIA/v8AAAIA/v8CAP3/AwD+/wEAAAAAAP//AgD+/wEAAQD+/wIA/v8CAP//AAABAP7/AgD//wAAAAAAAAEA/v8CAP7/AQAAAAAAAAAAAP//AQAAAAAAAQD9/wMA/v8CAP////8CAP7/AgD//wAAAAAAAAEA/v8CAP//AAABAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP//AAACAP3/AwD9/wMA/v8BAAAA//8BAAAA/v8DAP3/AgD//wAAAQD+/wIA/v8DAP3/AwD9/wEAAgD8/wUA+/8EAP3/AgD//wAAAQD+/wIA//8BAP//AAAAAAEA//8CAPz/BQD8/wMA/v8BAP//AwD8/wMA///+/wUA+/8DAAAA/P8GAPv/BAD9/wIA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAAAAAABAP7/AgD+/wEAAQD//wAAAAD//wMA/f8DAP3/AQABAP//AAABAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAABAP3/BAD8/wMA/v8CAP3/BAD7/wQA///+/wQA/P8DAP7/AQD//wEAAAD//wIA/P8EAP7/AAACAP3/AgAAAP//AQD//wEA//8AAAEA//8BAP7/AgD+/wMA/f8CAP7/AwD8/wQA/f8BAAEA/v8CAP////8CAP7/AgD+/wEAAAD//wEA//8BAAAAAAD//wEA//8BAP//AgD9/wMA/f8DAP3/AgD//wAAAgD9/wIA/v8CAP7/AwD8/wQA/f8CAP//AAABAP//AAABAP7/AwD9/wIA/v8BAAAAAAAAAP//AgD9/wMA/v8BAAEA/v8BAAAAAAAAAAEA/v8CAP//AAAAAAAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AQAAAAAA//8CAP7/AQAAAP//AQAAAP//AgD9/wMA/f8DAP7/AQAAAP//AgD+/wEAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP////8CAP7/AgD+/wIA/v8CAP7/AgD/////AgD+/wMA/f8CAP7/AgD//wAAAQD//wAAAQD+/wIA//8AAAEA/v8CAP////8DAP3/AgD/////AgD+/wMA/P8DAP7/AgD+/wIA/v8BAAEA/v8CAP//AAAAAAEA//8AAAAAAAABAP//AAAAAP//AgD+/wIA/v8BAAAA//8DAPz/BAD8/wMA/v8CAP//AAAAAAAAAAABAP7/AwD8/wUA+/8EAP7/AAAAAAEA//8BAP//AAAAAAIA/P8FAPr/BgD7/wUA+/8DAP//AAABAP//AAAAAAEA/v8CAP7/AwD9/wEAAAAAAAEA/v8CAP7/AgD+/wIA/v8CAP7/AQAAAAAAAAAAAAAAAAD//wIA/f8EAP3/AQD//wEA//8CAP////8CAP7/AgD//wEA//8AAAEA//8CAP7/AQAAAP//AQABAP3/BQD7/wMA/v8BAAEA//8AAAAAAAAAAAAAAAAAAAEA/v8CAP7/AgD/////AgD+/wIA/////wIA/v8CAP7/AgD//wEA/v8BAAAAAAABAP3/BAD8/wQA/P8DAP7/AgD//wAAAAD//wIA/v8CAP7/AQAAAAAAAAAAAP//AgD+/wEAAQD9/wQA/P8DAP7/AgD//wAAAAAAAAAAAQD+/wIA/v8CAP////8CAP//AAABAP7/AwD9/wIA//8BAAAA//8BAP//AQAAAP7/BAD7/wYA+v8EAP7/AQAAAAAAAAAAAAEA/v8CAP//AAAAAAAAAAABAP7/AQD//wEAAAAAAP//AQAAAP//AgD9/wMA/v8CAP7/AQD//wIA/v8CAP3/BAD8/wMA/v8BAAEA/v8CAP7/AgD+/wIA/v8DAPz/BAD8/wMA/////wIA/f8EAPv/BgD7/wMA/////wIAAAD//wEA/v8CAP//AQD//wAAAAAAAAAAAAAAAAAAAAD//wEAAAAAAAAA//8BAP//AQAAAAAA//8BAP//AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAA//8BAAEA/v8DAPv/BQD8/wMA/v8CAP7/AAABAP//AQD//wAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA//8BAP//AAABAP//AQD//wEA//8BAP//AAABAP7/AwD9/wIA//8AAAEA//8AAAEA/v8DAP3/AgD+/wEAAQD+/wIA/v8BAAEA/v8CAP////8DAPz/BAD8/wQA/P8EAPz/AwD/////AgD+/wIA/v8CAP3/BAD8/wQA/P8DAP////8CAP7/AQAAAP//AQAAAAAAAAD//wIA/f8EAPz/BAD9/wEAAQD9/wUA+/8EAP3/AgD//wEA//8BAP7/AwD9/wMA/v8AAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP//AAABAP7/AgD//wAAAQD+/wMA/P8EAP3/AgD//wAAAAABAP7/AwD8/wQA/f8BAAAAAAAAAAEA/v8BAAAAAAAAAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAP//AgD+/wIA/v8BAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAAAAAAAAAAAA//8DAPz/BAD8/wMA/v8CAP//AAAAAAAAAQD+/wMA/f8CAP//AAABAP//AQD+/wMA/v8BAP//AQAAAAAAAAD//wEAAAD//wIA/v8CAP3/AwD+/wIA/v8CAP3/AwD+/wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wIA/v8BAAEA/v8CAP//AAAAAAEA/v8CAP//AAABAP7/AQAAAAEA//8AAP//AgD+/wIA//8AAAAAAAAAAAEA/v8DAPz/BAD9/wIA//8BAP7/AwD9/wMA/v8AAAIA/f8EAPz/AwD9/wMA/v8BAP//AQD//wIA/f8CAP//AQAAAP//AgD8/wUA+/8EAP7/AAACAP3/AgD//wAAAQAAAP7/AwD9/wIAAAD//wEA//8BAAAAAAD//wEA//8BAAAA/v8CAP//AAACAPz/BAD9/wIA//8BAP7/AgD//wAAAQD//wAAAQD+/wMA/f8DAP3/AgD//wEA//8AAAEA//8BAP//AAAAAAEA//8BAP//AAAAAAEA/v8DAPz/BQD6/wYA+/8DAAAA/v8CAP7/AgD+/wMA/P8DAP7/AgD//wAAAAD//wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD/////AwD8/wQA/f8CAP7/AwD9/wMA/f8CAP//AQD//wEAAAD//wIA/f8DAP7/AQAAAP//AgD9/wMA/f8CAP//AQD//wEA/v8CAP//AQD//wEA/v8DAP3/AwD+/wAAAgD8/wUA/P8CAAAA/v8DAP3/AgD/////AgD//wAAAAAAAAAAAAABAP7/AgD//wAAAQD+/wIA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAQD+/wIA//8AAAAAAAAAAAEA/v8CAP3/BAD9/wIA//8AAAAAAQD+/wIA//8AAAEA/////wIA/v8CAP//AAAAAAAAAAAAAAEA/v8CAP//AAABAP7/AgAAAP7/AgD+/wIA//8BAP7/AgD//wEA//8AAAEA/v8EAPz/AwD9/wMA/f8DAP7/AQAAAP//AQD//wEA//8BAAAA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AgD9/wIAAAD//wIA/P8EAP3/AwD9/wMA/f8CAP//AAABAP//AQD+/wMA/f8DAP3/AwD+/wEAAQD9/wMA/////wIA/////wIA/v8AAAIA/v8BAAAA//8BAP//AgD+/wIA/v8BAAAAAQD+/wIA/f8EAPz/BAD7/wUA/P8DAP3/AwD9/wMA/f8CAP//AQD//wEA/v8CAP//AAACAPz/BQD7/wQA/f8CAP//AQD//wAAAAAAAAAAAQD+/wIA/v8CAP//AAAAAAAAAQD+/wIA/v8CAP////8CAP7/AgD+/wEAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wEAAAD//wEA//8AAAEA//8AAAAAAQD+/wIA/v8CAP//AQD+/wMA/f8DAP3/AgAAAP7/AwD9/wIA//8AAAAAAQD+/wMA/f8CAAAA//8BAP//AQAAAAAAAAD//wEAAAD//wIA/v8BAAAAAAAAAAAAAAD//wMA/f8CAP////8CAP7/AwD9/wIA/////wMA/P8FAPv/BAD9/wIA//8AAAEA//8AAAEA//8AAAEA/v8CAP//AAABAP7/AgD//wEA//8BAP7/BAD8/wMA/v8BAAAAAAAAAAAAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEAAQD9/wQA+/8FAP3/AAACAP3/AwD9/wMA/f8DAP3/AwD9/wIAAAD//wIA/f8CAAAA//8CAP3/AwD+/wEA//8BAAAA//8BAP7/AwD+/wAAAQD9/wQA/f8CAP//AAAAAAAAAQD//wAAAAABAP//AQD+/wIA//8BAP//AQD//wAAAQD//wEA//8BAP7/AwD9/wIA//8AAAEA//8AAAAAAAAAAAEA/v8CAP//AAAAAP//AgD+/wMA/f8BAAAA//8CAP//AAAAAAAAAAABAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/v8BAP//AQD//wEA//8AAAAAAQD//wEA//8BAP//AQD//wEAAAD//wEA//8AAAIA/P8FAPz/AwD+/wEA//8BAAAAAAAAAP//AQD//wIA/v8BAP//AQAAAAAA//8AAAEA//8CAPz/BQD6/wcA+v8EAP7/AQD//wEAAAD//wIA/v8BAAAAAAAAAAAA//8BAAAAAAAAAP//AQD//wEAAAD//wEA//8AAAEA/v8DAP3/AgD+/wIA//8BAP//AAABAP//AQD//wAAAQD//wEA//8BAP//AAABAP//AQD//wEA//8BAP//AQD//wEA//8AAAEA/v8CAP7/AgD+/wEAAQD+/wIA/v8CAP7/AwD9/wIA//8AAAAAAgD8/wUA+/8EAP7/AAABAP//AQD//wAAAQD//wAAAAAAAAEA/v8CAP7/AgD//wAAAQD//wAAAAABAP//AQD/////AwD9/wIA//8AAAEA//8BAP7/AgD//wEA//8BAP7/AgD//wEA//8AAAEA/v8EAPv/BAD9/wIAAAD+/wMA/f8CAAAA/v8DAP7/AQAAAP//AQAAAAAAAAAAAAAA//8CAP7/AgD+/wIA/v8CAP//AAABAP7/AwD9/wMA/f8CAAAA/v8DAP3/AwD+/wEA//8BAP//AQAAAP//AgD9/wMA/v8BAP//AgD+/wEAAAD+/wQA/f8BAAAA//8CAP//AAABAP7/AQABAP7/AwD9/wIA//8AAAEA/v8DAP3/AgD/////AgD+/wEAAQD9/wQA/P8DAP7/AQAAAAAA//8CAP7/AQAAAP//AgD+/wEA//8BAP//AQD//wEA/v8DAPz/BQD8/wIA//8BAP7/AwD+/wAAAgD8/wUA/P8CAAAA//8BAAAAAAD//wIA/f8DAP//AAAAAAAA//8CAP7/AgD9/wMA/v8BAAAA/v8DAP7/AAABAP//AAACAP3/AgD//wEA//8BAP//AQD//wEA//8AAAEA//8BAP//AQD+/wMA/f8DAP3/AgD//wAAAQD//wAAAQD+/wMA/P8EAP7/AAABAP//AAABAP//AAABAP//AQD//wEA//8AAAEA//8BAAAA//8AAAEA//8BAP//AAABAAAA//8AAAEA//8CAP3/AwD9/wMA/v8BAP//AQD//wAAAgD9/wMA/v8AAAEAAAD//wIA/f8DAP3/AwD+/wEA//8AAAAAAQD//wEA/v8CAP7/AgAAAP7/AwD8/wQA/f8DAP7///8EAPr/BgD8/wIA//8BAP7/AwD9/wMA/f8DAP3/AwD+/wEA//8BAP//AQD//wEA//8BAP//AAABAP7/AwD9/wIA/v8CAP7/AgD+/wEAAQD+/wIA/v8CAP//AAAAAAEA//8AAAAAAQD+/wMA/P8EAP3/AwD9/wIA//8BAAAAAAD//wEAAAD//wIA/v8BAAAA/v8DAP7/AQD//wEA/v8EAPv/BAD+/wEA//8BAP//AQAAAP//AQD//wIA/f8DAP3/AgAAAP//AAAAAAEA//8AAAAAAAABAP7/AgD//wAAAAAAAP//AwD8/wMA/v8BAP//AgD+/wEA//8BAP//AgD+/wAAAgD+/wAAAgD9/wIAAAD//wEA//8AAAEAAAD//wEA//8BAAAAAAD//wIA/f8DAP7/AQABAP3/AwD+/wEAAAD//wEAAAAAAP//AgD+/wEAAAAAAAAAAQD+/wEAAQD+/wMA/f8CAP//AQD//wEA//8BAP//AAABAP//AQD//wAAAAAAAAEA//8AAAEA/v8CAP//AAABAP//AAABAP7/AgD+/wMA/f8BAAAAAAABAP//AAD//wMA/f8DAP7/AAABAAAA//8BAAAA/v8DAP3/AgD//wAAAQD//wAAAQD+/wMA/f8CAP//AQD//wEA/v8DAP3/AwD+/wAAAQD//wEA//8CAP3/AwD+/wAAAgD+/wIA/v8CAP7/AgD//wAAAQD+/wMA/P8EAP7/AAABAP7/AwD9/wMA/v8AAAEA/v8DAP7/AAABAP7/AwD9/wMA/f8DAP7/AAACAP7/AQAAAP//AQABAP7/AgD9/wMA/f8EAP3/AQD//wAAAgD+/wIA/f8CAAAAAAAAAAAA//8BAP//AgD+/wEAAAD//wEAAAD//wEAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wAAAgD9/wMA/v8AAAEA//8BAP7/AgD//wEAAAD//wAAAQD//wIA/f8CAP7/AwD9/wIA/v8BAAEA//8AAAAAAAABAP7/AwD8/wQA/P8EAPz/BAD8/wMA/v8CAP7/AgD+/wEAAQD+/wEAAAAAAAAAAQD9/wQA/P8DAP//AAABAP7/AgD+/wIA//8BAP7/AgD/////AwD8/wQA/f8BAAAAAAAAAAEA/v8CAP7/AQAAAAEA/v8CAP3/AwD+/wEAAAD//wIA/v8BAP//AgD+/wIA/v8BAAAAAQD9/wQA/P8DAP////8CAP7/AgD+/wIA/v8BAAEA/v8DAPz/BAD8/wQA/f8CAP//AQD+/wIA//8BAAAA/v8DAP3/AwD+/wAAAQD//wAAAQD//wEA//8BAP//AQD//wEA//8CAP3/AwD9/wMA/f8DAP7/AQAAAP//AgD+/wEAAAAAAAAAAQD9/wQA/P8DAP//AAAAAAAA//8CAP7/AwD7/wYA+v8FAP3/AgD+/wEAAAAAAP//AgD9/wQA/P8DAP3/AgAAAP//AQD//wAAAQD+/wIA/v8CAP//AAAAAAAAAQD//wEA//8BAP//AQD//wEA//8BAP7/AgAAAP7/AwD9/wEAAQD//wAAAQD+/wIA//8AAAAAAAABAP7/AgD/////AwD8/wMA/////wIA/v8BAAAA//8BAAAA//8BAP//AgD9/wMA/f8CAAAA//8BAP7/AwD9/wMA/f8DAP3/AwD9/wMA/f8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAEA//8BAP7/AgD//wEA//8BAP7/AwD8/wUA/P8CAAAA/v8DAP7/AAACAP3/AwD9/wMA/f8DAP3/AwD+/wEA//8AAAIA/f8DAP3/AgAAAP//AQD//wEAAAD//wEA//8BAAAA/v8DAP3/AgD//wAAAAABAP7/AgD+/wEAAQD9/wQA/P8DAP//AAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP//AQD+/wMA/f8DAP7/AAABAAAA/v8DAP7/AAACAP3/AgD//wEA//8BAP//AAABAAAA//8BAP//AQAAAP//AQD//wEA//8BAAAA//8BAP//AQD//wEA//8CAP3/AwD9/wMA/v8BAP//AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAA//8BAAAAAAABAP3/AwD+/wIA//8AAAAA//8CAP//AAABAP3/BAD8/wMA//8AAAEA/v8BAAAAAQD+/wIA//8AAAEA/v8CAP//AAAAAAEA//8BAP7/AQABAP7/AgD+/wIA/v8BAP//AQABAP3/AwD9/wMA/v8BAP//AQD//wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAP7/AwD9/wMA/v8BAP//AQD//wEAAAD//wEA//8BAAAA//8BAP//AQAAAP//AQD//wEAAAD//wAAAQD+/wQA+/8EAP3/AgD//wEA//8BAP7/AwD+/wEAAAD//wEAAAAAAP//AgD9/wMA/v8AAAIA/f8DAP7/AAABAAAA//8BAP//AQD//wEA//8AAAIA/f8DAP3/AgD//wEAAAD//wEA//8AAAIA/f8DAP3/AgAAAP//AQD//wAAAQD//wIA/f8DAPz/BAD+/wEA//8BAP7/AwD9/wIA//8AAAEA/v8CAP//AAABAP7/AgAAAP//AQD//wEA//8CAP3/AwD9/wIA//8BAP7/AgD+/wIA//8AAAAAAAAAAAAAAAABAP3/BAD8/wQA/f8BAAAAAAAAAAAAAAAAAP//AgD9/wQA/P8EAPz/BAD7/wUA/f8BAAEA/f8DAP7/AQD//wEA//8BAAAA/v8CAP//AAACAPz/BQD7/wQA/f8DAP7/AAABAP7/AwD9/wMA/f8DAP7/AAACAP3/BAD8/wMA/v8BAAAAAAAAAP//AQD//wMA/P8DAP3/AwD//wAAAAAAAP//AwD8/wQA/f8CAP7/AgD+/wMA/f8DAP3/AgAAAP7/AwD+/wEA//8BAP//AAABAP//AQD//wAAAAACAPz/BQD7/wUA/P8CAP//AQAAAP//AQD//wEA//8BAP//AAABAAAA//8BAP7/AwD9/wMA/P8EAP7/AAAAAP//AgD+/wIA/f8DAP7/AQD//wEA//8CAP3/AwD9/wMA/v8BAAAA//8BAAAAAAAAAAEA/v8BAAAAAAAAAAAA//8BAP//AQD//wAAAQD+/wMA/f8CAP//AAABAAAA/v8EAPz/AgAAAP7/AwD+/wAAAQD//wAAAgD8/wUA+/8EAP7/AAABAP7/AgD//wAAAQD+/wEAAQD9/wQA/f8BAAAAAAD//wIA/f8EAP3/AQAAAP//AgD+/wEA//8BAP//AQD//wEA//8AAAAAAAABAP//AQD+/wEAAAAAAAEA/////wIA/f8EAPz/AwD/////AQD//wEAAAD//wEA//8BAP//AAABAP//AQD//wAAAAABAP//AQD//wAAAQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAAAAAAAAAAAAAAAAAAEA//8BAP//AAAAAAEA//8BAP7/AgD/////AwD9/wIA/v8CAP7/AwD9/wIA//8BAP//AQD//wIA/v8BAAAAAAD//wIA/v8BAAAA//8BAAAA//8BAP7/AwD9/wIA//8AAAAAAQD9/wQA/P8EAPz/BAD8/wMA/v8CAP7/AgD+/wEAAQD+/wIA/v8CAP7/AwD8/wQA/P8DAP////8CAP7/AQAAAP//AgD9/wMA/v8BAP//AQD+/wQA+/8FAPz/AwD+/wEAAAAAAAAAAAD//wIA/f8EAPz/AwD+/wAAAgD9/wMA/v8AAAEA//8AAAEA//8AAAAAAAAAAAEA/v8BAAEA/v8DAPz/BAD+/wAAAQD//wEA//8AAAEA//8CAPz/BAD+/wAAAgD9/wIAAAD+/wMA/f8CAP//AAABAP//AAABAP//AQD+/wIA/v8CAP//AAAAAAAA//8BAAEA/f8EAPz/BAD9/wIA/v8CAP//AQD//wEA/v8CAP//AAAAAAAAAAAAAAAA//8BAAEA/f8EAPz/AwD+/wIA/v8BAAAA//8CAP3/AwD+/wEA//8BAP//AQAAAP//AgD9/wIAAAAAAAAA//8BAP//AgD+/wIA/f8DAP7/AQAAAP//AgD9/wMA/f8DAP7/AgD9/wMA/f8EAPz/AwD9/wIAAQD9/wQA/P8CAAAAAAAAAAAA//8BAAAA//8BAP//AAABAP//AAABAP//AAABAP7/AgD//wEA//8AAAAAAAABAP//AAABAP//AQD//wEA//8BAAAA//8CAP3/AwD9/wMA/v8BAAAA//8CAP3/BAD8/wQA/P8DAP7/AgD+/wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAP//AgD+/wIA/v8BAAAAAAAAAAAA//8CAP7/AQAAAP//AgD9/wQA/P8DAP7/AQAAAAAAAAAAAAAAAQD+/wMA/f8CAP//AQD//wEA/v8DAP7/AQAAAP7/AwD+/wIA/v8CAP3/BAD9/wIA//8AAAAAAAAAAAAAAAAAAP//AQD//wEAAAAAAP7/AwD9/wMA/v8AAAAAAQD//wEA//8AAAIA/f8DAP7/AAACAP3/AgAAAP//AQD//wAAAQD//wEA//8AAAEA/v8CAP//AQD+/wIA/v8CAAAA/v8DAPz/BAD9/wMA/f8CAP//AAACAPz/BQD6/wYA/P8CAP//AAAAAAEA//8BAP7/AgD//wAAAgD9/wIA//8AAAEAAAD//wEA//8BAAAAAAD//wEA//8BAAAA//8AAAAAAQD+/wMA/P8EAPz/AwD+/wIA/v8BAP//AQD//wIA/f8CAP//AQD//wIA/f8DAP7/AQAAAP//AQABAP7/AQAAAP//AgD+/wEAAAAAAAAA//8BAP//AQD//wEA//8AAAEA//8BAP7/AwD8/wUA/P8CAAAA/v8CAP//AgD9/wMA/f8CAAAA//8BAAAA//8BAAAA//8BAAAA//8BAP//AAABAP//AAABAP//AAABAP7/AwD9/wMA/f8CAP//AAABAP//AAABAP7/AwD8/wUA+/8FAPv/BAD9/wMA/f8DAP3/AwD9/wIA//8AAAEA//8AAAEA/v8CAP//AQD//wAAAQD+/wMA/f8DAP3/AwD9/wMA/v8BAAAA//8CAP7/AQAAAP//AgD9/wQA/P8DAP7/AQAAAAAAAAD//wIA/v8CAP3/BAD8/wQA/f8BAAAAAAABAP7/AgD+/wEAAAAAAAAA//8CAP3/BAD8/wMA//8AAAAAAAAAAAEA/////wIA/v8DAP3/AgD+/wIA//8AAAAAAAABAP7/AgD+/wEAAAAAAAAAAAAAAP//AgD+/wIA/v8CAP////8CAP7/AgD/////AgD+/wIA/v8BAAAAAAAAAAAA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAQD+/wMA/P8EAP3/AgD+/wIA/v8CAP7/AQAAAAAA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAQD9/wQA/P8DAP////8CAP3/AwD+/wEAAAD//wIA/v8CAP7/AQABAP7/AgD/////AwD8/wMA/////wIA/////wIA/v8BAAEA/f8DAP7/AQAAAP//AgD9/wMA/f8DAP////8BAAAAAAAAAAAA//8CAP//AAAAAAAA//8CAP3/BAD8/wIA//8BAP//AgD9/wIAAAD//wEA//8CAP3/AgAAAP//AQAAAP7/AwD+/wEA//8CAP3/AwD/////AwD7/wUA/f8BAAAAAAD//wIA/v8AAAIA/f8EAPz/AwD+/wAAAgD9/wMA/v8AAAEA//8BAAAA//8BAAAA//8CAP7/AQAAAAAA//8CAP7/AQAAAP//AgD+/wEAAAD//wIA/v8BAAAA//8CAP7/AQAAAP//AgD+/wEA//8CAP7/AgD9/wMA/v8CAP7/AQD//wIA/v8CAP7/AQAAAP//AgD//wAAAAD//wIA//8BAP7/AgD+/wMA/P8EAP3/AwD9/wIA/v8DAP3/AgD//wAAAQD//wAAAAAAAAAAAQD+/wIA//8AAAEA/v8CAP//AAAAAAAAAQD+/wIA/f8DAP7/AQAAAP//AgD9/wMA/f8EAPz/BAD7/wUA/P8EAPz/AwD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAAAAAAAAAAD//wEAAAAAAP//AgD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AQD//wEA//8CAP7/AQD//wEA//8CAP7/AQAAAP//AQD//wEAAAAAAP//AQAAAAAAAAAAAP//AgD+/wIA/v8BAP//AQD//wIA/f8CAP//AQD//wEA//8BAAAA//8BAP//AQAAAP//AQAAAP//AgD9/wMA/v8CAP7/AQAAAP//AgD9/wMA/v8BAP//AQD//wEA//8BAAAA//8BAAAA//8CAP7/AQABAP3/AwD+/wIA/f8DAP3/AwD+/wEA//8CAP3/BAD7/wYA+v8FAPz/AwD+/wEA//8BAAAA//8BAP7/AwD+/wEA//8BAP//AgD9/wMA/f8DAP3/AwD+/wEA/v8DAP3/BAD7/wQA/v8BAAAA//8BAAAA//8BAP//AgD+/wEA//8BAP//AgD+/wEA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAA//8DAPz/BAD8/wMA//8AAAEA/v8BAAEA/v8CAP////8DAPz/AwD+/wEAAAD//wIA/f8EAPv/BQD8/wQA/P8CAAAA//8DAPz/AgD//wEAAAAAAAAA//8BAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAP//AgD+/wEAAAD//wEAAAD+/wMA/f8DAP3/AgD+/wIA//8AAAEA/v8DAPz/BAD+/wAAAQD//wAAAgD8/wQA/v8AAAEA//8AAAIA/f8CAP//AAACAP3/AwD8/wQA/f8CAAAA/v8CAP7/AgD//wEA/v8CAP7/AgD/////AwD8/wQA/f8BAAEA/v8DAP3/AQABAP7/AwD9/wEAAQD+/wIA//8AAAEA/////wMA/f8CAP//AAABAP//AAAAAAEA//8AAAEA/v8DAP3/AwD8/wQA/v8BAP//AAAAAAIA/f8DAPz/BAD+/wEA//8AAAAAAQD//wEA//8AAAEA//8BAP//AQD//wEA//8BAP//AQD//wEA/v8CAP//AQD//wAAAQD//wEA/v8DAP3/AwD9/wIA/v8CAP//AAAAAAAAAAABAP//AAAAAAAAAAABAP7/AgD+/wEAAQD+/wIA//8AAAAAAQD+/wMA/f8CAP//AQD+/wMA/P8EAP3/AwD9/wIA//8AAAEA//8BAP7/AwD8/wQA/f8CAP7/AwD8/wQA/f8CAP//AQD//wAAAgD8/wUA/P8CAAAA//8AAAEA//8BAAAA/v8EAPr/BwD6/wQA/f8CAP//AQD//wAAAAAAAAEA/v8CAP7/AgD+/wIA/v8BAAAA//8CAP3/BAD8/wIAAAD//wEAAAD+/wQA+/8FAPv/BQD8/wMA/f8DAP3/BAD8/wMA/f8DAP3/AwD+/wAAAQD//wAAAQD//wAAAQD+/wIA//8AAAEA//8AAAEA/v8CAAAA/v8CAP////8DAP3/AgD+/wIA/v8DAP3/AgD//wEA//8AAAEA/v8DAP3/AgD//wAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/v8BAAEA/v8DAPz/BAD9/wIA//8AAAEA//8AAAAAAQD//wEA//8AAAEAAAD//wEAAAD+/wMA/f8CAAAA//8AAAEA/v8DAP3/AwD9/wMA/f8CAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AQAAAP//AQD//wEAAAAAAP//AAACAP3/BAD7/wQA/f8DAP3/AwD9/wIA//8AAAAAAQD+/wMA/P8DAP7/AgD+/wIA/v8CAP//AAAAAAEA//8BAP//AAABAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAEA//8BAP//AQD//wEAAAAAAP//AgD9/wMA/v8BAP//AQD//wEA//8BAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AAAAAAEA//8BAP//AAAAAAEA//8CAP3/AgD//wEAAAD//wEA//8BAAAA//8BAAAA//8CAP3/AwD+/wEA//8BAAAA//8BAP//AQAAAP7/AwD9/wMA/v8AAAEA/v8CAAAA//8BAP7/AgD//wEA/v8DAPz/BAD9/wIA/v8CAP7/AgD/////AgD+/wMA/P8EAPz/AwD/////AgD+/wEAAAD//wIA/v8BAAEA/f8EAPz/BAD8/wQA/P8EAP3/AgD//wAAAQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQAAAAAA//8BAP//AQAAAP7/AwD+/wEAAAD+/wMA/v8CAP7/AQAAAP//AgD+/wIA/f8DAP7/AQAAAP7/AwD+/wEA//8BAP//AQAAAP7/AwD9/wIAAAD+/wIA//8AAAEA//8AAAEA//8BAP//AQD//wEAAAD//wEAAAD+/wMA/v8AAAIA/f8DAP7/AAACAP7/AQAAAP//AQAAAP//AgD+/wEA//8BAP//AQAAAP//AQD//wEA//8CAP3/AwD9/wMA/f8DAP7/AAABAP7/AwD+/wAAAQD+/wMA/v8AAAIA/f8DAP3/AwD+/wEAAAD//wIA/v8BAAAA//8CAP7/AgD+/wIA/v8BAAEA/v8CAP////8DAP3/AgD+/wEAAAABAP7/AgD+/wEAAQD9/wQA/P8DAP7/AgD+/wEA//8BAAAAAAD//wEA//8BAAAA//8BAP//AQAAAAAA//8BAP//AgD+/wEA//8AAAIA/v8BAP//AAABAP//AgD+/wEA//8BAAAAAAAAAP//AgD+/wIA/f8DAP7/AQAAAP//AQAAAAAAAAAAAP//AwD9/wIA/////wMA/f8CAP////8CAP//AAAAAP//AQAAAAAAAAD//wIA/v8CAP////8DAPz/BAD9/wIA//8AAAEA/v8DAP7/AAACAPz/BAD+/wEAAAD+/wMA/v8CAP7/AQAAAAAAAAAAAAAA//8BAAAA//8CAP7/AQAAAP//AQABAP3/BAD7/wYA+v8GAPr/BQD9/wIA/v8CAP7/AgD/////AgD//wAAAAAAAP//AwD9/wEAAQD9/wQA/P8EAPz/BAD7/wUA/f8BAAAA//8BAAAAAAD//wIA/f8EAPz/AwD+/wEAAAAAAP//AgD+/wEAAAD//wIA/v8BAAAAAAD//wIA/f8EAP3/AQAAAP//AgD+/wIA/v8BAP//AQD//wIA/v8AAAEA//8CAP7/AQAAAAAAAAD//wIA/v8DAPz/AwD+/wIA/////wIA/f8DAP///v8EAPv/BAD+/wEA//8BAP//AAACAP3/AwD+/wAAAQAAAP//AgD+/wEAAQD9/wMA//8AAAEA/v8BAAEA/v8CAP7/AgD//wAAAAD//wIA/v8CAP7/AQAAAAAAAAD//wEAAAABAP7/AgD+/wEAAAAAAAEA/v8CAP3/BAD8/wQA/f8BAAEA/v8CAP//AAAAAAAAAQD+/wIA/v8BAAEA/v8CAP7/AgD+/wIA/////wMA/P8EAP3/AQAAAAAAAQD9/wQA/P8DAP////8CAP7/AQAAAP//AgD+/wEAAAAAAAAA//8CAP7/AgD/////AwD8/wMA//8AAAAAAAD//wIA//8AAAAAAAD//wIA//8AAAAA//8BAAAAAAD//wEA/v8EAPz/AgD//wAAAQD//wEA//8AAAEA//8CAP7/AQD//wEAAAD//wEAAAD//wEA//8BAAAAAAAAAAAAAAAAAAAAAQD+/wIA/v8CAP7/AgD+/wEAAAD//wIA/v8BAAAAAAAAAAAAAAABAP7/AwD8/wUA/P8CAP//AAABAP//AAABAP//AQD//wEA//8BAAAA//8CAP7/AQD//wEAAAD//wIA/f8DAP7/AQAAAP//AQAAAAAA//8CAP3/AwD+/wEA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP7/AwD+/wEA//8AAAEA//8BAP//AQAAAP7/AwD9/wQA/P8CAP//AQD//wEA//8BAP//AQD//wEAAAD//wIA/f8EAPv/BQD8/wMA/v8BAP//AQD//wEA//8BAP//AAABAP7/BAD7/wUA+/8EAP7/AQAAAP//AQAAAP//AgD+/wEAAAD//wIA/v8BAAAAAAD//wIA/f8DAP//AAD//wEA//8CAP7/AAABAP//AgD+/wAAAQAAAAAAAAD//wIA/v8CAP//AAAAAP//AgD//wAAAQD+/wEAAQD+/wMA/v8AAAEA/v8DAP7/AAACAPz/BQD8/wIA//8AAAIA/f8DAP3/AwD+/wEA//8BAAAAAAAAAAAA//8CAP7/AQABAP7/AgD9/wMA/v8CAP7/AgD+/wEAAAAAAAAAAQD9/wQA/f8BAAEA/v8CAP//AAABAP//AQD//wEA//8AAAEA//8BAP//AAAAAAEA//8BAP//AQD//wEAAAD+/wMA/f8CAP////8DAPz/BAD9/wEAAQD//wAAAgD8/wQA/v///wQA+/8DAP////8CAP//AAD//wEA//8BAAEA/f8DAP3/AgAAAP//AQD//wEA//8BAP//AQAAAP//AQD//wIA/f8DAP3/AwD+/wAAAQAAAP//AQD//wEAAAAAAP//AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/v8AAAIA/v8CAP7/AQAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAQD9/wQA/P8DAP////8BAAEA/f8EAPz/AwD//wAAAAAAAAAAAQD+/wMA/P8EAP7///8EAPr/BwD6/wQA/v8BAP//AQD//wEAAAD//wAAAQD//wEAAAD+/wMA/f8DAP7/AQD//wEA//8BAAAA//8BAP//AQD//wIA/v8BAAAA//8DAP3/AgD//wAAAQAAAP7/AwD9/wIAAAD+/wMA/f8CAP//AAACAP3/AwD9/wIA//8BAAAA/v8CAP//AAABAP7/AgD//wEA/f8FAPr/BgD8/wEAAQD+/wMA/f8CAP//AAABAAAA/v8DAP3/AwD+/wEA//8BAP//AQAAAP7/AwD9/wIA//8AAAAAAQD//wEA/v8CAP//AAABAP//AAABAP//AAABAP//AQD//wAAAQD//wEA//8AAAEA//8BAP//AAABAP//AAABAP7/AgD//wAAAQD+/wIA//8AAAIA/f8CAP//AQD//wEA//8BAP//AQD+/wMA/v8AAAEA//8AAAIA/f8DAP7/AQD//wIA/v8CAP7/AQAAAAAAAAD//wEA//8BAAAA//8BAP//AQD//wIA/v8BAAAA//8BAAAA/v8EAPv/BAD9/wIA//8AAAAAAAAAAAEA/v8DAPz/BAD8/wQA/f8CAP////8DAP3/AwD9/wEAAQD//wEA/v8CAP//AAAAAAAA//8DAP3/AgD+/wEAAQD+/wMA/f8CAP7/AgD+/wMA/P8EAPz/AwD/////AgD+/wEAAAAAAP//AgD9/wMA/v8BAP//AAABAP//AAABAP7/AwD9/wEAAQD+/wMA/f8CAP//AAAAAAAAAQD+/wMA/P8DAP//AAAAAAEA/f8FAPr/BQD8/wQA/P8EAPz/AgAAAP//AgD+/wEA//8BAAAAAAD//wEA//8BAAAA//8AAAEA//8BAP//AAAAAAEA//8AAAEA/f8FAPr/BQD9/wEAAAAAAP//AgD9/wMA/v8BAAAA//8BAAAA//8CAP7/AgD+/wIA/v8CAP//AAABAP7/AgD//wAAAQD+/wIA/////wMA/P8DAAAA/f8FAPr/BQD9/wIA/////wMA/P8EAP3/AQAAAAAAAAAAAP//AQD//wIA/f8DAP7/AQD//wEA//8CAP7/AAABAP//AQD//wAAAQD//wAAAAAAAAAAAAAAAAAAAAD//wEA//8CAP3/AwD+/wEAAAD//wEAAAAAAP//AgD9/wQA/P8DAP7/AAACAP3/BAD8/wIAAAD//wIA/f8DAP7/AgD9/wMA/v8BAAAA//8BAAAA//8BAP//AgD+/wEA//8CAP7/AQD//wEAAAAAAP//AQD//wIA/f8DAP7/AQD//wEA//8CAP7/AAABAP7/BAD8/wIA//8BAP//AQD//wAAAQD+/wIA//8AAAAAAAAAAAAAAQD+/wMA/P8EAP3/AgD//wAAAAABAP7/AgD+/wIA//8AAAAAAAAAAAAAAAD//wIA/v8BAP//AQD//wIA/f8CAP//AQD//wEA//8AAAAAAQD+/wMA/P8DAP7/AQAAAAAA//8BAP//AQAAAP//AgD9/wMA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAAAAAD//wEAAAAAAP//AgD+/wIA/v8CAP7/AgD//wAAAAABAP3/BQD6/wUA/f8BAAAA//8BAP//AQD//wAAAQD+/wIA//8AAAEA/v8CAP//AAAAAAAAAAABAP//AAAAAAEA/v8EAPv/BAD+/wAAAQD//wAAAQD//wAAAQD+/wMA/f8DAP7/AQAAAP//AQAAAAAAAAAAAP//AQAAAAAAAAAAAP//AgD//wAAAAABAP7/AwD9/wIA//8BAP//AAABAP7/AwD8/wQA/f8BAAEA/v8CAP7/AgD+/wIA/v8CAP7/AgD+/wEAAQD9/wQA/P8DAP////8CAP7/AQAAAAAA//8CAP3/AwD+/wEA//8CAP3/AwD9/wMA/v8BAP//AAABAP//AAABAP7/AwD8/wQA/f8CAP////8DAP3/AwD8/wQA/P8FAPz/AQABAP7/AgD//wAAAAAAAAAAAAAAAAAAAAABAP//AAAAAAEA/v8DAPz/BQD7/wQA/P8EAPz/BAD9/wIA/v8CAP3/BAD9/wIA/v8CAP//AQD//wAAAQD//wEAAAD+/wMA/f8CAAAA/v8DAP3/AgAAAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wIA/f8CAAAA//8BAAAA/v8DAP7/AAACAP3/AwD9/wMA/v8BAAAA//8CAP7/AQAAAAAA//8BAAAA//8CAP3/AgD//wEA//8CAP3/AwD9/wMA/v8BAP//AgD9/wMA/f8DAP3/AwD9/wMA/f8CAP7/BAD7/wQA/f8BAAEA//8BAP//AAABAP//AgD9/wMA/v8BAAAA//8BAAAA//8CAP3/AwD9/wQA+/8FAPv/BAD+/wEA//8BAP//AQAAAP//AQAAAAAA//8BAAAA//8CAP3/AwD/////AgD9/wMA/v8BAAAA//8BAP//AQD//wEA//8BAP//AQD//wEA//8BAP7/AgD//wAAAAAAAAAAAAAAAP//AgD+/wEAAAAAAP//AgD9/wMA/////wIA/v8AAAIA/v8BAAAA//8AAAIA/P8FAPz/AgD//wEAAAD//wIA/f8DAP7/AgD+/wIA/v8BAAEA/v8CAP7/AgD+/wIA/v8CAP7/AgD9/wMA/v8BAAAA//8BAP//AQD//wEAAAAAAP//AQD//wEAAQD+/wEA//8BAAAAAQD+/wIA/v8CAP7/AgD+/wIA/////wIA/v8CAP7/AgD9/wQA/P8EAPz/AwD+/wEAAAD//wIA/v8CAP7/AAACAP////8DAPv/BgD7/wMA//8AAAAAAAD//wIA/v8CAP7/AQAAAP//AgD+/wEAAAD//wEA//8BAAAA//8BAP//AQD//wEAAAD//wEA//8AAAEA//8AAAEA/v8CAP7/AgD+/wIA/v8BAAEA/f8EAPz/AwD/////AgD+/wEAAAAAAP//AgD+/wEA//8CAP3/BAD8/wMA/v8BAP//AQABAP3/BAD7/wUA/f8CAP7/AgD9/wQA/f8BAAEA/v8CAP////8DAP3/AgD//wEA//8AAAAAAAACAP3/AgD+/wIA//8AAAEA/v8BAAEA/v8CAP7/AQAAAAAAAAAAAAAAAAD//wEAAAAAAAAAAAD//wIA/v8CAP//AAAAAAEA/v8CAP////8CAP7/AQAAAP//AQD//wEA//8BAP//AQAAAP//AQD//wIA/v8CAP3/AwD+/wEAAAD//wIA/f8CAAAA/v8EAPv/BAD9/wIA//8AAAAAAAAAAAAAAAAAAP//AgD+/wIA//8AAAEA/v8DAPz/BQD8/wIAAAD+/wMA/f8DAP3/AgD//wEAAAD//wAAAAABAAAA//8BAP7/AwD+/wEA//8AAAIA/f8DAP3/AwD+/wEA/v8DAP7/AQD//wEA//8CAP3/AgAAAP7/AwD9/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAEA/v8CAP//AAABAP7/AgD//wEA//8AAAEA//8AAAEA/v8CAAAA/v8CAP7/AQABAP7/AgD+/wIA/v8BAAAAAAABAP7/AQD//wIA//8AAAAAAAD//wMA/P8DAP////8CAP7/AQD//wIA/f8DAP7/AQAAAP//AgD+/wIA/v8BAAAAAQD+/wIA/v8CAP//AAABAP7/AwD9/wMA/f8CAAAA/v8DAP7/AAABAP//AAABAP//AAAAAAEA//8AAAEA/v8CAP//AQD+/wMA/P8EAP3/AgD//wAAAQD//wAAAQD//wAAAQD+/wMA/P8EAP3/AQAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAQD+/wEAAAAAAAAAAQD+/wEAAQD9/wQA/f8BAAAA//8BAP//AgD9/wMA/f8CAP//AQD//wEA//8BAP//AQD//wEA//8BAAAA//8BAP//AQD//wEAAAD+/wQA+/8EAP7/AAACAP3/AgAAAP7/BAD8/wMA/v8BAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAQD9/wUA+v8FAP3/AQABAP3/BAD8/wMA/////wEAAAAAAAAAAAD//wEAAAAAAP//AgD9/wMA/v8AAAIA/f8CAAAA//8BAAAA/v8EAPv/BAD+/wEA//8BAP7/AwD+/wAAAgD9/wMA/v8AAAEA//8AAAEA//8AAAEA/v8CAP7/AgD//wEA/v8CAP7/AgD+/wIA/v8CAP3/BAD9/wEAAAD//wIA//8AAAEA/f8DAP7/AgD/////AQD//wEA//8BAP//AAABAP7/AgAAAP7/AwD9/wIA//8BAP//AgD9/wIA//8AAAIA/v8BAP//AAACAP3/AwD9/wIAAAD+/wIA//8BAAAA/v8CAP//AQD//wEA/v8CAP//AAAAAAEA/v8CAAAA/f8FAPr/BgD8/wEAAQD+/wIA//8AAP//AgD/////AwD7/wUA/f8BAAEA/v8CAP7/AgD//wAAAAD//wIA/////wIA/v8CAP//AAAAAAEA/v8CAP//AAAAAAAAAAABAP7/AgD+/wMA/f8CAP7/AgD//wAAAQD+/wEAAQD+/wIA/v8BAAEA/v8CAP7/AQABAP//AAAAAAAAAAABAP//AAAAAAAAAQD//wEA/v8CAP//AAABAP7/AgD//wAAAQD+/wMA/v8BAAAA//8BAAAAAAAAAP//AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP3/BAD8/wMA/v8BAAAAAAAAAP//AgD+/wIA//8AAAAAAAABAP7/AwD8/wQA/v8AAAEA//8AAAIA/f8DAP7/AQD//wEA//8BAAAA/v8DAP3/AgD//wEA//8AAAEA//8AAAEA//8AAAEA/v8CAP//AAAAAAAAAAAAAAAA//8CAP7/AQAAAAAA//8DAPz/AwD+/wEAAAAAAAAA//8BAP//AQAAAP//AQD//wEA//8CAP3/AgD//wEAAAAAAP//AQAAAP//AgD9/wQA/P8DAP7/AQAAAP//AgD9/wMA/v8BAAAA//8CAP3/AwD9/wMA/v8BAAAA/v8DAP7/AQAAAP//AQAAAAAA//8CAP3/BAD8/wMA/v8BAAAA//8CAP7/AgD+/wEAAAAAAAEA/v8CAP7/AgD//wAAAAAAAAEA//8BAP7/AgD+/wMA/v///wIA/v8DAP3/AgD+/wIA//8AAAAAAQD+/wIA/v8CAP7/AgD9/wQA/P8EAPv/BgD6/wYA+/8DAP//AAAAAAEA/v8CAP////8CAP7/AQAAAAAA//8CAP7/AAABAP//AQAAAP//AQD+/wMA/f8DAP7/AAABAP//AQD//wEAAAD//wEAAAD//wIA/f8DAP7/AQD//wIA/f8DAP3/AwD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAD//wIA/v8CAP3/AwD+/wIA/v8BAP//AQAAAAAA//8BAP//AQAAAP//AQD//wEAAAAAAP//AQAAAP//AgD+/wEA//8BAP//AQD//wEA//8AAAAAAAACAP3/AgD//wAAAgD9/wMA/f8DAP3/AgAAAP//AQAAAP//AQAAAP//AQAAAP//AgD+/wEAAAD//wEAAAD//wIA/f8DAP3/AwD9/wMA/v8BAP//AQAAAAAAAAD//wEA//8CAP7/AQAAAP//AQD//wEAAAAAAP//AQAAAP//AgD+/wEAAAAAAP//AgD9/wMA/v8CAP7/AQD//wEAAQD+/wIA/f8DAP//AAAAAP//AgD+/wIA/v8BAAEA/////wMA/P8EAP3/AQAAAAAA//8CAP7/AQAAAP//AgD+/wEAAAAAAAAA//8BAAAAAAAAAAAA//8CAP7/AgD//wAAAAD//wEAAAABAP7/AgD9/wQA/f8CAP//AAABAP//AQD//wAAAQD+/wMA/f8CAP7/AgD+/wIA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP//AAAAAAAAAAABAP//AQD+/wIA//8BAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8DAP3/AgAAAP7/AgD//wAAAgD8/wQA/f8BAAEA/f8EAP3/AQABAP3/BAD8/wMA//8AAAAA//8CAP//AAAAAP//AgD+/wIA/v8CAP//AAAAAAAAAAAAAAEA/v8CAP7/AQAAAAAAAAAAAP//AQABAP7/AgD9/wMA/v8CAP7/AAACAP3/AwD9/wIA//8BAP//AAAAAAEA//8BAP7/AgD//wEAAAD+/wMA/f8CAP//AQD//wEA/v8CAP//AAABAP//AAABAP7/AwD+/wEA//8BAP//AQAAAP//AgD9/wMA/v8BAAAA//8BAAAAAAAAAP//AQAAAAAAAAAAAAAAAAAAAAEA//8BAP7/AgD//wAAAQD//wAAAQD+/wIA//8AAAIA/f8CAP//AAABAP//AQD+/wIA//8AAAAAAAAAAAAAAAAAAAAAAAAAAAAA//8DAPz/BAD9/wEAAQD+/wIA//8AAAAAAAAAAAAAAQD+/wEAAQD9/wQA/f8BAAAAAAD//wEAAAD//wEAAAD//wEAAAD//wEAAAD//wEAAAD//wEA//8BAP//AQAAAP//AgD9/wMA/v8BAAAAAAAAAAAA//8CAP7/AgD/////AgD+/wEAAAD//wIA/f8EAPv/BQD8/wMA/v8CAP7/AgD/////AwD9/wIA//8BAP//AQD//wAAAAABAP7/AwD9/wIA/v8DAP3/AgD//wEA//8CAP3/AwD9/wMA/f8DAP7/AAACAPz/BAD9/wIA//8BAP7/AgD//wAAAQD//wAAAQD//wEA//8BAP//AgD+/wEA//8BAP//AQAAAP//AQD+/wIA//8BAP//AAAAAAAAAQD//wAAAQD+/wMA/f8DAP7/AQD//wEAAAAAAAAA//8CAP7/AQABAP3/BQD6/wUA/f8CAP//AAAAAAAAAQD//wEA//8AAAEA//8BAAAA//8AAAIA/f8DAP7/AQAAAAAAAAAAAAAAAQD+/wMA/f8CAP//AAABAP//AQD//wEA//8BAP//AQAAAP//AQD//wEA//8AAAEAAAD//wEA/v8DAP7/AQD//wIA/f8DAP7/AQAAAAAA//8BAAAA//8CAP3/BAD7/wUA/P8DAP////8BAAAAAAAAAAAA//8CAP3/BAD8/wMA/v8BAP//AQAAAP//AQD//wAAAQD//wAAAQD+/wIA//8AAAEA/v8CAP//AAABAP7/AgD//wAAAQD+/wIAAAD+/wMA/f8CAAAA/v8DAP3/AwD9/wIA//8BAP7/AwD8/wUA+/8EAP3/AgD//wEA//8AAAEA//8BAP//AAAAAAEA/v8CAP//AAAAAAAAAQD//wEA/v8CAAAA//8BAP7/AwD+/wEA//8BAP//AgD9/wMA/v8BAAAAAAD//wIA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP//AAAAAAAAAAABAP//AAAAAAAAAAAAAAEA/v8CAP7/AgD//wEA/v8CAP7/AwD9/wIA/v8BAAAAAAAAAAAAAAD//wIA/v8CAP7/AgD//wAAAAAAAAAAAAAAAP//AgD9/wMA/f8DAP3/AwD8/wQA/f8CAP//AAAAAAEA/v8CAP//AQD//wEA//8BAP//AQD//wEAAAD+/wMA/v8AAAIA/v8AAAIA/f8DAP7/AQD//wIA/v8CAP7/AQABAP//AQD/////AwD9/wMA/v///wMA/P8FAPz/AgD//wEA//8BAP//AQAAAP//AQD//wIA/v8CAP3/BAD8/wQA/P8DAP7/AQAAAAAA//8BAP//AQAAAP//AQAAAP//AgD+/wEAAAD//wIA//8AAAAA//8DAPz/BQD6/wUA/v8AAAEA/v8CAP//AAABAP7/AwD9/wIA/v8DAP3/AwD9/wIAAAD+/wMA/P8FAPv/BAD8/wQA/f8BAAEA/v8BAAEA/v8CAP7/AQAAAAAAAAD//wEAAAAAAAAA//8BAAAA//8CAP3/AwD+/wEAAAAAAP//AgD9/wMA/v8CAP7/AQAAAP//AgD+/wEAAAAAAP//AgD9/wIAAAD+/wQA/P8CAP//AQD//wIA/v8AAAEAAAD//wIA/f8CAAEA/f8DAP7/AAACAP3/BAD8/wQA/P8CAAAAAAAAAAEA/f8EAPz/BAD9/wIA//8AAAEA/v8DAP3/AgD//wAAAQD+/wIA/////wMA+/8GAPv/AwD/////AgD+/wEAAAD//wIA/v8AAAEA//8BAAAA/v8DAP3/AgD//wEA//8BAP7/AgD//wAAAgD8/wUA+v8FAP7/AAABAP7/AQABAP7/AgD+/wEAAAAAAAAA//8CAP7/AgD+/wEAAQD+/wIA/v8CAP//AAAAAP//AwD9/wEAAQD9/wQA/f8BAAAAAAD//wIA/f8DAP7/AQD//wEA//8CAP3/AwD9/wIAAAD//wEA//8BAP7/AwD9/wIAAAD+/wMA/f8CAP//AQD//wEA/v8DAP3/AwD9/wIA//8BAP//AAAAAAAAAQD+/wIA/v8DAPz/AwD+/wEAAQD//wAAAAAAAAAAAAABAP7/AgD/////AwD8/wMA//8AAAEA//8AAAEA/v8DAP3/AwD9/wIA//8AAAEA//8AAAEA/f8FAPv/BAD9/wEAAQD//wAAAQD+/wMA/f8CAP//AQD+/wMA/P8EAP3/AgAAAP7/AwD8/wUA/P8CAAAA//8AAAEA/v8DAP7/AAABAP//AQD//wEA//8CAP3/AwD9/wMA/v8AAAIA/f8DAP7/AQD//wIA/f8DAP7/AQAAAAAAAAAAAAAAAAAAAAAAAQD+/wEA//8CAP3/BAD7/wUA/P8CAAAA//8BAP//AQD//wEA//8BAP//AQD//wEAAAD//wEA//8BAP//AQD//wAAAQD//wAAAQD//wAAAQD//wAAAQD+/wIA//8AAAAAAAAAAAAAAQD9/wQA/f8BAAEA/v8CAP7/AgD+/wMA/f8CAP7/AgD//wAAAQD+/wEAAAAAAAAAAQD9/wMA/v8CAP//AAD//wIA/v8DAP3/AgD+/wIA/v8CAP//AAABAP7/AgD+/wIAAAD+/wMA/f8CAP//AQD//wEA//8AAAEA//8BAP//AAABAAAA//8BAP7/AwD+/wEA/v8CAAAA/v8DAPz/AwD//wAAAAAAAAAA//8CAP7/AQAAAP//AgD+/wIA/v8BAAAAAAAAAAAAAAAAAAAAAAAAAP//AgD+/wIA/f8DAP7/AQAAAP//AgD+/wIA/v8CAP7/AgD+/wMA/f8CAP7/AgD+/wIA/v8CAP7/AgD+/wIA/v8CAP7/AwD9/wIA//8AAAEA//8BAP7/AgD//wEAAAD+/wIA//8BAP//AQD//wEAAAD//wEAAAD+/wQA/P8EAPz/AgAAAAAAAAAAAP//AgD/////AgD9/wUA+v8FAP3/AQABAP7/AQABAP7/AgD+/wIA/v8CAP3/AwD+/wEAAAD//wEA//8BAP//AgD+/wAAAgD8/wUA/P8DAP3/AwD9/wMA/f8DAP3/AwD9/wIAAAD+/wMA/v8BAAAA//8BAAAA//8CAP3/BAD8/wMA/v8BAAAAAAAAAP//AgD9/wQA/P8DAP7/AQAAAP//AQAAAP//AgD9/wMA/f8DAP7/AQAAAP//AQD//wIA/f8EAPz/AgAAAP//AgD+/wEAAAD//wEA//8BAAAA//8AAAEA/v8DAP3/AgD//wAAAQD//wAAAAABAP//AgD9/wMA/f8EAPz/AwD+/wEAAAAAAP//AgD+/wEA//8BAAAAAAD//wEA//8BAAAA//8CAP7/AQAAAP//AgD+/wIA/v8CAP3/BAD8/wMA/v8BAAAAAAD//wIA/v8CAP7/AgD+/wMA/f8DAPz/BQD8/wMA/f8DAP3/BAD7/wUA+/8FAPv/BAD+/wEAAAD//wEA//8CAP7/AgD+/wIA/v8CAP//AQD+/wMA/f8CAAAA/v8DAP3/AgD//wAAAQD+/wIA/v8CAP//AAABAP7/AgD//wAAAQD//wEA//8BAP//AQAAAP//AQAAAP//AgD9/wMA/v8CAP////8CAP7/AgD/////AgD+/wIA/f8EAPv/BQD8/wMA/v8BAP//AQAAAP//AQD//wEA//8BAAAA//8BAP//AQAAAP//AQD//wEA//8BAP//AQD//wEA//8BAP//AgD9/wQA/P8DAP7/AgD+/wIA//8AAAEA/v8CAP//AAABAP7/AwD8/wQA/f8BAAIA/P8EAP3/AgD//wEA/v8CAP//AAAAAAEA/v8CAP7/AgD//wEA//8AAAEA//8BAP//AQD//wEA/v8DAP3/AgD//wAAAQD//wAAAQD//wEA//8BAP//AgD9/wMA/f8DAP3/AwD9/wMA/v8BAP//AQD//wEAAQD9/wQA/P8CAAAA//8CAP7/AgD+/wEAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP//AwD8/wQA/P8EAPz/BAD9/wEAAAAAAAAAAQD+/wEA//8CAP7/AgD+/wEA//8CAP7/AQAAAP//AgD+/wEAAAD//wIA/f8EAPz/AwD+/wEAAAAAAAAAAAD//wIA/f8EAPz/AwD+/wEAAAD//wEAAAD//wIA/v8BAAAA//8BAAAA//8BAP//AQD+/wIA//8AAAEA/v8CAP//AAABAP7/AwD+/wEA//8BAAAAAAD//wEA//8CAP7/AQD//wEAAAD//wIA/v8CAP7/AgD9/wQA/P8DAP////8CAP7/AQAAAAAAAAAAAAAAAAAAAAAA//8CAP7/AwD8/wQA/P8DAP//AAABAP7/AgD+/wIA//8AAAAAAQD+/wMA/f8CAAAA/v8DAP3/AwD+/wAAAgD9/wMA/v8AAAIA/f8DAP7/AQD//wEA//8BAAAA//8BAP//AQAAAAAA//8BAP//AgD+/wEA//8BAP//AQD//wEA//8AAAEA/v8DAP3/AgD//wEA//8BAP//AQD//wEA//8BAP//AAABAP//AQD+/wIA//8BAP//AAABAP//AQD//wEA//8BAP7/AwD9/wMA/P8FAPv/BAD9/wMA/f8DAP3/AwD9/wMA/v8BAP//AQD//wEAAAD//wEA//8BAP//AQD//wEA//8BAP//AAABAP7/AwD9/wEAAQD+/wIA/v8CAP7/AgD+/wEAAQD9/wQA/P8DAP7/AQAAAAAAAAD//wEAAAD//wMA/P8DAP////8CAP//AAAAAAAAAAAAAAAA//8BAAAA//8CAP3/AwD+/wAAAQAAAP//AgD9/wMA/v8BAAAAAAAAAAAAAAAAAAAAAAD//wMA/P8EAPz/AwD//wAAAAAAAP//AwD8/wQA/P8DAP7/AgD//wAAAAD//wMA/P8FAPv/BAD9/wIA/v8DAP3/AgD+/wIA/v8CAP////8CAP7/AQAAAAAA//8CAP3/AgABAP3/AwD+/wEAAAAAAAAAAAD//wIA/v8DAP3/AgD//wEA//8BAAAAAAABAP7/AgD+/wIA//8BAP7/AgD+/wIA/v8CAP7/AQAAAAAA//8DAPz/AwD//wAAAAABAP3/BAD9/wIA/v8DAPz/BAD9/wIA//8AAAEA/v8DAPz/BAD8/wQA/P8EAPz/AwD+/wAAAQAAAP//AgD9/wIAAAD//wEAAAD//wEA//8AAAEA/v8CAP7/AgD+/wEAAAAAAP//AQD//wEAAAD//wEA/v8CAP//AQD//wEA/v8CAP//AAABAP//AAAAAAEA/v8DAPz/BQD7/wQA/f8CAP//AAAAAAAAAAAAAAAAAAAAAAAAAQD+/wIA//8AAAEA//8AAAEA//8AAAEA//8BAP//AAACAPz/BQD7/wQA///+/wIA//8BAAAA/v8DAP3/AwD+/wAAAQD//wEA//8BAP//AAABAP//AAACAP3/AwD9/wIA//8BAP//AQD+/wMA/P8FAPv/BAD9/wIA//8BAP7/AgD+/wIA//8AAAAA//8CAP//AAABAP3/BAD8/wQA/f8BAAEA/v8CAP7/AgD+/wMA/P8EAPz/AwD/////AgD+/wEAAAD//wEA//8CAP7/AAACAP3/BAD8/wMA/v8CAP7/AgD+/wIA//8AAAAAAAAAAAEA/v8CAP7/AgD//wAAAAAAAP//AwD9/wIA/v8BAAEA/v8CAP////8DAPz/BAD8/wQA+/8HAPn/BQD8/wMA/v8CAP7/AQAAAP//AQD//wEAAAD//wIA/f8DAP7/AQAAAP//AQD//wEAAAD//wAAAQD//wIA/f8CAAAA//8CAPz/BQD8/wMA/v8BAP//AQAAAAAAAAD//wEAAAAAAAAA//8BAAEA/f8EAPz/AwD+/wEAAAAAAAAAAAD//wIA/v8CAP7/AQAAAAAAAAD//wEAAAAAAAAA//8BAP//AQD//wEAAAD//wEAAAD+/wQA/P8DAP7/AQAAAAAAAAD//wEAAAD//wIA/v8BAP//AQD//wIA/f8DAP7/AQAAAP//AQD//wIA/v8BAP//AQD//wIA/f8CAP//"
TOGGLE_SOUND_PATH = APP_DIR / "toggle_click.wav"


def ensure_click_sound_file():
    try:
        if not CLICK_SOUND_PATH.exists() and CLICK_SOUND_B64:
            CLICK_SOUND_PATH.write_bytes(base64.b64decode(CLICK_SOUND_B64))
        return CLICK_SOUND_PATH
    except Exception:
        return None


def play_click_sound():
    if os.name != "nt":
        return
    try:
        path = ensure_click_sound_file()
        if path and path.exists():
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass


def ensure_toggle_sound_file():
    try:
        if not TOGGLE_SOUND_PATH.exists() and TOGGLE_SOUND_B64:
            TOGGLE_SOUND_PATH.write_bytes(base64.b64decode(TOGGLE_SOUND_B64))
        return TOGGLE_SOUND_PATH
    except Exception:
        return None


def play_toggle_sound():
    if os.name != "nt":
        return
    try:
        path = ensure_toggle_sound_file()
        if path and path.exists():
            winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass


def apply_theme(name: str, custom_accent=None):
    preset = THEME_PRESETS.get(name, THEME_PRESETS["purple"])
    THEME.clear()
    THEME.update(BASE)

    THEME.update(preset)


    try:
        if custom_accent and re.fullmatch(r"#[0-9a-fA-F]{6}", str(custom_accent).strip()):
            custom_accent = str(custom_accent).strip().upper()
            THEME["accent"] = custom_accent
            THEME["accent_hover"] = lighten_hex(custom_accent, 0.12)
            THEME["accent_soft"] = mix_hex(custom_accent, BASE["bg"], 0.78)
    except Exception:
        pass

    try:
        if custom_accent and re.fullmatch(r"#[0-9a-fA-F]{6}", str(custom_accent).strip()):
            custom_accent = str(custom_accent).strip().upper()
            THEME["accent"] = custom_accent
            THEME["accent_hover"] = lighten_hex(custom_accent, 0.12)
            THEME["accent_soft"] = mix_hex(custom_accent, BASE["bg"], 0.78)
    except Exception:
        pass
    return preset

apply_theme(DEFAULT_CONFIG["theme"])


def is_windows_admin():
    if os.name != "nt":
        return os.getuid() == 0 if hasattr(os, "getuid") else False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def relaunch_as_admin():
    if os.name != "nt":
        return False
    try:
        params = " ".join([f'"{a}"' for a in sys.argv])
        ctypes.windll.shell32.ShellExecuteW(None, "runas", sys.executable, params, None, 1)
        return True
    except Exception:
        return False


def _set_windows_appwindow_style(root):
    """Возвращает hwnd и принудительно делает окно обычным приложением Windows."""
    if os.name != "nt":
        return None
    try:
        root.update_idletasks()

        # Для Tkinter чаще нужен parent hwnd, но иногда parent == 0.
        hwnd = ctypes.windll.user32.GetParent(root.winfo_id())
        if not hwnd:
            hwnd = root.winfo_id()

        GWL_EXSTYLE = -20
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_APPWINDOW = 0x00040000
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_NOZORDER = 0x0004
        SWP_FRAMECHANGED = 0x0020

        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style &= ~WS_EX_TOOLWINDOW
        style |= WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        ctypes.windll.user32.SetWindowPos(
            hwnd, None, 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_FRAMECHANGED
        )
        return hwnd
    except Exception:
        return None


def force_taskbar_appwindow(root, remap=False):
    """Показывает frameless Tkinter окно в панели задач.

    Важный момент: на Windows одного SetWindowLong часто мало.
    Нужно один раз сделать withdraw/deiconify после смены стиля, иначе кнопка
    в панели задач может не появиться или появиться пустой.
    """
    if os.name != "nt":
        return
    try:
        geom = root.geometry()
        _set_windows_appwindow_style(root)

        if remap:
            root.withdraw()

            def _restore():
                try:
                    root.deiconify()
                    root.geometry(geom)
                    root.overrideredirect(True)
                    root.update_idletasks()
                    _set_windows_appwindow_style(root)
                except Exception:
                    pass

            root.after(80, _restore)
    except Exception:
        pass



def normalize_site(value: str) -> str:
    value = str(value or "").strip().lower()
    if not value:
        return ""
    value = value.replace("\\", "/").strip()
    if "://" not in value:
        value = "https://" + value
    parsed = urlparse(value)
    site = (parsed.netloc or parsed.path or "").strip().strip("/")
    if "@" in site:
        site = site.rsplit("@", 1)[-1]
    # Убираем порт, иначе строка в hosts вида example.com:443 не работает.
    if ":" in site and not site.startswith("["):
        site = site.split(":", 1)[0]
    site = site.strip(". ")
    if site.startswith("*."):
        site = site[2:]
    if site.startswith("www."):
        site = site[4:]
    # hosts не понимает пути/параметры, нужен только домен.
    site = site.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0].strip(". ")
    if not site or " " in site:
        return ""
    return site

def site_hosts_variants(site: str):
    """Домены, которые реально прописываем в hosts."""
    site = normalize_site(site)
    if not site:
        return []
    variants = [site]
    if not site.startswith("www."):
        variants.append("www." + site)
    # Частые мобильные поддомены. hosts не поддерживает wildcard, поэтому добавляем явно.
    for prefix in ("m.", "mobile."):
        if not site.startswith(prefix):
            variants.append(prefix + site)
    result = []
    seen = set()
    for item in variants:
        if item and item not in seen:
            seen.add(item)
            result.append(item)
    return result




def hash_code(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def verify_code(value: str, expected_hash: str) -> bool:
    if not value or not expected_hash:
        return False
    return hash_code(value) == expected_hash


def program_base_name(value: str) -> str:
    raw = str(value or "").strip().strip('"').lower()
    base = Path(raw).name.lower()
    if not base:
        base = raw
    if base and not base.endswith(".exe"):
        base += ".exe"
    return base


def guard_command_for_current_file() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --bs-guard'
    script = Path(sys.argv[0]).resolve()
    return f'"{sys.executable}" "{script}" --bs-guard'


def _reg_access(*flags):
    access = 0
    for f in flags:
        access |= f
    try:
        access |= winreg.KEY_WOW64_64KEY
    except Exception:
        pass
    return access


def ifeo_set_debugger(exe_name: str):
    if os.name != "nt" or winreg is None:
        return False, "IFEO поддерживается только на Windows."
    if not is_windows_admin():
        return False, "Для системной блокировки запуска нужны права администратора."
    exe_name = program_base_name(exe_name)
    if not exe_name:
        return False, "Пустое имя программы."
    try:
        key_path = IFEO_ROOT + "\\" + exe_name
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, 0, _reg_access(winreg.KEY_SET_VALUE)) as key:
            winreg.SetValueEx(key, "Debugger", 0, winreg.REG_SZ, guard_command_for_current_file())
            winreg.SetValueEx(key, IFEO_TAG, 0, winreg.REG_SZ, "1")
        return True, ""
    except Exception as e:
        return False, f"Не удалось включить системную блокировку для {exe_name}: {e}"


def ifeo_remove_debugger(exe_name: str):
    if os.name != "nt" or winreg is None:
        return False, ""
    exe_name = program_base_name(exe_name)
    if not exe_name:
        return False, ""
    try:
        key_path = IFEO_ROOT + "\\" + exe_name
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, _reg_access(winreg.KEY_SET_VALUE, winreg.KEY_QUERY_VALUE)) as key:
            try:
                tag, _ = winreg.QueryValueEx(key, IFEO_TAG)
            except Exception:
                tag = ""
            if tag == "1":
                for value_name in ("Debugger", IFEO_TAG):
                    try:
                        winreg.DeleteValue(key, value_name)
                    except FileNotFoundError:
                        pass
        return True, ""
    except FileNotFoundError:
        return True, ""
    except Exception as e:
        return False, str(e)


def read_config_safe():
    try:
        if CONFIG_PATH.exists():
            data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            cfg = DEFAULT_CONFIG.copy()
            cfg.update(data)
            cfg.setdefault("program_options", {})
            cfg.setdefault("site_options", {})
            return cfg
    except Exception:
        pass
    return DEFAULT_CONFIG.copy()


def run_guard_mode():
    # Запускается Windows-ом вместо заблокированной программы через IFEO Debugger.
    # Это не опрос раз в N мс: процесс вообще не стартует, пока guard не разрешит.
    exe_name = program_base_name(sys.argv[sys.argv.index("--bs-guard") + 1] if len(sys.argv) > sys.argv.index("--bs-guard") + 1 else "")
    original_args = sys.argv[sys.argv.index("--bs-guard") + 1:]
    original_path = original_args[0] if original_args else exe_name

    cfg = read_config_safe()
    blocked = {program_base_name(x) for x in cfg.get("blocked_programs", [])}
    options = cfg.setdefault("program_options", {})
    opts = options.get(exe_name, {})
    if not opts and exe_name.endswith(".exe"):
        opts = options.get(exe_name[:-4], {})
    code_hash = (opts or {}).get("code_hash")

    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)

    try:
        if exe_name not in blocked:
            # На случай старого ключа в реестре — чистим и запускаем.
            ifeo_remove_debugger(exe_name)
            subprocess.Popen(original_args, shell=False)
            root.destroy()
            return

        if code_hash:
            entered = simpledialog.askstring(APP_NAME, f"Программа заблокирована:\n{exe_name}\n\nВведи код для запуска:", show="*", parent=root)
            if verify_code(entered or "", code_hash):
                ifeo_remove_debugger(exe_name)
                try:
                    subprocess.Popen(original_args, shell=False)
                finally:
                    time.sleep(1.2)
                    ifeo_set_debugger(exe_name)
                root.destroy()
                return
            messagebox.showerror(APP_NAME, "Неверный код. Запуск заблокирован.", parent=root)
        else:
            messagebox.showerror(APP_NAME, f"Запуск заблокирован:\n{exe_name}", parent=root)
    except Exception as e:
        messagebox.showerror(APP_NAME, f"Ошибка guard-блокировки:\n{e}", parent=root)
    finally:
        try:
            root.destroy()
        except Exception:
            pass


def format_reset_time(timestamp):
    if not timestamp:
        return ""
    try:
        left = int(float(timestamp) - time.time())
        if left <= 0:
            return "сейчас"
        days, rem = divmod(left, 86400)
        hours, rem = divmod(rem, 3600)
        minutes, _ = divmod(rem, 60)
        if days:
            return f"{days}д {hours}ч"
        if hours:
            return f"{hours}ч {minutes}м"
        return f"{max(1, minutes)}м"
    except Exception:
        return ""


def parse_duration_to_seconds(value: str):
    raw = (value or "").strip().lower().replace(" ", "")
    if not raw:
        return None

    units = {
        "m": 60, "м": 60, "min": 60, "мин": 60, "minute": 60, "minutes": 60,
        "h": 3600, "ч": 3600, "час": 3600, "часа": 3600, "часов": 3600, "hour": 3600, "hours": 3600,
        "d": 86400, "д": 86400, "день": 86400, "дня": 86400, "дней": 86400, "day": 86400, "days": 86400,
    }

    # Plain number means minutes.
    try:
        return max(1, int(float(raw) * 60))
    except Exception:
        pass

    m = re.match(r"^(\d+(?:[.,]\d+)?)([a-zа-я]+)$", raw)
    if not m:
        return None
    num = float(m.group(1).replace(",", "."))
    unit = m.group(2)
    if unit not in units:
        return None
    return max(1, int(num * units[unit]))




def draw_smooth_round_rect(canvas, x1, y1, x2, y2, radius=10, fill="#000000", outline=None, width=1):
    return round_rect(canvas, x1, y1, x2, y2, r=radius, fill=fill, outline=outline or "", width=width)



def round_rect(canvas, x1, y1, x2, y2, r=16, **kwargs):
    """
    Old clean polygon rounded rectangle.
    No create_arc/create_oval here, so no random corner circles.
    """
    pts = [
        x1+r, y1,
        x2-r, y1,
        x2, y1,
        x2, y1+r,
        x2, y2-r,
        x2, y2,
        x2-r, y2,
        x1+r, y2,
        x1, y2,
        x1, y2-r,
        x1, y1+r,
        x1, y1,
    ]
    return canvas.create_polygon(pts, smooth=True, splinesteps=36, **kwargs)



def app_flag(widget, key, default=True):
    try:
        root = widget.winfo_toplevel()
        return bool(getattr(root, "config_data", {}).get(key, default))
    except Exception:
        return default


def play_ui_sound(widget=None):
    if widget is None or app_flag(widget, "button_sounds", True):
        play_click_sound()


def play_ui_toggle_sound(widget=None):
    if widget is None or app_flag(widget, "button_sounds", True):
        play_toggle_sound()


class Card(tk.Canvas):
    def __init__(self, master, width=300, height=180, radius=20, fill=None):
        super().__init__(master, width=width, height=height, highlightthickness=0, bd=0, bg=master.cget("bg"))
        self.radius = radius
        self.fill = fill or THEME["card"]
        self.inner = tk.Frame(self, bg=self.fill)
        self._win = self.create_window(0, 0, anchor="nw", window=self.inner)
        self.bind("<Configure>", self._redraw)
        self._redraw()

    def _redraw(self, _=None):
        self.delete("shape")
        w = max(10, self.winfo_width())
        h = max(10, self.winfo_height())
        round_rect(self, 1, 1, w-1, h-1, r=self.radius, fill=self.fill, outline=THEME["stroke"], width=1.1, tags="shape")
        self.coords(self._win, 18, 16)
        self.itemconfigure(self._win, width=max(20, w-36), height=max(20, h-32))
        self.tag_lower("shape")


class TitleButton(tk.Canvas):
    def __init__(self, master, kind, command):
        super().__init__(master, width=28, height=28, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.kind = kind
        self.command = command
        self.hover = False
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._click)
        self._draw()

    def _enter(self, _):
        self.hover = True
        self._draw()

    def _leave(self, _):
        self.hover = False
        self._draw()

    def _draw(self):
        self.delete("all")
        if self.hover:
            round_rect(self, 1, 1, 27, 27, r=8, fill="#151A2B", outline=THEME["stroke"], width=1)
        c = THEME["text"]
        if self.kind == "min":
            self.create_line(8, 18, 20, 18, fill=c, width=1.8)
        elif self.kind == "max":
            self.create_rectangle(9, 8, 19, 18, outline=c, width=1.5)
        else:
            self.create_line(9, 9, 19, 19, fill=c, width=1.6)
            self.create_line(19, 9, 9, 19, fill=c, width=1.6)


class SidebarButton(tk.Canvas):
    def __init__(self, master, icon, label, command):
        super().__init__(master, width=60, height=60, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.icon = icon
        self.label = label
        self.command = command
        self.active = False
        self.hover = False
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._click)
        self._draw()

    def _click(self, _=None):
        play_ui_toggle_sound(self)
        self.command()

    def _pulse(self, step=0):
        if step > 2:
            self._draw()
            return
        self.delete("pulse")
        pad = 4 + step * 3
        round_rect(self, pad, pad, 60-pad, 60-pad, r=18, fill="", outline=THEME["accent"], width=1.2, tags="pulse")
        self.after(35, lambda: self._pulse(step + 1))

    def set_active(self, state: bool):
        self.active = state
        self._draw()

    def _enter(self, _):
        self.hover = True
        self._draw()

    def _leave(self, _):
        self.hover = False
        self._draw()

    def _draw(self):
        self.delete("all")
        fill = THEME["card_alt"] if getattr(self, "active", False) or getattr(self, "hover", False) else THEME["sidebar"]
        outline = THEME["stroke"]
        round_rect(self, 4, 4, 54, 54, r=10, fill=fill, outline=outline, width=1)
        if getattr(self, "active", False):
            self.create_rectangle(4, 17, 8, 41, fill=THEME["accent"], outline="")

        raw = str(getattr(self, "icon", getattr(self, "raw_icon", "")))
        icon_map = {
            "⌂": "home",
            "▦": "shield-check",
            "◉": "globe",
            "⚙": "settings",
            "home": "home",
            "programs": "shield-check",
            "apps": "shield-check",
            "sites": "globe",
            "settings": "settings",
            "dashboard": "home",
        }
        icon_name = icon_map.get(raw, raw)
        color = THEME["accent"] if getattr(self, "active", False) else "#F2EEFF"
        if icon_name in ("globe", "globe-lock", "sites", "settings", "gear", "cog"):
            draw_sidebar_real_svg_icon(self, "settings" if icon_name in ("settings", "gear", "cog") else "site", 29, 29, active=getattr(self, "active", False), color=color)
        else:
            (draw_sidebar_real_svg_icon(self, "settings" if icon_name in ("settings", "gear", "cog") else "site", 29, 29, active=getattr(self, "active", False), color=color) if icon_name in ("globe", "globe-lock", "sites", "settings", "gear", "cog") else draw_real_lucide_svg(self, icon_name, 29, 29, size=35, color=color, active=getattr(self, "active", False)))


    def _draw_icon(self, cx, cy):
        c = THEME["text"]
        a = THEME["accent"]
        if self.icon == "home":
            self.create_polygon(cx-13, cy+2, cx, cy-10, cx+13, cy+2, outline=c, fill="", width=2, joinstyle=tk.ROUND)
            self.create_rectangle(cx-9, cy+1, cx+9, cy+15, outline=c, width=2)
            self.create_rectangle(cx-3, cy+7, cx+3, cy+15, outline=c, width=2)
        elif self.icon == "apps":
            for dx in (-9, 3):
                for dy in (-9, 3):
                    col = a if dx == -9 and dy == -9 else c
                    self.create_rectangle(cx+dx, cy+dy, cx+dx+6, cy+dy+6, outline=col, width=2)
        elif self.icon == "globe":
            self.create_oval(cx-14, cy-14, cx+14, cy+14, outline=c, width=2)
            self.create_line(cx-14, cy, cx+14, cy, fill=c, width=2)
            self.create_line(cx, cy-14, cx, cy+14, fill=c, width=2)
            self.create_arc(cx-8, cy-14, cx+8, cy+14, start=90, extent=180, outline=c, style=tk.ARC, width=2)
            self.create_arc(cx-8, cy-14, cx+8, cy+14, start=270, extent=180, outline=c, style=tk.ARC, width=2)
        elif self.icon == "settings":
            pts = []
            for i in range(16):
                r = 14 if i % 2 == 0 else 10
                ang = -math.pi/2 + i * (math.tau / 16)
                pts.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i+1) % len(pts)]
                self.create_line(x1, y1, x2, y2, fill=c, width=2)
            self.create_oval(cx-6, cy-6, cx+6, cy+6, outline=a, width=2)
        elif self.icon == "shield":
            self.create_polygon(cx, cy-14, cx+13, cy-9, cx+11, cy+7, cx, cy+15, cx-11, cy+7, cx-13, cy-9,
                                outline=c, fill="", width=2, joinstyle=tk.ROUND)
            self.create_oval(cx-4, cy-4, cx+4, cy+4, fill=a, outline="")
            self.create_oval(cx-9, cy-9, cx+9, cy+9, outline=a, width=1.5)


class AccentButton(tk.Canvas):
    def __init__(self, master, text, command, kind="primary", width=180, height=42):
        super().__init__(master, width=width, height=height, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.text = text
        self.command = command
        self.kind = kind
        self.hover = False
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._click)
        self._draw()

    def _enter(self, _):
        self.hover = True
        self._draw()

    def _leave(self, _):
        self.hover = False
        self._draw()

    def _click(self, _=None):
        play_ui_sound(self)
        # Для плавности не накладываем белый flash поверх кнопки.
        # Действие выполняется сразу, без задержки.
        self.command()

    def _flash(self):
        # Оставлено для совместимости, но больше не используется.
        pass

    def _draw(self):
        self.delete("all")
        w = int(self["width"])
        h = int(self["height"])
        if self.kind == "primary":
            fill = THEME["accent_hover"] if self.hover else THEME["accent"]
            outline = fill
            txt = "#FFFFFF" if self.text else THEME["text"]
        else:
            fill = THEME["card_alt"] if not self.hover else "#1C2340"
            outline = THEME["stroke"]
            txt = THEME["text"]
        round_rect(self, 1, 1, w-1, h-1, r=18, fill=fill, outline=outline, width=1.2)
        self.create_text(w/2, h/2, text=self.text, fill=txt, font=("Segoe UI Semibold", 11))


class IconActionButton(tk.Canvas):
    def __init__(self, master, icon_key, command, width=44, height=34):
        super().__init__(master, width=width, height=height, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.icon_key = icon_key
        self.command = command
        self.hover = False
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._click)
        self._draw()

    def _enter(self, _):
        self.hover = True
        self._draw()

    def _leave(self, _):
        self.hover = False
        self._draw()

    def _click(self, _=None):
        try:
            play_ui_sound(self)
        except Exception:
            pass
        if self.command:
            self.command()

    def _draw(self):
        self.delete("all")
        fill = "#1C2340" if self.hover else THEME["card_alt"]
        round_rect(self, 1, 1, int(self["width"])-1, int(self["height"])-1, r=10, fill=fill, outline=THEME["stroke"], width=1)
        draw_action_svg_icon(self, self.icon_key, int(self["width"])//2, int(self["height"])//2)


class KebabButton(tk.Canvas):
    def __init__(self, master, command, width=36, height=34):
        super().__init__(master, width=width, height=height, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.command = command
        self.hover = False
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._click)
        self._draw()

    def _click(self, event):
        play_ui_sound(self)
        self.command(event)

    def _enter(self, _):
        self.hover = True
        self._draw()

    def _leave(self, _):
        self.hover = False
        self._draw()

    def _draw(self):
        self.delete("all")
        fill = "#1C2340" if self.hover else THEME["card_alt"]
        round_rect(self, 1, 1, int(self["width"])-1, int(self["height"])-1, r=10, fill=fill, outline=THEME["stroke"], width=1)
        draw_action_svg_icon(self, "kebab_white_22", int(self["width"])//2, int(self["height"])//2)



class ModernPopupMenu(tk.Toplevel):
    def __init__(self, master, items, x, y):
        super().__init__(master)
        self.items = items
        self.overrideredirect(True)
        self.configure(bg=THEME["stroke"])
        try:
            self.attributes("-topmost", True)
        except Exception:
            pass

        self.container = tk.Frame(self, bg=THEME["card_alt"], highlightthickness=1, highlightbackground=THEME["stroke"])
        self.container.pack(fill="both", expand=True, padx=1, pady=1)

        for label, command, danger in items:
            row = tk.Label(
                self.container,
                text=label,
                fg=("#FFB4B4" if danger else THEME["text"]),
                bg=THEME["card_alt"],
                font=("Segoe UI Semibold", 10),
                padx=18,
                pady=9,
                anchor="w",
                cursor="hand2"
            )
            row.pack(fill="x")
            row.bind("<Enter>", lambda e, w=row, d=danger: self._hover(w, True, d))
            row.bind("<Leave>", lambda e, w=row, d=danger: self._hover(w, False, d))
            row.bind("<Button-1>", lambda e, cmd=command: self._run(cmd))

        self.update_idletasks()
        w = max(190, self.winfo_reqwidth())
        h = self.winfo_reqheight()

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        x = int(min(max(8, x), sw - w - 8))
        y = int(min(max(8, y), sh - h - 48))

        self.geometry(f"{w}x{h}+{x}+{y}")
        self.bind("<Escape>", lambda e: self.destroy())
        self.after(90, self._bind_outside_close)

    def destroy(self):
        try:
            if getattr(self.master, "active_context_menu", None) is self:
                self.master.active_context_menu = None
        except Exception:
            pass
        try:
            self.unbind_all("<Button-1>")
        except Exception:
            pass
        try:
            super().destroy()
        except Exception:
            pass

    def _hover(self, widget, active, danger=False):
        if active:
            widget.configure(bg=("#3A1E2A" if danger else THEME["accent_soft"]))
        else:
            widget.configure(bg=THEME["card_alt"])

    def _run(self, command):
        try:
            self.destroy()
        except Exception:
            pass
        if command:
            command()

    def _bind_outside_close(self):
        try:
            self.bind_all("<Button-1>", self._outside_click, add="+")
        except Exception:
            pass

    def _outside_click(self, event):
        try:
            x1 = self.winfo_rootx()
            y1 = self.winfo_rooty()
            x2 = x1 + self.winfo_width()
            y2 = y1 + self.winfo_height()
            if not (x1 <= event.x_root <= x2 and y1 <= event.y_root <= y2):
                self.destroy()
        except Exception:
            try:
                self.destroy()
            except Exception:
                pass



class ToggleSwitch(tk.Canvas):
    def __init__(self, master, value=False, command=None):
        super().__init__(master, width=64, height=34, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.value = bool(value)
        self.command = command
        self.hover = False
        self.animating = False
        self.knob_x = 34 if self.value else 4
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)
        self.bind("<Button-1>", self._toggle)
        self._draw()

    def _enter(self, _):
        self.hover = True
        self._draw()

    def _leave(self, _):
        self.hover = False
        self._draw()

    def _toggle(self, _=None):
        if self.animating:
            return
        play_ui_sound(self)
        self.value = not self.value
        if app_flag(self, "ui_animations", True):
            self.animate_knob()
        else:
            self.knob_x = 34 if self.value else 4
            self._draw()
        if self.command:
            self.command(self.value)

    def animate_knob(self):
        self.animating = True
        start_x = self.knob_x
        end_x = 34 if self.value else 4
        steps = 7

        def step(i=1):
            t = i / steps
            ease = 1 - (1 - t) * (1 - t)
            self.knob_x = start_x + (end_x - start_x) * ease
            self._draw()
            if i < steps:
                self.after(13, lambda: step(i + 1))
            else:
                self.knob_x = end_x
                self.animating = False
                self._draw()

        step()

    def _pill(self, x1, y1, x2, y2, r, fill, outline="", width=1):
        # ровная pill-форма через arc/rect, без пиксельного polygon smooth
        self.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline="")
        self.create_rectangle(x1, y1+r, x2, y2-r, fill=fill, outline="")
        self.create_oval(x1, y1, x1+2*r, y1+2*r, fill=fill, outline="")
        self.create_oval(x2-2*r, y1, x2, y1+2*r, fill=fill, outline="")
        self.create_oval(x1, y2-2*r, x1+2*r, y2, fill=fill, outline="")
        self.create_oval(x2-2*r, y2-2*r, x2, y2, fill=fill, outline="")
        if outline:
            self.create_arc(x1, y1, x1+2*r, y1+2*r, start=90, extent=90, outline=outline, width=width, style="arc")
            self.create_arc(x2-2*r, y1, x2, y1+2*r, start=0, extent=90, outline=outline, width=width, style="arc")
            self.create_arc(x2-2*r, y2-2*r, x2, y2, start=270, extent=90, outline=outline, width=width, style="arc")
            self.create_arc(x1, y2-2*r, x1+2*r, y2, start=180, extent=90, outline=outline, width=width, style="arc")
            self.create_line(x1+r, y1, x2-r, y1, fill=outline, width=width)
            self.create_line(x1+r, y2, x2-r, y2, fill=outline, width=width)
            self.create_line(x1, y1+r, x1, y2-r, fill=outline, width=width)
            self.create_line(x2, y1+r, x2, y2-r, fill=outline, width=width)

    def _draw(self):
        self.delete("all")
        w = int(self["width"])
        h = int(self["height"])

        track = THEME["accent"] if self.value else "#161C31"
        if self.hover and not self.value:
            track = "#1C2440"
        outline = THEME["accent_hover"] if self.value else "#30385D"

        self._pill(0, 0, w-1, h-1, 17, fill=track, outline=outline, width=1)

        knob = 26
        x1 = int(round(self.knob_x))
        y1 = 4
        x2 = x1 + knob
        y2 = y1 + knob

        self.create_oval(x1+1, y1+1, x2+1, y2+1, fill="#000000", outline="", stipple="gray50")
        self.create_oval(x1, y1, x2, y2, fill="#F2EEFF", outline="#FFFFFF", width=1)


class EntryBox(tk.Frame):
    def __init__(self, master, width=380):
        super().__init__(master, bg=master.cget("bg"))
        self.width = width
        self.canvas = tk.Canvas(self, width=width, height=46, bg=master.cget("bg"), highlightthickness=0, bd=0)
        self.canvas.pack()
        self.entry = tk.Entry(self, bg="#0E1222", bd=0, fg=THEME["text"], insertbackground=THEME["text"], font=("Segoe UI", 11))
        self.entry.place(x=16, y=12, width=width-32, height=22)
        self.entry.bind("<FocusIn>", lambda e: self._draw(True))
        self.entry.bind("<FocusOut>", lambda e: self._draw(False))
        self._draw(False)

    def _draw(self, focus=False):
        self.canvas.delete("all")
        round_rect(self.canvas, 1, 1, self.width-1, 45, r=14,
                   fill="#0E1222", outline=(THEME["accent"] if focus else THEME["stroke"]), width=1.2)

    def get(self):
        return self.entry.get()

    def insert(self, idx, value):
        self.entry.insert(idx, value)

    def delete(self, a, b=None):
        self.entry.delete(a, b)

    def bind(self, sequence=None, func=None, add=None):
        self.entry.bind(sequence, func, add)

    def focus_set(self):
        self.entry.focus_set()


class ModernSlider(tk.Canvas):
    def __init__(self, master, value=99, minimum=65, maximum=100, width=520, command=None):
        super().__init__(master, width=width, height=28, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.value = float(value)
        self.minimum = minimum
        self.maximum = maximum
        self.command = command
        self.width_px = width
        self.bind("<Button-1>", self._event)
        self.bind("<B1-Motion>", self._event)
        self._draw()

    def set(self, value):
        self.value = max(self.minimum, min(self.maximum, float(value)))
        self._draw()

    def get(self):
        return self.value

    def _event(self, event):
        left, right = 12, self.width_px - 12
        x = max(left, min(right, event.x))
        ratio = (x - left) / (right - left)
        self.value = self.minimum + ratio * (self.maximum - self.minimum)
        self._draw()
        if self.command:
            self.command(self.value)

    def _draw(self):
        self.delete("all")
        left, right, y = 12, self.width_px - 12, 14
        ratio = (self.value - self.minimum) / (self.maximum - self.minimum)
        knob = left + ratio * (right - left)
        self.create_line(left, y, right, y, fill="#343C5A", width=8, capstyle=tk.ROUND)
        self.create_line(left, y, knob, y, fill=THEME["accent"], width=8, capstyle=tk.ROUND)
        self.create_oval(knob-9, y-9, knob+9, y+9, fill="#F0EAFF", outline=THEME["accent"], width=2)


class Orb(tk.Canvas):
    def __init__(self, master):
        super().__init__(master, width=54, height=54, bg=master.cget("bg"), highlightthickness=0, bd=0)
        self.phase = 0
        self.running = True
        self.animate()

    def animate(self):
        if not self.running:
            return
        self.phase = (self.phase + 4) % 360
        self.delete("all")
        cx, cy = 27, 27
        pulse = (math.sin(math.radians(self.phase*2)) + 1) / 2
        outer = 18 + pulse * 2
        self.create_oval(cx-outer, cy-outer, cx+outer, cy+outer, outline=THEME["accent"], width=2)
        self.create_oval(cx-14, cy-14, cx+14, cy+14, fill=THEME["accent_soft"], outline=THEME["accent"], width=1)
        self.create_arc(cx-18, cy-18, cx+18, cy+18, start=self.phase, extent=110, style=tk.ARC, outline=THEME["accent_hover"], width=2)
        self.create_oval(cx-7, cy-7, cx+7, cy+7, fill="#DCCFFF", outline="")
        self.create_oval(cx-3, cy-3, cx+3, cy+3, fill=THEME["accent"], outline="")
        self.after(45, self.animate)


class ThemeTile(tk.Canvas):
    def __init__(self, master, color, name, selected, command):
        super().__init__(master, width=96, height=96, bg=master.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.color = color
        self.name = name
        self.selected = selected
        self.command = command
        self.bind("<Button-1>", lambda e: self.command())
        self._draw()

    def _draw(self):
        self.delete("all")
        round_rect(self, 2, 2, 94, 74, r=16, fill=self.color, outline=(THEME["accent"] if self.selected else THEME["stroke"]), width=2 if self.selected else 1)
        if self.selected:
            self.create_text(48, 38, text="✓", fill="#FFFFFF" if self.color.lower() != "#eaeaf1" else "#111111", font=("Segoe UI Bold", 22))
        self.create_text(48, 87, text=self.name, fill=(THEME["text"] if self.selected else THEME["muted"]), font=("Segoe UI", 10))


class Toast(tk.Toplevel):
    def __init__(self, master, message):
        super().__init__(master)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=BASE["bg"])
        self.active_context_menu = None

        # Было слишком мало: Card 76px давал внутренней области около 44px,
        # из-за этого текст уведомления резался снизу.
        width = 340
        height = 112

        card = Card(self, width=width, height=height, radius=16, fill=THEME["card"])
        card.pack(fill="both", expand=True)

        tk.Label(
            card.inner,
            text=APP_NAME,
            fg=THEME["text"],
            bg=THEME["card"],
            font=("Segoe UI Semibold", 11)
        ).pack(anchor="w")

        tk.Label(
            card.inner,
            text=message,
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 10),
            wraplength=285,
            justify="left"
        ).pack(anchor="w", pady=(8, 0))

        self.update_idletasks()
        x = master.winfo_rootx() + master.winfo_width() - width - 22
        y = master.winfo_rooty() + master.winfo_height() - height - 28
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.after(2600, self.destroy)




def _paste_clipboard_into_widget(widget):
    try:
        data = widget.clipboard_get()
    except Exception:
        return "break"

    try:
        # Some widgets are nested; make sure the real focused widget is used.
        try:
            focused = widget.focus_get()
            if focused is not None:
                widget = focused
        except Exception:
            pass

        cls = widget.winfo_class()
        if cls in ("Entry", "TEntry") or isinstance(widget, tk.Entry):
            try:
                widget.delete("sel.first", "sel.last")
            except Exception:
                pass
            widget.insert(widget.index(tk.INSERT), data)
            return "break"

        if cls in ("Text",) or isinstance(widget, tk.Text):
            try:
                widget.delete("sel.first", "sel.last")
            except Exception:
                pass
            widget.insert(tk.INSERT, data)
            return "break"
    except Exception:
        pass

    return "break"


def _bind_paste_to_existing_entries(widget):
    try:
        cls = widget.winfo_class()
        if cls in ("Entry", "TEntry", "Text") or isinstance(widget, (tk.Entry, tk.Text)):
            widget.bind("<Control-v>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-V>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Shift-Insert>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-KeyPress-Cyrillic_em>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-KeyPress-M>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-KeyPress-m>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-KeyPress-М>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-KeyPress-м>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<KeyPress>", lambda e: _paste_clipboard_into_widget(e.widget) if _is_ctrl_v_like_event(e) else None, add="+")
            # Russian keyboard layouts often produce Cyrillic keysyms with Ctrl.
            widget.bind("<Control-igrave>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
            widget.bind("<Control-Cyrillic_em>", lambda e: _paste_clipboard_into_widget(e.widget), add="+")
    except Exception:
        pass

    try:
        for child in widget.winfo_children():
            _bind_paste_to_existing_entries(child)
    except Exception:
        pass


def _is_ctrl_v_like_event(event):
    try:
        # Ctrl mask in Tk is 0x4.
        if not (int(event.state) & 0x4):
            return False

        keysym = str(getattr(event, "keysym", "") or "").lower()
        char = str(getattr(event, "char", "") or "").lower()
        keycode = int(getattr(event, "keycode", 0) or 0)

        # English layout: v / V.
        if keysym in ("v", "V".lower()) or char == "v":
            return True

        # Russian layout: physical V is м / М.
        if keysym in ("cyrillic_em", "м") or char in ("м", "М".lower()):
            return True

        # Windows fallback: physical V key.
        if keycode == 86:
            return True
    except Exception:
        pass
    return False


def _global_ctrl_v_handler(root, event):
    try:
        if _is_ctrl_v_like_event(event):
            return _paste_clipboard_into_widget(root)
    except Exception:
        pass
    return None


def enable_ctrl_v_paste(root):
    """
    Включает вставку в Entry/Text на EN и RU раскладке:
    Ctrl+V, Ctrl+М/м, Shift+Insert.
    """
    try:
        paste = lambda e: _paste_clipboard_into_widget(e.widget)

        for cls in ("Entry", "Text", "TEntry"):
            root.bind_class(cls, "<Control-v>", paste, add="+")
            root.bind_class(cls, "<Control-V>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-v>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-V>", paste, add="+")

            # Russian layout physical V -> Cyrillic м.
            root.bind_class(cls, "<Control-KeyPress-Cyrillic_em>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-igrave>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-M>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-m>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-М>", paste, add="+")
            root.bind_class(cls, "<Control-KeyPress-м>", paste, add="+")

            root.bind_class(cls, "<Shift-Insert>", paste, add="+")
    except Exception:
        pass

    try:
        # Global fallback by event.keycode/char, works even if Tk keysyms differ.
        root.bind_all("<KeyPress>", lambda e: _global_ctrl_v_handler(root, e), add="+")
        root.bind_all("<Shift-Insert>", lambda e: _paste_clipboard_into_widget(root), add="+")
    except Exception:
        pass

    try:
        _bind_paste_to_existing_entries(root)
    except Exception:
        pass



class BlockSecurityApp(tk.Tk):

    def minimize_to_tray(self):
        try:
            self.withdraw()
        except Exception:
            try:
                self.destroy()
            except Exception:
                pass

    def restore_from_tray(self):
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
        except Exception:
            pass

    def toggle_tray_setting(self):
        try:
            self.config_data["minimize_to_tray_on_close"] = bool(
                self.minimize_to_tray_var.get()
            )
            if hasattr(self, "save_config"):
                self.save_config()
        except Exception:
            pass

    def on_close(self):
        try:
            if self.config_data.get("minimize_to_tray_on_close", True):
                self.minimize_to_tray()
                return
        except Exception:
            pass

        try:
            self.destroy()
        except Exception:
            pass


    def __init__(self):
        super().__init__()
        enable_ctrl_v_paste(self)
        # Полностью прячем окно до первой нормальной отрисовки.
        # Это убирает белый квадрат Tk в левом верхнем углу при старте.
        try:
            self.withdraw()
            self.configure(bg=BASE["bg"])
        except Exception:
            pass
        self.embedded_icon_path = ensure_embedded_icon_files()
        self.withdraw()
        self.title(APP_NAME)
        try:
            if getattr(self, "embedded_icon_path", None) and str(self.embedded_icon_path).lower().endswith(".ico"):
                self.iconbitmap(str(self.embedded_icon_path))
        except Exception:
            pass
        self.geometry("1240x790")
        self.minsize(1120, 720)
        self.configure(bg=BASE["bg"])
        # Стабильный режим окна: обычная рамка Windows.
        # Так кнопка в панели задач не пропадает при Alt-Tab/клике по другим окнам/сворачивании.
        self.overrideredirect(False)
        
        self.tray_icon = None
        self.tray_visible = False

        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.config_data = self.load_config()
        self.sanitize_self_protection()
        apply_theme(self.config_data.get("theme", "purple"), self.config_data.get("custom_accent_color", ""))
        self.fullscreen = False
        self._normal_geometry = None
        self._is_minimizing = False
        self._taskbar_ready = False
        self._drag = {"x": 0, "y": 0}
        self.current_page = "dashboard"
        self.blocker_running = True
        self._last_killed = {}
        self._auth_pending_pids = set()
        self._allowed_pids = {}
        self.sidebar_buttons = {}
        self.pro_limit_banner = None
        self._pro_banner_visible = False
        self._pro_banner_anim = None

        self._bg_source_path = None
        self._bg_source_mode = None
        self._bg_image_original = None
        self._bg_photo = None
        self._bg_last_size = None
        self._bg_gif_frames = []
        self._bg_gif_index = 0
        self._bg_video_cap = None
        self._bg_video_frame = None
        self._bg_animation_job = None
        self._attached_bg_canvases = []
        self._admin_hint_shown = False

        self._target_alpha = float(self.config_data.get("transparency", 0.99))
        self.attributes("-topmost", bool(self.config_data.get("always_on_top", False)))

        self.bind("<Map>", self._on_map)
        self.bind("<FocusIn>", self._on_focus_in)
        self.bind("<F11>", lambda e: self.toggle_fullscreen())
        self.bind("<Escape>", lambda e: self.exit_fullscreen())

        self.build_shell()
        self.show_page(self.current_page)
        self.after(120, self.reveal_after_first_paint)
        self.deiconify()
        self.sync_system_program_blocking(show_errors=False)
        if is_windows_admin():
            self.apply_hosts_blocking()
        self.enforce_program_blocks_now()
        self.start_blocker_thread()

    def load_config(self):
        if CONFIG_PATH.exists():
            try:
                data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
                cfg = DEFAULT_CONFIG.copy()
                cfg.update(data)
                cfg.setdefault("program_options", {})
                cfg.setdefault("site_options", {})
                cfg.setdefault("background_mode", "default")
                cfg.setdefault("background_path", "")
                cfg.setdefault("background_dim", 42)
                if cfg.get("ui_version") != 28:
                    cfg["ui_version"] = 28
                    # Keep dark background if old version had theme-painted background.
                    old_theme_bgs = {"#060A14", "#070913", "#090611", "#0B0710", "#060D0B", "#110B06", "#12070A", "#F5F5F5"}
                    if cfg.get("background_color") in old_theme_bgs:
                        cfg["background_color"] = BASE["bg"]
                self.save_config(cfg)
                return cfg
            except Exception:
                pass
        self.save_config(DEFAULT_CONFIG.copy())
        return DEFAULT_CONFIG.copy()

    def save_config(self, data=None):
        if data is not None:
            self.config_data = data
        CONFIG_PATH.write_text(json.dumps(self.config_data, ensure_ascii=False, indent=2), encoding="utf-8")

    def build_shell(self):
        self.bg_canvas = tk.Canvas(self, bg=self.config_data.get("background_color", BASE["bg"]), highlightthickness=0, bd=0)
        self.bg_canvas.place(relx=0, rely=0, relwidth=1, relheight=1)
        self.bg_canvas.bind("<Configure>", self.draw_background)

        self.sidebar = tk.Frame(self, bg=THEME["sidebar"], width=84)
        self.sidebar.place(x=0, y=0, width=84, relheight=1)

        self.titlebar = tk.Frame(self, bg=THEME["title"], height=52)
        self.titlebar.place(x=84, y=0, relwidth=1, width=-84, height=52)
        self.titlebar.bind("<ButtonPress-1>", self.start_move)
        self.titlebar.bind("<B1-Motion>", self.do_move)

        self.content = tk.Frame(self, bg=self.config_data.get("background_color", BASE["bg"]))
        self.content.place(x=84, y=52, relwidth=1, width=-84, relheight=1, height=-52)

        self.logo = Orb(self.sidebar)
        self.logo.place(x=15, y=14)

        nav = [("dashboard", "home"), ("programs", "apps"), ("sites", "globe"), ("settings", "settings")]
        y = 104
        for key, icon in nav:
            btn = SidebarButton(self.sidebar, icon, key, lambda k=key: self.show_page(k))
            btn.place(x=12, y=y)
            self.sidebar_buttons[key] = btn
            y += 72

        self.top_title = tk.Label(self.titlebar, text=APP_NAME, fg=THEME["text"], bg=THEME["title"], font=("Segoe UI Semibold", 12))
        self.top_title.place(x=14, y=14)
        self.top_title.bind("<ButtonPress-1>", self.start_move)
        self.top_title.bind("<B1-Motion>", self.do_move)

        # Статус "Защита включена" убран, чтобы не перекрывал Pro-плашку.
        self.admin_chip = tk.Canvas(self.titlebar, width=1, height=1, bg=THEME["title"], highlightthickness=0, bd=0)
        self.admin_chip.place_forget()

        self.create_pro_limit_banner()

    def draw_background(self, _=None):
        c = self.bg_canvas
        c.delete("all")
        w = max(100, c.winfo_width())
        h = max(100, c.winfo_height())
        bg = self.config_data.get("background_color", BASE["bg"])
        c.configure(bg=bg)
        c.create_rectangle(0, 0, w, h, fill=bg, outline="")

        mode = self.config_data.get("background_mode", "default")
        if mode in ("image", "gif", "video") and self.config_data.get("background_path"):
            if self.draw_custom_background(w, h):
                dim = max(0, min(85, int(self.config_data.get("background_dim", 42))))
                if dim:
                    stipple = "gray75" if dim < 25 else "gray50" if dim < 55 else "gray25"
                    c.create_rectangle(0, 0, w, h, fill="#000000", outline="", stipple=stipple)
                self.draw_attached_backgrounds()
                return

        # Стандартный фон без больших кругов: оставляем чистую тёмную подложку.
        c.create_rectangle(0, 0, w, h, fill=bg, outline="")
        self.draw_attached_backgrounds()

    def attach_background_canvas(self, master):
        # Важно: Frame в tkinter непрозрачный и скрывает картинку.
        # Поэтому страницы/body теперь Canvas, и фон рисуется прямо на них.
        try:
            if isinstance(master, tk.Canvas):
                master.bind("<Configure>", lambda e, c=master: self.draw_background_on_canvas(c))
                self._attached_bg_canvases.append(master)
                self.after(20, lambda c=master: self.draw_background_on_canvas(c))
                return master

            canvas = tk.Canvas(master, bg=self.config_data.get("background_color", BASE["bg"]), highlightthickness=0, bd=0)
            canvas.place(x=0, y=0, relwidth=1, relheight=1)
            canvas.lower()
            canvas.bind("<Configure>", lambda e, c=canvas: self.draw_background_on_canvas(c))
            self._attached_bg_canvases.append(canvas)
            self.after(20, lambda c=canvas: self.draw_background_on_canvas(c))
            return canvas
        except Exception:
            return None


    def draw_attached_backgrounds(self):
        for canvas in list(getattr(self, "_attached_bg_canvases", [])):
            try:
                if canvas.winfo_exists():
                    self.draw_background_on_canvas(canvas)
            except Exception:
                pass

    def background_canvas_region(self, canvas):
        # Все Canvas рисуют один общий фон, а не растягивают картинку каждый раз заново.
        # Так фон не повторяется в разных вкладках и секциях.
        try:
            total_w = max(100, self.content.winfo_width())
            total_h = max(100, self.content.winfo_height())
            off_x = max(0, canvas.winfo_rootx() - self.content.winfo_rootx())
            off_y = max(0, canvas.winfo_rooty() - self.content.winfo_rooty())
            return int(off_x), int(off_y), int(total_w), int(total_h)
        except Exception:
            return 0, 0, max(100, canvas.winfo_width()), max(100, canvas.winfo_height())

    def draw_background_on_canvas(self, canvas):
        try:
            canvas.delete("bs_bg")
            w = max(100, canvas.winfo_width())
            h = max(100, canvas.winfo_height())
            bg = self.config_data.get("background_color", BASE["bg"])
            canvas.configure(bg=bg)
            canvas.create_rectangle(0, 0, w, h, fill=bg, outline="", tags="bs_bg")

            off_x, off_y, total_w, total_h = self.background_canvas_region(canvas)

            mode = self.config_data.get("background_mode", "default")
            if mode in ("image", "gif", "video") and self.config_data.get("background_path"):
                if self.draw_custom_background_to(canvas, w, h, off_x, off_y, total_w, total_h):
                    dim = max(0, min(85, int(self.config_data.get("background_dim", 42))))
                    if dim:
                        stipple = "gray75" if dim < 25 else "gray50" if dim < 55 else "gray25"
                        canvas.create_rectangle(0, 0, w, h, fill="#000000", outline="", stipple=stipple, tags="bs_bg")
                    try:
                        canvas.tag_lower("bs_bg")
                    except Exception:
                        pass
                    return

            # Стандартный фон без больших кругов.
            canvas.create_rectangle(0, 0, w, h, fill=bg, outline="", tags="bs_bg")
            try:
                canvas.tag_lower("bs_bg")
            except Exception:
                pass
        except Exception:
            pass


    def draw_custom_background_to(self, canvas, w, h, off_x=0, off_y=0, total_w=None, total_h=None):
        if not self.ensure_background_loaded():
            return False
        mode = self.config_data.get("background_mode", "default")

        try:
            if total_w is None:
                total_w = w
            if total_h is None:
                total_h = h

            if mode == "image":
                source = self._bg_image_original
            elif mode == "gif":
                if not self._bg_gif_frames:
                    return False
                source = self._bg_gif_frames[self._bg_gif_index % len(self._bg_gif_frames)]
            elif mode == "video":
                if self._bg_video_frame is None:
                    return False
                source = self._bg_video_frame
            else:
                return False

            full = self.cover_resize_background(source, total_w, total_h)
            if full is None:
                return False

            left = max(0, int(off_x))
            top = max(0, int(off_y))
            right = min(left + w, total_w)
            bottom = min(top + h, total_h)
            region = full.crop((left, top, right, bottom))

            if region.size != (w, h):
                region = region.resize((w, h), Image.Resampling.LANCZOS)

            photo = ImageTk.PhotoImage(region)
            canvas._bs_bg_photo = photo
            canvas.create_image(0, 0, image=photo, anchor="nw", tags="bs_bg")
            try:
                canvas.tag_lower("bs_bg")
            except Exception:
                pass
            return True
        except Exception:
            return False


    def stop_background_animation(self):
        if self._bg_animation_job:
            try:
                self.after_cancel(self._bg_animation_job)
            except Exception:
                pass
            self._bg_animation_job = None
        if self._bg_video_cap is not None:
            try:
                self._bg_video_cap.release()
            except Exception:
                pass
            self._bg_video_cap = None

    def reset_background_cache(self):
        self.stop_background_animation()
        self._bg_source_path = None
        self._bg_source_mode = None
        self._bg_image_original = None
        self._bg_photo = None
        self._bg_last_size = None
        self._bg_gif_frames = []
        self._bg_gif_index = 0
        self._bg_video_frame = None

    def ensure_background_loaded(self):
        mode = self.config_data.get("background_mode", "default")
        path = self.config_data.get("background_path", "")
        if not path or not Path(path).exists():
            return False

        if self._bg_source_path == path and self._bg_source_mode == mode:
            return True

        self.reset_background_cache()
        self._bg_source_path = path
        self._bg_source_mode = mode

        try:
            if mode == "image":
                if Image is None or ImageTk is None:
                    return False
                self._bg_image_original = Image.open(path).convert("RGB")
                return True

            if mode == "gif":
                if Image is None or ImageTk is None or ImageSequence is None:
                    return False
                img = Image.open(path)
                self._bg_gif_frames = [frame.convert("RGB").copy() for frame in ImageSequence.Iterator(img)]
                self._bg_gif_index = 0
                self.schedule_background_animation()
                return bool(self._bg_gif_frames)

            if mode == "video":
                if cv2 is None or Image is None or ImageTk is None:
                    return False
                self._bg_video_cap = cv2.VideoCapture(path)
                ok, frame = self._bg_video_cap.read()
                if not ok:
                    return False
                frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                self._bg_video_frame = Image.fromarray(frame)
                self.schedule_background_animation()
                return True
        except Exception:
            self.reset_background_cache()
            return False

        return False

    def cover_resize_background(self, image, w, h):
        if Image is None:
            return None
        iw, ih = image.size
        if iw <= 0 or ih <= 0:
            return None
        scale = max(w / iw, h / ih)
        nw, nh = max(1, int(iw * scale)), max(1, int(ih * scale))
        resized = image.resize((nw, nh), Image.Resampling.LANCZOS)
        left = max(0, (nw - w) // 2)
        top = max(0, (nh - h) // 2)
        return resized.crop((left, top, left + w, top + h))

    def draw_custom_background(self, w, h):
        if not self.ensure_background_loaded():
            return False
        mode = self.config_data.get("background_mode", "default")

        try:
            if mode == "image":
                if self._bg_last_size != (w, h) or self._bg_photo is None:
                    img = self.cover_resize_background(self._bg_image_original, w, h)
                    self._bg_photo = ImageTk.PhotoImage(img)
                    self._bg_last_size = (w, h)
                self.bg_canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")
                return True

            if mode == "gif":
                if not self._bg_gif_frames:
                    return False
                frame = self._bg_gif_frames[self._bg_gif_index % len(self._bg_gif_frames)]
                img = self.cover_resize_background(frame, w, h)
                self._bg_photo = ImageTk.PhotoImage(img)
                self.bg_canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")
                return True

            if mode == "video":
                if self._bg_video_frame is None:
                    return False
                img = self.cover_resize_background(self._bg_video_frame, w, h)
                self._bg_photo = ImageTk.PhotoImage(img)
                self.bg_canvas.create_image(0, 0, image=self._bg_photo, anchor="nw")
                return True
        except Exception:
            return False

        return False

    def schedule_background_animation(self):
        self.stop_background_animation()
        mode = self.config_data.get("background_mode", "default")
        if mode not in ("gif", "video"):
            return

        def tick():
            if self.config_data.get("background_mode") == "gif" and self._bg_gif_frames:
                self._bg_gif_index = (self._bg_gif_index + 1) % len(self._bg_gif_frames)
                self.draw_background()

            elif self.config_data.get("background_mode") == "video" and self._bg_video_cap is not None:
                try:
                    ok, frame = self._bg_video_cap.read()
                    if not ok:
                        self._bg_video_cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        ok, frame = self._bg_video_cap.read()
                    if ok:
                        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                        self._bg_video_frame = Image.fromarray(frame)
                        self.draw_background()
                except Exception:
                    pass

            delay = 80 if self.config_data.get("background_mode") == "gif" else 33
            self._bg_animation_job = self.after(delay, tick)

        delay = 80 if mode == "gif" else 33
        self._bg_animation_job = self.after(delay, tick)


    def draw_admin_chip(self):
        # Верхняя плашка "Защита включена" специально отключена.
        try:
            self.admin_chip.place_forget()
            self.admin_chip.delete("all")
        except Exception:
            pass

    def start_move(self, event):
        self._drag["x"] = event.x_root - self.winfo_x()
        self._drag["y"] = event.y_root - self.winfo_y()

    def do_move(self, event):
        if self.fullscreen:
            return
        self.geometry(f"+{event.x_root - self._drag['x']}+{event.y_root - self._drag['y']}")

    def _on_map(self, _=None):
        # В стабильном режиме Windows сам нормально держит кнопку в панели задач.
        pass

    def _on_focus_in(self, _=None):
        pass

    def restore_custom_frame(self):
        pass

    def ensure_taskbar_button(self):
        pass

    def minimize_window(self):
        # Обычное сворачивание. Значок в панели задач остаётся.
        self.iconify()

    def toggle_fullscreen(self):
        self.fullscreen = not self.fullscreen
        try:
            self.attributes("-fullscreen", self.fullscreen)
        except Exception:
            if self.fullscreen:
                self._normal_geometry = self.geometry()
                self.geometry(f"{self.winfo_screenwidth()}x{self.winfo_screenheight()}+0+0")
            else:
                self.geometry(self._normal_geometry or "1240x790")

    def exit_fullscreen(self):
        if self.fullscreen:
            self.fullscreen = False
            try:
                self.attributes("-fullscreen", False)
            except Exception:
                self.geometry(self._normal_geometry or "1240x790")

    def clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()

    def reveal_after_first_paint(self):
        try:
            self.update_idletasks()
            target_alpha = float(self.config_data.get("transparency", 0.99))
            if target_alpha < 0.98:
                self.attributes("-alpha", target_alpha)
            else:
                self.attributes("-alpha", 1.0)
            self.deiconify()
            self.lift()
        except Exception:
            try:
                self.deiconify()
            except Exception:
                pass


    def show_page(self, key):
        self.leave_ultimate_if_needed(key)
        self.current_page = key
        for name, btn in self.sidebar_buttons.items():
            btn.set_active(name == key)
        self.clear_content()
        self._attached_bg_canvases = []
        page = tk.Canvas(self.content, bg=BASE["bg"], highlightthickness=0, bd=0)
        page.pack(fill="both", expand=True)
        self.attach_background_canvas(page)
        if key == "dashboard":
            self.build_dashboard(page)
        elif key == "programs":
            self.build_programs(page)
        elif key == "sites":
            self.build_sites(page)
        else:
            self.build_settings(page)
        self.draw_admin_chip()
        self.update_pro_limit_banner()


    def total_block_count(self):
        return len(self.config_data.get("blocked_programs", [])) + len(self.config_data.get("blocked_sites", []))

    def is_free_limit_exhausted(self):
        return self.total_block_count() >= FREE_BLOCK_LIMIT

    def open_pro_settings(self):
        self.config_data["settings_tab"] = "pro"
        self.save_config()
        self.show_page("settings")

    def create_pro_limit_banner(self):
        if self.pro_limit_banner is not None:
            return
        banner = tk.Canvas(self, width=560, height=50, bg=BASE["bg"], highlightthickness=0, bd=0, cursor="hand2")
        self.pro_limit_banner = banner
        banner.bind("<Button-1>", lambda e: (play_ui_sound(self), self.open_pro_settings()))
        banner.bind("<Configure>", lambda e: self.draw_pro_limit_banner())
        self.draw_pro_limit_banner()

    def draw_pro_limit_banner(self):
        c = self.pro_limit_banner
        if c is None:
            return
        c.delete("all")
        w = int(c["width"])
        h = int(c["height"])
        c.configure(bg=THEME.get("title", BASE["title"]))
        # Мягкое свечение и сама плашка в стиле Pro.
        round_rect(c, 2, 2, w-2, h-2, r=24, fill="#171224", outline=THEME["accent"], width=1.4)
        round_rect(c, 5, 5, w-5, h-5, r=22, fill="#201735", outline="#3A236B", width=1)
        c.create_oval(22, 10, 52, 40, fill=THEME["accent"], outline="")
        draw_cta_svg_icon(c, "shield_white_24", 37, 25)
        c.create_text(72, 25, anchor="w", text="Лимит 3 блокировки исчерпан — обновитесь до Pro", fill=THEME["text"], font=("Segoe UI Semibold", 12))
        draw_lucide_arrow_right(c, w-33, 25)

    def update_pro_limit_banner(self):
        if self.pro_limit_banner is None:
            return
        exhausted = self.is_free_limit_exhausted()
        if not exhausted:
            if self._pro_banner_anim:
                try:
                    self.after_cancel(self._pro_banner_anim)
                except Exception:
                    pass
                self._pro_banner_anim = None
            self._pro_banner_visible = False
            self.pro_limit_banner.place_forget()
            return

        width = min(620, max(470, self.winfo_width() - 190))
        try:
            self.pro_limit_banner.configure(width=width)
        except Exception:
            pass
        target_x = 84 + max(18, (self.winfo_width() - 84 - width) // 2)
        target_y = 4
        self.draw_pro_limit_banner()

        if self._pro_banner_visible:
            self.pro_limit_banner.place(x=target_x, y=target_y)
            self.pro_limit_banner.lift()
            return

        self._pro_banner_visible = True
        start_y = -54
        steps = 12
        delay = 12 if self.config_data.get("ui_animations", True) else 0
        self.pro_limit_banner.place(x=target_x, y=start_y)
        self.pro_limit_banner.lift()

        def animate(i=0):
            if not self._pro_banner_visible:
                return
            t = i / steps
            eased = 1 - (1 - t) ** 3
            y = int(start_y + (target_y - start_y) * eased)
            self.pro_limit_banner.place(x=target_x, y=y)
            self.pro_limit_banner.lift()
            if i < steps and delay:
                self._pro_banner_anim = self.after(delay, lambda: animate(i + 1))
            else:
                self._pro_banner_anim = None
                self.pro_limit_banner.place(x=target_x, y=target_y)
                self.pro_limit_banner.lift()

        animate(0)

    def can_add_block_or_show_pro(self):
        if not self.is_free_limit_exhausted():
            return True
        self.toast("Лимит 3 блокировки исчерпан. Откройте Pro.")
        self.add_history("Достигнут лимит 3 блокировки — нужен Pro")
        self.update_pro_limit_banner()
        return False


    def make_heading(self, page, title, subtitle):
        tk.Label(page, text=title, fg=THEME["text"], bg=page.cget("bg"), font=("Segoe UI Semibold", 30)).pack(anchor="w", padx=30, pady=(28, 0))
        tk.Label(page, text=subtitle, fg=THEME["muted"], bg=page.cget("bg"), font=("Segoe UI", 11)).pack(anchor="w", padx=30, pady=(6, 0))

    def make_toggle_row(self, master, label, key):
        row = tk.Frame(master, bg=THEME["card"], height=52)
        row.pack(fill="x", pady=6)
        row.pack_propagate(False)
        tk.Label(row, text=label, fg=THEME["text"], bg=THEME["card"], font=("Segoe UI", 11)).pack(side="left", fill="y")
        ToggleSwitch(row, value=self.config_data.get(key, False), command=lambda v, k=key: self.on_toggle(k, v)).pack(side="right", pady=(0, 0))

    def on_toggle(self, key, value):
        self.config_data[key] = bool(value)
        if key == "always_on_top":
            self.attributes("-topmost", bool(value))
        self.save_config()
        self.draw_admin_chip()
        # Не пересобираем всю страницу после каждого тумблера.
        # Полный show_page() вызывал заметное мерцание интерфейса.

    def build_dashboard(self, page):
        self.make_heading(page, APP_NAME, "Блокировка программ и сайтов в одном месте")
        body = tk.Canvas(page, bg=page.cget("bg"), highlightthickness=0, bd=0)
        body.pack(fill="both", expand=True, padx=28, pady=(18, 22))
        self.attach_background_canvas(body)
        body.grid_columnconfigure(0, weight=1)
        body.grid_columnconfigure(1, weight=1)
        body.grid_rowconfigure(0, weight=1)
        body.grid_rowconfigure(1, weight=1)

        history = Card(body, width=520, height=260)
        history.grid(row=0, column=0, sticky="nsew", padx=(0, 16), pady=(0, 16))
        tk.Label(history.inner, text="История команд", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        hist_box = tk.Frame(history.inner, bg=THEME["card"])
        hist_box.pack(fill="both", expand=True, pady=(12, 0))
        for tm, text_ in self.config_data.get("history", [])[:6]:
            row = tk.Frame(hist_box, bg=THEME["card"])
            row.pack(fill="x", pady=5)
            tk.Frame(row, width=3, height=18, bg=THEME["accent"]).pack(side="left", padx=(0, 12), pady=2)
            tk.Label(row, text=text_, fg=THEME["text"], bg=THEME["card"], font=("Segoe UI", 10)).pack(side="left")
            tk.Label(row, text=tm, fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 9)).pack(side="right")

        status = Card(body, width=430, height=180)
        status.grid(row=0, column=1, sticky="nsew", pady=(0, 16))
        tk.Label(status.inner, text="Состояние", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        st = tk.Frame(status.inner, bg=THEME["card"])
        st.pack(fill="x", pady=(16, 0))
        stats = [
            (str(len(self.config_data.get("blocked_programs", []))), "Программ"),
            (str(len(self.config_data.get("blocked_sites", []))), "Сайтов"),
            ("Да" if is_windows_admin() else "Нет", "Админ"),
        ]
        for val, lab in stats:
            tile = Card(st, width=110, height=84, radius=16, fill=THEME["card_alt"])
            tile.pack(side="left", padx=(0, 12))
            tk.Label(tile.inner, text=val, fg=THEME["accent"], bg=THEME["card_alt"], font=("Segoe UI Semibold", 24)).pack(pady=(2, 0))
            tk.Label(tile.inner, text=lab, fg=THEME["text"], bg=THEME["card_alt"], font=("Segoe UI", 10)).pack()

        controls = Card(body, width=520, height=250)
        controls.grid(row=1, column=0, sticky="nsew", padx=(0, 16))
        tk.Label(controls.inner, text="Панель управления", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        rows = tk.Frame(controls.inner, bg=THEME["card"])
        rows.pack(fill="both", expand=True, pady=(16, 0))
        self.make_toggle_row(rows, "Сворачивание в трей", "minimize_to_tray_on_close")
        self.make_toggle_row(rows, "Уведомления", "notifications")
        self.make_toggle_row(rows, "Окно поверх", "always_on_top")
        self.make_toggle_row(rows, "Сворачивать в трей", "minimize_to_tray_on_close")

        quick = Card(body, width=430, height=250)
        quick.grid(row=1, column=1, sticky="nsew")
        tk.Label(quick.inner, text="Быстрые действия", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(quick.inner, text="Добавь сайт или программу для блокировки", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 14))
        AccentButton(quick.inner, "Заблокировать программу", lambda: self.show_page("programs"), width=350).pack(anchor="w", pady=(0, 10))
        AccentButton(quick.inner, "Заблокировать сайт", lambda: self.show_page("sites"), kind="secondary", width=350).pack(anchor="w", pady=(0, 10))
        AccentButton(quick.inner, "Открыть настройки", lambda: self.show_page("settings"), kind="secondary", width=350).pack(anchor="w")

    def build_programs(self, page):
        self.make_heading(page, "Блокировка программ", "Укажи путь к .exe или имя процесса")
        body = tk.Canvas(page, bg=page.cget("bg"), highlightthickness=0, bd=0)
        body.pack(fill="both", expand=True, padx=28, pady=(18, 22))
        self.attach_background_canvas(body)

        top = Card(body, height=170)
        top.pack(fill="x", pady=(0, 16))
        tk.Label(top.inner, text="Добавить программу", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(top.inner, text="Поддерживается путь к файлу или имя процесса, например discord.exe", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 12))
        row = tk.Frame(top.inner, bg=THEME["card"])
        row.pack(fill="x")
        self.program_entry = EntryBox(row, width=520)
        self.program_entry.pack(side="left")
        self.program_entry.bind("<Return>", lambda e: self.add_program())
        self.program_entry.bind("<Control-v>", lambda e: (self.paste_to_entry(self.program_entry), "break"))
        self.program_entry.bind("<Shift-Insert>", lambda e: (self.paste_to_entry(self.program_entry), "break"))
        btns = tk.Frame(row, bg=THEME["card"])
        btns.pack(side="left", padx=(12, 0))
        AccentButton(btns, "Обзор", self.browse_program, kind="secondary", width=100).pack(side="left", padx=(0, 8))
        AccentButton(btns, "Вставить", lambda: self.paste_to_entry(self.program_entry), kind="secondary", width=100).pack(side="left", padx=(0, 8))
        AccentButton(btns, "Добавить", self.add_program, width=120).pack(side="left")

        lst = Card(body, height=420)
        lst.pack(fill="both", expand=True)
        tk.Label(lst.inner, text="Список заблокированных программ", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        box = tk.Frame(lst.inner, bg=THEME["card"])
        box.pack(fill="both", expand=True, pady=(14, 0))
        items = self.config_data.get("blocked_programs", [])
        if not items:
            tk.Label(box, text="Пока нет заблокированных программ", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 11)).pack(anchor="w")
        for name in items:
            item = Card(box, height=76, radius=14, fill=THEME["card_alt"])
            item.pack(fill="x", pady=6)
            tk.Label(item.inner, text=name, fg=THEME["text"], bg=THEME["card_alt"], font=("Segoe UI", 11)).pack(side="left", pady=(9, 0))
            info = self.get_option_label("program", name)
            if info:
                tk.Label(item.inner, text=info, fg=THEME["muted"], bg=THEME["card_alt"], font=("Segoe UI", 9)).pack(side="left", padx=(14, 0), pady=(11, 0))
            KebabButton(item.inner, lambda e, n=name: self.show_item_menu(e, "program", n)).pack(side="right", padx=(8, 0), pady=(5, 0))
            IconActionButton(item.inner, "trash_white_22", lambda n=name: self.remove_program(n), width=44, height=34).pack(side="right", pady=(5, 0))

    def build_sites(self, page):
        self.make_heading(page, "Блокировка сайтов", "Сайт добавляется в hosts и перестаёт открываться")
        body = tk.Canvas(page, bg=page.cget("bg"), highlightthickness=0, bd=0)
        body.pack(fill="both", expand=True, padx=28, pady=(18, 22))
        self.attach_background_canvas(body)

        top = Card(body, height=170)
        top.pack(fill="x", pady=(0, 16))
        tk.Label(top.inner, text="Добавить сайт", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(top.inner, text="Можно вставить домен, ссылку или адрес из буфера обмена", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 12))
        row = tk.Frame(top.inner, bg=THEME["card"])
        row.pack(fill="x")
        self.site_entry = EntryBox(row, width=520)
        self.site_entry.pack(side="left")
        self.site_entry.bind("<Return>", lambda e: self.add_site())
        self.site_entry.bind("<Control-v>", lambda e: (self.paste_to_entry(self.site_entry), "break"))
        self.site_entry.bind("<Shift-Insert>", lambda e: (self.paste_to_entry(self.site_entry), "break"))
        btns = tk.Frame(row, bg=THEME["card"])
        btns.pack(side="left", padx=(12, 0))
        AccentButton(btns, "Вставить", lambda: self.paste_to_entry(self.site_entry), kind="secondary", width=100).pack(side="left", padx=(0, 8))
        AccentButton(btns, "Добавить", self.add_site, width=120).pack(side="left")

        lst = Card(body, height=420)
        lst.pack(fill="both", expand=True)
        tk.Label(lst.inner, text="Список заблокированных сайтов", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        box = tk.Frame(lst.inner, bg=THEME["card"])
        box.pack(fill="both", expand=True, pady=(14, 0))
        items = self.config_data.get("blocked_sites", [])
        if not items:
            tk.Label(box, text="Пока нет заблокированных сайтов", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 11)).pack(anchor="w")
        for site in items:
            item = Card(box, height=76, radius=14, fill=THEME["card_alt"])
            item.pack(fill="x", pady=6)
            tk.Label(item.inner, text=site, fg=THEME["text"], bg=THEME["card_alt"], font=("Segoe UI", 11)).pack(side="left", pady=(9, 0))
            info = self.get_option_label("site", site)
            if info:
                tk.Label(item.inner, text=info, fg=THEME["muted"], bg=THEME["card_alt"], font=("Segoe UI", 9)).pack(side="left", padx=(14, 0), pady=(11, 0))
            KebabButton(item.inner, lambda e, s=site: self.show_item_menu(e, "site", s)).pack(side="right", padx=(8, 0), pady=(5, 0))
            IconActionButton(item.inner, "trash_white_22", lambda s=site: self.remove_site(s), width=44, height=34).pack(side="right", pady=(5, 0))

    def build_ultimate_settings(self, body):
        outer = Card(body, height=388, radius=14, fill=THEME["card"])
        outer.pack(fill="x", padx=18, pady=(8, 0))

        tk.Label(
            outer.inner,
            text="BlockSecurity Ultimate",
            fg=THEME["text"],
            bg=THEME["card"],
            font=("Segoe UI Semibold", 24)
        ).pack(anchor="w", padx=2, pady=(0, 12))

        tk.Label(
            outer.inner,
            text="Ultimate — уровень выше Standart: расширенный доступ, закрытый чат, плагины и прямой контакт с разработчиком.",
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 10),
            wraplength=900,
            justify="left"
        ).pack(anchor="w", padx=2, pady=(0, 22))

        stats = tk.Frame(outer.inner, bg=THEME["card"])
        stats.pack(fill="x", pady=(0, 26))

        stat_data = [
            ("Версия", "Ultimate"),
            ("Преимущество", "Плагины"),
            ("Поддержка", "Через владельца"),
        ]

        for title, value in stat_data:
            box = tk.Frame(stats, bg=THEME["card_alt"], highlightthickness=1, highlightbackground=THEME["stroke"])
            box.pack(side="left", fill="x", expand=True, padx=(0, 12))
            tk.Label(box, text=title, fg=THEME["muted"], bg=THEME["card_alt"], font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(12, 6))
            tk.Label(box, text=value, fg=THEME["text"], bg=THEME["card_alt"], font=("Segoe UI Semibold", 14)).pack(anchor="w", padx=16, pady=(0, 14))

        cta = tk.Canvas(outer.inner, height=58, bg=THEME["card"], highlightthickness=0, bd=0, cursor="hand2")
        cta.pack(fill="x", pady=(0, 20))

        def draw_cta(event=None, hover=False):
            cta.delete("all")
            w = max(300, cta.winfo_width())
            fill = THEME["accent_soft"] if not hover else "#2A1550"
            outline = THEME["accent_hover"] if hover else THEME["accent"]
            round_rect(cta, 0, 0, w-1, 57, r=16, fill=fill, outline=outline, width=1.6)
            draw_cta_svg_icon(cta, "sparkles_accent_24", 28, 29)
            cta.create_text(70, 29, anchor="w", text="Купить Ultimate можно у владельца в Telegram: @BlackNoirDev", fill=THEME["text"], font=("Segoe UI Semibold", 12))
            draw_lucide_arrow_right(cta, w-37, 29)

        cta.bind("<Configure>", draw_cta)
        cta.bind("<Enter>", lambda e: draw_cta(hover=True))
        cta.bind("<Leave>", lambda e: draw_cta(hover=False))
        cta.bind("<Button-1>", lambda e: self.open_creator_dm())
        draw_cta()

        tk.Label(
            outer.inner,
            text="После покупки владелец подскажет, как активировать доступ. Эта вкладка встроена в текущие настройки и не создаёт отдельное окно.",
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 9),
            wraplength=900,
            justify="left"
        ).pack(anchor="w", padx=2, pady=(0, 0))


    def open_creator_dm(self):
        try:
            import webbrowser
            webbrowser.open("https://t.me/BlackNoirDev")
        except Exception:
            messagebox.showinfo(APP_NAME, "ЛС создателя: @BlackNoirDev")

    def open_ultimate_chat(self):
        messagebox.showinfo(APP_NAME, "Закрытый чат Ultimate будет доступен после выдачи доступа.")

    def open_updates_channel(self):
        messagebox.showinfo(APP_NAME, "Ultimate-обновления появятся в следующих версиях.")

    def canvas_round_rect(self, c, x1, y1, x2, y2, r, fill, outline='', width=1):
        # Ровные закругления через дуги и прямоугольники, без polygon-пикселей.
        c.create_rectangle(x1+r, y1, x2-r, y2, fill=fill, outline="")
        c.create_rectangle(x1, y1+r, x2, y2-r, fill=fill, outline="")
        c.create_oval(x1, y1, x1+2*r, y1+2*r, fill=fill, outline="")
        c.create_oval(x2-2*r, y1, x2, y1+2*r, fill=fill, outline="")
        c.create_oval(x1, y2-2*r, x1+2*r, y2, fill=fill, outline="")
        c.create_oval(x2-2*r, y2-2*r, x2, y2, fill=fill, outline="")
        if outline:
            c.create_arc(x1, y1, x1+2*r, y1+2*r, start=90, extent=90, outline=outline, width=width, style="arc")
            c.create_arc(x2-2*r, y1, x2, y1+2*r, start=0, extent=90, outline=outline, width=width, style="arc")
            c.create_arc(x2-2*r, y2-2*r, x2, y2, start=270, extent=90, outline=outline, width=width, style="arc")
            c.create_arc(x1, y2-2*r, x1+2*r, y2, start=180, extent=90, outline=outline, width=width, style="arc")
            c.create_line(x1+r, y1, x2-r, y1, fill=outline, width=width)
            c.create_line(x1+r, y2, x2-r, y2, fill=outline, width=width)
            c.create_line(x1, y1+r, x1, y2-r, fill=outline, width=width)
            c.create_line(x2, y1+r, x2, y2-r, fill=outline, width=width)

    def aa_round_rect_image(self, c, x1, y1, x2, y2, r, fill, outline="", width=1):
        # Антиалиасные скругления через PIL, чтобы карточки не выглядели пиксельно.
        try:
            if Image is None or ImageTk is None:
                round_rect(c, x1, y1, x2, y2, r=r, fill=fill, outline=outline, width=width)
                return None
            scale = 3
            w = max(1, int(x2 - x1))
            h = max(1, int(y2 - y1))
            img = Image.new("RGBA", (w * scale, h * scale), (0, 0, 0, 0))
            from PIL import ImageDraw
            d = ImageDraw.Draw(img)
            d.rounded_rectangle(
                [0, 0, w * scale - 1, h * scale - 1],
                radius=int(r * scale),
                fill=fill,
                outline=outline if outline else None,
                width=max(1, int(width * scale)) if outline else 1,
            )
            img = img.resize((w, h), Image.Resampling.LANCZOS)
            tk_img = ImageTk.PhotoImage(img)
            if not hasattr(c, "_aa_images"):
                c._aa_images = []
            c._aa_images.append(tk_img)
            return c.create_image(x1, y1, anchor="nw", image=tk_img)
        except Exception:
            round_rect(c, x1, y1, x2, y2, r=r, fill=fill, outline=outline, width=width)
            return None

    def draw_gold_tab_button(self, c, active=False, hover=False):
        c.delete("all")
        c._aa_images = []
        w = int(c["width"])
        h = int(c["height"])
        if active:
            fill = "#E2AB2E"
            outline = "#FFE7A3"
            txt = "#120B00"
        else:
            fill = "#14100A" if not hover else "#211706"
            outline = "#5A4114" if not hover else "#A77A25"
            txt = "#F5C95A"
        self.aa_round_rect_image(c, 1, 1, w-1, h-1, 18, fill, outline, 1)
        c.create_text(w//2, h//2, text="✦ Ultimate", fill=txt, font=("Segoe UI Semibold", 10))

    def build_ultimate_full_canvas(self, page):
        # Полностью Canvas-экран: без Label, поэтому нет чёрных подложек за текстом.
        page.configure(bg="#090805")
        canvas = tk.Canvas(page, bg="#090805", highlightthickness=0, bd=0)
        canvas.pack(fill="both", expand=True, padx=0, pady=0)
        canvas._aa_images = []

        def draw_tab(x, text_value, key, active=False, width=152):
            fill = "#151B31"
            outline = "#30385D"
            fg = "#FFFFFF"
            if active:
                fill = "#E2AB2E"
                outline = "#FFE7A3"
                fg = "#120B00"
            self.aa_round_rect_image(canvas, x, 106, x + width, 148, 12, fill, outline, 1)
            item = canvas.create_text(x + width//2, 127, text=text_value, fill=fg, font=("Segoe UI Semibold", 10))
            tag = f"tab_{key}"
            canvas.addtag_withtag(tag, item)
            # invisible clickable rect over image/text
            hit = canvas.create_rectangle(x, 106, x + width, 148, fill="", outline="")
            canvas.addtag_withtag(tag, hit)
            canvas.tag_bind(tag, "<Button-1>", lambda e, k=key: self.switch_settings_tab(k))
            canvas.tag_bind(tag, "<Enter>", lambda e: canvas.config(cursor="hand2"))
            canvas.tag_bind(tag, "<Leave>", lambda e: canvas.config(cursor=""))

        def draw_button(x, y, w, label, command):
            self.aa_round_rect_image(canvas, x, y, x+w, y+44, 18, "#E2AB2E", "#FFE7A3", 1)
            txt = canvas.create_text(x+w//2, y+22, text=label, fill="#120B00", font=("Segoe UI Semibold", 10))
            hit = canvas.create_rectangle(x, y, x+w, y+44, fill="", outline="")
            tag = f"btn_{label}_{x}"
            canvas.addtag_withtag(tag, txt)
            canvas.addtag_withtag(tag, hit)
            canvas.tag_bind(tag, "<Button-1>", lambda e: command())
            canvas.tag_bind(tag, "<Enter>", lambda e: canvas.config(cursor="hand2"))
            canvas.tag_bind(tag, "<Leave>", lambda e: canvas.config(cursor=""))

        def redraw(_=None):
            canvas.delete("all")
            canvas._aa_images = []
            w = max(1050, canvas.winfo_width())
            h = max(650, canvas.winfo_height())

            bg = "#090805"
            gold = "#F3C45A"
            gold_light = "#FFE7A3"
            muted = "#C7B27B"

            canvas.create_rectangle(0, 0, w, h, fill=bg, outline="")
            canvas.create_oval(w-420, -280, w+180, 280, fill="#171107", outline="")
            canvas.create_oval(w-290, -190, w+110, 180, fill="#211707", outline="")
            canvas.create_oval(-230, h-260, 380, h+250, fill="#100D08", outline="")

            # Header text drawn directly on canvas: no black label boxes.
            canvas.create_text(28, 31, anchor="w", text="Ultimate", fill=gold_light, font=("Segoe UI Semibold", 34))
            canvas.create_text(30, 73, anchor="w", text="Золотой уровень возможностей BlockSecurity", fill=muted, font=("Segoe UI", 11))

            # Tabs
            x = 28
            draw_tab(x, "Основные", "main", False, 152); x += 166
            draw_tab(x, "Темы", "themes", False, 152); x += 166
            draw_tab(x, "Фон", "background", False, 140); x += 154
            draw_tab(x, "Standard", "pro", False, 120); x += 134
            draw_tab(x, "✦ Ultimate", "ultimate", True, 166)

            # Hero
            left = 28
            top = 170
            right = w - 28
            self.aa_round_rect_image(canvas, left, top, right, top+238, 30, "#0F0C07", "#A77A25", 1)
            canvas.create_line(left+34, top+94, right-34, top+94, fill="#2E260F", width=1)

            canvas.create_text(left+42, top+39, anchor="w", text="✦ BLOCKSECURITY ULTIMATE", fill=gold_light, font=("Segoe UI Semibold", 25))
            canvas.create_text(left+44, top+74, anchor="w", text="Закрытый уровень выше Pro: приватный доступ, ранние обновления и расширенные лимиты.", fill="#D2BD82", font=("Segoe UI", 11))

            self.aa_round_rect_image(canvas, right-210, top+31, right-38, top+71, 20, "#171007", "#A77A25", 1)
            canvas.create_text(right-124, top+51, text="COMING SOON", fill=gold_light, font=("Segoe UI Semibold", 10))

            self.aa_round_rect_image(canvas, left+38, top+120, right-38, top+202, 22, "#151009", "#423112", 1)
            canvas.create_text(left+66, top+145, anchor="w", text="Максимум возможностей BlockSecurity", fill=gold_light, font=("Segoe UI Semibold", 17))
            canvas.create_text(left+66, top+171, anchor="w", text="Ultimate — витрина будущего уровня: мощнее, красивее и с приоритетным доступом.", fill=muted, font=("Segoe UI", 10))

            features = [
                ("Закрытый чат", "Приватное комьюнити Ultimate."),
                ("ЛС создателя", "Приоритетная связь с @BlackNoirDev."),
                ("Куча обнов", "Ранние версии и новые функции."),
                ("Больше лимитов", "Больше программ, сайтов и правил."),
                ("Золотые темы", "Премиум-оформление интерфейса."),
                ("Приоритетные фиксы", "Исправления быстрее обычного."),
            ]

            y0 = top + 266
            gap = 16
            col_w = int((w - 76 - gap*2) / 3)
            row_h = 94
            for i, (title, desc) in enumerate(features):
                col = i % 3
                row = i // 3
                fx = 38 + col * (col_w + gap)
                fy = y0 + row * (row_h + gap)
                self.aa_round_rect_image(canvas, fx, fy, fx+col_w, fy+row_h, 20, "#151109", "#36270F", 1)
                self.aa_round_rect_image(canvas, fx+16, fy+17, fx+46, fy+47, 12, "#1B1408", "#72531A", 1)
                canvas.create_text(fx+31, fy+32, text="✦", fill=gold, font=("Segoe UI Semibold", 11))
                canvas.create_text(fx+58, fy+20, anchor="w", text=title, fill=gold_light, font=("Segoe UI Semibold", 12))
                canvas.create_text(fx+58, fy+49, anchor="w", text=desc, fill="#BBA775", font=("Segoe UI", 9))

            by = y0 + 2 * (row_h + gap) + 8
            if by + 44 < h - 6:
                draw_button(38, by, 170, "ЛС создателя", self.open_creator_dm)
                draw_button(220, by, 170, "Закрытый чат", self.open_ultimate_chat)
                draw_button(402, by, 170, "Обновления", self.open_updates_channel)

        canvas.bind("<Configure>", redraw)
        redraw()

    def apply_ultimate_chrome(self, active=False):
        try:
            self.configure(bg=BASE["bg"])
            if hasattr(self, "bg_canvas"):
                self.bg_canvas.configure(bg=BASE["bg"])
            if hasattr(self, "sidebar"):
                self.sidebar.configure(bg=THEME.get("sidebar", BASE["sidebar"]))
            if hasattr(self, "titlebar"):
                self.titlebar.configure(bg=THEME.get("title", BASE["title"]))
            if hasattr(self, "content"):
                self.content.configure(bg=BASE["bg"])
        except Exception:
            pass


    def leave_ultimate_if_needed(self, target_page=None):
        try:
            if not (target_page == "settings" and self.config_data.get("settings_tab") == "ultimate"):
                self.apply_ultimate_chrome(False)
        except Exception:
            pass

    def build_settings(self, page):
        current = self.config_data.get("settings_tab", "main")
        self.apply_ultimate_chrome(False)

        page.configure(bg=BASE["bg"])
        self.make_heading(page, "Настройки", "Основные параметры и цветовая тема")

        body = tk.Canvas(page, bg=page.cget("bg"), highlightthickness=0, bd=0)
        body.pack(fill="both", expand=True, padx=28, pady=(14, 22))
        self.attach_background_canvas(body)

        tabs = tk.Frame(body, bg=body.cget("bg"))
        tabs.pack(fill="x", pady=(0, 16))
        AccentButton(tabs, "Основные", lambda: self.switch_settings_tab("main"), kind=("primary" if current == "main" else "secondary"), width=154).pack(side="left", padx=(0, 12))
        AccentButton(tabs, "Темы", lambda: self.switch_settings_tab("themes"), kind=("primary" if current == "themes" else "secondary"), width=154).pack(side="left", padx=(0, 12))
        AccentButton(tabs, "Фон", lambda: self.switch_settings_tab("background"), kind=("primary" if current == "background" else "secondary"), width=140).pack(side="left", padx=(0, 12))
        AccentButton(tabs, "Standard", lambda: self.switch_settings_tab("pro"), kind=("primary" if current == "pro" else "secondary"), width=120).pack(side="left", padx=(0, 12))
        AccentButton(tabs, "Ultimate", lambda: self.switch_settings_tab("ultimate"), kind=("primary" if current == "ultimate" else "secondary"), width=150).pack(side="left")

        if current == "themes":
            self.build_theme_settings(body)
        elif current == "background":
            self.build_background_settings(body)
        elif current == "pro":
            self.build_pro_settings(body)
        elif current == "ultimate":
            self.build_ultimate_settings(body)
        else:
            self.build_main_settings(body)


    def draw_gold_tab_button(self, c, active=False, hover=False):
        c.delete("all")
        w = int(c["width"])
        h = int(c["height"])
        if active:
            fill = "#E0A526"
            outline = "#FFE9A6"
            txt = "#140D00"
        else:
            fill = "#151007" if not hover else "#201606"
            outline = "#5B4214" if not hover else "#A77A25"
            txt = "#F5C95A"
        self.canvas_round_rect(c, 1, 1, w-1, h-1, 18, fill, outline, 1.2)
        c.create_text(w//2, h//2, text="✦ Ultimate", fill=txt, font=("Segoe UI Semibold", 10))


    def build_main_settings(self, body):
        top = Card(body, height=220)
        top.pack(fill="x", pady=(0, 16))
        tk.Label(top.inner, text="Фон и окно", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(top.inner, text="Прозрачность и цвет фона", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 10)).pack(anchor="w", pady=(6, 18))

        row1 = tk.Frame(top.inner, bg=THEME["card"])
        row1.pack(fill="x")
        tk.Label(row1, text="Прозрачность", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI", 11)).pack(side="left")
        slider = ModernSlider(row1, value=float(self.config_data.get("transparency", 0.99))*100, command=self.on_alpha_slide)
        slider.pack(side="left", padx=(18, 12))
        self.alpha_label = tk.Label(row1, text=f"{int(slider.get())}%", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 11))
        self.alpha_label.pack(side="left")

        row2 = tk.Frame(top.inner, bg=THEME["card"])
        row2.pack(fill="x", pady=(24, 0))
        tk.Label(row2, text="Цвет фона", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI", 11)).pack(side="left")
        self.color_entry = EntryBox(row2, width=160)
        self.color_entry.insert(0, self.config_data.get("background_color", BASE["bg"]))
        self.color_entry.pack(side="left", padx=(28, 12))
        AccentButton(row2, "Применить", self.apply_bg_color, kind="secondary", width=120).pack(side="left", padx=(0, 8))
        AccentButton(row2, "Сброс", self.reset_bg_color, kind="secondary", width=100).pack(side="left")

        lower = tk.Frame(body, bg=body.cget("bg"))
        lower.pack(fill="both", expand=True)
        left = Card(lower, width=470, height=300)
        left.pack(side="left", fill="both", expand=True, padx=(0, 16))
        tk.Label(left.inner, text="Поведение", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        box = tk.Frame(left.inner, bg=THEME["card"])
        box.pack(fill="both", expand=True, pady=(16, 0))
        self.make_toggle_row(box, "Сворачивание в трей", "minimize_to_tray_on_close")
        self.make_toggle_row(box, "Уведомления", "notifications")
        self.make_toggle_row(box, "Окно поверх", "always_on_top")
        self.make_toggle_row(box, "Звуки кнопок", "button_sounds")
        self.make_toggle_row(box, "Анимации интерфейса", "ui_animations")

        right = Card(lower, width=470, height=300)
        right.pack(side="left", fill="both", expand=True)
        tk.Label(right.inner, text="Сервис", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(right.inner, text="Снятие блокировок, папка настроек и админ-запуск", fg=THEME["muted"], bg=THEME["card"], font=("Segoe UI", 10), wraplength=360, justify="left").pack(anchor="w", pady=(6, 16))
        AccentButton(right.inner, "Снять все блокировки", self.remove_all_blocks, width=330).pack(anchor="w", pady=(0, 10))
        AccentButton(right.inner, "Открыть папку настроек", self.open_settings_folder, kind="secondary", width=330).pack(anchor="w", pady=(0, 10))
        AccentButton(right.inner, "Перезапустить от администратора", self.restart_admin, kind="secondary", width=330).pack(anchor="w")


    def build_pro_settings(self, body):
        outer = Card(body, height=388, radius=14, fill=THEME["card"])
        outer.pack(fill="x", padx=18, pady=(8, 0))

        tk.Label(
            outer.inner,
            text="BlockSecurity Standart",
            fg=THEME["text"],
            bg=THEME["card"],
            font=("Segoe UI Semibold", 24)
        ).pack(anchor="w", padx=2, pady=(0, 12))

        tk.Label(
            outer.inner,
            text="Standart-версия снимает ограничение Free на количество блокировок в одном профиле.",
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 10),
            wraplength=900,
            justify="left"
        ).pack(anchor="w", padx=2, pady=(0, 22))

        stats = tk.Frame(outer.inner, bg=THEME["card"])
        stats.pack(fill="x", pady=(0, 26))

        stat_data = [
            ("Версия", "Standart"),
            ("Блокировки", "Без лимита"),
            ("Поддержка", "Через владельца"),
        ]

        for title, value in stat_data:
            box = tk.Frame(stats, bg=THEME["card_alt"], highlightthickness=1, highlightbackground=THEME["stroke"])
            box.pack(side="left", fill="x", expand=True, padx=(0, 12))
            tk.Label(box, text=title, fg=THEME["muted"], bg=THEME["card_alt"], font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(12, 6))
            tk.Label(box, text=value, fg=THEME["text"], bg=THEME["card_alt"], font=("Segoe UI Semibold", 14)).pack(anchor="w", padx=16, pady=(0, 14))

        cta = tk.Canvas(outer.inner, height=58, bg=THEME["card"], highlightthickness=0, bd=0, cursor="hand2")
        cta.pack(fill="x", pady=(0, 20))

        def draw_cta(event=None, hover=False):
            cta.delete("all")
            w = max(300, cta.winfo_width())
            fill = THEME["accent_soft"] if not hover else "#2A1550"
            outline = THEME["accent_hover"] if hover else THEME["accent"]
            round_rect(cta, 0, 0, w-1, 57, r=16, fill=fill, outline=outline, width=1.6)
            draw_cta_svg_icon(cta, "shield_accent_24", 28, 29)
            cta.create_text(70, 29, anchor="w", text="Купить Standart можно у владельца в Telegram: @BlackNoirDev", fill=THEME["text"], font=("Segoe UI Semibold", 12))
            draw_lucide_arrow_right(cta, w-37, 29)

        cta.bind("<Configure>", draw_cta)
        cta.bind("<Enter>", lambda e: draw_cta(hover=True))
        cta.bind("<Leave>", lambda e: draw_cta(hover=False))
        cta.bind("<Button-1>", lambda e: self.open_telegram_owner())
        draw_cta()

        tk.Label(
            outer.inner,
            text="После покупки владелец подскажет, как активировать доступ. Эта вкладка встроена в текущие настройки и не создаёт отдельное окно.",
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 9),
            wraplength=900,
            justify="left"
        ).pack(anchor="w", padx=2, pady=(0, 0))


    def open_telegram_owner(self):
        try:
            import webbrowser
            webbrowser.open("https://t.me/BlackNoirDev")
        except Exception:
            self.toast("Telegram: @BlackNoirDev")


    def save_custom_accent_color(self):
        value = ""
        try:
            value = self.custom_accent_var.get().strip()
        except Exception:
            value = ""

        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            messagebox.showerror(APP_NAME, "Введите цвет в формате HEX, например #7A3DFF")
            return

        self.config_data["custom_accent_color"] = value.upper()
        self.save_config()
        apply_theme(self.config_data.get("theme", "purple"), self.config_data.get("custom_accent_color", ""))
        self.show_page("settings")
        self.toast("Цвет программы обновлён")


    def clear_custom_accent_color(self):
        self.config_data["custom_accent_color"] = ""
        self.save_config()
        apply_theme(self.config_data.get("theme", "purple"), "")
        self.show_page("settings")
        self.toast("Цвет программы сброшен")


    def change_theme(self, key):
        try:
            return self.select_theme(key)
        except Exception:
            if key not in THEME_PRESETS:
                return
            self.config_data["theme"] = key
            self.config_data["custom_accent_color"] = ""
            self.save_config()
            apply_theme(self.config_data.get("theme", "purple"), "")
            self.show_page("settings")

    def build_theme_settings(self, body):
        card = Card(body, height=420)
        card.pack(fill="x", padx=18, pady=(8, 0))

        tk.Label(card.inner, text="Темы", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 16)).pack(anchor="w")
        tk.Label(
            card.inner,
            text="Меняется акцент: тумблеры, кнопки, счётчики, активные элементы слева и оттенок графики справа.",
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 10),
            wraplength=900,
            justify="left"
        ).pack(anchor="w", pady=(8, 22))

        content = tk.Frame(card.inner, bg=THEME["card"])
        content.pack(fill="both", expand=True)

        presets_frame = tk.Frame(content, bg=THEME["card"])
        presets_frame.pack(side="left", anchor="nw")

        current = self.config_data.get("theme", "purple")
        custom_active = bool(str(self.config_data.get("custom_accent_color", "") or "").strip())

        order = ["blue", "purple", "violet", "pink", "green", "orange", "red", "white"]
        row = col = 0

        for key in order:
            preset = THEME_PRESETS[key]
            cell = tk.Frame(presets_frame, bg=THEME["card"], width=94, height=108)
            cell.grid(row=row, column=col, padx=(0, 22), pady=(0, 22))
            cell.grid_propagate(False)

            sw = tk.Canvas(cell, width=92, height=72, bg=THEME["card"], highlightthickness=0, bd=0, cursor="hand2")
            sw.pack(anchor="center")
            round_rect(sw, 2, 2, 90, 70, r=10, fill=preset["accent"], outline=(THEME["accent"] if current == key and not custom_active else THEME["stroke"]), width=(2 if current == key and not custom_active else 1))
            if current == key and not custom_active:
                sw.create_text(46, 36, text="✓", fill="#FFFFFF" if key != "white" else "#111111", font=("Segoe UI Bold", 24))

            sw.bind("<Button-1>", lambda e, k=key: self.change_theme(k))

            name = tk.Label(cell, text=preset["name"], fg=THEME["text"] if current == key and not custom_active else THEME["muted"], bg=THEME["card"], font=("Segoe UI", 10), cursor="hand2")
            name.pack()
            name.bind("<Button-1>", lambda e, k=key: self.change_theme(k))

            col += 1
            if col == 4:
                col = 0
                row += 1

        custom_box = tk.Frame(content, bg=THEME["card"])
        custom_box.pack(side="left", anchor="nw", padx=(34, 0), fill="y")

        tk.Label(custom_box, text="Цвет программы", fg=THEME["text"], bg=THEME["card"], font=("Segoe UI Semibold", 14)).pack(anchor="w", pady=(0, 8))
        tk.Label(
            custom_box,
            text="Введи свой HEX-цвет. Он заменит цвет кнопок, тумблеров и активных элементов.",
            fg=THEME["muted"],
            bg=THEME["card"],
            font=("Segoe UI", 9),
            wraplength=330,
            justify="left"
        ).pack(anchor="w", pady=(0, 12))

        row_custom = tk.Frame(custom_box, bg=THEME["card"])
        row_custom.pack(anchor="w", fill="x")

        current_custom = str(self.config_data.get("custom_accent_color", "") or "").strip()
        display_custom = current_custom or THEME.get("accent", "#7A3DFF")
        self.custom_accent_var = tk.StringVar(value=display_custom.upper())

        entry_wrap = tk.Canvas(row_custom, width=160, height=42, bg=THEME["card"], highlightthickness=0, bd=0)
        entry_wrap.pack(side="left", padx=(0, 12))
        draw_smooth_round_rect(entry_wrap, 1, 1, 159, 41, radius=10, fill=THEME["card_alt"], outline=THEME["stroke"], width=1)

        entry = tk.Entry(
            entry_wrap,
            textvariable=self.custom_accent_var,
            bg=THEME["card_alt"],
            fg=THEME["text"],
            insertbackground=THEME["text"],
            relief="flat",
            bd=0,
            font=("Segoe UI Semibold", 11),
            width=13
        )
        entry_wrap.create_window(80, 21, window=entry, width=136, height=26)
        _bind_paste_to_existing_entries(entry)

        preview = tk.Canvas(row_custom, width=42, height=40, bg=THEME["card"], highlightthickness=0, bd=0)
        preview.pack(side="left")

        def draw_preview(color):
            preview.delete("all")
            draw_smooth_round_rect(preview, 1, 1, 41, 39, radius=10, fill=color, outline=THEME["stroke"], width=1)

        draw_preview(display_custom)

        def update_preview(*_):
            value = self.custom_accent_var.get().strip()
            if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                draw_preview(value)

        self.custom_accent_var.trace_add("write", update_preview)

        buttons = tk.Frame(custom_box, bg=THEME["card"])
        buttons.pack(anchor="w", pady=(16, 0))
        AccentButton(buttons, "Применить цвет", self.save_custom_accent_color, width=170).pack(side="left", padx=(0, 12))
        AccentButton(buttons, "Сбросить", self.clear_custom_accent_color, width=120, kind="secondary").pack(side="left")


    def build_background_settings(self, body):
        # Без превью: выбранный фон должен быть виден сразу на самой странице.
        surface_bg = body.cget("bg")

        tk.Label(body, text="Фон", fg=THEME["text"], bg=surface_bg, font=("Segoe UI Semibold", 18)).pack(anchor="w", padx=18, pady=(8, 0))

        tk.Label(
            body,
            text="Загрузи PNG/JPG, GIF или видео. Выбранный файл становится фоном интерфейса.",
            fg=THEME["muted"],
            bg=surface_bg,
            font=("Segoe UI", 10),
            wraplength=830,
            justify="left"
        ).pack(anchor="w", padx=18, pady=(6, 18))

        mode = self.config_data.get("background_mode", "default")
        path = self.config_data.get("background_path", "")

        status = tk.Frame(body, bg=THEME["card_alt"], highlightthickness=1, highlightbackground=THEME["stroke"])
        status.pack(fill="x", padx=18, pady=(0, 18))
        tk.Label(status, text=f"Текущий режим: {mode}", fg=THEME["text"], bg=THEME["card_alt"], font=("Segoe UI Semibold", 11)).pack(anchor="w", padx=14, pady=(10, 2))
        shown_path = path if path else "Стандартный фон"
        tk.Label(status, text=shown_path, fg=THEME["muted"], bg=THEME["card_alt"], font=("Segoe UI", 9), wraplength=890, justify="left").pack(anchor="w", padx=14, pady=(0, 10))

        row = tk.Frame(body, bg=surface_bg)
        row.pack(fill="x", padx=18, pady=(0, 18))
        AccentButton(row, "PNG / JPG", lambda: self.choose_background_file("image"), width=140).pack(side="left", padx=(0, 10))
        AccentButton(row, "GIF", lambda: self.choose_background_file("gif"), kind="secondary", width=110).pack(side="left", padx=(0, 10))
        AccentButton(row, "Видео", lambda: self.choose_background_file("video"), kind="secondary", width=120).pack(side="left", padx=(0, 10))
        AccentButton(row, "Вернуть прежний фон", self.reset_custom_background, kind="secondary", width=175).pack(side="left")

        dim_row = tk.Frame(body, bg=surface_bg)
        dim_row.pack(fill="x", padx=18, pady=(4, 0))
        tk.Label(dim_row, text="Затемнение", fg=THEME["text"], bg=surface_bg, font=("Segoe UI", 11)).pack(side="left")
        dim_value = int(self.config_data.get("background_dim", 0))
        dim_slider = ModernSlider(dim_row, value=dim_value, minimum=0, maximum=85, width=420, command=self.on_background_dim_slide)
        dim_slider.pack(side="left", padx=(20, 12))
        self.bg_dim_label = tk.Label(dim_row, text=f"{dim_value}%", fg=THEME["text"], bg=surface_bg, font=("Segoe UI Semibold", 11))
        self.bg_dim_label.pack(side="left")


    def choose_background_file(self, kind):
        if kind in ("image", "gif") and (Image is None or ImageTk is None):
            messagebox.showwarning(APP_NAME, "Модуль изображений недоступен в этой сборке.")
            return
        if kind == "video" and (cv2 is None or Image is None or ImageTk is None):
            messagebox.showwarning(APP_NAME, "Видеомодуль недоступен в этой сборке.")
            return

        if kind == "image":
            filetypes = [("Images", "*.png *.jpg *.jpeg"), ("PNG", "*.png"), ("JPG", "*.jpg *.jpeg"), ("All files", "*.*")]
            mode = "image"
        elif kind == "gif":
            filetypes = [("GIF", "*.gif"), ("All files", "*.*")]
            mode = "gif"
        else:
            filetypes = [("Video", "*.mp4 *.avi *.mov *.mkv *.webm"), ("All files", "*.*")]
            mode = "video"

        path = filedialog.askopenfilename(title="Выбери фон", filetypes=filetypes)
        if not path:
            return

        try:
            src = Path(path)
            bg_dir = APP_DIR / "backgrounds"
            bg_dir.mkdir(parents=True, exist_ok=True)
            safe_name = f"custom_background{src.suffix.lower()}"
            dst = bg_dir / safe_name
            if src.resolve() != dst.resolve():
                import shutil
                shutil.copy2(src, dst)

            self.config_data["background_mode"] = mode
            self.config_data["background_path"] = str(dst)
            self.config_data["background_dim"] = 0
            self.save_config()
            self.reset_background_cache()
            self.draw_background()
            self.add_history(f"Фон изменён: {mode}")
            self.show_page("settings")
        except Exception as e:
            messagebox.showerror(APP_NAME, f"Не удалось загрузить фон:\n{e}")

    def reset_custom_background(self):
        # Возвращает стандартный фон программы: тёмный фон + неоновые круги справа.
        self.config_data["background_mode"] = "default"
        self.config_data["background_path"] = ""
        self.config_data["background_dim"] = 42
        self.save_config()
        self.reset_background_cache()
        self.draw_background()
        self.add_history("Возвращён стандартный фон")
        self.show_page("settings")

    def on_background_dim_slide(self, value):
        dim = max(0, min(85, int(value)))
        self.config_data["background_dim"] = dim
        self.save_config()
        if hasattr(self, "bg_dim_label"):
            self.bg_dim_label.configure(text=f"{dim}%")
        self.draw_background()

    def switch_settings_tab(self, tab):
        self.config_data["settings_tab"] = tab
        self.save_config()
        self.apply_ultimate_chrome(False)
        self.show_page("settings")


    def on_alpha_slide(self, value):
        alpha = max(0.65, min(1.0, float(value) / 100.0))
        self.attributes("-alpha", alpha)
        self.config_data["transparency"] = alpha
        self.save_config()
        if hasattr(self, "alpha_label"):
            self.alpha_label.configure(text=f"{int(alpha*100)}%")

    def apply_bg_color(self):
        color = self.color_entry.get().strip()
        if not color.startswith("#") or len(color) not in (4, 7):
            messagebox.showwarning(APP_NAME, "Укажи цвет в формате #0A0A0A")
            return
        self.config_data["background_color"] = color
        self.save_config()
        self.apply_bg_color_from_config()
        self.add_history(f"Изменён цвет фона: {color}")

    def reset_bg_color(self):
        self.config_data["background_color"] = BASE["bg"]
        self.save_config()
        self.apply_bg_color_from_config()
        self.add_history("Цвет фона сброшен")

    def apply_bg_color_from_config(self):
        color = self.config_data.get("background_color", BASE["bg"])
        self.content.configure(bg=color)
        self.draw_background()
        if self.current_page:
            self.show_page(self.current_page)

    def select_theme(self, key):
        preset = apply_theme(key, "")
        self.config_data["theme"] = key
        self.config_data["custom_accent_color"] = ""
        self.save_config()
        self.logo.running = False
        self.logo.destroy()
        self.logo = Orb(self.sidebar)
        self.logo.place(x=15, y=14)
        self.titlebar.configure(bg=THEME["title"])
        self.top_title.configure(bg=THEME["title"], fg=THEME["text"])
        self.admin_chip.configure(bg=THEME["title"])
        for btn in self.sidebar_buttons.values():
            btn._draw()
        self.apply_bg_color_from_config()
        self.draw_admin_chip()
        self.add_history(f"Выбрана тема: {preset['name']}")

    def paste_to_entry(self, entrybox):
        try:
            text = self.clipboard_get().strip()
        except Exception:
            text = ""
        if text:
            entrybox.delete(0, "end")
            entrybox.insert(0, text)
            entrybox.focus_set()

    def browse_program(self):
        path = filedialog.askopenfilename(title="Выбери программу", filetypes=[("Executable", "*.exe"), ("All files", "*.*")])
        if path:
            self.program_entry.delete(0, "end")
            self.program_entry.insert(0, path)

    def run_background(self, work, done=None):
        # Тяжёлые операции Windows/реестра/процессов не должны выполняться в UI-потоке.
        # Иначе окно выглядит зависшим, пока идёт sync_system_program_blocking/enforce.
        def runner():
            result = None
            error = None
            try:
                result = work()
            except Exception as e:
                error = e
            if done:
                self.after(0, lambda: done(result, error))
        threading.Thread(target=runner, daemon=True).start()

    def refresh_current_page_safe(self):
        try:
            self.show_page(self.current_page)
        except Exception:
            pass

    def maybe_offer_admin_for_strong_blocking(self):
        if self._admin_hint_shown or is_windows_admin():
            return
        self._admin_hint_shown = True
        ask = messagebox.askyesno(
            APP_NAME,
            "Программа добавлена в блокировку.\n\n"
            "Для жёсткой блокировки запуска Windows нужны права администратора.\n"
            "Без админа BlockSecurity Free будет закрывать процесс уже после запуска.\n\n"
            "Перезапустить от имени администратора?"
        )
        if ask and relaunch_as_admin():
            self.on_close(exit_only=True)

    def add_program(self):
        value = self.program_entry.get().strip().strip('"')
        if not value:
            return
        if is_blocksecurity_program_name(value):
            messagebox.showwarning(APP_NAME, "BlockSecurity нельзя добавить в блокировку. Это защита от случайного отключения самой программы.")
            return
        name = Path(value).name.lower() if ("\\" in value or "/" in value) else value.lower()
        if name and not name.endswith(".exe"):
            name = name + ".exe"
        if is_blocksecurity_program_name(name):
            messagebox.showwarning(APP_NAME, "BlockSecurity нельзя добавить в блокировку. Это защита от случайного отключения самой программы.")
            return
        items = self.config_data.setdefault("blocked_programs", [])
        if name not in items and not self.can_add_block_or_show_pro():
            return
        if name not in items:
            items.append(name)
            items.sort()
            self.save_config()
            self.program_entry.delete(0, "end")
            self.add_history(f"Добавлена программа: {name}")
            self.toast(f"Программа добавлена: {name}")
            self.show_page("programs")
            self.after(120, self.maybe_offer_admin_for_strong_blocking)

            def work():
                self.sync_system_program_blocking(show_errors=False)
                self.enforce_program_blocks_now()
                return True

            def done(result, error):
                if error:
                    messagebox.showwarning(APP_NAME, f"Программа добавлена, но системная блокировка не обновилась:\n{error}")
                else:
                    if result is False and not is_windows_admin():
                        self.toast("Блокировка работает через фоновый контроль. Для жёсткой блокировки нужен админ.")
                    else:
                        self.toast(f"Блокировка применена: {name}")
                self.enforce_program_blocks_now()
                self.draw_admin_chip()

            self.run_background(work, done)

    def remove_program(self, name):
        items = self.config_data.get("blocked_programs", [])
        if name in items:
            items.remove(name)
            self.config_data.setdefault("program_options", {}).pop(name, None)
            self.save_config()
            self.add_history(f"Удалена программа: {name}")
            self.show_page("programs")

            def work():
                self.sync_system_program_blocking(show_errors=False)
                return True

            def done(_, error):
                if error:
                    messagebox.showwarning(APP_NAME, f"Программа удалена из списка, но системная блокировка могла остаться:\n{error}")
                else:
                    self.toast(f"Блокировка снята: {name}")
                self.draw_admin_chip()

            self.run_background(work, done)

    def add_site(self):
        raw = self.site_entry.get().strip()
        site = normalize_site(raw)
        if not site:
            return

        items = self.config_data.setdefault("blocked_sites", [])
        if site in items:
            self.toast(f"Сайт уже в списке: {site}")
            return

        if not self.can_add_block_or_show_pro():
            return

        if not is_windows_admin():
            ask = messagebox.askyesno(
                APP_NAME,
                "Для блокировки сайтов нужен запуск от имени администратора.\n\n"
                "Перезапустить BlockSecurity Free от имени администратора?"
            )
            if ask and relaunch_as_admin():
                self.on_close(exit_only=True)
            return

        # UI обновляется сразу, тяжёлая запись hosts/DNS/Firewall выполняется в фоне.
        items.append(site)
        items.sort()
        self.save_config()
        self.site_entry.delete(0, "end")
        self.add_history(f"Добавлен сайт: {site}")
        self.toast(f"Применяю жёсткую блокировку: {site}")
        self.show_page("sites")

        def work():
            return self.apply_hosts_blocking()

        def done(result, error):
            if error:
                # Откатываем только если сайт всё ещё в списке и системное применение реально упало.
                current = self.config_data.setdefault("blocked_sites", [])
                if site in current:
                    current.remove(site)
                    self.save_config()
                self.add_history(f"Ошибка блокировки сайта: {site}")
                messagebox.showwarning(APP_NAME, f"Сайт не заблокирован:\n{error}")
                self.refresh_current_page_safe()
                return

            ok, err = result if result else (False, "Неизвестная ошибка")
            if ok:
                if err:
                    self.add_history(f"Сайт добавлен, но есть предупреждение: {site}")
                    self.toast(f"hosts применён: {site}")
                else:
                    self.add_history(f"Жёсткая блокировка применена: {site}")
                    self.toast(f"Сайт заблокирован: {site}")
            else:
                current = self.config_data.setdefault("blocked_sites", [])
                if site in current:
                    current.remove(site)
                    self.save_config()
                self.add_history(f"Ошибка блокировки сайта: {site}")
                messagebox.showwarning(APP_NAME, err)
                self.refresh_current_page_safe()

        self.run_background(work, done)


    def remove_site(self, site):
        if not is_windows_admin():
            ask = messagebox.askyesno(
                APP_NAME,
                "Для удаления сайта из hosts нужен запуск от имени администратора.\n\n"
                "Перезапустить BlockSecurity Free от имени администратора?"
            )
            if ask and relaunch_as_admin():
                self.on_close(exit_only=True)
            return

        items = self.config_data.get("blocked_sites", [])
        if site not in items:
            return

        # Сначала убираем из UI, затем чистим hosts/Firewall в фоне.
        items.remove(site)
        self.config_data.setdefault("site_options", {}).pop(site, None)
        self.save_config()
        self.add_history(f"Удалён сайт: {site}")
        self.toast(f"Снимаю блокировку: {site}")
        self.show_page("sites")

        def work():
            return self.apply_hosts_blocking(extra_cleanup_sites=[site])

        def done(result, error):
            if error:
                messagebox.showwarning(APP_NAME, f"Сайт удалён из списка, но системная очистка могла не завершиться:\n{error}")
                self.add_history(f"Сайт удалён из списка, но системная очистка дала ошибку: {site}")
                return

            ok, err = result if result else (False, "Неизвестная ошибка")
            if ok:
                if err:
                    self.toast("Список обновлён, есть предупреждение по Firewall")
                else:
                    self.toast(f"Сайт разблокирован: {site}")
                self.add_history(f"Системная блокировка снята: {site}")
            else:
                messagebox.showwarning(APP_NAME, err)
                self.add_history(f"Сайт удалён из списка, но hosts мог не очиститься: {site}")

        self.run_background(work, done)


    def get_options_map(self, item_type):
        return self.config_data.setdefault("program_options" if item_type == "program" else "site_options", {})

    def get_item_options(self, item_type, name):
        return self.get_options_map(item_type).setdefault(name, {})

    def get_option_label(self, item_type, name):
        opts = self.get_options_map(item_type).get(name, {})
        parts = []
        if opts.get("code_hash"):
            parts.append("код")
        reset_at = opts.get("reset_at")
        left = format_reset_time(reset_at)
        if left:
            parts.append(f"сброс через {left}")
        return " • ".join(parts)

    def show_item_menu(self, event, item_type, name):
        menu_key = (item_type, name)

        old_menu = getattr(self, "active_context_menu", None)
        if old_menu is not None:
            try:
                if getattr(old_menu, "menu_key", None) == menu_key and old_menu.winfo_exists():
                    old_menu.destroy()
                    self.active_context_menu = None
                    return
                old_menu.destroy()
            except Exception:
                pass
            self.active_context_menu = None

        opts = self.get_options_map(item_type).get(name, {})
        items = [
            ("Поставить код", lambda: self.set_item_code(item_type, name), False),
        ]

        if opts.get("code_hash"):
            items.append(("Убрать код", lambda: self.clear_item_code(item_type, name), True))

        items.append(("Сброс через...", lambda: self.set_item_reset_timer(item_type, name), False))

        if opts.get("reset_at"):
            items.append(("Убрать таймер", lambda: self.clear_item_reset_timer(item_type, name), True))

        if item_type == "site" and opts.get("code_hash"):
            items.append(("Ввести код и разблокировать сайт", lambda: self.unlock_site_with_code(name), False))

        try:
            x = event.x_root
            y = event.y_root + 8
        except Exception:
            x = self.winfo_pointerx()
            y = self.winfo_pointery()

        popup = ModernPopupMenu(self, items, x, y)
        popup.menu_key = menu_key
        self.active_context_menu = popup


    def set_item_code(self, item_type, name):
        prompt = f"Код для {'программы' if item_type == 'program' else 'сайта'}:\n{name}"
        if item_type == "site":
            prompt += "\n\nВажно: браузер сам не покажет окно кода. Код вводится в BlockSecurity Free через три точки → Ввести код и разблокировать сайт."
        code = simpledialog.askstring(APP_NAME, prompt, show="*", parent=self)
        if not code:
            return
        confirm = simpledialog.askstring(APP_NAME, "Повтори код:", show="*", parent=self)
        if code != confirm:
            messagebox.showwarning(APP_NAME, "Коды не совпали.")
            return
        opts = self.get_item_options(item_type, name)
        opts["code_hash"] = hash_code(code)
        self.save_config()
        if item_type == "program":
            self.run_background(lambda: self.sync_system_program_blocking(show_errors=False))
        if item_type == "site":
            ok, err = self.apply_hosts_blocking()
            if not ok:
                messagebox.showwarning(APP_NAME, err)
        self.add_history(f"Поставлен код: {name}")
        self.show_page(self.current_page)

    def clear_item_code(self, item_type, name):
        opts = self.get_item_options(item_type, name)
        opts.pop("code_hash", None)
        if not opts:
            self.get_options_map(item_type).pop(name, None)
        self.save_config()
        if item_type == "program":
            self.run_background(lambda: self.sync_system_program_blocking(show_errors=False))
        if item_type == "site":
            self.apply_hosts_blocking()
        self.add_history(f"Код убран: {name}")
        self.show_page(self.current_page)

    def set_item_reset_timer(self, item_type, name):
        raw = simpledialog.askstring(
            APP_NAME,
            "Через сколько снять блокировку?\nПримеры: 30m, 2h, 1d\nМожно просто число — это минуты.",
            parent=self
        )
        seconds = parse_duration_to_seconds(raw or "")
        if not seconds:
            messagebox.showwarning(APP_NAME, "Не понял время. Используй например 30m, 2h или 1d.")
            return
        opts = self.get_item_options(item_type, name)
        opts["reset_at"] = time.time() + seconds
        self.save_config()
        if item_type == "program":
            self.run_background(lambda: self.sync_system_program_blocking(show_errors=False))
        if item_type == "site":
            self.apply_hosts_blocking()
        self.add_history(f"Таймер сброса поставлен: {name}")
        self.show_page(self.current_page)

    def clear_item_reset_timer(self, item_type, name):
        opts = self.get_item_options(item_type, name)
        opts.pop("reset_at", None)
        if not opts:
            self.get_options_map(item_type).pop(name, None)
        self.save_config()
        if item_type == "program":
            self.run_background(lambda: self.sync_system_program_blocking(show_errors=False))
        if item_type == "site":
            self.apply_hosts_blocking()
        self.add_history(f"Таймер сброса убран: {name}")
        self.show_page(self.current_page)

    def unlock_site_with_code(self, site):
        opts = self.get_options_map("site").get(site, {})
        expected = opts.get("code_hash")
        if not expected:
            return
        entered = simpledialog.askstring(APP_NAME, f"Введи код для разблокировки сайта:\n{site}", show="*", parent=self)
        if verify_code(entered or "", expected):
            self.remove_site(site)
            self.toast(f"Сайт разблокирован: {site}")
        else:
            messagebox.showerror(APP_NAME, "Неверный код.")

    def check_expired_blocks(self):
        changed = False
        now = time.time()

        programs = self.config_data.get("blocked_programs", [])
        program_options = self.config_data.setdefault("program_options", {})
        for name in list(programs):
            opts = program_options.get(name, {})
            reset_at = opts.get("reset_at")
            if reset_at and now >= float(reset_at):
                programs.remove(name)
                program_options.pop(name, None)
                self.add_history(f"Автосброс программы: {name}")
                changed = True

        sites = self.config_data.get("blocked_sites", [])
        site_options = self.config_data.setdefault("site_options", {})
        sites_changed = False
        for site in list(sites):
            opts = site_options.get(site, {})
            reset_at = opts.get("reset_at")
            if reset_at and now >= float(reset_at):
                sites.remove(site)
                site_options.pop(site, None)
                self.add_history(f"Автосброс сайта: {site}")
                changed = True
                sites_changed = True

        # remove orphan options
        for name in list(program_options.keys()):
            if name not in programs:
                program_options.pop(name, None)
                changed = True
        for site in list(site_options.keys()):
            if site not in sites:
                site_options.pop(site, None)
                changed = True

        if sites_changed:
            self.apply_hosts_blocking()
        if changed:
            self.sync_system_program_blocking(show_errors=False)
            self.save_config()
            self.after(0, lambda: self.show_page(self.current_page))

    def get_program_code_hash(self, name):
        opts = self.config_data.setdefault("program_options", {})
        name = str(name or "").lower()
        if name in opts and opts[name].get("code_hash"):
            return opts[name].get("code_hash")
        if name.endswith(".exe"):
            short = name[:-4]
            if short in opts and opts[short].get("code_hash"):
                return opts[short].get("code_hash")
        else:
            exe = name + ".exe"
            if exe in opts and opts[exe].get("code_hash"):
                return opts[exe].get("code_hash")
        return None


    def firewall_rule_name_for_site(self, site):
        clean = normalize_site(site)
        digest = hashlib.sha1(clean.encode("utf-8")).hexdigest()[:10] if clean else "empty"
        return SITE_FIREWALL_RULE_PREFIX + digest

    def resolve_site_ips(self, site):
        ips = set()
        for host in site_hosts_variants(site):
            try:
                for info in socket.getaddrinfo(host, None):
                    ip = info[4][0]
                    if ip:
                        ips.add(ip)
            except Exception:
                pass
        return sorted(ips)

    def cleanup_site_firewall_rules(self, sites=None):
        if os.name != "nt":
            return
        targets = list(sites or self.config_data.get("blocked_sites", []))
        for site in targets:
            name = self.firewall_rule_name_for_site(site)
            for rule_name in (name, name + "_out", name + "_in"):
                try:
                    run_silent(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={rule_name}"])
                except Exception:
                    pass

    def sync_site_firewall_rules(self, extra_cleanup_sites=None):
        if os.name != "nt" or not is_windows_admin():
            return False, "Для жёсткой блокировки через Firewall нужны права администратора."

        # Удаляем правила только для удалённых сайтов. Для текущих сайтов правила пересоздаём ниже.
        self.cleanup_site_firewall_rules(extra_cleanup_sites or [])

        errors = []
        for site in self.config_data.get("blocked_sites", []):
            site = normalize_site(site)
            if not site:
                continue
            ips = self.resolve_site_ips(site)
            if not ips:
                errors.append(f"{site}: не удалось получить IP")
                continue

            base_name = self.firewall_rule_name_for_site(site)
            remote_ips = ",".join(ips)

            # Перед добавлением чистим именно этот сайт, чтобы повторное удалил->добавил не ломало правило.
            self.cleanup_site_firewall_rules([site])

            for direction in ("out", "in"):
                rule_name = f"{base_name}_{direction}"
                try:
                    subprocess.run(
                        [
                            "netsh", "advfirewall", "firewall", "add", "rule",
                            f"name={rule_name}",
                            f"dir={direction}",
                            "action=block",
                            f"remoteip={remote_ips}",
                            "enable=yes",
                            "profile=any",
                        ],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        shell=False,
                    )
                except Exception as e:
                    errors.append(f"{site}: firewall {direction}: {e}")

        if errors:
            return True, "hosts обновлён, но часть Firewall-правил могла не добавиться: " + "; ".join(errors[:3])
        return True, ""

    def apply_hosts_blocking(self, extra_cleanup_sites=None):
        if os.name != "nt":
            return False, "Блокировка сайтов через hosts поддерживается в основном на Windows."
        if not is_windows_admin():
            return False, "Для изменения hosts нужен запуск от имени администратора."

        try:
            hosts_text = HOSTS_PATH.read_text(encoding="utf-8", errors="ignore") if HOSTS_PATH.exists() else ""

            # Удаляем старый блок BlockSecurity между метками.
            if HOSTS_MARK_START in hosts_text and HOSTS_MARK_END in hosts_text:
                s = hosts_text.index(HOSTS_MARK_START)
                e = hosts_text.index(HOSTS_MARK_END) + len(HOSTS_MARK_END)
                hosts_text = hosts_text[:s].rstrip() + "\n\n" + hosts_text[e:].lstrip("\n")

            # Если сайт удаляется, дополнительно вычищаем его старые строки, даже если метки пропали.
            cleanup_sites = set()
            for site in (extra_cleanup_sites or []):
                cleanup_sites.update(site_hosts_variants(site))

            if cleanup_sites:
                cleaned = []
                for line in hosts_text.splitlines():
                    low = line.strip().lower()
                    parts = low.split()
                    if len(parts) >= 2 and parts[0] in ("127.0.0.1", "0.0.0.0", "::1") and parts[1].strip(".") in cleanup_sites:
                        continue
                    cleaned.append(line)
                hosts_text = "\n".join(cleaned)

            section = []
            seen = set()
            for site in self.config_data.get("blocked_sites", []):
                for host in site_hosts_variants(site):
                    if host in seen:
                        continue
                    seen.add(host)
                    # Максимально жёстко через hosts: IPv4 localhost, null-route и IPv6.
                    section.append(f"0.0.0.0 {host}")
                    section.append(f"127.0.0.1 {host}")
                    section.append(f"::1 {host}")

            if section:
                block = HOSTS_MARK_START + "\n" + "\n".join(section) + "\n" + HOSTS_MARK_END
                hosts_text = hosts_text.rstrip() + "\n\n" + block + "\n"
            else:
                hosts_text = hosts_text.rstrip() + "\n"

            HOSTS_PATH.write_text(hosts_text, encoding="utf-8")

            # Жёсткий сброс DNS-кэша Windows.
            for cmd in (
                ["ipconfig", "/flushdns"],
                ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "Clear-DnsClientCache"],
            ):
                try:
                    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, shell=False)
                except Exception:
                    pass

            fw_ok, fw_msg = self.sync_site_firewall_rules(extra_cleanup_sites=extra_cleanup_sites)
            if fw_msg:
                return True, fw_msg
            return True, ""
        except PermissionError:
            return False, "Нет прав на изменение hosts. Запусти BlockSecurity Free от имени администратора."
        except Exception as e:
            return False, f"Не удалось обновить hosts: {e}"



    def remove_all_blocks(self):
        if not messagebox.askyesno(APP_NAME, "Снять все блокировки программ и сайтов?"):
            return

        old_sites = list(self.config_data.get("blocked_sites", []))
        self.config_data["blocked_programs"] = []
        self.config_data["blocked_sites"] = []
        self.config_data["program_options"] = {}
        self.config_data["site_options"] = {}
        self.save_config()
        self.add_history("Список блокировок очищен")
        self.toast("Очищаю системные блокировки...")
        self.show_page(self.current_page)

        def work():
            self.sync_system_program_blocking(show_errors=False)
            result = self.apply_hosts_blocking(extra_cleanup_sites=old_sites)
            self.cleanup_site_firewall_rules(old_sites)
            return result

        def done(result, error):
            if error:
                messagebox.showwarning(APP_NAME, f"Списки очищены, но системная очистка не завершилась:\n{error}")
                return

            ok, err = result if result else (False, "Неизвестная ошибка")
            if not ok:
                if not is_windows_admin():
                    ask = messagebox.askyesno(
                        APP_NAME,
                        "Блокировки в программе сняты, но hosts не очищен: нужны права администратора.\n\n"
                        "Перезапустить BlockSecurity Free от имени администратора?"
                    )
                    if ask and relaunch_as_admin():
                        self.on_close(exit_only=True)
                        return
                else:
                    messagebox.showwarning(APP_NAME, err)
                self.add_history("Блокировки сняты частично: hosts не очищен")
                self.toast("Нужен админ для очистки hosts")
            else:
                self.add_history("Сняты все блокировки")
                self.toast("Все блокировки сняты")
            self.refresh_current_page_safe()

        self.run_background(work, done)

    def open_settings_folder(self):
        APP_DIR.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(str(APP_DIR))
        elif sys.platform == "darwin":
            subprocess.Popen(["open", str(APP_DIR)])
        else:
            subprocess.Popen(["xdg-open", str(APP_DIR)])

    def restart_admin(self):
        if is_windows_admin():
            messagebox.showinfo(APP_NAME, "Программа уже запущена от имени администратора.")
            return
        if relaunch_as_admin():
            self.on_close(exit_only=True)
        else:
            messagebox.showwarning(APP_NAME, "Не удалось перезапустить программу от имени администратора.")

    def sanitize_self_protection(self):
        try:
            items = self.config_data.get("blocked_programs", [])
            cleaned = [x for x in items if not is_blocksecurity_program_name(x)]
            if cleaned != items:
                self.config_data["blocked_programs"] = cleaned
                self.save_config()
        except Exception:
            pass

    def add_history(self, text):
        hist = self.config_data.setdefault("history", [])
        hist.insert(0, [time.strftime("%H:%M"), text])
        self.config_data["history"] = hist[:16]
        self.save_config()
        if self.current_page == "dashboard":
            self.show_page("dashboard")

    def toast(self, message):
        if self.config_data.get("notifications", True):
            try:
                Toast(self, message)
            except Exception:
                pass

    def normalize_program_targets(self):
        result = set()
        for item in self.config_data.get("blocked_programs", []):
            raw = str(item).strip().strip('"').lower()
            if not raw:
                continue
            result.add(raw)
            base = Path(raw).name.lower()
            if base:
                result.add(base)
                if base.endswith(".exe"):
                    result.add(base[:-4])
            if raw.endswith(".exe"):
                result.add(raw[:-4])
        return result

    def process_matches_block(self, proc, blocked_targets):
        try:
            # proc.info["exe"] часто пустой без прав админа, поэтому name берём несколькими способами.
            name = (proc.info.get("name") or "").lower()
            exe_full = (proc.info.get("exe") or "").lower()

            if not name:
                try:
                    name = (proc.name() or "").lower()
                except Exception:
                    name = ""

            if not exe_full:
                try:
                    exe_full = (proc.exe() or "").lower()
                except Exception:
                    exe_full = ""

            exe_base = Path(exe_full).name.lower() if exe_full else ""

            candidates = {name, exe_base, exe_full}
            if name.endswith(".exe"):
                candidates.add(name[:-4])
            if exe_base.endswith(".exe"):
                candidates.add(exe_base[:-4])

            # 1) Точное совпадение.
            for c in candidates:
                if c and c in blocked_targets:
                    return c

            # 2) Мягкое совпадение.
            # Пример: пользователь ввёл roblox, а процесс называется RobloxPlayerBeta.exe.
            # Или github, а процесс githubdesktop.exe.
            compact_candidates = [c for c in candidates if c]
            for target in blocked_targets:
                t = str(target or "").lower().strip()
                if not t or "\\" in t or "/" in t:
                    continue
                t_short = t[:-4] if t.endswith(".exe") else t
                if len(t_short) < 3:
                    continue
                for c in compact_candidates:
                    c_short = c[:-4] if c.endswith(".exe") else c
                    if t_short in c_short:
                        return target

            return None
        except Exception:
            return None

    def kill_process_force(self, proc):
        try:
            pid = proc.pid
            try:
                proc.suspend()
            except Exception:
                pass

            if os.name == "nt":
                # taskkill часто надёжнее psutil.kill для дочерних процессов.
                run_silent(["taskkill", "/PID", str(pid), "/T", "/F"])
                time.sleep(0.03)
                try:
                    if not psutil.pid_exists(pid):
                        return True
                except Exception:
                    return True

            try:
                proc.kill()
                time.sleep(0.05)
                return True
            except Exception:
                pass
        except Exception:
            pass
        return False

    def enforce_program_blocks_now(self):
        # Сразу закрывает уже запущенные заблокированные процессы.
        # Это нужно, если программа уже была открыта до добавления в блок.
        if psutil is None:
            return
        blocked = self.normalize_program_targets()
        if not blocked:
            return
        for proc in psutil.process_iter(["pid", "name", "exe"]):
            try:
                match = self.process_matches_block(proc, blocked)
                if not match:
                    continue
                pid = proc.pid
                if pid in self._allowed_pids and self._allowed_pids.get(pid) == match:
                    continue
                if self.get_program_code_hash(match):
                    continue
                self.kill_process_force(proc)
            except Exception:
                pass

    def ensure_admin_for_program_blocking(self):
        if is_windows_admin():
            return True
        answer = messagebox.askyesno(
            APP_NAME,
            "Чтобы программа реально НЕ запускалась, нужны права администратора.\n\n"
            "Без администратора Windows может разрешить запуск, особенно если программа системная или уже запущена.\n\n"
            "Перезапустить BlockSecurity Free от имени администратора сейчас?"
        )
        if answer and relaunch_as_admin():
            self.on_close(exit_only=True)
        return False

    def sync_system_program_blocking(self, show_errors=False):
        # Реальная блокировка запуска через IFEO. Без этого polling может лишь закрывать уже открывшееся окно.
        if os.name != "nt" or winreg is None:
            return False
        if not is_windows_admin():
            if show_errors:
                self.ensure_admin_for_program_blocking()
            return False

        ok_all = True
        errors = []
        wanted = {program_base_name(x) for x in self.config_data.get("blocked_programs", []) if program_base_name(x)}

        for exe in wanted:
            ok, err = ifeo_set_debugger(exe)
            if not ok:
                ok_all = False
                if err:
                    errors.append(err)

        # Чистим старые IFEO-ключи BlockSecurity, которых больше нет в списке.
        try:
            access = winreg.KEY_ENUMERATE_SUB_KEYS
            try:
                access |= winreg.KEY_WOW64_64KEY
            except Exception:
                pass
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, IFEO_ROOT, 0, access) as root_key:
                i = 0
                old = []
                while True:
                    try:
                        sub = winreg.EnumKey(root_key, i)
                        i += 1
                        qaccess = winreg.KEY_QUERY_VALUE
                        try:
                            qaccess |= winreg.KEY_WOW64_64KEY
                        except Exception:
                            pass
                        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, IFEO_ROOT + "\\" + sub, 0, qaccess) as k:
                            try:
                                tag, _ = winreg.QueryValueEx(k, IFEO_TAG)
                            except Exception:
                                tag = ""
                            if tag == "1" and sub.lower() not in wanted:
                                old.append(sub)
                    except OSError:
                        break
            for sub in old:
                ifeo_remove_debugger(sub)
        except Exception:
            pass

        if show_errors and errors:
            messagebox.showwarning(APP_NAME, "\n".join(errors[:3]))
        return ok_all


    def start_blocker_thread(self):
        if psutil is None:
            self.add_history("psutil не установлен — блокировка программ отключена")
            return
        threading.Thread(target=self.blocker_loop, daemon=True).start()

    def blocker_loop(self):
        while self.blocker_running:
            try:
                self.check_expired_blocks()
            except Exception:
                pass

            if self.config_data.get("minimize_to_tray_on_close", True):
                blocked = self.normalize_program_targets()
                if blocked:
                    now = time.time()
                    for proc in psutil.process_iter(["pid", "name", "exe"]):
                        try:
                            pid = proc.pid
                            match = self.process_matches_block(proc, blocked)
                            if not match:
                                continue

                            if pid in self._allowed_pids and self._allowed_pids.get(pid) == match:
                                continue
                            if pid in self._auth_pending_pids:
                                continue

                            code_hash = self.get_program_code_hash(match)
                            if code_hash:
                                self._auth_pending_pids.add(pid)
                                self.after(0, lambda p=pid, m=match, h=code_hash: self.ask_program_code(p, m, h))
                                continue

                            # Без кода — сразу закрываем. Интервал маленький, чтобы окно не успевало нормально открыться.
                            if now - self._last_killed.get(pid, 0) < 0.8:
                                continue
                            self._last_killed[pid] = now
                            self.kill_process_force(proc)
                            self.after(0, lambda m=match: self.on_program_blocked(m))

                        except Exception:
                            continue

            time.sleep(0.05)

    def ask_program_code(self, pid, name, code_hash):
        proc = None
        suspended = False
        try:
            proc = psutil.Process(pid)

            # Важно: пока пользователь вводит код, процесс уже запущен.
            # Поэтому сначала замораживаем его. Без этого окно программы может открыться
            # и казаться, что блокировка не сработала.
            try:
                proc.suspend()
                suspended = True
            except Exception:
                suspended = False

            entered = simpledialog.askstring(
                APP_NAME,
                f"Программа заблокирована:\n{name}\n\nВведи код для запуска:",
                show="*",
                parent=self
            )

            if verify_code(entered or "", code_hash):
                self._allowed_pids[pid] = name
                if suspended:
                    try:
                        proc.resume()
                    except Exception:
                        pass
                self.add_history(f"Разрешён запуск по коду: {name}")
                self.toast(f"Код принят: {name}")
            else:
                self.kill_process_force(proc)
                self.on_program_blocked(name)

        except Exception:
            try:
                if proc:
                    self.kill_process_force(proc)
            except Exception:
                pass
        finally:
            self._auth_pending_pids.discard(pid)

    def on_program_blocked(self, name):
        self.add_history(f"Остановлена программа: {name}")
        self.toast(f"Доступ заблокирован: {name}")
        try:
            messagebox.showerror(APP_NAME, f"Эта программа заблокирована: {name}")
        except Exception:
            pass

    def minimize_to_tray(self):
        if pystray is None:
            self.destroy()
            return

        try:
            self.withdraw()
            self.tray_visible = True

            if self.tray_icon:
                return

            image = None
            try:
                if Image:
                    image = Image.open(str(self.embedded_icon_path))
            except Exception:
                image = None

            def show_window(icon=None, item=None):
                try:
                    self.after(0, self.restore_from_tray)
                except Exception:
                    pass

            def quit_app(icon=None, item=None):
                try:
                    if self.tray_icon:
                        self.tray_icon.stop()
                except Exception:
                    pass
                self.after(0, self.destroy)

            menu = pystray.Menu(
                pystray.MenuItem("Открыть", show_window),
                pystray.MenuItem("Выход", quit_app)
            )

            self.tray_icon = pystray.Icon("BlockSecurity", image, "BlockSecurity Free", menu)

            import threading
            threading.Thread(target=self.tray_icon.run, daemon=True).start()
        except Exception:
            self.destroy()

    def restore_from_tray(self):
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
            self.tray_visible = False

            if self.tray_icon:
                self.tray_icon.stop()
                self.tray_icon = None
        except Exception:
            pass



    

    def create_tray_setting_checkbox(self, parent):
        try:
            self.minimize_to_tray_var = tk.BooleanVar(
                value=self.config_data.get("minimize_to_tray_on_close", True)
            )

            cb = tk.Checkbutton(
                parent,
                text="Сворачивать в трей при закрытии",
                variable=self.minimize_to_tray_var,
                command=self.toggle_tray_setting,
                bg=THEME.get("card", "#101426"),
                fg=THEME.get("text", "#FFFFFF"),
                activebackground=THEME.get("card", "#101426"),
                activeforeground=THEME.get("text", "#FFFFFF"),
                selectcolor=THEME.get("card_alt", "#161B30"),
                font=("Segoe UI", 10),
                borderwidth=0,
                highlightthickness=0
            )
            cb.pack(anchor="w", pady=(8, 4))
            return cb
        except Exception:
            return None

    def toggle_tray_setting(self):
        try:
            self.config_data["minimize_to_tray_on_close"] = bool(
                self.minimize_to_tray_var.get()
            )

            if hasattr(self, "save_config"):
                self.save_config()
        except Exception:
            pass
        try:
            self.logo.running = False
        except Exception:
            pass
        try:
            self.stop_background_animation()
        except Exception:
            pass
        self.save_config()
        self.destroy()
        if exit_only:
            sys.exit(0)


def main():
    if not acquire_single_instance_lock():
        return

    if "--bs-guard" in sys.argv:
        run_guard_mode()
        return

    app = BlockSecurityApp()
    try:
        app.mainloop()
    finally:
        release_single_instance_lock()


if __name__ == "__main__":
    main()


# Настройка трея
# minimize_to_tray_on_close = True
# UI label: Сворачивать в трей при закрытии


# Добавить в настройки:
# self.create_tray_setting_checkbox(settings_frame)