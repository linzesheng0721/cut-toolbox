# -*- coding: utf-8 -*-
"""剪映工具箱 · 花字/字幕预设模块

- 管理「账号名 + 字幕样式 + 花字样式」预设（新增/编辑/删除）
- 从剪映「文本预设」目录 (JianyingPro Presets\\Text_V2\\*.textpreset) 导入
- 导出 / 导入 JSON 预设文件
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid

import beauty as _beauty


def _new_id() -> str:
    return "t_" + uuid.uuid4().hex[:12]


_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")


def _hex(v, default="#ffffff") -> str:
    s = str(v or "").strip()
    if s and not s.startswith("#"):
        s = "#" + s
    return s.lower() if _HEX_RE.match(s) else default


def _num(v, lo, hi, default=0.0) -> float:
    try:
        x = float(v)
    except Exception:
        return default
    if x != x:  # NaN
        return default
    return max(lo, min(hi, x))


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "on")
    return bool(v)


# ───────────────────────── 数据模型 ─────────────────────────

def default_style() -> dict:
    return {
        "font": "", "fontSize": 15,
        "bold": False, "italic": False, "underline": False,
        "colorMode": "solid", "color": "#ffffff",
        "gradientStart": "#ffffff", "gradientEnd": "#ff6a00", "gradientAngle": 90,
        "posX": 0.0, "posY": 0.0,
        "strokeEnabled": False, "strokeColor": "#000000", "strokeWidth": 0,
        "shadowEnabled": False, "shadowColor": "#000000", "shadowAlpha": 0.5,
        "shadowDistance": 0, "shadowAngle": 0, "shadowDiffuse": 0,
        "glowEnabled": False, "glowColor": "#ffffff", "glowStrength": 0, "glowRange": 0,
        "glowHorDeg": 0, "glowVerDeg": 0,
    }


def default_preset() -> dict:
    fl = default_style()
    fl["backupFont"] = ""
    return {
        "id": _new_id(),
        "account": "",
        "name": "",
        "kind": "subtitle",   # subtitle（字幕样式） | flower（花字样式）
        "subtitle": default_style(),
        "flower": fl,
        "flowerResId": "",
        "note": "",
        "source": "manual",
        "srcKey": "",
        "updated": time.time(),
    }


def _clean_style(raw) -> dict:
    s = default_style()
    if not isinstance(raw, dict):
        return s
    s["font"] = str(raw.get("font") or "").strip()[:120]
    s["fontSize"] = _num(raw.get("fontSize"), 1, 200, 15)
    s["bold"] = _bool(raw.get("bold"))
    s["italic"] = _bool(raw.get("italic"))
    s["underline"] = _bool(raw.get("underline"))
    mode = str(raw.get("colorMode") or "solid").lower()
    s["colorMode"] = mode if mode in ("solid", "gradient") else "solid"
    s["color"] = _hex(raw.get("color"), "#ffffff")
    s["gradientStart"] = _hex(raw.get("gradientStart"), "#ffffff")
    s["gradientEnd"] = _hex(raw.get("gradientEnd"), "#ff6a00")
    s["gradientAngle"] = _num(raw.get("gradientAngle"), 0, 360, 90)
    s["posX"] = _num(raw.get("posX"), -2, 2, 0.0)
    s["posY"] = _num(raw.get("posY"), -2, 2, 0.0)
    s["strokeEnabled"] = _bool(raw.get("strokeEnabled"))
    s["strokeColor"] = _hex(raw.get("strokeColor"), "#000000")
    s["strokeWidth"] = _num(raw.get("strokeWidth"), 0, 100, 0)
    s["shadowEnabled"] = _bool(raw.get("shadowEnabled"))
    s["shadowColor"] = _hex(raw.get("shadowColor"), "#000000")
    s["shadowAlpha"] = _num(raw.get("shadowAlpha"), 0, 1, 0.5)
    s["shadowDistance"] = _num(raw.get("shadowDistance"), 0, 200, 0)
    s["shadowAngle"] = _num(raw.get("shadowAngle"), 0, 360, 0)
    s["shadowDiffuse"] = _num(raw.get("shadowDiffuse"), 0, 200, 0)
    s["glowEnabled"] = _bool(raw.get("glowEnabled"))
    s["glowColor"] = _hex(raw.get("glowColor"), "#ffffff")
    s["glowStrength"] = _num(raw.get("glowStrength"), 0, 100, 0)
    s["glowRange"] = _num(raw.get("glowRange"), 0, 100, 0)
    s["glowHorDeg"] = _num(raw.get("glowHorDeg"), -180, 180, 0)
    s["glowVerDeg"] = _num(raw.get("glowVerDeg"), -180, 180, 0)
    return s


def _clean_preset(raw: dict, existing: dict | None = None) -> dict:
    p = dict(existing or {})
    p.setdefault("id", _new_id())
    p["account"] = str(raw.get("account", p.get("account", "")) or "").strip()[:60]
    p["name"] = str(raw.get("name", p.get("name", "")) or "").strip()[:80]
    kind = str(raw.get("kind", p.get("kind", "subtitle")) or "subtitle").lower()
    p["kind"] = kind if kind in ("subtitle", "flower") else "subtitle"
    if "subtitle" in raw:
        sub = raw.get("subtitle") or {}
    else:
        sub = p.get("subtitle") or {}
    if "flower" in raw:
        fl = raw.get("flower") or {}
    else:
        fl = p.get("flower") or {}
    p["subtitle"] = _clean_style(sub)
    flc = _clean_style(fl)
    flc["backupFont"] = str(fl.get("backupFont", (p.get("flower") or {}).get("backupFont", "")) or "").strip()[:120]
    p["flower"] = flc
    p["flowerResId"] = str(raw.get("flowerResId", p.get("flowerResId", "")) or "").strip()[:80]
    p["note"] = str(raw.get("note", p.get("note", "")) or "").strip()[:2000]
    p.setdefault("source", "manual")
    p.setdefault("srcKey", "")
    p["updated"] = time.time()
    return p


def load_presets(path: str) -> list[dict]:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        presets = data.get("presets") if isinstance(data, dict) else data
        if isinstance(presets, list):
            return [p for p in presets if isinstance(p, dict)]
    except Exception:
        pass
    return []


def save_presets(path: str, presets: list[dict]) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"presets": presets}, f, ensure_ascii=False, indent=1)
    os.replace(tmp, path)


def save_preset(path: str, raw: dict) -> dict:
    presets = load_presets(path)
    pid = str(raw.get("id") or "").strip()
    existing = next((p for p in presets if p.get("id") == pid), None) if pid else None
    cleaned = _clean_preset(raw, existing)
    if existing is not None:
        existing.update(cleaned)
    else:
        presets.append(cleaned)
    save_presets(path, presets)
    return cleaned


def delete_presets(path: str, ids: list[str]) -> int:
    idset = set(ids)
    presets = load_presets(path)
    kept = [p for p in presets if p.get("id") not in idset]
    n = len(presets) - len(kept)
    if n:
        save_presets(path, kept)
    return n


# ───────────────────────── 剪映文本预设导入 ─────────────────────────

def _rgb_triplet_to_hex(c) -> str:
    if isinstance(c, str):
        return _hex(c, "")
    if isinstance(c, (list, tuple)) and len(c) >= 3:
        try:
            vals = []
            for x in c[:3]:
                fx = float(x)
                if fx > 1.0:
                    fx = fx / 255.0
                vals.append(int(round(max(0.0, min(1.0, fx)) * 255)))
            return "#%02x%02x%02x" % tuple(vals)
        except Exception:
            return ""
    return ""


def _parse_fill(fill_color) -> dict:
    """解析剪映 style.fill_color 字符串 -> {colorMode, color, gradientStart, gradientEnd, gradientAngle}。"""
    out = {"colorMode": "solid", "color": "#ffffff",
           "gradientStart": "#ffffff", "gradientEnd": "#ff6a00", "gradientAngle": 90}
    try:
        j = json.loads(fill_color) if isinstance(fill_color, str) else (fill_color or {})
    except Exception:
        return out
    if not isinstance(j, dict):
        return out
    rt = str(j.get("render_type") or "").lower()
    solid = j.get("solid")
    if rt == "solid" or (solid and rt != "gradient"):
        if isinstance(solid, dict):
            h = _rgb_triplet_to_hex(solid.get("color"))
            if h:
                out["color"] = h
        return out
    if rt == "gradient":
        out["colorMode"] = "gradient"
        g = j.get("gradient") or {}
        if isinstance(g, dict):
            colors = g.get("colors") or g.get("color") or []
            hs = []
            if isinstance(colors, list):
                for c in colors:
                    if isinstance(c, dict):
                        h = _rgb_triplet_to_hex(c.get("color"))
                    else:
                        h = _rgb_triplet_to_hex(c)
                    if h:
                        hs.append(h)
            if len(hs) >= 2:
                out["gradientStart"] = hs[0]
                out["gradientEnd"] = hs[-1]
            elif len(hs) == 1:
                out["gradientStart"] = hs[0]
            try:
                if g.get("angle") is not None:
                    out["gradientAngle"] = float(g.get("angle"))
            except Exception:
                pass
        return out
    return out


def _jianying_style_to_ours(style: dict) -> dict:
    """剪映 .textpreset 的 style 对象 -> 工具箱样式 dict。"""
    s = default_style()
    if not isinstance(style, dict):
        return s
    s["font"] = str(style.get("font_name") or "").strip()[:120]
    s["fontSize"] = _num(style.get("font_size"), 1, 200, 15)
    s["bold"] = _bool(style.get("has_bold_width"))
    try:
        s["italic"] = float(style.get("italic_degree") or 0) > 0
    except Exception:
        s["italic"] = False
    s["underline"] = _bool(style.get("has_underline"))
    s.update(_parse_fill(style.get("fill_color")))
    s["posX"] = _num(style.get("transform_x"), -2, 2, 0.0)
    s["posY"] = _num(style.get("transform_y"), -2, 2, 0.0)
    s["strokeEnabled"] = _bool(style.get("border_item_checked"))
    if not s["strokeColor"]:
        s["strokeColor"] = "#000000"
    h = _hex(style.get("border_color"), "")
    if h:
        s["strokeColor"] = h
    s["strokeWidth"] = _num(style.get("border_width"), 0, 100, 0)
    s["shadowEnabled"] = _bool(style.get("shadow_checked"))
    h = _hex(style.get("shadow_color"), "")
    if h:
        s["shadowColor"] = h
    s["shadowAlpha"] = _num(style.get("shadow_alpha"), 0, 1, 0.5)
    s["shadowDistance"] = _num(style.get("shadow_distance"), 0, 200, 0)
    s["shadowAngle"] = _num(style.get("shadow_angle"), 0, 360, 0)
    s["shadowDiffuse"] = _num(style.get("shadow_diffuse"), 0, 200, 0)
    s["glowEnabled"] = _bool(style.get("light_checked"))
    h = _hex(style.get("light_color"), "")
    if h:
        s["glowColor"] = h
    s["glowStrength"] = _num(style.get("light_strength"), 0, 100, 0)
    s["glowRange"] = _num(style.get("light_range"), 0, 100, 0)
    s["glowHorDeg"] = _num(style.get("light_hor_degree"), -180, 180, 0)
    s["glowVerDeg"] = _num(style.get("light_ver_degree"), -180, 180, 0)
    return s


def find_text_preset_files(data_dir: str) -> list[str]:
    files = []
    for root in _beauty.find_preset_dirs(data_dir):
        for sub in ("Text_V2", "Text"):
            td = os.path.join(root, sub)
            if not os.path.isdir(td):
                continue
            try:
                for f in sorted(os.listdir(td)):
                    if f.lower().endswith(".textpreset"):
                        files.append(os.path.join(td, f))
            except OSError:
                pass
    return files


def scan_jianying_text_presets(data_dir: str) -> list[dict]:
    out = []
    seen = set()
    for fp in find_text_preset_files(data_dir):
        try:
            with open(fp, "r", encoding="utf-8", errors="ignore") as f:
                doc = json.load(f)
        except Exception:
            continue
        if not isinstance(doc, dict):
            continue
        name = str(doc.get("name") or os.path.splitext(os.path.basename(fp))[0]).strip()
        key = "textpreset:" + os.path.normcase(os.path.normpath(fp))
        if key in seen:
            continue
        seen.add(key)
        style = _jianying_style_to_ours(doc.get("style") or {})
        flower_res = str(doc.get("flowerResId") or (doc.get("style") or {}).get("flowerResId") or "").strip()
        fl = dict(style)
        fl["backupFont"] = ""
        # 额外字体（resources 里 panel=fonts 的第二个字体视为备用字体）
        fonts = []
        for r in (doc.get("resources") or []):
            if isinstance(r, dict) and str(r.get("panel") or "").lower() == "fonts":
                fn = os.path.splitext(os.path.basename(str(r.get("file_path") or "")))[0]
                if fn:
                    fonts.append(fn)
        if len(fonts) >= 2:
            fl["backupFont"] = fonts[1]
        kind = "flower" if flower_res else "subtitle"
        out.append({
            "id": _new_id(),
            "account": "",
            "name": name,
            "kind": kind,
            "subtitle": style,
            "flower": fl,
            "flowerResId": flower_res,
            "note": ("示例文字：" + str(doc.get("content") or "")) if doc.get("content") else "",
            "source": "jianying",
            "srcKey": key,
            "updated": time.time(),
        })
    return out


def import_jianying(data_dir: str, presets_path: str) -> dict:
    found = scan_jianying_text_presets(data_dir)
    existing = load_presets(presets_path)
    by_src = {p.get("srcKey"): p for p in existing if p.get("srcKey")}
    imported = updated = 0
    for it in found:
        rec = by_src.get(it["srcKey"])
        if rec is None:
            for p in existing:
                if p.get("source") == "jianying" and (p.get("name") or "").lower() == it["name"].lower():
                    rec = p
                    break
        if rec is not None:
            rec["srcKey"] = it["srcKey"]
            rec["name"] = it["name"]
            rec["subtitle"] = it["subtitle"]
            rec["flower"] = it["flower"]
            rec["flowerResId"] = it["flowerResId"]
            rec["updated"] = time.time()
            updated += 1
        else:
            existing.append(it)
            by_src[it["srcKey"]] = it
            imported += 1
    if imported or updated:
        save_presets(presets_path, existing)
    return {"ok": True, "found": len(found), "imported": imported, "updated": updated,
            "presets": existing, "files": find_text_preset_files(data_dir)}


# ───────────────────────── 导出 / 导入 JSON ─────────────────────────

def export_presets(presets_path: str, ids: list[str] | None, dest: str) -> dict:
    presets = load_presets(presets_path)
    if ids:
        idset = set(ids)
        presets = [p for p in presets if p.get("id") in idset]
    if not presets:
        return {"ok": False, "error": "没有可导出的预设"}
    presets = sorted(presets, key=lambda p: ((p.get("account") or "").lower(), (p.get("name") or "").lower()))
    dest = os.path.abspath(os.path.expanduser(dest.strip()))
    os.makedirs(dest, exist_ok=True)
    ts = time.strftime("%Y%m%d-%H%M%S")
    fp = os.path.join(dest, f"剪映花字预设_{ts}.json")
    payload = {
        "app": "jianying-toolbox",
        "type": "text_presets",
        "version": 1,
        "exportedAt": time.strftime("%Y-%m-%d %H:%M:%S"),
        "presets": presets,
    }
    with open(fp, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)
    return {"ok": True, "file": fp, "name": os.path.basename(fp), "count": len(presets), "dest": dest}


def import_json(presets_path: str, payload) -> dict:
    """导入工具箱导出的 JSON 预设文件内容（list 或 {presets:[...]}）。"""
    items = None
    if isinstance(payload, dict):
        items = payload.get("presets")
    elif isinstance(payload, list):
        items = payload
    if not isinstance(items, list):
        return {"ok": False, "error": "JSON 格式不正确：缺少 presets 列表"}
    existing = load_presets(presets_path)
    by_id = {p.get("id"): p for p in existing if p.get("id")}
    imported = updated = 0
    for raw in items:
        if not isinstance(raw, dict):
            continue
        raw = dict(raw)
        raw.pop("id", None)
        base = _clean_preset(raw)
        # 按 账号名+预设名 匹配已有记录
        rec = None
        for p in existing:
            if (p.get("account") or "") == base["account"] and (p.get("name") or "") == base["name"] and base["name"]:
                rec = p
                break
        if rec is not None:
            rec.update({k: base[k] for k in ("subtitle", "flower", "kind", "flowerResId", "note", "updated")})
            updated += 1
        else:
            existing.append(base)
            imported += 1
    if imported or updated:
        save_presets(presets_path, existing)
    return {"ok": True, "imported": imported, "updated": updated, "presets": existing}


def api_state(presets_path: str) -> dict:
    return {"presets": load_presets(presets_path)}
