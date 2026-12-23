"""
PortableHub - 跨电脑软件信息 JSON 合并与 AI 批量多语言翻译引擎
功能:
1. 自动识别并解析另一台电脑导出的 apps_db.json / catalog.json / 自定义软件信息 JSON
2. 智能指纹匹配（Key / EXE / 规范化名称），仅合并可迁移软件资料，绝不覆盖本机路径/扫描状态/Token
3. 合并前自动备份到 data/backups/，支持仅新增 / 补充缺失 / 导入优先三种策略
4. 自动检测缺少英文 (en) 或日文 (ja) 的条目，按批次生成 AI 批量翻译 Prompt
5. 容错解析 AI 批量翻译回复的 JSON 并一键写回 config/catalog.json 与 data/apps_db.json
"""
import json
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .ai_helper import _extract_lang_block, _parse_features, _parse_tags, _try_parse_json
from .catalog_data import (
    CATALOG_PATH,
    USER_CATALOG_PATH,
    get_catalog,
    get_system_catalog,
    get_user_catalog,
    save_user_catalog,
)
from .scanner import DATA_DIR, DB_PATH, load_saved_db, normalize_token, save_db

BACKUPS_DIR = DATA_DIR / "backups"

PORTABLE_STR_FIELDS = (
    "name",
    "subtitle",
    "category",
    "homepage",
    "repo_url",
    "github_repo",
    "update_source",
    "update_url",
    "update_regex",
    "license",
    "tech_stack",
    "accent",
    "summary",
    "description",
    "use_cases",
)

PLACEHOLDER_SUBTITLES = {
    "",
    "便携免安装应用程序",
    "便携命令行工具",
}


def _is_placeholder_text(val: str) -> bool:
    s = (val or "").strip()
    if not s or s in PLACEHOLDER_SUBTITLES:
        return True
    if re.match(r"^位于\s*`?[^`]+`?\s*的(绿色免安装便携应用程序|便携命令行)", s):
        return True
    return False


def _has_rich_info(entry: Dict[str, Any]) -> bool:
    sub = entry.get("subtitle") or ""
    summ = entry.get("summary") or ""
    desc = entry.get("description") or ""
    return (
        (not _is_placeholder_text(sub))
        or (not _is_placeholder_text(summ))
        or (not _is_placeholder_text(desc))
        or bool(entry.get("homepage"))
        or bool(entry.get("github_repo"))
        or bool(entry.get("features"))
    )


def _normalize_incoming_entry(raw_key: str, raw: Dict[str, Any]) -> Dict[str, Any]:
    """Extract only safe, machine-independent software profile fields from an incoming record."""
    out: Dict[str, Any] = {}
    for k in PORTABLE_STR_FIELDS:
        v = raw.get(k)
        if v is not None and str(v).strip():
            out[k] = str(v).strip()

    # Handle exe vs exe_rel
    exe_val = raw.get("exe") or raw.get("exe_rel") or ""
    if str(exe_val).strip():
        out["exe"] = str(exe_val).strip()

    # Tags & features
    tags = _parse_tags(raw.get("tags"))
    if tags:
        out["tags"] = tags
    feats = _parse_features(raw.get("features"))
    if feats:
        out["features"] = feats

    # Remote screenshots (never copy local /static/screenshots/... paths from another PC)
    raw_shots = raw.get("screenshots") or raw.get("remote_screenshots") or []
    if isinstance(raw_shots, list):
        shots = [str(u).strip() for u in raw_shots if str(u).strip().startswith(("http://", "https://"))]
        if shots:
            out["screenshots"] = shots[:5]

    # Optional personal notes (only applied to local apps_db if non-empty)
    if raw.get("notes") and str(raw["notes"]).strip():
        out["_notes"] = str(raw["notes"]).strip()

    # Optional existing i18n block (in case incoming file already has partial or full i18n)
    i18n_clean: Dict[str, Dict[str, Any]] = {}
    if isinstance(raw.get("i18n"), dict):
        for lg in ("zh", "en", "ja"):
            blk = _extract_lang_block(raw["i18n"].get(lg))
            if blk:
                i18n_clean[lg] = blk

    # Build zh block from top-level fields if missing in i18n
    top_zh = _extract_lang_block(out)
    if top_zh and "zh" not in i18n_clean:
        i18n_clean["zh"] = top_zh
    if i18n_clean:
        out["i18n"] = i18n_clean

    if not out.get("name"):
        out["name"] = raw_key.split("::")[-1]
    return out


def parse_incoming_json(raw_text: str) -> Tuple[str, Dict[str, Dict[str, Any]]]:
    """
    Parse uploaded/pasted JSON from another PC.
    Supports:
      - apps_db.json format: {"apps": {"folder": {...}}, "settings": {...}}
      - catalog.json format: {"folder": {"name": ..., "subtitle": ...}}
    Returns: (detected_format, {key: normalized_entry})
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("JSON 内容为空")
    try:
        data = json.loads(raw_text.lstrip("\ufeff"))
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON 语法解析失败: {e}") from e

    if not isinstance(data, dict):
        raise ValueError("JSON 顶层必须是对象（dict），应为 apps_db.json 或 catalog.json")

    if isinstance(data.get("apps"), dict):
        fmt = "apps_db"
        raw_map = data["apps"]
    else:
        fmt = "catalog"
        raw_map = data

    entries: Dict[str, Dict[str, Any]] = {}
    for k, v in raw_map.items():
        if not isinstance(k, str) or not k.strip() or not isinstance(v, dict):
            continue
        # Skip non-app metadata keys if someone pasted a weird wrapper
        if not any(fk in v for fk in ("name", "subtitle", "summary", "description", "exe", "exe_rel", "homepage", "folder")):
            continue
        entries[k.strip()] = _normalize_incoming_entry(k.strip(), v)

    if not entries:
        raise ValueError("未在该 JSON 中找到有效的软件条目（请确认选择的是 apps_db.json 或 catalog.json）")
    return fmt, entries


def _build_lookup_index(mapping: Dict[str, Dict[str, Any]]) -> Dict[str, Dict[str, str]]:
    by_lower: Dict[str, str] = {}
    by_exe: Dict[str, str] = {}
    by_name: Dict[str, str] = {}
    for k, v in mapping.items():
        by_lower[k.lower()] = k
        exe = v.get("exe") or v.get("exe_rel") or ""
        if exe:
            nt = normalize_token(Path(exe).stem)
            if nt and nt not in by_exe:
                by_exe[nt] = k
        nm = normalize_token(v.get("name", ""))
        if nm and nm not in by_name:
            by_name[nm] = k
    return {"lower": by_lower, "exe": by_exe, "name": by_name}


def _find_matching_key(
    inc_key: str,
    inc_entry: Dict[str, Any],
    target_map: Dict[str, Dict[str, Any]],
    index: Dict[str, Dict[str, str]],
) -> Optional[str]:
    if inc_key in target_map:
        return inc_key
    low = inc_key.lower()
    if low in index["lower"]:
        return index["lower"][low]
    exe = inc_entry.get("exe") or ""
    if exe:
        nt_exe = normalize_token(Path(exe).stem)
        if nt_exe and nt_exe in index["exe"]:
            return index["exe"][nt_exe]
    nt_name = normalize_token(inc_entry.get("name", ""))
    if nt_name and nt_name in index["name"]:
        return index["name"][nt_name]
    return None


def _compute_field_changes(
    existing: Dict[str, Any],
    incoming: Dict[str, Any],
    mode: str,
) -> Dict[str, Any]:
    """Compute which portable metadata fields will be written to `existing` under `mode`."""
    changes: Dict[str, Any] = {}
    if mode == "new_only":
        return changes

    for k in PORTABLE_STR_FIELDS:
        inc_val = incoming.get(k)
        if not inc_val:
            continue
        cur_val = existing.get(k, "")
        if mode == "prefer_incoming":
            if not _is_placeholder_text(inc_val) and inc_val != cur_val:
                changes[k] = inc_val
        else:  # fill_missing
            if _is_placeholder_text(cur_val) and not _is_placeholder_text(inc_val):
                changes[k] = inc_val

    # exe (catalog)
    if incoming.get("exe") and not existing.get("exe") and not existing.get("exe_rel"):
        changes["exe"] = incoming["exe"]

    # tags & features
    for lk in ("tags", "features"):
        inc_list = incoming.get(lk) or []
        cur_list = existing.get(lk) or []
        if not inc_list:
            continue
        if mode == "prefer_incoming":
            if inc_list != cur_list:
                changes[lk] = inc_list
        else:
            if not cur_list or (lk == "tags" and cur_list == ["便携版"]):
                changes[lk] = inc_list

    # remote screenshots
    inc_shots = incoming.get("screenshots") or []
    cur_shots = existing.get("screenshots") if "screenshots" in existing else existing.get("remote_screenshots") or []
    if inc_shots and not cur_shots:
        changes["screenshots"] = inc_shots

    # Merge i18n carefully: never delete existing en/ja when incoming is single-language!
    inc_i18n = incoming.get("i18n") or {}
    cur_i18n = existing.get("i18n") if isinstance(existing.get("i18n"), dict) else {}
    merged_i18n: Dict[str, Dict[str, Any]] = {lg: dict(blk) for lg, blk in cur_i18n.items() if isinstance(blk, dict)}
    i18n_changed = False
    for lg in ("zh", "en", "ja"):
        inc_blk = inc_i18n.get(lg)
        if not isinstance(inc_blk, dict) or not inc_blk:
            continue
        cur_blk = merged_i18n.get(lg, {})
        new_blk = dict(cur_blk)
        for fk, fv in inc_blk.items():
            if not fv:
                continue
            cur_fv = cur_blk.get(fk)
            if mode == "prefer_incoming":
                if isinstance(fv, str) and _is_placeholder_text(fv):
                    continue
                if fv != cur_fv:
                    new_blk[fk] = fv
                    i18n_changed = True
            else:  # fill_missing
                is_empty = (not cur_fv) or (isinstance(cur_fv, str) and _is_placeholder_text(cur_fv))
                if is_empty and not (isinstance(fv, str) and _is_placeholder_text(fv)):
                    new_blk[fk] = fv
                    i18n_changed = True
        if new_blk:
            merged_i18n[lg] = new_blk

    if i18n_changed:
        changes["i18n"] = merged_i18n

    return changes


def _entry_missing_langs(entry: Dict[str, Any]) -> List[str]:
    i18n = entry.get("i18n") if isinstance(entry.get("i18n"), dict) else {}
    missing: List[str] = []
    for lg in ("en", "ja"):
        blk = i18n.get(lg) if isinstance(i18n.get(lg), dict) else {}
        if not (blk.get("subtitle") and blk.get("summary") and blk.get("description")):
            missing.append(lg)
    return missing


def preview_merge(raw_text: str, mode: str = "fill_missing") -> Dict[str, Any]:
    """Dry-run analysis of merging an incoming JSON file into catalog.json & apps_db.json."""
    if mode not in ("fill_missing", "prefer_incoming", "new_only"):
        mode = "fill_missing"

    fmt, incoming = parse_incoming_json(raw_text)
    cat = get_catalog()
    db = load_saved_db()
    db_apps = db.get("apps", {})

    cat_idx = _build_lookup_index(cat)
    db_idx = _build_lookup_index(db_apps)

    items: List[Dict[str, Any]] = []
    counts = {"new": 0, "update": 0, "unchanged": 0, "local_sync": 0, "needs_translation": 0}

    for inc_key in sorted(incoming.keys(), key=lambda s: s.lower()):
        inc = incoming[inc_key]
        cat_match = _find_matching_key(inc_key, inc, cat, cat_idx)
        db_match = _find_matching_key(inc_key, inc, db_apps, db_idx)

        missing_langs = _entry_missing_langs(inc)
        if cat_match is None:
            status = "new"
            changed_fields = [k for k in inc.keys() if not k.startswith("_")]
            counts["new"] += 1
            needs_tr = bool(missing_langs)
        else:
            changes = _compute_field_changes(cat[cat_match], inc, mode)
            changed_fields = sorted(changes.keys())
            if changes:
                status = "update"
                counts["update"] += 1
            else:
                status = "unchanged"
                counts["unchanged"] += 1
            # Check whether merged result would still lack en/ja
            sim = {**cat[cat_match], **changes}
            missing_langs = _entry_missing_langs(sim)
            needs_tr = bool(missing_langs)

        local_changes = _compute_field_changes(db_apps[db_match], inc, mode) if db_match else {}
        if local_changes:
            counts["local_sync"] += 1
        if needs_tr and status in ("new", "update"):
            counts["needs_translation"] += 1

        items.append(
            {
                "incoming_key": inc_key,
                "target_key": cat_match or inc_key,
                "local_db_key": db_match or "",
                "name": inc.get("name", inc_key),
                "subtitle": inc.get("subtitle", ""),
                "category": inc.get("category", "system"),
                "status": status,  # new | update | unchanged
                "changed_fields": changed_fields,
                "local_will_update": bool(local_changes),
                "missing_langs": missing_langs,
                "has_rich_info": _has_rich_info(inc),
            }
        )

    return {
        "detected_format": fmt,
        "mode": mode,
        "total_incoming": len(incoming),
        "counts": counts,
        "items": items,
    }


def _backup_file(path: Path, tag: str) -> Optional[Path]:
    if not path.is_file():
        return None
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    ts = time.strftime("%Y%m%d_%H%M%S")
    dst = BACKUPS_DIR / f"{path.stem}_{tag}_{ts}{path.suffix}"
    dst.write_bytes(path.read_bytes())
    return dst


def _build_new_catalog_record(inc_key: str, inc: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "name": inc.get("name", inc_key),
        "subtitle": inc.get("subtitle", ""),
        "category": inc.get("category", "system"),
        "tags": inc.get("tags", []),
        "exe": inc.get("exe", ""),
        "homepage": inc.get("homepage", ""),
        "repo_url": inc.get("repo_url", ""),
        "github_repo": inc.get("github_repo", ""),
        "update_source": inc.get("update_source", "github_release" if inc.get("github_repo") else "none"),
        "update_url": inc.get("update_url", ""),
        "update_regex": inc.get("update_regex", ""),
        "license": inc.get("license", "Unknown"),
        "tech_stack": inc.get("tech_stack", "Windows Portable"),
        "accent": inc.get("accent", "#00f0ff"),
        "summary": inc.get("summary", ""),
        "description": inc.get("description", ""),
        "features": inc.get("features", []),
        "use_cases": inc.get("use_cases", ""),
        "screenshots": inc.get("screenshots", []),
        "i18n": inc.get("i18n", {}),
    }


def apply_merge(
    raw_text: str,
    mode: str = "fill_missing",
    selected_keys: Optional[List[str]] = None,
    merge_to_catalog: bool = True,
    sync_to_local_db: bool = True,
    target_catalog: str = "user",
) -> Dict[str, Any]:
    """Execute the JSON merge with automatic backups and return detailed stats + untranslated keys.

    target_catalog:
      - "user" (default): write to gitignored data/user_catalog.json (keeps Git clean!)
      - "system": write directly to Git-tracked config/catalog.json
    """
    if mode not in ("fill_missing", "prefer_incoming", "new_only"):
        mode = "fill_missing"
    if target_catalog not in ("user", "system"):
        target_catalog = "user"

    fmt, incoming = parse_incoming_json(raw_text)
    allowed = set(selected_keys) if selected_keys is not None else set(incoming.keys())

    # Effective view for matching/diffing; target file is either user_catalog.json or system catalog.json
    effective_cat = get_catalog()
    target_path = USER_CATALOG_PATH if target_catalog == "user" else CATALOG_PATH
    target_cat: Dict[str, Dict[str, Any]] = (
        json.loads(target_path.read_text(encoding="utf-8")) if target_path.is_file() else {}
    )
    db = load_saved_db()
    db_apps: Dict[str, Dict[str, Any]] = db.get("apps", {})

    eff_idx = _build_lookup_index(effective_cat)
    target_idx = _build_lookup_index(target_cat)
    db_idx = _build_lookup_index(db_apps)

    added_keys: List[str] = []
    updated_cat_keys: List[str] = []
    updated_db_keys: List[str] = []
    needs_translation_keys: List[str] = []

    if merge_to_catalog:
        _backup_file(target_path, "before_merge")
    if sync_to_local_db:
        _backup_file(DB_PATH, "before_merge")

    for inc_key, inc in incoming.items():
        if inc_key not in allowed:
            continue

        eff_match = _find_matching_key(inc_key, inc, effective_cat, eff_idx)
        target_match = _find_matching_key(inc_key, inc, target_cat, target_idx)
        target_key = target_match or eff_match or inc_key

        if merge_to_catalog:
            if eff_match is None and target_match is None:
                new_rec = _build_new_catalog_record(inc_key, inc)
                target_cat[target_key] = new_rec
                added_keys.append(target_key)
                if _entry_missing_langs(new_rec):
                    needs_translation_keys.append(target_key)
            else:
                base_entry = target_cat[target_match] if target_match is not None else effective_cat[eff_match]
                changes = _compute_field_changes(base_entry, inc, mode)
                if changes:
                    if target_match is not None:
                        target_cat[target_match].update(changes)
                    else:
                        # Store merged user override cleanly in user_catalog.json
                        merged_rec = dict(base_entry)
                        merged_rec.update(changes)
                        target_cat[target_key] = merged_rec
                    updated_cat_keys.append(target_key)
                final_entry = target_cat.get(target_key) or base_entry
                if _entry_missing_langs(final_entry) and target_key not in needs_translation_keys:
                    needs_translation_keys.append(target_key)

        if sync_to_local_db:
            db_match = _find_matching_key(inc_key, inc, db_apps, db_idx)
            if db_match:
                rec = db_apps[db_match]
                changes = _compute_field_changes(rec, inc, mode)
                if changes:
                    # Map catalog's `screenshots` -> db's `remote_screenshots`, skip `exe` overwrite
                    if "screenshots" in changes:
                        rec["remote_screenshots"] = changes.pop("screenshots")
                    changes.pop("exe", None)
                    rec.update(changes)
                    if inc.get("_notes") and not rec.get("notes"):
                        rec["notes"] = inc["_notes"]
                    updated_db_keys.append(db_match)
                if _entry_missing_langs(rec) and db_match not in needs_translation_keys:
                    needs_translation_keys.append(db_match)

    if merge_to_catalog and (added_keys or updated_cat_keys):
        if target_catalog == "user":
            save_user_catalog(target_cat)
        else:
            cat_sorted = {k: target_cat[k] for k in sorted(target_cat.keys(), key=lambda s: s.lower())}
            CATALOG_PATH.write_text(json.dumps(cat_sorted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if sync_to_local_db and updated_db_keys:
        save_db(db)

    return {
        "detected_format": fmt,
        "target_catalog": target_catalog,
        "added_to_catalog": added_keys,
        "updated_in_catalog": updated_cat_keys,
        "updated_in_local_db": updated_db_keys,
        "needs_translation_keys": sorted(set(needs_translation_keys)),
    }


def preview_user_to_system_merge(mode: str = "prefer_incoming") -> Dict[str, Any]:
    """Compare gitignored data/user_catalog.json against Git-tracked config/catalog.json."""
    if mode not in ("fill_missing", "prefer_incoming", "new_only"):
        mode = "prefer_incoming"

    user_raw = get_user_catalog()
    sys_cat = get_system_catalog()
    sys_idx = _build_lookup_index(sys_cat)

    items: List[Dict[str, Any]] = []
    counts = {"new": 0, "update": 0, "unchanged": 0, "needs_translation": 0}

    for ukey in sorted(user_raw.keys(), key=lambda s: s.lower()):
        raw_entry = user_raw[ukey]
        if not isinstance(raw_entry, dict):
            continue
        inc = _normalize_incoming_entry(ukey, raw_entry)
        sys_match = _find_matching_key(ukey, inc, sys_cat, sys_idx)

        missing_langs = _entry_missing_langs(inc)
        if sys_match is None:
            status = "new"
            changed_fields = [k for k in inc.keys() if not k.startswith("_")]
            counts["new"] += 1
            needs_tr = bool(missing_langs)
        else:
            changes = _compute_field_changes(sys_cat[sys_match], inc, mode)
            changed_fields = sorted(changes.keys())
            if changes:
                status = "update"
                counts["update"] += 1
            else:
                status = "unchanged"
                counts["unchanged"] += 1
            sim = {**sys_cat[sys_match], **changes}
            missing_langs = _entry_missing_langs(sim)
            needs_tr = bool(missing_langs)

        if needs_tr and status in ("new", "update"):
            counts["needs_translation"] += 1

        items.append(
            {
                "incoming_key": ukey,
                "target_key": sys_match or ukey,
                "name": inc.get("name", ukey),
                "subtitle": inc.get("subtitle", ""),
                "category": inc.get("category", "system"),
                "status": status,
                "changed_fields": changed_fields,
                "missing_langs": missing_langs,
            }
        )

    return {
        "mode": mode,
        "user_path": "data/user_catalog.json",
        "system_path": "config/catalog.json",
        "total_user": len(items),
        "counts": counts,
        "items": items,
    }


def apply_user_to_system_merge(
    mode: str = "prefer_incoming",
    selected_keys: Optional[List[str]] = None,
    clear_merged: bool = True,
) -> Dict[str, Any]:
    """Promote selected user-added/edited entries from data/user_catalog.json into Git-tracked config/catalog.json."""
    if mode not in ("fill_missing", "prefer_incoming", "new_only"):
        mode = "prefer_incoming"

    user_cat: Dict[str, Dict[str, Any]] = (
        json.loads(USER_CATALOG_PATH.read_text(encoding="utf-8")) if USER_CATALOG_PATH.is_file() else {}
    )
    if not user_cat:
        return {
            "added_to_system": [],
            "updated_in_system": [],
            "removed_from_user": [],
            "remaining_user_count": 0,
            "needs_translation_keys": [],
        }

    allowed = set(selected_keys) if selected_keys is not None else set(user_cat.keys())
    sys_cat: Dict[str, Dict[str, Any]] = (
        json.loads(CATALOG_PATH.read_text(encoding="utf-8")) if CATALOG_PATH.is_file() else {}
    )
    sys_idx = _build_lookup_index(sys_cat)

    _backup_file(CATALOG_PATH, "before_promote")
    _backup_file(USER_CATALOG_PATH, "before_promote")

    added_to_system: List[str] = []
    updated_in_system: List[str] = []
    removed_from_user: List[str] = []
    needs_translation_keys: List[str] = []

    for ukey in list(user_cat.keys()):
        if ukey not in allowed:
            continue
        raw_entry = user_cat[ukey]
        if not isinstance(raw_entry, dict):
            continue
        inc = _normalize_incoming_entry(ukey, raw_entry)
        sys_match = _find_matching_key(ukey, inc, sys_cat, sys_idx)

        promoted = False
        if sys_match is None:
            new_rec = _build_new_catalog_record(ukey, inc)
            sys_cat[ukey] = new_rec
            added_to_system.append(ukey)
            promoted = True
            if _entry_missing_langs(new_rec):
                needs_translation_keys.append(ukey)
        else:
            changes = _compute_field_changes(sys_cat[sys_match], inc, mode)
            if changes:
                sys_cat[sys_match].update(changes)
                updated_in_system.append(sys_match)
                promoted = True
            else:
                # Already identical to system catalog -> safe to clean up if clear_merged
                promoted = True
            if _entry_missing_langs(sys_cat[sys_match]) and sys_match not in needs_translation_keys:
                needs_translation_keys.append(sys_match)

        if clear_merged and promoted:
            user_cat.pop(ukey, None)
            removed_from_user.append(ukey)

    if added_to_system or updated_in_system:
        sys_sorted = {k: sys_cat[k] for k in sorted(sys_cat.keys(), key=lambda s: s.lower())}
        CATALOG_PATH.write_text(json.dumps(sys_sorted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if removed_from_user:
        save_user_catalog(user_cat)

    return {
        "added_to_system": added_to_system,
        "updated_in_system": updated_in_system,
        "removed_from_user": removed_from_user,
        "remaining_user_count": len(user_cat),
        "needs_translation_keys": sorted(set(needs_translation_keys)),
    }


def list_missing_translations() -> List[Dict[str, Any]]:
    """Scan catalog.json and local apps_db.json for any entry missing English (en) or Japanese (ja)."""
    cat = get_catalog()
    db = load_saved_db()
    db_apps = db.get("apps", {})

    combined: Dict[str, Dict[str, Any]] = {}
    for k, v in cat.items():
        combined[k] = {"source": "catalog", "entry": v}
    for k, v in db_apps.items():
        if k == "bin::imagemagick":
            continue
        if k not in combined:
            combined[k] = {"source": "local_db", "entry": v}
        else:
            # Prefer whichever has richer info
            if _has_rich_info(v) and not _has_rich_info(combined[k]["entry"]):
                combined[k] = {"source": "both", "entry": v}

    out: List[Dict[str, Any]] = []
    for k in sorted(combined.keys(), key=lambda s: s.lower()):
        entry = combined[k]["entry"]
        missing = _entry_missing_langs(entry)
        if not missing:
            continue
        out.append(
            {
                "key": k,
                "name": entry.get("name", k),
                "subtitle": entry.get("subtitle", ""),
                "source": combined[k]["source"],
                "missing_langs": missing,
                "has_zh_content": _has_rich_info(entry),
            }
        )
    return out


def build_batch_translation_prompt(
    keys: Optional[List[str]] = None,
    batch_index: int = 0,
    batch_size: int = 10,
    lang: str = "zh",
) -> Dict[str, Any]:
    """
    Build a copy-paste-ready batch prompt asking any Web AI (ChatGPT/Gemini/Claude/DeepSeek)
    to translate all untranslated entries into natural English (en) and Japanese (ja) JSON.
    """
    missing_list = list_missing_translations()
    if keys:
        wanted = set(keys)
        target_items = [m for m in missing_list if m["key"] in wanted]
    else:
        target_items = missing_list

    cat = get_catalog()
    db_apps = load_saved_db().get("apps", {})

    total_items = len(target_items)
    if batch_size <= 0:
        batch_size = max(1, total_items)
    total_batches = max(1, (total_items + batch_size - 1) // batch_size)
    batch_index = max(0, min(batch_index, total_batches - 1))

    slice_items = target_items[batch_index * batch_size : (batch_index + 1) * batch_size]
    payload_obj: Dict[str, Any] = {}
    for item in slice_items:
        k = item["key"]
        src = cat.get(k) or db_apps.get(k) or {}
        zh_blk = (src.get("i18n") or {}).get("zh") or {}
        payload_obj[k] = {
            "name": src.get("name", k),
            "subtitle": zh_blk.get("subtitle") or src.get("subtitle", ""),
            "summary": zh_blk.get("summary") or src.get("summary", ""),
            "description": zh_blk.get("description") or src.get("description", ""),
            "features": zh_blk.get("features") or src.get("features", []),
            "use_cases": zh_blk.get("use_cases") or src.get("use_cases", ""),
            "tags": zh_blk.get("tags") or src.get("tags", []),
        }

    src_json = json.dumps(payload_obj, ensure_ascii=False, indent=2)

    intro_map = {
        "en": (
            f"Please translate the following {len(payload_obj)} Windows portable software profiles into natural, "
            "idiomatic **English (`en`)** and **Japanese (`ja`)**.\n"
            "Return strictly valid UTF-8 JSON inside a ```json ... ``` code block (no comments, no trailing commas)."
        ),
        "ja": (
            f"以下の {len(payload_obj)} 件の Windows ポータブルソフト情報を、自然で正確な**英語 (`en`)** と **日本語 (`ja`)** に翻訳してください。\n"
            "コメントや末尾カンマを含まない厳密な JSON を ```json ... ``` コードブロックで出力してください。"
        ),
        "zh": (
            f"请将下方这 {len(payload_obj)} 款 Windows 便携软件的中文资料，精准、地道地翻译成**英文 (`en`)** 和**日文 (`ja`)**。\n"
            "请严格按照输出格式，将合法 JSON 放到 ```json ... ``` 代码块中返回（不要写注释或尾随逗号）。"
        ),
    }
    intro = intro_map.get(lang, intro_map["zh"])

    prompt = f"""{intro}

【Rules / 翻译要求】
1. Keep EVERY top-level app key EXACTLY as provided (do NOT rename, merge, or omit any key).
2. For each key, return an object containing `"en"` and `"ja"` (if a Chinese entry is clearly an empty placeholder like "便携免安装应用程序", you may also include an improved `"zh"` object).
3. Inside each language object (`"en"`, `"ja"`), include ALL 6 fields:
   - `subtitle`: Crisp one-line tagline
   - `summary`: Concise overview for card display
   - `description`: Full introduction (preserve `\\n\\n` paragraph breaks)
   - `features`: Array of strings (matching the original feature count)
   - `use_cases`: One sentence describing typical use cases
   - `tags`: Array of concise localized tags
4. Keep technical proper nouns, file formats, protocols, and tool names accurate (e.g. NTFS, Vulkan, GitHub, Qt6, Rust, SSH, FLAC).

【Output JSON Format / 输出格式示例】
```json
{{
  "<exact_app_key>": {{
    "en": {{
      "subtitle": "...",
      "summary": "...",
      "description": "...",
      "features": ["..."],
      "use_cases": "...",
      "tags": ["..."]
    }},
    "ja": {{
      "subtitle": "...",
      "summary": "...",
      "description": "...",
      "features": ["..."],
      "use_cases": "...",
      "tags": ["..."]
    }}
  }}
}}
```

【Source Software Data / 待翻译软件列表 (Batch {batch_index + 1}/{total_batches})】
```json
{src_json}
```"""

    return {
        "prompt": prompt,
        "total_missing": total_items,
        "batch_index": batch_index,
        "batch_size": batch_size,
        "total_batches": total_batches,
        "batch_keys": list(payload_obj.keys()),
    }


def import_batch_translations(
    raw_text: str,
    preview_only: bool = False,
    target_catalog: str = "user",
) -> Dict[str, Any]:
    """
    Parse AI's batch translation JSON reply and write `en` / `ja` (and optional `zh`)
    into target catalog (default: gitignored data/user_catalog.json) and matching entries in data/apps_db.json.
    """
    if target_catalog not in ("user", "system"):
        target_catalog = "user"
    data = _try_parse_json(raw_text)
    # Unwrap optional outer wrapper like {"translations": {...}} or {"apps": {...}}
    if len(data) == 1:
        only_val = next(iter(data.values()))
        if isinstance(only_val, dict) and all(isinstance(v, dict) for v in only_val.values()):
            if not any(k in ("en", "ja", "zh") for k in only_val.keys()):
                data = only_val

    eff_cat = get_catalog()
    target_path = USER_CATALOG_PATH if target_catalog == "user" else CATALOG_PATH
    target_cat: Dict[str, Dict[str, Any]] = (
        json.loads(target_path.read_text(encoding="utf-8")) if target_path.is_file() else {}
    )
    db = load_saved_db()
    db_apps: Dict[str, Dict[str, Any]] = db.get("apps", {})

    eff_lower = {k.lower(): k for k in eff_cat.keys()}
    target_lower = {k.lower(): k for k in target_cat.keys()}
    db_lower = {k.lower(): k for k in db_apps.keys()}

    parsed_entries: List[Dict[str, Any]] = []
    warnings: List[str] = []
    updated_cat: List[str] = []
    updated_db: List[str] = []

    if not preview_only:
        _backup_file(target_path, "before_i18n")
        _backup_file(DB_PATH, "before_i18n")

    for raw_k, raw_v in data.items():
        if not isinstance(raw_v, dict):
            continue
        # Allow nested {"i18n": {"en": ..., "ja": ...}} OR direct {"en": ..., "ja": ...}
        src_map = raw_v.get("i18n") if isinstance(raw_v.get("i18n"), dict) else raw_v
        lang_blocks: Dict[str, Dict[str, Any]] = {}
        for lg in ("zh", "en", "ja"):
            blk = _extract_lang_block(src_map.get(lg))
            if blk:
                lang_blocks[lg] = blk

        if not lang_blocks:
            warnings.append(f"条目 `{raw_k}` 未包含合法的 en / ja 翻译字段，已跳过")
            continue

        cat_k = raw_k if raw_k in eff_cat else eff_lower.get(raw_k.lower())
        tgt_k = raw_k if raw_k in target_cat else target_lower.get(raw_k.lower())
        db_k = raw_k if raw_k in db_apps else db_lower.get(raw_k.lower())
        if not cat_k and not tgt_k and not db_k:
            warnings.append(f"未在本机 catalog 或数据库中找到 `{raw_k}`，已跳过")
            continue

        write_k = tgt_k or cat_k or db_k
        parsed_entries.append(
            {
                "key": write_k,
                "langs": sorted(lang_blocks.keys()),
                "en_subtitle": (lang_blocks.get("en") or {}).get("subtitle", ""),
                "ja_subtitle": (lang_blocks.get("ja") or {}).get("subtitle", ""),
            }
        )

        if preview_only:
            continue

        if write_k:
            if write_k not in target_cat:
                base_src = eff_cat.get(cat_k) if cat_k else (db_apps.get(db_k) if db_k else {})
                target_cat[write_k] = _normalize_incoming_entry(write_k, base_src or {})
            cur_i18n = target_cat[write_k].setdefault("i18n", {})
            if not isinstance(cur_i18n, dict):
                cur_i18n = {}
                target_cat[write_k]["i18n"] = cur_i18n
            for lg, blk in lang_blocks.items():
                cur_i18n[lg] = {**(cur_i18n.get(lg) or {}), **blk}
            if "zh" in lang_blocks:
                for fk, fv in lang_blocks["zh"].items():
                    target_cat[write_k][fk] = fv
            updated_cat.append(write_k)

        if db_k:
            cur_i18n = db_apps[db_k].setdefault("i18n", {})
            if not isinstance(cur_i18n, dict):
                cur_i18n = {}
                db_apps[db_k]["i18n"] = cur_i18n
            for lg, blk in lang_blocks.items():
                cur_i18n[lg] = {**(cur_i18n.get(lg) or {}), **blk}
            if "zh" in lang_blocks:
                for fk, fv in lang_blocks["zh"].items():
                    db_apps[db_k][fk] = fv
            updated_db.append(db_k)

    if not parsed_entries:
        raise ValueError("未在粘贴内容中提取到任何匹配本机软件的翻译条目")

    if not preview_only:
        if updated_cat:
            if target_catalog == "user":
                save_user_catalog(target_cat)
            else:
                cat_sorted = {k: target_cat[k] for k in sorted(target_cat.keys(), key=lambda s: s.lower())}
                CATALOG_PATH.write_text(json.dumps(cat_sorted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if updated_db:
            save_db(db)

    return {
        "preview_only": preview_only,
        "target_catalog": target_catalog,
        "matched_count": len(parsed_entries),
        "entries": parsed_entries,
        "updated_catalog": updated_cat,
        "updated_local_db": updated_db,
        "warnings": warnings,
        "remaining_missing": len(list_missing_translations()),
    }
