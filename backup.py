# -*- coding: utf-8 -*-
"""Cut工具箱 · 一键备份 / 一键恢复

备份文件统一为 zip（也可以是单独导出的 JSON）：
  manifest.json          -> {"app":"Cut工具箱","type":"beauty|text|fonts|all", ...}
  beauty_presets.json    -> 美颜预设（工具箱数据）
  text_presets.json      -> 花字预设（工具箱数据）
  fonts_manifest.json    -> 字体清单
  fonts/*.ttf|otf|ttc    -> 剪映来源的字体文件

恢复时根据文件内容自动识别类型（zip 看 manifest / 包含的文件；JSON 看结构）。
"""
from __future__ import annotations

import io
import json
import os
import time
import zipfile

import beauty
import textpreset

BACKUP_NAMES = {
    "beauty": "Cut工具箱_美颜预设备份",
    "text": "Cut工具箱_花字预设备份",
    "fonts": "Cut工具箱_字体备份",
    "all": "Cut工具箱_全部备份",
}
KIND_LABEL = {"beauty": "美颜预设", "text": "花字预设", "fonts": "字体", "all": "全部"}


def _ts() -> str:
    return time.strftime("%Y%m%d-%H%M%S")


# ───────────────────────── 备份 ─────────────────────────

def _jianying_font_items(scanner) -> list[dict]:
    out = []
    for f in scanner.snapshot().get("fonts", []):
        if f.get("source") in ("effect", "aitemplate", "builtin"):
            out.append(f)
    return out


def create_backup(kind: str, dest: str, scanner=None, beauty_file: str = "", text_file: str = "") -> dict:
    """创建备份 zip 到 dest 指定的目录。kind: beauty / text / fonts / all"""
    if kind not in BACKUP_NAMES:
        return {"ok": False, "error": "未知的备份类型"}
    dest = os.path.abspath(os.path.expanduser((dest or "").strip()))
    os.makedirs(dest, exist_ok=True)
    name = f"{BACKUP_NAMES[kind]}_{_ts()}.zip"
    path = os.path.join(dest, name)
    tmp = path + ".part"
    manifest = {"app": "Cut工具箱", "type": kind, "version": 1,
                "createdAt": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED) as zf:
            if kind in ("beauty", "all") and beauty_file:
                presets = beauty.load_presets(beauty_file)
                zf.writestr("beauty_presets.json", json.dumps({"presets": presets}, ensure_ascii=False))
                manifest["beautyCount"] = len(presets)
            if kind in ("text", "all") and text_file:
                presets = textpreset.load_presets(text_file)
                zf.writestr("text_presets.json", json.dumps({"presets": presets}, ensure_ascii=False))
                manifest["textCount"] = len(presets)
            if kind in ("fonts", "all") and scanner is not None:
                items = _jianying_font_items(scanner)
                used = set()
                font_meta = []
                for f in items:
                    fn = f.get("filename") or os.path.basename(f.get("path", ""))
                    if not fn:
                        continue
                    arc = "fonts/" + fn
                    if arc in used:
                        base, ext = os.path.splitext(fn)
                        n = 2
                        while f"fonts/{base} ({n}){ext}" in used:
                            n += 1
                        arc = f"fonts/{base} ({n}){ext}"
                    try:
                        zf.write(f["path"], arc)
                    except Exception:
                        continue
                    used.add(arc)
                    font_meta.append({"file": arc, "family": f.get("family") or "", "filename": fn,
                                      "source": f.get("source") or "", "size": f.get("size") or 0})
                manifest["fontCount"] = len(font_meta)
                zf.writestr("fonts_manifest.json", json.dumps({"fonts": font_meta}, ensure_ascii=False))
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))
        os.replace(tmp, path)
    except Exception as e:
        try:
            if os.path.exists(tmp):
                os.remove(tmp)
        except OSError:
            pass
        return {"ok": False, "error": str(e)}
    return {"ok": True, "type": kind, "kindLabel": KIND_LABEL[kind], "file": path, "name": name,
            "dest": dest, "counts": {k: v for k, v in manifest.items() if k.endswith("Count")}}


# ───────────────────────── 恢复 ─────────────────────────

def _merge_beauty(raw_presets: list, ctx: dict) -> dict:
    store = ctx["beauty_file"]
    existing = beauty.load_presets(store)
    by_id = {p.get("id"): p for p in existing if p.get("id")}
    by_key = {((p.get("person") or "").lower(), (p.get("name") or "").lower()): p for p in existing}
    added = updated = 0
    restored = []
    for raw in raw_presets:
        if not isinstance(raw, dict):
            continue
        p = dict(raw)
        rec = by_id.get(p.get("id")) if p.get("id") else None
        if rec is None:
            rec = by_key.get(((p.get("person") or "").lower(), (p.get("name") or "").lower()))
        if rec is not None:
            for k in ("person", "name", "overall", "overallIntensity", "params", "note", "source"):
                if k in p:
                    rec[k] = p[k]
            rec["updated"] = time.time()
            updated += 1
        else:
            p.pop("id", None)
            p["updated"] = time.time()
            existing.append(p)
            rec = p
            added += 1
        restored.append(rec)
    if added or updated:
        beauty.save_presets(store, existing)
    # 尽力写回剪映 BeautyFace（有剪映预设目录时）
    synced = 0
    if ctx.get("data_dir"):
        changed = False
        for rec in restored:
            try:
                s = beauty.sync_preset_to_jianying(rec, ctx["data_dir"])
                if s.get("ok"):
                    rec["srcKey"] = s["srcKey"]
                    rec["name"] = s.get("name", rec.get("name"))
                    changed = True
                    synced += 1
            except Exception:
                pass
        if changed:
            beauty.save_presets(store, existing)
    return {"added": added, "updated": updated, "synced": synced}


def _merge_text(raw_presets: list, ctx: dict) -> dict:
    store = ctx["text_file"]
    existing = textpreset.load_presets(store)
    by_id = {p.get("id"): p for p in existing if p.get("id")}
    by_key = {((p.get("account") or "").lower(), (p.get("name") or "").lower()): p for p in existing}
    added = updated = 0
    for raw in raw_presets:
        if not isinstance(raw, dict):
            continue
        p = dict(raw)
        rec = by_id.get(p.get("id")) if p.get("id") else None
        if rec is None:
            rec = by_key.get(((p.get("account") or "").lower(), (p.get("name") or "").lower()))
        if rec is not None:
            for k in ("account", "name", "kind", "subtitle", "flower", "flowerResId", "note", "source", "srcKey"):
                if k in p:
                    rec[k] = p[k]
            rec["updated"] = time.time()
            updated += 1
        else:
            p.pop("id", None)
            p = textpreset._clean_preset(p)
            existing.append(p)
            added += 1
    if added or updated:
        textpreset.save_presets(store, existing)
    return {"added": added, "updated": updated}


def _restore_fonts_zip(zf: zipfile.ZipFile, names: list, ctx: dict) -> dict:
    base = os.path.join(ctx.get("export_dest") or ".", f"Cut工具箱_字体恢复_{_ts()}")
    os.makedirs(base, exist_ok=True)
    n = 0
    used = set()
    for nm in names:
        if not nm.startswith("fonts/") or nm.endswith("/"):
            continue
        fn = os.path.basename(nm)
        if not fn:
            continue
        target = os.path.join(base, fn)
        if target.lower() in used:
            stem, ext = os.path.splitext(fn)
            i = 2
            while os.path.join(base, f"{stem} ({i}){ext}").lower() in used:
                i += 1
            target = os.path.join(base, f"{stem} ({i}){ext}")
        used.add(target.lower())
        try:
            with zf.open(nm) as src, open(target, "wb") as dst:
                while True:
                    chunk = src.read(1024 * 1024)
                    if not chunk:
                        break
                    dst.write(chunk)
            n += 1
        except Exception:
            continue
    return {"fonts": n, "folder": base}


def restore_from_bytes(data: bytes, filename: str, ctx: dict) -> dict:
    """根据上传的文件内容自动识别 花字预设 / 美颜预设 / 字体（或全部备份）并恢复。"""
    if not data:
        return {"ok": False, "error": "文件内容为空"}
    bio = io.BytesIO(data)

    # 1) zip 备份包
    if zipfile.is_zipfile(bio):
        try:
            with zipfile.ZipFile(bio) as zf:
                names = zf.namelist()
                manifest = {}
                if "manifest.json" in names:
                    try:
                        manifest = json.loads(zf.read("manifest.json"))
                    except Exception:
                        manifest = {}
                kind = str(manifest.get("type") or "")
                has_b = "beauty_presets.json" in names
                has_t = "text_presets.json" in names
                has_f = any(n.startswith("fonts/") for n in names)
                if not kind:
                    if has_b and has_t:
                        kind = "all"
                    elif has_b:
                        kind = "beauty"
                    elif has_t:
                        kind = "text"
                    elif has_f:
                        kind = "fonts"
                if kind not in ("beauty", "text", "fonts", "all"):
                    return {"ok": False, "error": "无法识别的备份文件（缺少类型标识）"}
                summary = {}
                if kind in ("beauty", "all") and has_b:
                    try:
                        raw = json.loads(zf.read("beauty_presets.json"))
                        presets = raw.get("presets") if isinstance(raw, dict) else raw
                        if isinstance(presets, list):
                            summary["beauty"] = _merge_beauty(presets, ctx)
                    except Exception as e:
                        summary["beauty"] = {"error": str(e)}
                if kind in ("text", "all") and has_t:
                    try:
                        raw = json.loads(zf.read("text_presets.json"))
                        presets = raw.get("presets") if isinstance(raw, dict) else raw
                        if isinstance(presets, list):
                            summary["text"] = _merge_text(presets, ctx)
                    except Exception as e:
                        summary["text"] = {"error": str(e)}
                if kind in ("fonts", "all") and has_f:
                    try:
                        summary["fonts"] = _restore_fonts_zip(zf, names, ctx)
                    except Exception as e:
                        summary["fonts"] = {"error": str(e)}
                return {"ok": True, "type": kind, "kindLabel": KIND_LABEL.get(kind, kind),
                        "summary": summary, "filename": filename}
        except zipfile.BadZipFile:
            return {"ok": False, "error": "压缩包已损坏"}

    # 2) 普通 JSON 文件（例如之前导出的花字预设 JSON）
    try:
        obj = json.loads(data.decode("utf-8-sig", errors="ignore"))
    except Exception:
        return {"ok": False, "error": "无法识别的文件：既不是备份 zip，也不是 JSON"}
    presets = None
    if isinstance(obj, dict):
        if obj.get("type") == "text_presets" or isinstance(obj.get("presets"), list):
            presets = obj.get("presets")
    elif isinstance(obj, list):
        presets = obj
    if isinstance(presets, list) and presets:
        sample = presets[0] if isinstance(presets[0], dict) else {}
        if "subtitle" in sample or "flower" in sample:
            return {"ok": True, "type": "text", "kindLabel": KIND_LABEL["text"],
                    "summary": {"text": _merge_text(presets, ctx)}, "filename": filename}
        if "params" in sample or "person" in sample or "overall" in sample:
            return {"ok": True, "type": "beauty", "kindLabel": KIND_LABEL["beauty"],
                    "summary": {"beauty": _merge_beauty(presets, ctx)}, "filename": filename}
    return {"ok": False, "error": "无法识别的文件（不是花字预设、美颜预设或字体备份）"}
