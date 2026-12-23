"""In-process backend controller for PortableHub Desktop Edition.

Reuses all existing PortableHub Python modules (scanner, updater, installer,
virustotal, screenshots, shortcuts_mgr, ai_helper, merger, catalog_data)
directly without spawning a web server, dispatching background worker results
safely to the ImGui UI thread via imgui_kit.Signal.emit_queued().
"""

from __future__ import annotations

import asyncio
import ctypes
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import threading
import time
import uuid
import webbrowser
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import httpx
from PIL import Image
from imgui_kit import Signal

from core.ai_helper import build_ai_prompt, extract_ai_fields
from core.catalog_data import get_categories, get_launcher_actions, upsert_user_catalog_entry
from core.installer import find_auto_update_recipe, run_auto_update
from core.merger import (
    apply_merge,
    apply_user_to_system_merge,
    build_batch_translation_prompt,
    import_batch_translations,
    list_missing_translations,
    preview_merge,
    preview_user_to_system_merge,
)
from core.scanner import (
    APPS_ROOT,
    SCREENSHOTS_DIR,
    compute_size_and_stats,
    extract_exe_icon,
    format_size,
    load_saved_db,
    refresh_app_local_state,
    save_db,
    scan_apps,
)
from core.screenshots import USER_AGENT as SHOT_UA
from core.screenshots import fetch_screenshots_for_app
from core.shortcuts_mgr import SHORTCUTS_DIR, create_all_shortcuts, create_shortcut_for_app
from core.updater import USER_AGENT as UPD_UA
from core.updater import check_single_app_update, compare_versions
from core.virustotal import (
    check_file_virustotal,
    compute_file_sha256,
    record_manual_vt_result,
    run_local_security_scan,
)


def _split_win_args(args_str: str) -> List[str]:
    if not args_str or not args_str.strip():
        return []
    try:
        tokens = shlex.split(args_str, posix=False)
    except ValueError:
        tokens = args_str.split()
    cleaned: List[str] = []
    for tok in tokens:
        if len(tok) >= 2 and tok[0] == tok[-1] and tok[0] in ('"', "'"):
            cleaned.append(tok[1:-1])
        else:
            cleaned.append(tok)
    return cleaned


def _build_action_vars(item: Dict[str, Any]) -> Dict[str, str]:
    raw_path = Path(item.get("path") or "")
    dir_path = raw_path.parent if raw_path.is_file() else raw_path
    exe_str = item.get("exe_path") or ""
    exe_name = Path(exe_str).name if exe_str else ""
    return {
        "exe": exe_str,
        "exe_name": exe_name,
        "dir": str(dir_path),
        "path": str(raw_path),
        "folder": str(item.get("folder") or ""),
        "name": str(item.get("name") or item.get("folder") or ""),
        "version": str(item.get("local_version") or ""),
        "homepage": str(item.get("homepage") or item.get("repo_url") or ""),
        "repo_url": str(item.get("repo_url") or item.get("homepage") or ""),
    }


def _render_action_template(tpl: str, mapping: Dict[str, str]) -> str:
    if not tpl:
        return ""
    return re.sub(r"\{([a-z_]+)\}", lambda m: mapping.get(m.group(1), m.group(0)), tpl)


class PortableHubBackend:
    """Thread-safe local service layer emitting UI signals on state changes."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.apps: List[Dict[str, Any]] = []
        self.apps_by_folder: Dict[str, Dict[str, Any]] = {}
        self.categories: List[Dict[str, Any]] = []
        self.launcher_actions: List[Dict[str, Any]] = []
        self.stats: Dict[str, Any] = {}
        self.settings: Dict[str, Any] = {}
        self.has_doublecmd: bool = False

        # Background task progress (read safely by UI)
        self.task_active: bool = False
        self.task_kind: str = ""  # "scan" | "update_all" | "shots_all" | "auto_update" | "vt"
        self.task_label: str = ""
        self.task_detail: str = ""
        self.task_progress: Optional[float] = None  # 0.0..1.0 or None

        # Signals drained on UI thread every frame
        self.data_reloaded: Signal[[]] = Signal()
        self.toast_requested: Signal[[str, str]] = Signal()  # (message, tone)
        self.copy_requested: Signal[[str]] = Signal()
        self.ai_prompt_ready: Signal[[str, dict]] = Signal()
        self.task_finished: Signal[[str, str]] = Signal()  # (kind, message)

    # ---------- Enrich / Stats / Load ----------
    def _enrich_app(self, item: Dict[str, Any]) -> Dict[str, Any]:
        out = dict(item)
        recipe = find_auto_update_recipe(item)
        out["auto_update_supported"] = recipe is not None
        if recipe:
            out["auto_update_mode"] = recipe.get("install_mode", "")
            out["auto_update_preserve"] = list(recipe.get("preserve", []))
            out["auto_update_notes"] = recipe.get("notes", "")
            out["auto_update_notes_i18n"] = recipe.get("notes_i18n") or {}
        else:
            out["auto_update_mode"] = ""
            out["auto_update_preserve"] = []
            out["auto_update_notes"] = ""
            out["auto_update_notes_i18n"] = {}
        return out

    def _find_doublecmd(self, db: Dict[str, Any]) -> Optional[Path]:
        direct = APPS_ROOT / "doublecmd" / "doublecmd.exe"
        if direct.is_file():
            return direct
        for item in db.get("apps", {}).values():
            ep = item.get("exe_path") or ""
            if ep.lower().endswith("doublecmd.exe") and Path(ep).is_file():
                return Path(ep)
        found = shutil.which("doublecmd") or shutil.which("doublecmd.exe")
        if found and Path(found).is_file():
            return Path(found)
        return None

    def _merged_launcher_actions(self, db: Dict[str, Any]) -> List[Dict[str, Any]]:
        cfg_actions = get_launcher_actions()
        user_actions = db.get("launcher_actions", [])
        if not isinstance(user_actions, list):
            user_actions = []
        out: List[Dict[str, Any]] = []
        seen: set = set()
        for act in user_actions:
            if isinstance(act, dict) and act.get("id"):
                entry = dict(act)
                entry["source"] = "user"
                out.append(entry)
                seen.add(entry["id"])
        for act in cfg_actions:
            if act["id"] not in seen:
                entry = dict(act)
                entry["source"] = "config"
                out.append(entry)
                seen.add(entry["id"])
        return out

    def _compute_stats(self, db: Dict[str, Any]) -> Dict[str, Any]:
        apps_list = list(db.get("apps", {}).values())
        total_size = sum(a.get("size_bytes", 0) for a in apps_list)
        updates_avail = sum(1 for a in apps_list if a.get("update_status") == "update_available")
        up_to_date = sum(1 for a in apps_list if a.get("update_status") == "up_to_date")
        favorites = sum(1 for a in apps_list if a.get("favorite"))
        cat_counts: Dict[str, int] = {"all": len(apps_list)}
        for a in apps_list:
            c = a.get("category", "system")
            cat_counts[c] = cat_counts.get(c, 0) + 1
        return {
            "total_apps": len(apps_list),
            "updates_available": updates_avail,
            "up_to_date": up_to_date,
            "favorites": favorites,
            "total_size_bytes": total_size,
            "total_size_human": format_size(total_size),
            "category_counts": cat_counts,
            "apps_root": str(APPS_ROOT),
            "last_scan": db.get("last_scan", 0),
        }

    def reload_sync(self, emit_signal: bool = False) -> None:
        with self._lock:
            db = load_saved_db()
            raw_apps = db.get("apps", {})
            enriched = [self._enrich_app(a) for a in raw_apps.values()]
            enriched.sort(key=lambda x: (not x.get("favorite", False), (x.get("name") or "").lower()))
            self.apps = enriched
            self.apps_by_folder = {a["folder"]: a for a in enriched}
            self.categories = get_categories()
            self.launcher_actions = self._merged_launcher_actions(db)
            self.stats = self._compute_stats(db)
            self.settings = dict(db.get("settings", {}))
            self.has_doublecmd = self._find_doublecmd(db) is not None
        if emit_signal:
            self.data_reloaded.emit_queued()

    def _run_bg(self, fn: Callable[[], None]) -> None:
        threading.Thread(target=fn, daemon=True).start()

    # ---------- Scanning ----------
    def scan_async(self, only_new: bool = True) -> None:
        if self.task_active:
            self.toast_requested.emit_queued("后台任务正在进行中，请稍候...", "warn")
            return

        def _work() -> None:
            self.task_active = True
            self.task_kind = "scan"
            self.task_label = "Scanning new apps..." if only_new else "Full rescanning..."
            self.task_detail = str(APPS_ROOT)
            self.task_progress = None
            try:
                with self._lock:
                    res = scan_apps(only_new=only_new, compute_sizes=True, extract_icons=True)
                self.reload_sync(emit_signal=True)
                added = res.get("added", [])
                migrated = res.get("migrated", [])
                removed = res.get("removed", [])
                if only_new:
                    if added or migrated:
                        msg = f"新增 {len(added)} 款，识别改名 {len(migrated)} 款"
                    else:
                        msg = f"未发现新增应用（共 {len(self.apps)} 款）"
                else:
                    msg = f"全量扫描完成：共 {len(self.apps)} 款（+{len(added)} / -{len(removed)}）"
                self.toast_requested.emit_queued(msg, "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"扫描失败: {e}", "err")
            finally:
                self.task_active = False
                self.task_progress = None
                self.task_finished.emit_queued("scan", "")

        self._run_bg(_work)

    # ---------- Launch / Open Folder / Favorite ----------
    def launch_app(self, folder: str) -> None:
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                self.toast_requested.emit_queued(f"未找到应用: {folder}", "err")
                return
            exe_path = item.get("exe_path")
            if not exe_path or not Path(exe_path).is_file():
                self.toast_requested.emit_queued("该条目未配置可执行文件，已改为打开目录", "warn")
                self.open_folder(folder, "auto")
                return
            exe_p = Path(exe_path)
            try:
                if exe_p.suffix.lower() in (".bat", ".cmd"):
                    subprocess.Popen(["cmd", "/c", "start", "", str(exe_p)], cwd=str(exe_p.parent), shell=False)
                else:
                    os.startfile(str(exe_p))
            except Exception as e:
                self.toast_requested.emit_queued(f"启动失败: {e}", "err")
                return
            item["launch_count"] = int(item.get("launch_count", 0)) + 1
            item["last_launched"] = time.time()
            save_db(db)
            name = item.get("name", folder)
        self.reload_sync(emit_signal=True)
        self.toast_requested.emit_queued(f"▶ {name}", "ok")

    def open_folder(self, folder: str, opener: str = "auto") -> None:
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                self.toast_requested.emit_queued(f"未找到应用: {folder}", "err")
                return
            target = Path(item["path"])
            if not target.exists():
                self.toast_requested.emit_queued("目标路径不存在", "err")
                return
            exe_str = item.get("exe_path") or ""
            exe_file = Path(exe_str) if exe_str and Path(exe_str).is_file() else None
            mode = (opener or "auto").lower()
            try:
                if mode in ("auto", "doublecmd"):
                    dc = self._find_doublecmd(db)
                    if dc:
                        open_dir = target.parent if target.is_file() else target
                        subprocess.Popen([str(dc), "-C", "-T", str(open_dir)], cwd=str(dc.parent))
                        if mode == "doublecmd":
                            self.toast_requested.emit_queued(f"Double Commander: {item.get('name', folder)}", "ok")
                        return
                    if mode == "doublecmd":
                        self.toast_requested.emit_queued("未在本机找到 Double Commander (doublecmd.exe)", "err")
                        return
                if exe_file:
                    subprocess.Popen(["explorer", f"/select,{exe_file}"])
                elif target.is_file():
                    subprocess.Popen(["explorer", f"/select,{target}"])
                else:
                    os.startfile(str(target))
                if mode == "explorer":
                    self.toast_requested.emit_queued(f"Explorer: {item.get('name', folder)}", "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"打开目录失败: {e}", "err")

    def toggle_favorite(self, folder: str) -> None:
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                return
            item["favorite"] = not bool(item.get("favorite", False))
            save_db(db)
        self.reload_sync(emit_signal=True)

    # ---------- Single & Batch Update Check ----------
    def check_single_update_async(self, folder: str) -> None:
        def _work() -> None:
            with self._lock:
                db = load_saved_db()
                item = db.get("apps", {}).get(folder)
                if not item:
                    return
                snapshot = dict(item)
                token = db.get("settings", {}).get("github_token", "")
            try:
                local_upd = refresh_app_local_state(snapshot)
                fresh = {**snapshot, **local_upd}
                res = asyncio.run(check_single_app_update(fresh, token=token))
                with self._lock:
                    db = load_saved_db()
                    if folder in db.get("apps", {}):
                        db["apps"][folder].update(local_upd)
                        db["apps"][folder].update(res)
                        save_db(db)
                        updated = dict(db["apps"][folder])
                    else:
                        updated = {**fresh, **res}
                self.reload_sync(emit_signal=True)
                st = updated.get("update_status")
                name = updated.get("name", folder)
                if st == "update_available":
                    self.toast_requested.emit_queued(f"{name}: NEW v{updated.get('latest_version')}", "ok")
                elif st == "up_to_date":
                    self.toast_requested.emit_queued(f"{name}: ✓ v{updated.get('latest_version')}", "ok")
                elif st == "error":
                    self.toast_requested.emit_queued(f"{name}: {updated.get('check_error')}", "err")
                else:
                    self.toast_requested.emit_queued(f"{name}: {updated.get('latest_version') or 'Done'}", "info")
            except Exception as e:
                self.toast_requested.emit_queued(f"检查更新失败: {e}", "err")

        self._run_bg(_work)

    def check_all_updates_async(self) -> None:
        if self.task_active:
            self.toast_requested.emit_queued("后台任务正在进行中...", "warn")
            return

        def _work() -> None:
            self.task_active = True
            self.task_kind = "update_all"
            self.task_label = "Checking updates..."
            self.task_detail = ""
            self.task_progress = 0.0
            found = 0
            try:
                with self._lock:
                    db = load_saved_db()
                    token = db.get("settings", {}).get("github_token", "")
                    apps_list = [dict(a) for a in db.get("apps", {}).values()]
                total = max(1, len(apps_list))
                done = 0

                async def _runner() -> None:
                    nonlocal done, found
                    sem = asyncio.Semaphore(8)
                    async with httpx.AsyncClient(
                        headers={"User-Agent": UPD_UA}, follow_redirects=True, timeout=18.0
                    ) as client:
                        async def _one(a: Dict[str, Any]) -> None:
                            nonlocal done, found
                            async with sem:
                                self.task_detail = a.get("name", a["folder"])
                                local_upd = await asyncio.to_thread(refresh_app_local_state, a)
                                fresh = {**a, **local_upd}
                                res = await check_single_app_update(fresh, client=client, token=token)
                                with self._lock:
                                    cur_db = load_saved_db()
                                    if a["folder"] in cur_db.get("apps", {}):
                                        cur_db["apps"][a["folder"]].update(local_upd)
                                        cur_db["apps"][a["folder"]].update(res)
                                        save_db(cur_db)
                                done += 1
                                if res.get("update_status") == "update_available":
                                    found += 1
                                self.task_progress = done / total
                                if done % 5 == 0 or done == total:
                                    self.reload_sync(emit_signal=True)

                        await asyncio.gather(*(_one(a) for a in apps_list))

                asyncio.run(_runner())
                self.reload_sync(emit_signal=True)
                self.toast_requested.emit_queued(f"更新检查完成：发现 {found} 款可更新", "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"批量检查失败: {e}", "err")
            finally:
                self.task_active = False
                self.task_progress = None
                self.task_finished.emit_queued("update_all", "")

        self._run_bg(_work)

    # ---------- Auto-Update ----------
    def auto_update_async(self, folder: str) -> None:
        if self.task_active:
            self.toast_requested.emit_queued("后台任务正在进行中...", "warn")
            return
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                return
            recipe = find_auto_update_recipe(item)
            if not recipe:
                self.toast_requested.emit_queued("该应用暂不支持自动更新", "warn")
                return
            snapshot = dict(item)
            token = db.get("settings", {}).get("github_token", "")

        def _work() -> None:
            self.task_active = True
            self.task_kind = "auto_update"
            self.task_label = f"Auto-Updating {snapshot.get('name', folder)}"
            self.task_detail = "Starting..."
            self.task_progress = 0.02

            def _cb(info: Dict[str, Any]) -> None:
                self.task_label = f"⚡ {snapshot.get('name', folder)} · {info.get('stage', '')}"
                self.task_detail = info.get("detail", "")
                self.task_progress = max(0.0, min(1.0, float(info.get("percent", 0)) / 100.0))

            try:
                old_exe = snapshot.get("exe_path", "")
                result = asyncio.run(run_auto_update(snapshot, recipe, token=token, status_cb=_cb))
                with self._lock:
                    cur_db = load_saved_db()
                    cur = cur_db.get("apps", {}).get(folder)
                    if cur:
                        if cur.get("exe_path") and not Path(cur["exe_path"]).is_file():
                            cur["exe_path"] = ""
                        loc_upd = refresh_app_local_state(cur)
                        cur.update(loc_upd)
                        if not cur.get("source_container") and Path(cur["path"]).is_dir():
                            sz, cnt, mt = compute_size_and_stats(Path(cur["path"]))
                            cur["size_bytes"] = sz
                            cur["size_human"] = format_size(sz)
                            cur["file_count"] = cnt
                            cur["mtime"] = mt
                        if cur.get("exe_path") and cur["exe_path"] != old_exe:
                            ic = extract_exe_icon(Path(cur["exe_path"]), cur["id"])
                            if ic:
                                cur["icon_url"] = ic
                            if SHORTCUTS_DIR.is_dir() and not cur.get("is_cli_tool"):
                                try:
                                    cur_lang = cur_db.get("settings", {}).get("language", "zh")
                                    create_shortcut_for_app(cur, lang=cur_lang)
                                except Exception:
                                    pass
                        if result.get("target_version") and not cur.get("latest_version"):
                            cur["latest_version"] = result["target_version"].lstrip("vV")
                        if cur.get("latest_version"):
                            cur["update_status"] = compare_versions(cur.get("local_version", ""), cur["latest_version"])
                        else:
                            cur["update_status"] = "up_to_date"
                        cur["check_error"] = ""
                        cur["last_checked"] = time.time()
                        save_db(cur_db)
                        new_ver = cur.get("local_version", "")
                    else:
                        new_ver = ""
                self.reload_sync(emit_signal=True)
                ver_s = f" (v{new_ver})" if new_ver else ""
                self.toast_requested.emit_queued(
                    f"{snapshot.get('name', folder)} 自动更新完成{ver_s}！{result.get('summary', '')}", "ok"
                )
            except Exception as e:
                self.toast_requested.emit_queued(f"自动更新失败: {e}", "err")
            finally:
                self.task_active = False
                self.task_progress = None
                self.task_finished.emit_queued("auto_update", "")

        self._run_bg(_work)

    # ---------- Screenshots ----------
    def fetch_screenshots_one_async(self, folder: str) -> None:
        def _work() -> None:
            with self._lock:
                db = load_saved_db()
                item = db.get("apps", {}).get(folder)
                if not item:
                    return
                snap = dict(item)
            try:
                shots = asyncio.run(fetch_screenshots_for_app(snap, max_images=3))
                with self._lock:
                    db = load_saved_db()
                    if folder in db.get("apps", {}):
                        db["apps"][folder]["local_screenshots"] = shots
                        save_db(db)
                self.reload_sync(emit_signal=True)
                self.toast_requested.emit_queued(f"已缓存 {len(shots)} 张项目截图", "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"抓取截图失败: {e}", "err")

        self._run_bg(_work)

    def fetch_all_screenshots_async(self) -> None:
        if self.task_active:
            self.toast_requested.emit_queued("后台任务正在进行中...", "warn")
            return

        def _work() -> None:
            self.task_active = True
            self.task_kind = "shots_all"
            self.task_label = "Fetching screenshots..."
            self.task_progress = 0.0
            fetched = 0
            try:
                with self._lock:
                    db = load_saved_db()
                    apps_list = [dict(a) for a in db.get("apps", {}).values()]
                total = max(1, len(apps_list))
                done = 0

                async def _runner() -> None:
                    nonlocal done, fetched
                    sem = asyncio.Semaphore(6)
                    async with httpx.AsyncClient(
                        headers={"User-Agent": SHOT_UA}, follow_redirects=True, timeout=15.0
                    ) as client:
                        async def _one(a: Dict[str, Any]) -> None:
                            nonlocal done, fetched
                            async with sem:
                                self.task_detail = a.get("name", a["folder"])
                                shots = await fetch_screenshots_for_app(a, max_images=2, client=client)
                                if shots:
                                    fetched += 1
                                    with self._lock:
                                        cur_db = load_saved_db()
                                        if a["folder"] in cur_db.get("apps", {}):
                                            cur_db["apps"][a["folder"]]["local_screenshots"] = shots
                                            save_db(cur_db)
                                done += 1
                                self.task_progress = done / total

                        await asyncio.gather(*(_one(a) for a in apps_list))

                asyncio.run(_runner())
                self.reload_sync(emit_signal=True)
                self.toast_requested.emit_queued(f"截图抓取完成：成功缓存 {fetched} 款应用", "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"抓取截图失败: {e}", "err")
            finally:
                self.task_active = False
                self.task_progress = None
                self.task_finished.emit_queued("shots_all", "")

        self._run_bg(_work)

    def upload_screenshot_file(self, folder: str, file_path: str) -> None:
        p = Path(file_path)
        if not p.is_file():
            self.toast_requested.emit_queued("图片文件不存在", "err")
            return
        try:
            content = p.read_bytes()
            with Image.open(p) as img:
                if img.width > 1600:
                    new_h = int(img.height * (1600 / img.width))
                    img = img.resize((1600, new_h), Image.Resampling.LANCZOS)
                if img.mode not in ("RGB", "RGBA"):
                    img = img.convert("RGB")
                with self._lock:
                    db = load_saved_db()
                    cur = db.get("apps", {}).get(folder)
                    if not cur:
                        return
                    digest = hashlib.md5(content + str(time.time()).encode()).hexdigest()[:8]
                    out_name = f"{cur['id']}__user_{digest}.webp"
                    out_path = SCREENSHOTS_DIR / out_name
                    img.save(out_path, "WEBP", quality=90)
                    rel_url = f"/static/screenshots/{out_name}"
                    shots = cur.get("local_screenshots", [])
                    shots.insert(0, rel_url)
                    cur["local_screenshots"] = shots
                    save_db(db)
            self.reload_sync(emit_signal=True)
            self.toast_requested.emit_queued("已上传并缓存本地截图", "ok")
        except Exception as e:
            self.toast_requested.emit_queued(f"上传失败: {e}", "err")

    def delete_screenshot(self, folder: str, url: str) -> None:
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                return
            if url.startswith("/static/screenshots/"):
                fname = Path(url).name
                fp = SCREENSHOTS_DIR / fname
                if fp.is_file() and fname.startswith(f"{item['id']}__"):
                    try:
                        fp.unlink()
                    except OSError:
                        pass
                item["local_screenshots"] = [u for u in item.get("local_screenshots", []) if u != url]
            else:
                item["remote_screenshots"] = [u for u in item.get("remote_screenshots", []) if u != url]
            save_db(db)
        self.reload_sync(emit_signal=True)
        self.toast_requested.emit_queued("已移除该截图", "info")

    # ---------- Shortcuts ----------
    def create_all_shortcuts_async(self, lang: Optional[str] = None) -> None:
        def _work() -> None:
            try:
                with self._lock:
                    db = load_saved_db()
                    apps_list = list(db.get("apps", {}).values())
                    use_lang = lang or db.get("settings", {}).get("language", "zh")
                res = create_all_shortcuts(apps_list, lang=use_lang)
                self.toast_requested.emit_queued(
                    f"已同步 {res['total_synced']} 个快捷方式 [{res.get('lang', use_lang)}]（新建 {res['created_count']}，更新 {res['updated_count']}）",
                    "ok",
                )
            except Exception as e:
                self.toast_requested.emit_queued(f"创建快捷方式失败: {e}", "err")

        self._run_bg(_work)

    def create_single_shortcut(self, folder: str, lang: Optional[str] = None) -> None:
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                return
            snap = dict(item)
            use_lang = lang or db.get("settings", {}).get("language", "zh")
        try:
            res = create_shortcut_for_app(snap, lang=use_lang)
            self.toast_requested.emit_queued(
                f"已同步快捷方式 [{res.get('lang', use_lang)}]：{res['shortcut_name']}", "ok"
            )
        except Exception as e:
            self.toast_requested.emit_queued(f"创建快捷方式失败: {e}", "err")

    # ---------- Security Audit (Defender + Authenticode + VT) ----------
    def run_security_scan_async(self, folder: str, mode: str = "local") -> None:
        def _work() -> None:
            with self._lock:
                db = load_saved_db()
                item = db.get("apps", {}).get(folder)
                if not item or not item.get("exe_path") or not Path(item["exe_path"]).is_file():
                    self.toast_requested.emit_queued("该条目没有可查杀的主程序文件", "warn")
                    return
                exe_p = Path(item["exe_path"])
                prev = item.get("vt_report")
                api_key = db.get("settings", {}).get("virustotal_api_key", "")
                name = item.get("name", folder)
            try:
                if mode == "api":
                    rep = asyncio.run(check_file_virustotal(exe_p, api_key=api_key, existing_report=prev))
                else:
                    rep = run_local_security_scan(exe_p, existing_report=prev)
                with self._lock:
                    db = load_saved_db()
                    if folder in db.get("apps", {}):
                        db["apps"][folder]["vt_report"] = rep
                        save_db(db)
                self.reload_sync(emit_signal=True)
                st = rep.get("status")
                if st == "clean":
                    self.toast_requested.emit_queued(f"🛡 {name}: 安全通过", "ok")
                elif st in ("warning", "malicious"):
                    self.toast_requested.emit_queued(f"⚠ {name}: 检测到安全告警，请查看详情", "err")
                else:
                    self.toast_requested.emit_queued(rep.get("message") or f"{name}: 体检完成", "info")
            except Exception as e:
                self.toast_requested.emit_queued(f"安全查杀失败: {e}", "err")

        self._run_bg(_work)

    def open_vt_web_report_async(self, folder: str) -> None:
        def _work() -> None:
            with self._lock:
                db = load_saved_db()
                item = db.get("apps", {}).get(folder)
                if not item or not item.get("exe_path") or not Path(item["exe_path"]).is_file():
                    self.toast_requested.emit_queued("该条目没有主程序文件", "warn")
                    return
                exe_p = Path(item["exe_path"])
            try:
                sha = compute_file_sha256(exe_p)
                url = f"https://www.virustotal.com/gui/file/{sha}"
                with self._lock:
                    db = load_saved_db()
                    cur = db.get("apps", {}).get(folder)
                    if cur:
                        rep = dict(cur.get("vt_report") or {})
                        rep["sha256"] = sha
                        rep["vt_url"] = url
                        rep.setdefault("status", "local_only")
                        cur["vt_report"] = rep
                        save_db(db)
                webbrowser.open(url)
                self.reload_sync(emit_signal=True)
                self.toast_requested.emit_queued("已打开 VirusTotal 官方报告页", "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"计算 SHA-256 失败: {e}", "err")

        self._run_bg(_work)

    def record_vt_manual(self, folder: str, malicious: int, total_engines: int) -> None:
        try:
            with self._lock:
                db = load_saved_db()
                item = db.get("apps", {}).get(folder)
                if not item:
                    return
                exe_str = item.get("exe_path") or ""
                exe_path = Path(exe_str) if exe_str else Path("__no_exe__")
                rep = record_manual_vt_result(
                    exe_path,
                    malicious,
                    total_engines,
                    existing_report=item.get("vt_report"),
                )
                item["vt_report"] = rep
                save_db(db)
            self.reload_sync(emit_signal=True)
            self.toast_requested.emit_queued(f"已记录 VirusTotal 结果：{malicious}/{total_engines}", "ok")
        except Exception as e:
            self.toast_requested.emit_queued(f"记录安全结果失败: {e}", "err")

    # ---------- Edit App & Settings ----------
    def save_app_edits(self, folder: str, updates: Dict[str, Any]) -> None:
        with self._lock:
            db = load_saved_db()
            item = db.get("apps", {}).get(folder)
            if not item:
                return
            new_i18n = updates.pop("i18n", None)
            for k, v in updates.items():
                item[k] = v
            if isinstance(new_i18n, dict):
                cur_i18n = item.setdefault("i18n", {})
                if not isinstance(cur_i18n, dict):
                    cur_i18n = {}
                    item["i18n"] = cur_i18n
                for lg, blk in new_i18n.items():
                    if lg in ("zh", "en", "ja") and isinstance(blk, dict):
                        cur_i18n[lg] = {**(cur_i18n.get(lg) or {}), **blk}
                zh_blk = cur_i18n.get("zh")
                if isinstance(zh_blk, dict):
                    for fk in ("subtitle", "summary", "description", "features", "use_cases", "tags"):
                        if fk in zh_blk:
                            item[fk] = zh_blk[fk]
            if "exe_rel" in updates:
                base = Path(item["path"])
                if base.is_dir():
                    cand = base / updates["exe_rel"] if updates["exe_rel"] else None
                    item["exe_path"] = str(cand) if cand and cand.is_file() else ""
            if updates.get("manual_version"):
                item["local_version"] = updates["manual_version"]
            save_db(db)
            # Persist user edits separately into gitignored data/user_catalog.json
            upsert_user_catalog_entry(folder, item)
        self.reload_sync(emit_signal=True)

    def save_db_settings(
        self,
        *,
        language: Optional[str] = None,
        github_token: Optional[str] = None,
        virustotal_api_key: Optional[str] = None,
    ) -> None:
        with self._lock:
            db = load_saved_db()
            st = db.setdefault("settings", {})
            if language in ("zh", "en", "ja"):
                st["language"] = language
            if github_token is not None and github_token.strip():
                st["github_token"] = github_token.strip()
            if virustotal_api_key is not None and virustotal_api_key.strip():
                st["virustotal_api_key"] = virustotal_api_key.strip()
            save_db(db)
        self.reload_sync(emit_signal=True)

    # ---------- AI Trilingual Profile ----------
    def build_ai_prompt_async(self, folder: str, lang: str = "zh") -> None:
        def _work() -> None:
            with self._lock:
                db = load_saved_db()
                item = db.get("apps", {}).get(folder)
                if not item:
                    return
                snap = dict(item)
            res = build_ai_prompt(snap, lang=lang)
            self.ai_prompt_ready.emit_queued(folder, res)

        self._run_bg(_work)

    def parse_ai_reply(self, raw_text: str) -> Dict[str, Any]:
        return extract_ai_fields(raw_text)

    def import_ai_reply_async(
        self, folder: str, raw_text: str, auto_check_update: bool = True, auto_fetch_shots: bool = True
    ) -> None:
        def _work() -> None:
            try:
                parsed = extract_ai_fields(raw_text)
                fields = parsed["fields"]
                with self._lock:
                    db = load_saved_db()
                    item = db.get("apps", {}).get(folder)
                    if not item:
                        return
                    for k, v in fields.items():
                        if k == "i18n" and isinstance(v, dict):
                            cur_i18n = item.setdefault("i18n", {})
                            if not isinstance(cur_i18n, dict):
                                cur_i18n = {}
                                item["i18n"] = cur_i18n
                            for lg, blk in v.items():
                                if lg in ("zh", "en", "ja") and isinstance(blk, dict):
                                    cur_i18n[lg] = {**(cur_i18n.get(lg) or {}), **blk}
                        else:
                            item[k] = v
                    item["ai_imported"] = True
                    token = db.get("settings", {}).get("github_token", "")
                    save_db(db)
                    # Persist AI-imported profile separately into gitignored data/user_catalog.json
                    upsert_user_catalog_entry(folder, item)
                    snap = dict(item)

                if auto_check_update and snap.get("update_source") in ("github_release", "web_regex"):
                    try:
                        upd_res = asyncio.run(check_single_app_update(snap, token=token))
                        with self._lock:
                            db = load_saved_db()
                            if folder in db.get("apps", {}):
                                db["apps"][folder].update(upd_res)
                                save_db(db)
                    except Exception:
                        pass

                if auto_fetch_shots and (snap.get("github_repo") or snap.get("remote_screenshots")):
                    try:
                        shots = asyncio.run(fetch_screenshots_for_app(snap, max_images=3))
                        with self._lock:
                            db = load_saved_db()
                            if folder in db.get("apps", {}):
                                db["apps"][folder]["local_screenshots"] = shots
                                save_db(db)
                    except Exception:
                        pass

                self.reload_sync(emit_signal=True)
                self.toast_requested.emit_queued(f"已导入 {parsed['field_count']} 项 AI 三语资料！", "ok")
            except Exception as e:
                self.toast_requested.emit_queued(f"导入失败: {e}", "err")

        self._run_bg(_work)

    # ---------- Custom Launcher Actions ----------
    def save_launcher_action(self, action_data: Dict[str, Any], edit_id: str = "") -> None:
        aid = edit_id.strip() or f"custom_{uuid.uuid4().hex[:8]}"
        entry = {
            "id": aid,
            "name": str(action_data.get("name", "")).strip(),
            "subtitle": str(action_data.get("subtitle", "")).strip(),
            "icon": (str(action_data.get("icon", "⚡")).strip()[:4] or "⚡"),
            "type": str(action_data.get("type", "command")).strip().lower(),
            "executable": str(action_data.get("executable", "")).strip(),
            "args": str(action_data.get("args", "")).strip(),
            "cwd": str(action_data.get("cwd", "{dir}")).strip() or "{dir}",
            "url": str(action_data.get("url", "")).strip(),
            "text": str(action_data.get("text", "")).strip(),
            "run_as_admin": bool(action_data.get("run_as_admin", False)),
            "terminal": bool(action_data.get("terminal", False)),
            "only_when": str(action_data.get("only_when", "always")),
            "keywords": [k.strip() for k in action_data.get("keywords", []) if k and k.strip()],
        }
        with self._lock:
            db = load_saved_db()
            lst = db.setdefault("launcher_actions", [])
            if not isinstance(lst, list):
                lst = []
                db["launcher_actions"] = lst
            idx = next((i for i, a in enumerate(lst) if isinstance(a, dict) and a.get("id") == aid), -1)
            if idx >= 0:
                lst[idx] = entry
            else:
                lst.append(entry)
            save_db(db)
        self.reload_sync(emit_signal=True)

    def delete_launcher_action(self, action_id: str) -> bool:
        with self._lock:
            db = load_saved_db()
            lst = db.get("launcher_actions", [])
            if not isinstance(lst, list):
                return False
            new_lst = [a for a in lst if not (isinstance(a, dict) and a.get("id") == action_id)]
            if len(new_lst) == len(lst):
                return False
            db["launcher_actions"] = new_lst
            save_db(db)
        self.reload_sync(emit_signal=True)
        return True

    def run_custom_action(self, folder: str, action: Dict[str, Any]) -> None:
        item = self.apps_by_folder.get(folder)
        if not item:
            return
        mapping = _build_action_vars(item)
        atype = (action.get("type") or "command").lower()

        if atype == "url":
            url = _render_action_template(action.get("url", ""), mapping).strip()
            if not url:
                self.toast_requested.emit_queued("该应用缺少对应的 URL 字段", "warn")
                return
            webbrowser.open(url)
            self.toast_requested.emit_queued(f"🌐 {url}", "ok")
            return

        if atype == "copy":
            txt = _render_action_template(action.get("text", ""), mapping)
            self.copy_requested.emit_queued(txt)
            self.toast_requested.emit_queued(f"📋 {txt}", "ok")
            return

        exe_str = _render_action_template(action.get("executable", ""), mapping).strip()
        if not exe_str:
            self.toast_requested.emit_queued("该应用未配置可执行文件", "warn")
            return
        args_str = _render_action_template(action.get("args", ""), mapping).strip()
        cwd_str = _render_action_template(action.get("cwd", "{dir}"), mapping).strip() or mapping["dir"]
        cwd_final = cwd_str if Path(cwd_str).is_dir() else (mapping["dir"] if Path(mapping["dir"]).is_dir() else None)

        resolved_exe = exe_str
        if not Path(exe_str).is_file():
            found = shutil.which(exe_str)
            if found:
                resolved_exe = found

        try:
            if action.get("run_as_admin"):
                rc = ctypes.windll.shell32.ShellExecuteW(None, "runas", resolved_exe, args_str or None, cwd_final, 1)
                if int(rc) <= 32:
                    raise RuntimeError(f"UAC canceled or failed (code={rc})")
            else:
                parsed_args = _split_win_args(args_str)
                if Path(resolved_exe).suffix.lower() in (".bat", ".cmd"):
                    argv = ["cmd.exe", "/c", resolved_exe] + parsed_args
                else:
                    argv = [resolved_exe] + parsed_args
                flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if action.get("terminal") else 0
                subprocess.Popen(argv, cwd=cwd_final, creationflags=flags)
            self.toast_requested.emit_queued(f"⚡ {action.get('name', action.get('id'))}", "ok")
        except Exception as e:
            self.toast_requested.emit_queued(f"执行 Action 失败: {e}", "err")

    # ---------- Merge, User→System Promote & Batch Translation ----------
    def preview_merge_json(self, raw_text: str, mode: str) -> Dict[str, Any]:
        return preview_merge(raw_text, mode=mode)

    def apply_merge_json(
        self,
        raw_text: str,
        mode: str,
        selected_keys: List[str],
        merge_cat: bool,
        sync_db: bool,
        target_catalog: str = "user",
    ) -> Dict[str, Any]:
        with self._lock:
            res = apply_merge(
                raw_text,
                mode=mode,
                selected_keys=selected_keys,
                merge_to_catalog=merge_cat,
                sync_to_local_db=sync_db,
                target_catalog=target_catalog,
            )
        self.reload_sync(emit_signal=True)
        return res

    def preview_user_to_system(self, mode: str = "prefer_incoming") -> Dict[str, Any]:
        return preview_user_to_system_merge(mode=mode)

    def apply_user_to_system(
        self,
        mode: str = "prefer_incoming",
        selected_keys: Optional[List[str]] = None,
        clear_merged: bool = True,
    ) -> Dict[str, Any]:
        with self._lock:
            res = apply_user_to_system_merge(
                mode=mode,
                selected_keys=selected_keys,
                clear_merged=clear_merged,
            )
        self.reload_sync(emit_signal=True)
        return res

    def get_missing_translations(self) -> List[Dict[str, Any]]:
        return list_missing_translations()

    def build_batch_tr_prompt(self, batch_index: int, batch_size: int, lang: str) -> Dict[str, Any]:
        return build_batch_translation_prompt(batch_index=batch_index, batch_size=batch_size, lang=lang)

    def import_batch_tr(
        self, raw_text: str, preview_only: bool = False, target_catalog: str = "user"
    ) -> Dict[str, Any]:
        with self._lock:
            res = import_batch_translations(raw_text, preview_only=preview_only, target_catalog=target_catalog)
        if not preview_only:
            self.reload_sync(emit_signal=True)
        return res
