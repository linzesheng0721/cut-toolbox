# -*- coding: utf-8 -*-
"""剪映字体管理器

本地字体管理软件：
- 自动查找剪映用户数据目录（多盘符 / 多用户 / 环境变量），换电脑也能自动定位
- 扫描剪映缓存字体（特效缓存、AI 文字模板缓存、内置字体）与系统字体（系统字体、用户字体）
- 网页内实时预览、搜索、筛选、去重合并
- 导出字体文件、安装到当前用户字体库、卸载用户字体（系统字体只读）
- 独立窗口模式（Edge/Chrome --app）与自动退出
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse, unquote

import beauty
import textpreset
import backup

APP_ID = "jianying-font-manager"
APP_VERSION = "3.1.2"
APP_TITLE = "Cut工具箱"

UPDATE_REPO = "linzesheng0721/cut-toolbox"

FROZEN = bool(getattr(sys, "frozen", False))
APP_DIR = os.path.dirname(os.path.abspath(sys.executable)) if FROZEN else os.path.dirname(os.path.abspath(__file__))
RESOURCE_DIR = getattr(sys, "_MEIPASS", APP_DIR)
STATIC_DIR = os.path.join(RESOURCE_DIR, "static")


# ───────────────────────── 自动更新（GitHub Releases） ─────────────────────────

_update_cache = {"time": 0.0, "data": None}


def _ver_tuple(v: str) -> tuple:
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(x) for x in nums[:4]) if nums else (0,)


def check_update(force: bool = False) -> dict:
    """查询 GitHub 最新 Release，判断是否有新版本。"""
    now = time.time()
    if not force and _update_cache["data"] is not None and now - _update_cache["time"] < 600:
        return _update_cache["data"]
    url = f"https://api.github.com/repos/{UPDATE_REPO}/releases/latest"
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "User-Agent": f"CutToolbox/{APP_VERSION}",
    })
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        return {"ok": False, "error": str(e), "current": APP_VERSION}
    tag = str(data.get("tag_name") or "")
    latest = tag.lstrip("vV")
    exe_url = ""
    setup_url = ""
    for a in (data.get("assets") or []):
        n = str(a.get("name") or "")
        low = n.lower()
        if not low.endswith(".exe"):
            continue
        if "setup" in low:
            if not setup_url:
                setup_url = str(a.get("browser_download_url") or "")
        elif not exe_url:
            exe_url = str(a.get("browser_download_url") or "")
    res = {
        "ok": True,
        "current": APP_VERSION,
        "latest": latest,
        "hasUpdate": bool(latest) and _ver_tuple(latest) > _ver_tuple(APP_VERSION),
        "notes": str(data.get("body") or ""),
        "releaseUrl": str(data.get("html_url") or ""),
        "exeUrl": exe_url,
        "setupUrl": setup_url,
    }
    _update_cache["time"] = now
    _update_cache["data"] = res
    return res


def apply_update(url: str) -> dict:
    """下载新版 exe 并后台替换当前程序（仅打包版 exe 支持）。"""
    if not FROZEN:
        return {"ok": False, "error": "当前为开发模式（python app.py），不支持自动替换，请打开发布页手动下载"}
    if not url or not str(url).startswith(("https://", "http://")):
        return {"ok": False, "error": "无效的下载地址"}
    import tempfile
    exe_path = os.path.abspath(sys.executable)
    tmp_dir = tempfile.gettempdir()
    dl_path = os.path.join(tmp_dir, "CutToolbox_update.exe")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": f"CutToolbox/{APP_VERSION}"})
        with urllib.request.urlopen(req, timeout=180) as r, open(dl_path, "wb") as f:
            shutil.copyfileobj(r, f)
    except Exception as e:
        return {"ok": False, "error": f"下载失败：{e}"}
    try:
        if os.path.getsize(dl_path) < 1024 * 1024:
            return {"ok": False, "error": "下载的文件不完整"}
    except OSError:
        return {"ok": False, "error": "下载失败"}
    bat_path = os.path.join(tmp_dir, "CutToolbox_updater.bat")
    old_path = exe_path + ".old"
    bat = (
        "@echo off\r\n"
        "ping 127.0.0.1 -n 4 >nul\r\n"
        f'move /y "{exe_path}" "{old_path}" >nul 2>&1\r\n'
        f'move /y "{dl_path}" "{exe_path}" >nul\r\n'
        f'start "" "{exe_path}"\r\n'
        "ping 127.0.0.1 -n 3 >nul\r\n"
        f'del /f /q "{old_path}" >nul 2>&1\r\n'
        'del "%~f0" >nul 2>&1\r\n'
    )
    try:
        with open(bat_path, "w", encoding="mbcs", errors="ignore") as f:
            f.write(bat)
    except Exception as e:
        return {"ok": False, "error": str(e)}
    try:
        subprocess.Popen(["cmd.exe", "/c", bat_path], creationflags=0x00000008 | 0x00000200, close_fds=True)
    except Exception as e:
        return {"ok": False, "error": str(e)}

    def _quit():
        time.sleep(1.5)
        os._exit(0)

    threading.Thread(target=_quit, daemon=True).start()
    return {"ok": True, "message": "正在更新，程序将自动重启"}


def _make_state_dir() -> str:
    """运行数据（配置、导出记录、日志）目录：打包版写到 LocalAppData，开发版放项目目录。"""
    if not FROZEN:
        return APP_DIR
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    d = os.path.join(base, "JianyingFontManager")
    try:
        os.makedirs(d, exist_ok=True)
    except OSError:
        return APP_DIR
    return d


STATE_DIR = _make_state_dir()
CONFIG_FILE = os.path.join(STATE_DIR, "config.json")
HISTORY_FILE = os.path.join(STATE_DIR, "export_history.json")
BEAUTY_FILE = os.path.join(STATE_DIR, "beauty_presets.json")
TEXT_FILE = os.path.join(STATE_DIR, "text_presets.json")
LOG_FILE = os.path.join(STATE_DIR, "app.log")
PROFILE_DIR = os.path.join(STATE_DIR, "window-profile")

FONT_EXTS = (".ttf", ".otf", ".ttc")

# 剪映数据目录下的字体来源：(来源 key, 相对路径, 显示名)
JIANYING_SOURCES = [
    ("effect", os.path.join("Cache", "effect"), "特效/花字缓存"),
    ("aitemplate", os.path.join("Cache", "AITextTemplate", "Resource"), "AI文字模板缓存"),
    ("builtin", os.path.join("Resources", "Font"), "剪映内置"),
]
SOURCE_PRIORITY = {"effect": 0, "aitemplate": 1, "builtin": 2, "userfont": 3, "system": 4}
SOURCE_LABELS = {
    "effect": "特效/花字缓存",
    "aitemplate": "AI文字模板缓存",
    "builtin": "剪映内置",
    "userfont": "用户字体",
    "system": "系统字体",
}
APP_NAMES = ("JianyingPro", "CapCut")


# ───────────────────────── 日志与配置 ─────────────────────────

def log(*args):
    try:
        msg = " ".join(str(a) for a in args)
    except Exception:
        msg = repr(args)
    line = time.strftime("[%Y-%m-%d %H:%M:%S] ") + msg
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        print(line, flush=True)
    except Exception:
        pass


def load_config() -> dict:
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(cfg: dict) -> None:
    try:
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log("保存配置失败:", e)


def load_history() -> dict:
    try:
        with open(HISTORY_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_history(h: dict) -> None:
    try:
        with open(HISTORY_FILE, "w", encoding="utf-8") as f:
            json.dump(h, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


# ───────────────────────── 剪映数据目录自动查找 ─────────────────────────

def _valid_data_dir(path: str) -> bool:
    """判断路径是否像一个剪映用户数据目录（User Data）。"""
    if not path or not os.path.isdir(path):
        return False
    markers = (
        os.path.join("Cache", "effect"),
        os.path.join("Cache", "AITextTemplate"),
        os.path.join("Resources", "Font"),
        os.path.join("Cache", "fontImage"),
        "Config",
        "Projects",
        "Presets",
    )
    return any(os.path.exists(os.path.join(path, m)) for m in markers)


def _fixed_drives() -> list[str]:
    """返回本机固定磁盘根目录列表（排除光驱、U 盘、网络盘）。"""
    drives = []
    try:
        mask = ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(26):
            if mask & (1 << i):
                root = f"{chr(65 + i)}:\\"
                if ctypes.windll.kernel32.GetDriveTypeW(root) == 3:  # DRIVE_FIXED
                    drives.append(root)
    except Exception:
        drives = ["C:\\", "D:\\", "E:\\"]
    return drives


def find_jianying_dirs() -> list[dict]:
    """多策略自动查找剪映（及 CapCut）用户数据目录。

    依次尝试：
    1. 环境变量 JIANYING_DATA_DIR
    2. 当前用户的 %LOCALAPPDATA%
    3. 所有固定磁盘的 Users\\*\\AppData\\Local（用户目录重定向 / 多账号 / 换电脑）
    4. 各磁盘根目录及 Program Files 下的 JianyingPro / CapCut 目录
    """
    found: list[dict] = []
    seen: set[str] = set()

    def add(path, reason):
        if not path:
            return
        try:
            path = os.path.normpath(path)
        except Exception:
            return
        key = path.lower()
        if key in seen:
            return
        seen.add(key)
        if _valid_data_dir(path):
            found.append({"path": path, "reason": reason})

    # 1. 环境变量显式指定
    add(os.environ.get("JIANYING_DATA_DIR", ""), "环境变量 JIANYING_DATA_DIR")

    # 2. 当前用户标准位置
    lad = os.environ.get("LOCALAPPDATA", "")
    if lad:
        for name in APP_NAMES:
            add(os.path.join(lad, name, "User Data"), "当前用户 AppData")

    drives = _fixed_drives()

    # 3. 各固定磁盘 Users 目录下的用户（用户目录被重定向到其他盘时也能命中）
    for drv in drives:
        users_dir = os.path.join(drv, "Users")
        try:
            users = os.listdir(users_dir)
        except OSError:
            continue
        for user in users:
            for name in APP_NAMES:
                add(os.path.join(users_dir, user, "AppData", "Local", name, "User Data"),
                    f"{drv[:2]} 用户 {user} 的 AppData")

    # 4. 磁盘根目录 / Program Files 下的剪映目录（便携安装等）
    for drv in drives:
        bases = [drv, os.path.join(drv, "Program Files"), os.path.join(drv, "Program Files (x86)")]
        for base in bases:
            for name in APP_NAMES + ("JianyingPro Drafts",):
                add(os.path.join(base, name, "User Data"), f"{base} 下的 {name}")

    return found


def default_fallback_dir() -> str:
    lad = os.environ.get("LOCALAPPDATA", "")
    return os.path.join(lad, "JianyingPro", "User Data") if lad else ""


def resolve_data_dir(cfg: dict) -> tuple[str, str]:
    """确定要使用的剪映数据目录，返回 (路径, 来源 manual/auto/fallback)。"""
    manual = str(cfg.get("data_dir") or "").strip()
    if manual and _valid_data_dir(manual):
        return os.path.normpath(manual), "manual"
    cands = find_jianying_dirs()
    if cands:
        return cands[0]["path"], "auto"
    return default_fallback_dir(), "fallback"


# ───────────────────────── 字体元数据解析 ─────────────────────────

def parse_font_meta(path: str) -> dict:
    """解析单个字体文件的元数据（名称、字形数、格式等）。失败时回退到文件名。"""
    info = {
        "family": os.path.splitext(os.path.basename(path))[0],
        "full_name": "",
        "subfamily": "",
        "postscript": "",
        "version": "",
        "glyphs": 0,
        "format": "",
    }
    try:
        with open(path, "rb") as fh:
            head = fh.read(4)
        if head == b"OTTO":
            info["format"] = "OTF"
        elif head == b"ttcf":
            info["format"] = "TTC"
        elif head in (b"\x00\x01\x00\x00", b"true"):
            info["format"] = "TTF"
        else:
            info["format"] = "未知"

        from fontTools.ttLib import TTFont
        font = TTFont(path, lazy=True, fontNumber=0)
        try:
            if "name" in font:
                zh_priority = (0x0804, 0x0404, 0x0C04, 0x1004)  # 简中优先
                table: dict[int, dict[int, str]] = {}
                for rec in font["name"].names:
                    if rec.platformID == 3 and rec.nameID in (1, 2, 4, 5, 6, 16, 17):
                        try:
                            s = rec.toUnicode().strip()
                        except Exception:
                            continue
                        if s:
                            table.setdefault(rec.nameID, {}).setdefault(rec.langID, s)

                def pick(nids: tuple[int, ...]) -> str:
                    for nid in nids:
                        langs = table.get(nid)
                        if not langs:
                            continue
                        for lang in zh_priority:
                            if lang in langs:
                                return langs[lang]
                        return next(iter(langs.values()))
                    return ""

                info["family"] = pick((16, 1)) or info["family"]
                info["subfamily"] = pick((17, 2))
                info["full_name"] = pick((4,))
                info["postscript"] = pick((6,))
                info["version"] = pick((5,))
            if "maxp" in font:
                info["glyphs"] = int(font["maxp"].numGlyphs)
        finally:
            font.close()
    except Exception as e:  # 损坏或被占用的字体不至于拖垮扫描
        info["error"] = str(e)
    return info


def load_installed_fonts() -> set[str]:
    """读取系统字体注册表，返回已安装字体（注册表值名 + 字体文件名，均小写）。"""
    import winreg
    names: set[str] = set()
    for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            with winreg.OpenKey(root, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts") as k:
                i = 0
                while True:
                    try:
                        vn, vd, _ = winreg.EnumValue(k, i)
                    except OSError:
                        break
                    names.add(str(vn).lower())
                    if vd:
                        names.add(os.path.basename(str(vd)).lower())
                    i += 1
        except OSError:
            pass
    return names


def user_fonts_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
    return os.path.join(base, "Microsoft", "Windows", "Fonts")


def _norm(path: str) -> str:
    return os.path.normcase(os.path.normpath(path))


def font_key(family: str, size: int) -> str:
    return f"{family.lower()}|{size}"


def path_id(path: str) -> str:
    return hashlib.md5(path.lower().encode("utf-8")).hexdigest()[:16]


# ───────────────────────── 扫描器 ─────────────────────────

class FontScanner:
    def __init__(self, data_dir: str):
        self.data_dir = data_dir
        self.lock = threading.RLock()
        self._meta_cache: dict[str, tuple[tuple[int, int], dict]] = {}
        self._rev = ""
        self._items: list[dict] = []
        self._items_by_id: dict[str, dict] = {}
        self._last_scan = 0.0
        self._last_rev_check = 0.0

    def _iter_jianying_files(self):
        for key, rel, label in JIANYING_SOURCES:
            root = os.path.join(self.data_dir, rel)
            if not os.path.isdir(root):
                continue
            for dp, dn, fn in os.walk(root):
                dn[:] = [d for d in dn if d != "__MACOSX"]
                for f in fn:
                    if f.startswith("._"):
                        continue
                    if f.lower().endswith(FONT_EXTS):
                        yield os.path.join(dp, f), key, label

    def _system_font_entries(self):
        """枚举注册表中的系统字体（HKLM）与用户安装字体（HKCU）。"""
        import winreg
        windir_fonts = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
        entries = []
        for root, src, label in (
            (winreg.HKEY_LOCAL_MACHINE, "system", SOURCE_LABELS["system"]),
            (winreg.HKEY_CURRENT_USER, "userfont", SOURCE_LABELS["userfont"]),
        ):
            try:
                with winreg.OpenKey(root, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts") as k:
                    i = 0
                    while True:
                        try:
                            vn, vd, _ = winreg.EnumValue(k, i)
                        except OSError:
                            break
                        i += 1
                        vd = str(vd or "").strip()
                        if not vd.lower().endswith(FONT_EXTS):
                            continue
                        p = vd if os.path.isabs(vd) else os.path.join(windir_fonts, vd)
                        try:
                            st = os.stat(p)
                        except OSError:
                            continue
                        entries.append({
                            "path": p,
                            "relpath": p if src == "userfont" else os.path.basename(p),
                            "filename": os.path.basename(p),
                            "source": src,
                            "sourceLabel": label,
                            "size": st.st_size,
                            "mtime": st.st_mtime,
                            "mtime_ns": st.st_mtime_ns,
                        })
            except OSError:
                pass
        return entries

    def scan(self, min_interval: float = 0.0) -> dict:
        with self.lock:
            now = time.time()
            if min_interval and self._last_rev_check and now - self._last_rev_check < min_interval:
                return {"rev": self._rev, "changed": False}
            self._last_rev_check = now

            entries: list[dict] = []
            rev_parts: list[str] = []

            def feed(p, relpath, filename, src, label, mtime, size, mtime_ns):
                sig = (int(mtime_ns), int(size))
                rev_parts.append(f"{src}|{p}|{sig[0]}|{sig[1]}")
                cached = self._meta_cache.get(p)
                if cached and cached[0] == sig:
                    meta = cached[1]
                else:
                    meta = parse_font_meta(p)
                    self._meta_cache[p] = (sig, meta)
                entries.append({
                    "path": p,
                    "relpath": relpath,
                    "filename": filename,
                    "source": src,
                    "sourceLabel": label,
                    "size": size,
                    "mtime": mtime,
                    "meta": meta,
                })

            for p, src, label in self._iter_jianying_files():
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                feed(p, os.path.relpath(p, self.data_dir), os.path.basename(p),
                     src, label, st.st_mtime, st.st_size, st.st_mtime_ns)

            for e in self._system_font_entries():
                feed(e["path"], e["relpath"], e["filename"], e["source"], e["sourceLabel"],
                     e["mtime"], e["size"], e["mtime_ns"])

            rev = hashlib.sha1("\n".join(sorted(rev_parts)).encode("utf-8")).hexdigest()[:12]
            self._last_scan = time.time()
            if rev == self._rev:
                return {"rev": rev, "changed": False}

            installed = load_installed_fonts()
            history = load_history()

            # 去重：同一款字体可能在剪映缓存、用户字体目录、系统字体目录各有一份
            groups: dict[tuple[str, int], list[dict]] = {}
            for e in entries:
                gk = (str(e["meta"].get("family", "")).lower(), int(e["size"]))
                groups.setdefault(gk, []).append(e)

            items: list[dict] = []
            items_by_id: dict[str, dict] = {}
            for (fam_l, _size), group in groups.items():
                # 主记录：来源优先（剪映缓存 > 用户字体 > 系统字体），同来源取最新
                group.sort(key=lambda e: (SOURCE_PRIORITY.get(e["source"], 9), -e["mtime"]))
                main = group[0]
                meta = main["meta"]
                family = meta.get("family") or os.path.splitext(main["filename"])[0]
                sub = str(meta.get("subfamily") or "").strip()
                display = family
                if sub and sub.lower() not in ("regular", "normal", "book", "roman", "standard", "常规", "常规体", "标准", "普通", "正常"):
                    display = f"{family} {sub}"
                item_id = path_id(main["path"])
                copies = [{
                    "path": c["path"],
                    "relpath": c["relpath"],
                    "filename": c["filename"],
                    "source": c["source"],
                    "sourceLabel": c["sourceLabel"],
                    "size": c["size"],
                    "mtime": c["mtime"],
                } for c in group[1:]]

                # 是否已安装：按字体文件名或注册表值名（"家族名 (TrueType)"）匹配
                fn_l = main["filename"].lower()
                is_inst = (
                    main["source"] in ("system", "userfont")
                    or fn_l in installed
                    or any(
                        v.endswith(f"({k})") and v.split("(")[0].strip() == family.lower()
                        for v in installed for k in ("truetype", "opentype")
                    )
                )
                can_uninstall = any(c["source"] == "userfont" for c in group)
                item = {
                    "id": item_id,
                    "family": family,
                    "display": display,
                    "full_name": meta.get("full_name", ""),
                    "subfamily": sub,
                    "filename": main["filename"],
                    "path": main["path"],
                    "relpath": main["relpath"],
                    "source": main["source"],
                    "sourceLabel": main["sourceLabel"],
                    "format": meta.get("format", ""),
                    "size": main["size"],
                    "mtime": main["mtime"],
                    "glyphs": meta.get("glyphs", 0),
                    "version": meta.get("version", ""),
                    "copies": copies,
                    "exported": font_key(family, main["size"]) in history,
                    "installed": is_inst,
                    "canUninstall": can_uninstall,
                }
                items.append(item)
                items_by_id[item_id] = item

            items.sort(key=lambda i: (i["display"].lower(), i["filename"].lower()))
            self._rev = rev
            self._items = items
            self._items_by_id = items_by_id
            return {"rev": rev, "changed": True}

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "rev": self._rev,
                "fonts": self._items,
                "lastScan": self._last_scan,
                "dataDir": self.data_dir,
                "dataDirExists": os.path.isdir(self.data_dir),
            }

    def get_item(self, item_id: str) -> dict | None:
        with self.lock:
            return self._items_by_id.get(item_id)


# ───────────────────────── 导出 / 安装 / 卸载 ─────────────────────────

def export_fonts(scanner: FontScanner, ids: list[str], dest: str) -> dict:
    dest = os.path.abspath(os.path.expanduser(dest.strip()))
    os.makedirs(dest, exist_ok=True)
    files = []
    errors = []
    exported_keys = {}
    for i in ids:
        item = scanner.get_item(i)
        if not item:
            errors.append(f"未知字体: {i}")
            continue
        target = os.path.join(dest, item["filename"])
        try:
            if os.path.exists(target) and os.path.getsize(target) == item["size"]:
                files.append({"name": item["filename"], "dest": target, "skipped": True})
            else:
                if os.path.exists(target):
                    base, ext = os.path.splitext(item["filename"])
                    n = 2
                    while os.path.exists(target):
                        target = os.path.join(dest, f"{base} ({n}){ext}")
                        n += 1
                shutil.copy2(item["path"], target)
                files.append({"name": os.path.basename(target), "dest": target, "skipped": False})
            exported_keys[font_key(item["family"], item["size"])] = {"time": time.time(), "dest": dest}
        except Exception as e:
            errors.append(f"{item['family']}: {e}")
    if exported_keys:
        hist = load_history()
        hist.update(exported_keys)
        save_history(hist)
    return {"ok": not errors or bool(files), "files": files, "errors": errors, "dest": dest}


def install_fonts(scanner: FontScanner, ids: list[str]) -> dict:
    """安装字体到当前用户（无需管理员权限）。"""
    import winreg
    fonts_dir = user_fonts_dir()
    os.makedirs(fonts_dir, exist_ok=True)
    results = []
    for i in ids:
        item = scanner.get_item(i)
        if not item:
            results.append({"id": i, "ok": False, "msg": "未知字体"})
            continue
        try:
            target = os.path.join(fonts_dir, item["filename"])
            need_copy = not (os.path.exists(target) and os.path.getsize(target) == item["size"])
            if need_copy:
                shutil.copy2(item["path"], target)
            kind = "OpenType" if item["format"] == "OTF" else "TrueType"
            full = item.get("full_name") or item["family"]
            value_name = f"{full} ({kind})"
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts") as k:
                winreg.SetValueEx(k, value_name, 0, winreg.REG_SZ, target)
            added = ctypes.windll.gdi32.AddFontResourceW(target)
            results.append({"id": i, "ok": True, "name": item["display"], "msg": f"已安装 {'（新加载）' if added else '（已存在）'}"})
        except Exception as e:
            results.append({"id": i, "ok": False, "name": item.get("display", ""), "msg": str(e)})
    try:
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)
    except Exception:
        pass
    ok = sum(1 for r in results if r["ok"])
    return {"ok": ok > 0, "okCount": ok, "failCount": len(results) - ok, "results": results}


def uninstall_fonts(scanner: FontScanner, ids: list[str]) -> dict:
    """卸载当前用户安装的字体（仅限用户字体目录，系统字体不允许）。"""
    import winreg
    results = []
    fonts_dir = user_fonts_dir()
    for i in ids:
        item = scanner.get_item(i)
        if not item:
            results.append({"id": i, "ok": False, "msg": "未知字体"})
            continue
        # 只处理位于用户字体目录中的副本
        targets = []
        for c in [item] + item["copies"]:
            if c["source"] == "userfont" and _norm(os.path.dirname(c["path"])) == _norm(fonts_dir):
                targets.append(c["path"])
        if not targets:
            results.append({"id": i, "ok": False, "name": item["display"], "msg": "不是用户安装的字体，无法卸载"})
            continue
        try:
            removed_files = []
            for t in targets:
                try:
                    ctypes.windll.gdi32.RemoveFontResourceW(t)
                except Exception:
                    pass
                try:
                    os.remove(t)
                    removed_files.append(t)
                except PermissionError:
                    raise RuntimeError("字体正在被其他程序使用，请关闭相关软件后重试")
                except FileNotFoundError:
                    removed_files.append(t)
            # 删除注册表中的对应项
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts",
                                    0, winreg.KEY_READ | winreg.KEY_SET_VALUE) as k:
                    to_del = []
                    j = 0
                    while True:
                        try:
                            vn, vd, _ = winreg.EnumValue(k, j)
                        except OSError:
                            break
                        j += 1
                        vd = str(vd or "")
                        for t in targets:
                            if _norm(vd) == _norm(t) or _norm(os.path.basename(vd)) == _norm(os.path.basename(t)):
                                to_del.append(vn)
                    for vn in set(to_del):
                        try:
                            winreg.DeleteValue(k, vn)
                        except OSError:
                            pass
            except OSError:
                pass
            results.append({"id": i, "ok": True, "name": item["display"], "msg": "已卸载"})
        except Exception as e:
            results.append({"id": i, "ok": False, "name": item["display"], "msg": str(e)})
    try:
        ctypes.windll.user32.SendMessageTimeoutW(0xFFFF, 0x001D, 0, 0, 0x0002, 1000, None)
    except Exception:
        pass
    ok = sum(1 for r in results if r["ok"])
    return {"ok": ok > 0, "okCount": ok, "failCount": len(results) - ok, "results": results}


def reveal_path(path: str) -> bool:
    if not path:
        return False
    try:
        if os.path.isdir(path):
            subprocess.Popen(["explorer", path])
        elif os.path.exists(path):
            subprocess.Popen(["explorer", "/select,", path])
        else:
            return False
        return True
    except Exception:
        return False


# ───────────────────────── 应用状态 ─────────────────────────

class AppState:
    def __init__(self, data_dir_override: str | None = None):
        self.lock = threading.RLock()
        self.cfg = load_config()
        if data_dir_override:
            self.cfg["data_dir"] = data_dir_override
        self.data_dir, self.dir_source = resolve_data_dir(self.cfg)
        self.scanner = FontScanner(self.data_dir)
        self.scanner.scan()
        self.last_activity = time.time()
        self.had_client = False
        self.exit_on_idle = False
        log("剪映数据目录:", self.data_dir, f"({self.dir_source})", "目录存在:", os.path.isdir(self.data_dir))

    def touch(self):
        with self.lock:
            self.last_activity = time.time()
            self.had_client = True

    def set_data_dir(self, path: str) -> tuple[bool, str]:
        path = os.path.normpath(os.path.expandvars(path.strip().strip('"').strip("'")))
        if not _valid_data_dir(path):
            return False, "目录无效：路径下没有剪映的缓存或资源目录"
        with self.lock:
            self.cfg["data_dir"] = path
            save_config(self.cfg)
            self.scanner = FontScanner(path)
            self.scanner.scan()
            self.data_dir = path
            self.dir_source = "manual"
        log("手动切换剪映数据目录:", path)
        return True, path

    def discover(self) -> dict:
        cands = find_jianying_dirs()
        manual = str(self.cfg.get("data_dir") or "").strip()
        if manual and os.path.isdir(manual):
            key = os.path.normcase(os.path.normpath(manual))
            if not any(os.path.normcase(c["path"]) == key for c in cands):
                cands.insert(0, {"path": os.path.normpath(manual), "reason": "手动指定"})
        # 自动命中的排前面，并标记是否为当前使用
        cur_key = os.path.normcase(os.path.normpath(self.data_dir)) if self.data_dir else ""
        for c in cands:
            c["current"] = os.path.normcase(c["path"]) == cur_key
        return {
            "current": self.data_dir,
            "dirSource": self.dir_source,
            "candidates": cands,
            "fallback": default_fallback_dir(),
        }


# ───────────────────────── HTTP 服务 ─────────────────────────

class Handler(BaseHTTPRequestHandler):
    state: AppState = None  # type: ignore

    def log_message(self, fmt, *args):  # 静默访问日志
        pass

    # ── 响应工具 ──
    def _send_json(self, obj, status: int = 200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _send_file(self, path: str, ctype: str, cache: str = "no-store"):
        try:
            size = os.path.getsize(path)
            fh = open(path, "rb")
        except OSError:
            self._send_json({"ok": False, "error": "文件不存在"}, 404)
            return
        with fh:
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", cache)
            self.end_headers()
            shutil.copyfileobj(fh, self.wfile)

    def _read_json(self) -> dict:
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            n = 0
        raw = self.rfile.read(min(n, 5 * 1024 * 1024)) if n else b"{}"
        try:
            data = json.loads(raw.decode("utf-8") or "{}")
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    # ── GET ──
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)
        st = self.state
        if path != "/api/bye" and st:
            st.touch()

        if path in ("/", "/index.html"):
            self._send_file(os.path.join(STATIC_DIR, "index.html"), "text/html; charset=utf-8")
            return

        if path.startswith("/static/"):
            fn = os.path.basename(unquote(path[len("/static/"):]))
            fp = os.path.join(STATIC_DIR, fn)
            if fn and os.path.isfile(fp):
                ctype = mimetypes.guess_type(fn)[0] or "application/octet-stream"
                self._send_file(fp, ctype, cache="public, max-age=3600")
            else:
                self._send_json({"ok": False, "error": "not found"}, 404)
            return

        if path == "/api/ping":
            self._send_json({"app": APP_ID, "version": APP_VERSION, "title": APP_TITLE})
            return

        if path == "/api/update/check":
            force = (qs.get("force") or ["0"])[0] == "1"
            self._send_json(check_update(force))
            return

        if path == "/api/discover":
            self._send_json(st.discover())
            return

        if path == "/api/beauty":
            payload = beauty.api_state(BEAUTY_FILE)
            payload["defaultDest"] = str(st.cfg.get("export_dir") or "") or os.path.join(get_desktop_dir(), "剪映字体导出")
            try:
                payload["presetDirs"] = beauty.find_preset_dirs(st.data_dir)
            except Exception:
                payload["presetDirs"] = []
            self._send_json(payload)
            return

        if path == "/api/text":
            payload = textpreset.api_state(TEXT_FILE)
            payload["defaultDest"] = str(st.cfg.get("export_dir") or "") or os.path.join(get_desktop_dir(), "剪映字体导出")
            try:
                payload["textFiles"] = textpreset.find_text_preset_files(st.data_dir)
            except Exception:
                payload["textFiles"] = []
            self._send_json(payload)
            return

        if path == "/api/fonts":
            svr = self.server
            force = (qs.get("force") or ["0"])[0] == "1"
            # 自动刷新时做 1 秒节流，避免多标签页重复扫描；手动刷新/首次加载不节流
            st.scanner.scan(min_interval=0.0 if force else 1.0)
            snap = st.scanner.snapshot()
            old_rev = (qs.get("rev") or [""])[0]
            dest = str(st.cfg.get("export_dir") or "") or os.path.join(get_desktop_dir(), "剪映字体导出")
            payload = {
                "rev": snap["rev"],
                "lastScan": snap["lastScan"],
                "dataDir": snap["dataDir"],
                "dataDirExists": snap["dataDirExists"],
                "dirSource": st.dir_source,
                "defaultDest": dest,
            }
            if force or old_rev != snap["rev"]:
                payload["changed"] = True
                payload["fonts"] = snap["fonts"]
            else:
                payload["changed"] = False
            self._send_json(payload)
            return

        if path.startswith("/font/"):
            item_id = path[len("/font/"):]
            item = st.scanner.get_item(item_id)
            if not item:
                self._send_json({"ok": False, "error": "字体不存在"}, 404)
                return
            ext = os.path.splitext(item["filename"])[1].lower()
            ctype = {".otf": "font/otf", ".ttf": "font/ttf", ".ttc": "font/collection"}.get(ext, "application/octet-stream")
            self._send_file(item["path"], ctype, cache="public, max-age=3600")
            return

        self._send_json({"ok": False, "error": "not found"}, 404)

    def _handle_restore(self):
        import cgi
        st = self.state
        st.touch()
        ct = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in ct:
            self._send_json({"ok": False, "error": "请使用文件上传方式恢复"})
            return
        fs = cgi.FieldStorage(fp=self.rfile, headers=self.headers,
                              environ={"REQUEST_METHOD": "POST", "CONTENT_TYPE": ct,
                                       "CONTENT_LENGTH": self.headers.get("Content-Length", "0")})
        item = fs["file"] if "file" in fs else None
        if item is None or not getattr(item, "file", None):
            self._send_json({"ok": False, "error": "没有收到上传的文件"})
            return
        data = item.file.read()
        ctx = {
            "data_dir": st.data_dir,
            "beauty_file": BEAUTY_FILE,
            "text_file": TEXT_FILE,
            "export_dest": str(st.cfg.get("export_dir") or "") or os.path.join(get_desktop_dir(), "剪映字体导出"),
        }
        res = backup.restore_from_bytes(data, item.filename or "", ctx)
        self._send_json(res)

    # ── POST ──
    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        st = self.state
        if path == "/api/restore":
            try:
                self._handle_restore()
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return
        body = self._read_json()

        if path == "/api/bye":
            with st.lock:
                st.last_activity = 0
            self._send_json({"ok": True})
            return

        if st:
            st.touch()

        if path == "/api/update/apply":
            url = str(body.get("url") or "").strip()
            self._send_json(apply_update(url))
            return

        if path == "/api/backup":
            kind = str(body.get("kind") or "").strip().lower()
            dest = str(body.get("dest") or "").strip() or os.path.join(get_desktop_dir(), "剪映字体导出")
            res = backup.create_backup(kind, dest, st.scanner, BEAUTY_FILE, TEXT_FILE)
            self._send_json(res)
            return

        if path == "/api/config":
            ok, msg = st.set_data_dir(str(body.get("data_dir") or ""))
            self._send_json({"ok": ok, "path": msg, "error": "" if ok else msg})
            return

        if path == "/api/export":
            ids = [str(x) for x in (body.get("ids") or [])]
            dest = str(body.get("dest") or "").strip() or os.path.join(get_desktop_dir(), "剪映字体导出")
            if not ids:
                self._send_json({"ok": False, "error": "未选择字体"})
                return
            try:
                res = export_fonts(st.scanner, ids, dest)
            except Exception as e:
                res = {"ok": False, "error": str(e), "files": [], "errors": [str(e)]}
            self._send_json(res)
            return

        if path == "/api/install":
            ids = [str(x) for x in (body.get("ids") or [])]
            if not ids:
                self._send_json({"ok": False, "error": "未选择字体"})
                return
            self._send_json(install_fonts(st.scanner, ids))
            return

        if path == "/api/uninstall":
            ids = [str(x) for x in (body.get("ids") or [])]
            if not ids:
                self._send_json({"ok": False, "error": "未选择字体"})
                return
            self._send_json(uninstall_fonts(st.scanner, ids))
            return

        if path == "/api/beauty/save":
            try:
                saved = beauty.save_preset(BEAUTY_FILE, body.get("preset") or {})
                sync = None
                if body.get("sync", True):
                    # 旧版无参数的草稿占位不同步到剪映
                    is_placeholder = saved.get("source") == "draft" and not (saved.get("params") or {})
                    if not is_placeholder:
                        sync = beauty.sync_preset_to_jianying(saved, st.data_dir)
                        if sync.get("ok"):
                            updated = beauty.update_record(BEAUTY_FILE, saved["id"], {
                                "srcKey": sync["srcKey"],
                                "name": sync.get("name", saved.get("name")),
                            })
                            if updated:
                                saved = updated
                self._send_json({"ok": True, "preset": saved, "presets": beauty.load_presets(BEAUTY_FILE), "sync": sync})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/beauty/delete":
            ids = [str(x) for x in (body.get("ids") or [])]
            sync = bool(body.get("sync", True))
            errors = []
            if sync:
                idset = set(ids)
                for rec in beauty.load_presets(BEAUTY_FILE):
                    if rec.get("id") in idset:
                        r = beauty.delete_jianying_preset(rec)
                        if not r.get("ok"):
                            errors.append(r.get("error") or "删除剪映预设失败")
            n = beauty.delete_presets(BEAUTY_FILE, ids)
            self._send_json({"ok": True, "deleted": n, "errors": errors, "presets": beauty.load_presets(BEAUTY_FILE)})
            return

        if path == "/api/beauty/import":
            try:
                res = beauty.import_presets(st.data_dir, BEAUTY_FILE)
                if res.get("found", 0) > 0:
                    res["presets"] = beauty.load_presets(BEAUTY_FILE)
                    self._send_json(res)
                else:
                    # 没找到剪映美颜预设目录时，退回读取明文草稿（旧版草稿）
                    d = beauty.import_drafts(st.data_dir, BEAUTY_FILE)
                    d["presets"] = beauty.load_presets(BEAUTY_FILE)
                    d["mode"] = "drafts"
                    d["dirs"] = res.get("dirs", [])
                    self._send_json(d)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/beauty/export":
            ids = [str(x) for x in (body.get("ids") or [])]
            fmt = str(body.get("format") or "both")
            dest = str(body.get("dest") or "").strip() or os.path.join(get_desktop_dir(), "剪映字体导出")
            try:
                self._send_json(beauty.export_presets(BEAUTY_FILE, ids or None, fmt, dest))
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/text/save":
            try:
                saved = textpreset.save_preset(TEXT_FILE, body.get("preset") or {})
                self._send_json({"ok": True, "preset": saved, "presets": textpreset.load_presets(TEXT_FILE)})
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/text/delete":
            ids = [str(x) for x in (body.get("ids") or [])]
            n = textpreset.delete_presets(TEXT_FILE, ids)
            self._send_json({"ok": True, "deleted": n, "presets": textpreset.load_presets(TEXT_FILE)})
            return

        if path == "/api/text/import":
            try:
                res = textpreset.import_jianying(st.data_dir, TEXT_FILE)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/text/import_json":
            try:
                payload = body.get("payload")
                if payload is None and isinstance(body.get("content"), str):
                    try:
                        payload = json.loads(body["content"])
                    except Exception as e:
                        self._send_json({"ok": False, "error": "JSON 解析失败：" + str(e)})
                        return
                if payload is None:
                    payload = body
                res = textpreset.import_json(TEXT_FILE, payload)
                self._send_json(res)
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/text/export":
            ids = [str(x) for x in (body.get("ids") or [])]
            dest = str(body.get("dest") or "").strip() or os.path.join(get_desktop_dir(), "剪映字体导出")
            try:
                self._send_json(textpreset.export_presets(TEXT_FILE, ids or None, dest))
            except Exception as e:
                self._send_json({"ok": False, "error": str(e)})
            return

        if path == "/api/reveal":
            item_id = str(body.get("id") or "")
            dest = str(body.get("dest") or "")
            target = ""
            if item_id:
                item = st.scanner.get_item(item_id)
                target = item["path"] if item else ""
            elif dest:
                target = os.path.abspath(os.path.expanduser(dest))
            ok = reveal_path(target)
            self._send_json({"ok": ok, "target": target})
            return

        self._send_json({"ok": False, "error": "not found"}, 404)


def get_desktop_dir() -> str:
    """读取真实桌面目录（兼容用户目录重定向）。"""
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
        ) as k:
            val, _ = winreg.QueryValueEx(k, "Desktop")
            val = os.path.expandvars(str(val))
            if os.path.isdir(val):
                return val
    except Exception:
        pass
    d = os.path.join(os.path.expanduser("~"), "Desktop")
    if os.path.isdir(d):
        return d
    return os.path.join(os.environ.get("USERPROFILE") or os.path.expanduser("~"), "Downloads")


# ───────────────────────── 窗口与运行控制 ─────────────────────────

def detect_existing(port: int) -> int | None:
    """检查目标端口上是否已经运行着本程序。"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/ping", timeout=1.0) as r:
            data = json.loads(r.read().decode("utf-8"))
            if data.get("app") == APP_ID:
                return port
    except Exception:
        pass
    return None


def find_browser() -> str | None:
    """找一个支持 --app 模式的 Chromium 浏览器（Edge 优先）。"""
    candidates = []
    for env_key in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(env_key)
        if base:
            candidates += [
                os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe"),
                os.path.join(base, "Google", "Chrome", "Application", "chrome.exe"),
            ]
    try:
        import winreg
        for exe in ("msedge.exe", "chrome.exe"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                    rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}") as k:
                    p = str(winreg.QueryValueEx(k, "")[0]).strip('"')
                    if os.path.isfile(p):
                        candidates.append(p)
            except OSError:
                pass
    except Exception:
        pass
    seen = set()
    for c in candidates:
        k = c.lower()
        if k in seen:
            continue
        seen.add(k)
        if os.path.isfile(c):
            return c
    return None


def launch_app_window(url: str) -> bool:
    """以独立应用窗口（无地址栏）打开；无 Chromium 浏览器时回退到默认浏览器。"""
    exe = find_browser()
    if exe:
        try:
            os.makedirs(PROFILE_DIR, exist_ok=True)
            args = [
                exe,
                f"--app={url}",
                f"--user-data-dir={PROFILE_DIR}",
                "--window-size=1440,940",
                "--no-first-run",
                "--no-default-browser-check",
                "--disable-features=Translate",
            ]
            subprocess.Popen(args, close_fds=True)
            return True
        except Exception as e:
            log("窗口模式启动失败:", e)
    try:
        webbrowser.open(url)
        return True
    except Exception:
        return False


def start_watchdog(state: AppState):
    """无心跳（窗口已关闭）后自动退出进程。"""
    while True:
        time.sleep(3)
        with state.lock:
            had = state.had_client
            la = state.last_activity
        now = time.time()
        if not had:
            # 启动后长时间没人打开页面，自动退出免得挂后台
            if now - state.__dict__.get("_start_ts", now) > 180:
                log("启动后无窗口连接，自动退出")
                os._exit(0)
            continue
        if la == 0 or now - la > 120:
            log("窗口已关闭，自动退出")
            os._exit(0)


def main():
    # 无控制台（--windowed 打包）时把标准输出吞掉，避免 print 报错
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        try:
            sys.stderr = open(LOG_FILE, "a", encoding="utf-8")
        except Exception:
            sys.stderr = open(os.devnull, "w", encoding="utf-8")

    ap = argparse.ArgumentParser(description=APP_TITLE)
    ap.add_argument("--data", default=None, help="手动指定剪映用户数据目录（User Data）")
    ap.add_argument("--port", type=int, default=8765, help="监听端口，默认 8765")
    ap.add_argument("--no-browser", action="store_true", help="启动后不打开窗口")
    ap.add_argument("--window", action="store_true", help="以独立应用窗口打开（打包版默认开启）")
    ap.add_argument("--no-window", action="store_true", help="使用系统默认浏览器打开")
    ap.add_argument("--exit-on-idle", action="store_true", help="窗口关闭后自动退出（打包版默认开启）")
    ap.add_argument("--no-exit-on-idle", action="store_true", help="窗口关闭后保持后台运行")
    args = ap.parse_args()

    window_mode = (FROZEN or args.window) and not args.no_window and not args.no_browser
    exit_on_idle = (FROZEN or args.exit_on_idle) and not args.no_exit_on_idle

    try:
        # 单实例：已有实例在跑就直接打开窗口指向它
        existing = detect_existing(args.port)
        if existing:
            url = f"http://127.0.0.1:{existing}/"
            log("发现已运行的实例:", url)
            if not args.no_browser:
                if window_mode:
                    launch_app_window(url)
                else:
                    webbrowser.open(url)
            return

        state = AppState(data_dir_override=args.data)
        state.exit_on_idle = exit_on_idle
        state._start_ts = time.time()
        Handler.state = state

        port = args.port
        server = None
        for _ in range(50):
            try:
                server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
                break
            except OSError:
                port += 1
        if server is None:
            log("找不到可用端口，启动失败")
            return

        url = f"http://127.0.0.1:{port}/"
        log(f"{APP_TITLE} v{APP_VERSION} 已启动: {url}")

        if exit_on_idle:
            threading.Thread(target=start_watchdog, args=(state,), daemon=True).start()

        if not args.no_browser:
            if window_mode:
                threading.Timer(0.3, lambda: launch_app_window(url)).start()
            else:
                threading.Timer(0.5, lambda: webbrowser.open(url)).start()

        server.serve_forever()
    except SystemExit:
        raise
    except Exception as e:
        log("启动异常:", repr(e))
        raise


if __name__ == "__main__":
    main()
