"""
PortableHub - FastAPI Web 版后端主服务
运行方式: python web/server.py（或双击根目录 start_web.bat）
"""
import asyncio
from contextlib import asynccontextmanager
import ctypes
import hashlib
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
import uuid
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional

WEB_DIR = Path(__file__).resolve().parent
WEB_STATIC_DIR = WEB_DIR / "static"
ROOT_DIR = WEB_DIR.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import httpx
import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image
from pydantic import BaseModel

from core.ai_helper import build_ai_prompt, extract_ai_fields
from core.catalog_data import (
    APP_CONFIG_PATH,
    AUTO_UPDATE_PATH,
    CATALOG_PATH,
    LAUNCHER_ACTIONS_PATH,
    USER_CATALOG_PATH,
    get_categories,
    get_launcher_actions,
    upsert_user_catalog_entry,
)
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
    BASE_DIR,
    SCREENSHOTS_DIR,
    STATIC_DIR,
    compute_size_and_stats,
    extract_exe_icon,
    format_size,
    load_saved_db,
    refresh_app_local_state,
    save_db,
    scan_all_apps,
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
    upload_file_virustotal,
)

HOST = os.environ.get("PORTABLEHUB_HOST", "127.0.0.1")
PORT = int(os.environ.get("PORTABLEHUB_PORT", "18765"))
SERVER_BOOT_ID = f"{time.time():.6f}"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Start listening immediately (<0.5s); full scan only if DB is empty, else instant incremental scan
    async def _bg_refresh():
        db = load_saved_db()
        only_new = bool(db.get("apps"))
        async with _DB_LOCK:
            await asyncio.to_thread(scan_apps, only_new, True, True)

    asyncio.create_task(_bg_refresh())
    yield


app = FastAPI(title="PortableHub", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def no_cache_source_assets(request: Request, call_next):
    response = await call_next(request)
    path = request.url.path
    if path == "/" or path.endswith((".js", ".css", ".html")):
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
        response.headers["Pragma"] = "no-cache"
    return response

# Mount shared media caches (icons/screenshots) before Web UI static assets
(STATIC_DIR / "icons").mkdir(parents=True, exist_ok=True)
(STATIC_DIR / "screenshots").mkdir(parents=True, exist_ok=True)
app.mount("/static/icons", StaticFiles(directory=str(STATIC_DIR / "icons")), name="static_icons")
app.mount("/static/screenshots", StaticFiles(directory=str(STATIC_DIR / "screenshots")), name="static_screenshots")
app.mount("/static", StaticFiles(directory=str(WEB_STATIC_DIR)), name="static")

# In-memory background task tracker for live UI progress bars
TASK_STATE: Dict[str, Any] = {
    "update_all": {"running": False, "total": 0, "done": 0, "current": "", "updated_found": 0, "started_at": 0},
    "screenshots_all": {"running": False, "total": 0, "done": 0, "current": "", "fetched": 0, "started_at": 0},
    "auto_update": {
        "running": False,
        "folder": "",
        "app_name": "",
        "stage": "",
        "percent": 0,
        "detail": "",
        "error": "",
        "result_msg": "",
        "finished_at": 0,
    },
}

_DB_LOCK = asyncio.Lock()


class AppUpdatePayload(BaseModel):
    name: Optional[str] = None
    subtitle: Optional[str] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    homepage: Optional[str] = None
    repo_url: Optional[str] = None
    github_repo: Optional[str] = None
    update_source: Optional[str] = None
    update_url: Optional[str] = None
    update_regex: Optional[str] = None
    exe_rel: Optional[str] = None
    manual_version: Optional[str] = None
    license: Optional[str] = None
    tech_stack: Optional[str] = None
    summary: Optional[str] = None
    description: Optional[str] = None
    features: Optional[List[str]] = None
    use_cases: Optional[str] = None
    notes: Optional[str] = None
    favorite: Optional[bool] = None
    i18n: Optional[Dict[str, Dict[str, Any]]] = None


class SettingsPayload(BaseModel):
    github_token: Optional[str] = None
    virustotal_api_key: Optional[str] = None
    theme: Optional[str] = None
    language: Optional[str] = None


class DeleteScreenshotPayload(BaseModel):
    url: str


class AiReplyPayload(BaseModel):
    raw_text: str
    auto_check_update: bool = True
    auto_fetch_screenshots: bool = True


class VtRecordPayload(BaseModel):
    malicious: int = 0
    total_engines: int = 72


class LauncherActionPayload(BaseModel):
    name: str
    subtitle: str = ""
    icon: str = "⚡"
    type: str = "command"  # command | url | copy
    executable: str = ""
    args: str = ""
    cwd: str = "{dir}"
    url: str = ""
    text: str = ""
    run_as_admin: bool = False
    terminal: bool = False
    only_when: str = "always"  # always | has_exe | has_homepage | has_repo
    keywords: List[str] = []


class RunActionPayload(BaseModel):
    action_id: str


class MergePreviewPayload(BaseModel):
    raw_text: str
    mode: str = "fill_missing"


class MergeApplyPayload(BaseModel):
    raw_text: str
    mode: str = "fill_missing"
    selected_keys: Optional[List[str]] = None
    merge_to_catalog: bool = True
    sync_to_local_db: bool = True
    target_catalog: str = "user"  # "user" (data/user_catalog.json, gitignored) | "system" (config/catalog.json)


class PromoteUserPayload(BaseModel):
    mode: str = "prefer_incoming"
    selected_keys: Optional[List[str]] = None
    clear_merged: bool = True


class BatchPromptPayload(BaseModel):
    keys: Optional[List[str]] = None
    batch_index: int = 0
    batch_size: int = 10
    lang: str = "zh"


class BatchImportPayload(BaseModel):
    raw_text: str
    preview_only: bool = False
    target_catalog: str = "user"


def _enrich_app(app_item: Dict[str, Any]) -> Dict[str, Any]:
    """Attach live external auto-update recipe flags without mutating saved DB."""
    out = dict(app_item)
    recipe = find_auto_update_recipe(app_item)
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


def _sorted_apps(db: Dict[str, Any]) -> List[Dict[str, Any]]:
    return sorted(
        (_enrich_app(a) for a in db.get("apps", {}).values()),
        key=lambda a: (not a.get("favorite", False), a.get("name", "").lower()),
    )


def _compute_stats(db: Dict[str, Any]) -> Dict[str, Any]:
    apps_list = list(db.get("apps", {}).values())
    total_size = sum(a.get("size_bytes", 0) for a in apps_list)
    updates_avail = sum(1 for a in apps_list if a.get("update_status") == "update_available")
    up_to_date = sum(1 for a in apps_list if a.get("update_status") == "up_to_date")
    favorites = sum(1 for a in apps_list if a.get("favorite"))
    with_shots = sum(
        1 for a in apps_list if a.get("local_screenshots") or a.get("remote_screenshots")
    )
    cat_counts: Dict[str, int] = {"all": len(apps_list)}
    for a in apps_list:
        c = a.get("category", "system")
        cat_counts[c] = cat_counts.get(c, 0) + 1
    return {
        "total_apps": len(apps_list),
        "updates_available": updates_avail,
        "up_to_date": up_to_date,
        "favorites": favorites,
        "with_screenshots": with_shots,
        "total_size_bytes": total_size,
        "total_size_human": format_size(total_size),
        "category_counts": cat_counts,
        "apps_root": str(APPS_ROOT),
        "last_scan": db.get("last_scan", 0),
    }


def _asset_mtime(path: Path) -> str:
    try:
        return str(int(path.stat().st_mtime * 1000))
    except OSError:
        return "0"


@app.get("/")
async def index():
    html = (WEB_STATIC_DIR / "index.html").read_text(encoding="utf-8")
    css_v = _asset_mtime(WEB_STATIC_DIR / "styles.css")
    i18n_v = _asset_mtime(WEB_STATIC_DIR / "i18n.js")
    js_v = _asset_mtime(WEB_STATIC_DIR / "app.js")
    html = html.replace('href="/static/styles.css"', f'href="/static/styles.css?v={css_v}"')
    html = html.replace('src="/static/i18n.js"', f'src="/static/i18n.js?v={i18n_v}"')
    html = html.replace('src="/static/app.js"', f'src="/static/app.js?v={js_v}"')
    return HTMLResponse(
        content=html,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"},
    )


@app.get("/api/dev/version")
async def dev_version():
    """Lightweight mtime signature for live CSS hot-swap and frontend/backend reload detection."""
    return {
        "boot_id": SERVER_BOOT_ID,
        "html": _asset_mtime(WEB_STATIC_DIR / "index.html"),
        "css": _asset_mtime(WEB_STATIC_DIR / "styles.css"),
        "js": f"{_asset_mtime(WEB_STATIC_DIR / 'i18n.js')}:{_asset_mtime(WEB_STATIC_DIR / 'app.js')}",
        "config": f"{_asset_mtime(APP_CONFIG_PATH)}:{_asset_mtime(CATALOG_PATH)}:{_asset_mtime(USER_CATALOG_PATH)}:{_asset_mtime(AUTO_UPDATE_PATH)}:{_asset_mtime(LAUNCHER_ACTIONS_PATH)}",
    }


@app.get("/api/health")
async def health():
    return {"ok": True, "app": "PortableHub", "root": str(APPS_ROOT), "boot_id": SERVER_BOOT_ID}


def _merged_launcher_actions(db: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Merge external config/launcher_actions.json with user-created actions in apps_db.json."""
    cfg_actions = get_launcher_actions()
    user_actions = db.get("launcher_actions", [])
    if not isinstance(user_actions, list):
        user_actions = []

    out: List[Dict[str, Any]] = []
    seen_ids: set = set()
    # User actions appear first (or override matching config id)
    for act in user_actions:
        if isinstance(act, dict) and act.get("id"):
            entry = dict(act)
            entry["source"] = "user"
            out.append(entry)
            seen_ids.add(entry["id"])
    for act in cfg_actions:
        if act["id"] not in seen_ids:
            entry = dict(act)
            entry["source"] = "config"
            out.append(entry)
            seen_ids.add(entry["id"])
    return out


@app.get("/api/apps")
async def get_apps():
    db = load_saved_db()
    if not db.get("apps"):
        db = await asyncio.to_thread(scan_all_apps, True, True)
    apps_list = _sorted_apps(db)
    settings = db.get("settings", {})
    safe_settings = {
        "theme": settings.get("theme", "cyber"),
        "language": settings.get("language", "zh"),
        "has_github_token": bool(settings.get("github_token")),
        "has_vt_api_key": bool(settings.get("virustotal_api_key")),
        "has_doublecmd": _find_doublecmd(db) is not None,
    }
    return {
        "categories": get_categories(),
        "apps": apps_list,
        "stats": _compute_stats(db),
        "settings": safe_settings,
        "launcher_actions": _merged_launcher_actions(db),
        "tasks": TASK_STATE,
    }


@app.post("/api/scan/new")
async def scan_new_only():
    """Fast incremental scan: only discover newly added apps (and migrate renamed folders)."""
    async with _DB_LOCK:
        res = await asyncio.to_thread(scan_apps, True, True, True)
    db = res["db"]
    return {
        "ok": True,
        "mode": "new_only",
        "added": res["added"],
        "migrated": res["migrated"],
        "added_count": len(res["added"]),
        "migrated_count": len(res["migrated"]),
        "apps": _sorted_apps(db),
        "stats": _compute_stats(db),
    }


@app.post("/api/scan")
async def rescan_apps():
    """Full scan: refresh all versions, disk sizes, icons, and prune deleted entries."""
    async with _DB_LOCK:
        res = await asyncio.to_thread(scan_apps, False, True, True)
    db = res["db"]
    return {
        "ok": True,
        "mode": "full",
        "added": res["added"],
        "migrated": res["migrated"],
        "removed": res["removed"],
        "apps": _sorted_apps(db),
        "stats": _compute_stats(db),
    }


@app.get("/api/tasks/status")
async def get_tasks_status():
    return TASK_STATE


@app.post("/api/apps/{folder}/launch")
async def launch_app(folder: str):
    async with _DB_LOCK:
        db = load_saved_db()
        item = db.get("apps", {}).get(folder)
        if not item:
            raise HTTPException(status_code=404, detail="未找到该应用程序")
        exe_path = item.get("exe_path")
        if not exe_path or not Path(exe_path).is_file():
            raise HTTPException(status_code=400, detail="该目录未配置可执行文件，请先点击打开目录或编辑启动路径")

        exe_p = Path(exe_path)
        try:
            if exe_p.suffix.lower() in (".bat", ".cmd"):
                subprocess.Popen(
                    ["cmd", "/c", "start", "", str(exe_p)],
                    cwd=str(exe_p.parent),
                    shell=False,
                )
            else:
                os.startfile(str(exe_p))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"启动失败: {e}")

        item["launch_count"] = int(item.get("launch_count", 0)) + 1
        item["last_launched"] = time.time()
        save_db(db)
        return {"ok": True, "launch_count": item["launch_count"], "last_launched": item["last_launched"]}


def _find_doublecmd(db: Dict[str, Any]) -> Optional[Path]:
    """Locate portable or PATH-installed Double Commander if available."""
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


@app.post("/api/apps/{folder}/open-folder")
async def open_app_folder(folder: str, opener: str = "auto"):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    target = Path(item["path"])
    if not target.exists():
        raise HTTPException(status_code=404, detail="路径不存在")
    exe_str = item.get("exe_path") or ""
    exe_file = Path(exe_str) if exe_str and Path(exe_str).is_file() else None
    mode = (opener or "auto").strip().lower()
    try:
        if mode in ("auto", "doublecmd"):
            dc_exe = _find_doublecmd(db)
            if dc_exe:
                open_dir = target.parent if target.is_file() else target
                subprocess.Popen(
                    [str(dc_exe), "-C", "-T", str(open_dir)],
                    cwd=str(dc_exe.parent),
                )
                return {"ok": True, "opener": "doublecmd"}
            if mode == "doublecmd":
                raise HTTPException(status_code=400, detail="未在本机找到 Double Commander (doublecmd.exe)")

        if exe_file:
            subprocess.Popen(["explorer", f"/select,{exe_file}"])
        elif target.is_file():
            subprocess.Popen(["explorer", f"/select,{target}"])
        else:
            os.startfile(str(target))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"打开目录失败: {e}")
    return {"ok": True, "opener": "explorer"}


@app.post("/api/apps/{folder}/favorite")
async def toggle_favorite(folder: str):
    async with _DB_LOCK:
        db = load_saved_db()
        item = db.get("apps", {}).get(folder)
        if not item:
            raise HTTPException(status_code=404, detail="未找到该应用程序")
        item["favorite"] = not bool(item.get("favorite", False))
        save_db(db)
        return {"ok": True, "favorite": item["favorite"], "stats": _compute_stats(db)}


@app.put("/api/apps/{folder}")
async def update_app_info(folder: str, payload: AppUpdatePayload):
    async with _DB_LOCK:
        db = load_saved_db()
        item = db.get("apps", {}).get(folder)
        if not item:
            raise HTTPException(status_code=404, detail="未找到该应用程序")

        data = payload.model_dump(exclude_none=True)
        new_i18n = data.pop("i18n", None)
        for k, v in data.items():
            item[k] = v

        if isinstance(new_i18n, dict):
            cur_i18n = item.setdefault("i18n", {})
            if not isinstance(cur_i18n, dict):
                cur_i18n = {}
                item["i18n"] = cur_i18n
            for lg, blk in new_i18n.items():
                if lg in ("zh", "en", "ja") and isinstance(blk, dict):
                    existing_blk = cur_i18n.get(lg) if isinstance(cur_i18n.get(lg), dict) else {}
                    cur_i18n[lg] = {**existing_blk, **blk}
            # Sync zh fields to top-level legacy fields for backward compatibility
            zh_blk = cur_i18n.get("zh")
            if isinstance(zh_blk, dict):
                for fk in ("subtitle", "summary", "description", "features", "use_cases", "tags"):
                    if fk in zh_blk:
                        item[fk] = zh_blk[fk]

        # Update exe_path if exe_rel changed
        if "exe_rel" in data:
            base = Path(item["path"])
            if base.is_dir():
                cand = base / data["exe_rel"] if data["exe_rel"] else None
                item["exe_path"] = str(cand) if cand and cand.is_file() else ""
        if "manual_version" in data and data["manual_version"]:
            item["local_version"] = data["manual_version"]

        save_db(db)
        # Save user-edited software profile separately into gitignored data/user_catalog.json
        upsert_user_catalog_entry(folder, item)
        return {"ok": True, "app": _enrich_app(item), "stats": _compute_stats(db)}


@app.post("/api/apps/{folder}/check-update")
async def check_one_update(folder: str):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    token = db.get("settings", {}).get("github_token", "")

    # Always refresh live local version & exe path from disk before checking online version
    local_updates = await asyncio.to_thread(refresh_app_local_state, item)
    fresh_item = {**item, **local_updates}
    res = await check_single_app_update(fresh_item, token=token)

    async with _DB_LOCK:
        db = load_saved_db()
        if folder in db.get("apps", {}):
            db["apps"][folder].update(local_updates)
            db["apps"][folder].update(res)
            save_db(db)
            updated_app = db["apps"][folder]
        else:
            updated_app = {**fresh_item, **res}
        return {"ok": True, "app": _enrich_app(updated_app), "stats": _compute_stats(db)}


async def _run_auto_update_background(folder: str, app_snapshot: Dict[str, Any], recipe: Dict[str, Any], token: str):
    state = TASK_STATE["auto_update"]
    state.update(
        {
            "running": True,
            "folder": folder,
            "app_name": app_snapshot.get("name", folder),
            "stage": "准备中",
            "percent": 2,
            "detail": "正在启动安全自动更新引擎...",
            "error": "",
            "result_msg": "",
        }
    )

    def _on_progress(info: Dict[str, Any]):
        state["stage"] = info.get("stage", "")
        state["percent"] = int(info.get("percent", 0))
        state["detail"] = info.get("detail", "")

    try:
        old_exe = app_snapshot.get("exe_path", "")
        result = await run_auto_update(app_snapshot, recipe, token=token, status_cb=_on_progress)

        # Refresh local version, exe_path, size, icon, and update_status
        async with _DB_LOCK:
            db = load_saved_db()
            cur = db.get("apps", {}).get(folder)
            if cur:
                # Force re-detect exe if single_exe_replace changed filename (e.g. rufus-4.9p -> rufus-4.16p)
                if cur.get("exe_path") and not Path(cur["exe_path"]).is_file():
                    cur["exe_path"] = ""
                loc_upd = await asyncio.to_thread(refresh_app_local_state, cur)
                cur.update(loc_upd)

                # Refresh folder size for standalone dirs
                if not cur.get("source_container") and Path(cur["path"]).is_dir():
                    sz, cnt, mt = await asyncio.to_thread(compute_size_and_stats, Path(cur["path"]))
                    cur["size_bytes"] = sz
                    cur["size_human"] = format_size(sz)
                    cur["file_count"] = cnt
                    cur["mtime"] = mt

                # Refresh icon if exe path changed
                if cur.get("exe_path") and cur["exe_path"] != old_exe:
                    ic = await asyncio.to_thread(extract_exe_icon, Path(cur["exe_path"]), cur["id"])
                    if ic:
                        cur["icon_url"] = ic
                    # Keep Flow Launcher shortcut synced if shortcuts/ already exists
                    if SHORTCUTS_DIR.is_dir() and not cur.get("is_cli_tool"):
                        try:
                            cur_lang = db.get("settings", {}).get("language", "zh")
                            await asyncio.to_thread(create_shortcut_for_app, cur, cur_lang)
                        except Exception:
                            pass

                # Update latest_version / update_status cleanly
                if result.get("target_version") and not cur.get("latest_version"):
                    cur["latest_version"] = result["target_version"].lstrip("vV")
                if cur.get("latest_version"):
                    cur["update_status"] = compare_versions(cur.get("local_version", ""), cur["latest_version"])
                else:
                    cur["update_status"] = "up_to_date"
                cur["check_error"] = ""
                cur["last_checked"] = time.time()
                save_db(db)
                new_ver = cur.get("local_version", "")
            else:
                new_ver = ""

        ver_suffix = f"（当前版本 v{new_ver}）" if new_ver else ""
        state["percent"] = 100
        state["stage"] = "更新完成"
        state["detail"] = result.get("summary", "")
        state["result_msg"] = f"{app_snapshot.get('name', folder)} 自动更新完成{ver_suffix}！{result.get('summary', '')}"
    except Exception as e:
        state["stage"] = "更新失败"
        state["error"] = str(e)
        state["detail"] = str(e)
    finally:
        state["running"] = False
        state["finished_at"] = time.time()


@app.post("/api/apps/{folder}/auto-update")
async def start_auto_update(folder: str):
    if TASK_STATE["auto_update"]["running"]:
        cur_name = TASK_STATE["auto_update"].get("app_name", "")
        raise HTTPException(status_code=409, detail=f"正在自动更新 {cur_name}，请稍候完成后再试")

    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")

    recipe = find_auto_update_recipe(item)
    if not recipe:
        raise HTTPException(status_code=400, detail="该软件暂未在 config/auto_update.json 中配置自动更新配方")

    token = db.get("settings", {}).get("github_token", "")
    asyncio.create_task(_run_auto_update_background(folder, dict(item), recipe, token))
    return {"ok": True, "started": True, "app_name": item.get("name", folder), "mode": recipe.get("install_mode", "")}


async def _run_update_all_background():
    state = TASK_STATE["update_all"]
    try:
        db = load_saved_db()
        token = db.get("settings", {}).get("github_token", "")
        apps_list = list(db.get("apps", {}).values())
        state.update(
            {
                "running": True,
                "total": len(apps_list),
                "done": 0,
                "current": "正在初始化并发引擎...",
                "updated_found": 0,
                "started_at": time.time(),
            }
        )

        sem = asyncio.Semaphore(8)
        async with httpx.AsyncClient(
            headers={"User-Agent": UPD_UA}, follow_redirects=True, timeout=15.0
        ) as client:

            async def worker(a: Dict[str, Any]):
                async with sem:
                    state["current"] = a["name"]
                    local_updates = await asyncio.to_thread(refresh_app_local_state, a)
                    fresh_a = {**a, **local_updates}
                    res = await check_single_app_update(fresh_a, token=token, client=client)
                    async with _DB_LOCK:
                        cur_db = load_saved_db()
                        if a["folder"] in cur_db.get("apps", {}):
                            cur_db["apps"][a["folder"]].update(local_updates)
                            cur_db["apps"][a["folder"]].update(res)
                            save_db(cur_db)
                    state["done"] += 1
                    if res.get("update_status") == "update_available":
                        state["updated_found"] += 1

            await asyncio.gather(*(worker(a) for a in apps_list))
    finally:
        state["running"] = False
        state["current"] = "检查完成"


@app.post("/api/check-updates-all")
async def start_check_updates_all():
    if TASK_STATE["update_all"]["running"]:
        return {"ok": True, "already_running": True, "state": TASK_STATE["update_all"]}
    asyncio.create_task(_run_update_all_background())
    return {"ok": True, "started": True}


@app.post("/api/apps/{folder}/fetch-screenshots")
async def fetch_one_screenshots(folder: str):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")

    local_shots = await fetch_screenshots_for_app(item, max_images=3)
    async with _DB_LOCK:
        db = load_saved_db()
        if folder in db.get("apps", {}):
            db["apps"][folder]["local_screenshots"] = local_shots
            save_db(db)
            item = db["apps"][folder]
    return {"ok": True, "app": item, "local_screenshots": local_shots}


async def _run_screenshots_all_background():
    state = TASK_STATE["screenshots_all"]
    try:
        db = load_saved_db()
        apps_list = list(db.get("apps", {}).values())
        state.update(
            {
                "running": True,
                "total": len(apps_list),
                "done": 0,
                "current": "正在拉取真实项目截图...",
                "fetched": 0,
                "started_at": time.time(),
            }
        )

        sem = asyncio.Semaphore(6)
        async with httpx.AsyncClient(
            headers={"User-Agent": SHOT_UA}, follow_redirects=True, timeout=15.0
        ) as client:

            async def worker(a: Dict[str, Any]):
                async with sem:
                    state["current"] = a["name"]
                    shots = await fetch_screenshots_for_app(a, max_images=2, client=client)
                    if shots:
                        state["fetched"] += 1
                    async with _DB_LOCK:
                        cur_db = load_saved_db()
                        if a["folder"] in cur_db.get("apps", {}):
                            cur_db["apps"][a["folder"]]["local_screenshots"] = shots
                            save_db(cur_db)
                    state["done"] += 1

            await asyncio.gather(*(worker(a) for a in apps_list))
    finally:
        state["running"] = False
        state["current"] = "截图同步完成"


@app.post("/api/fetch-screenshots-all")
async def start_fetch_screenshots_all():
    if TASK_STATE["screenshots_all"]["running"]:
        return {"ok": True, "already_running": True, "state": TASK_STATE["screenshots_all"]}
    asyncio.create_task(_run_screenshots_all_background())
    return {"ok": True, "started": True}


@app.post("/api/apps/{folder}/upload-screenshot")
async def upload_screenshot(folder: str, request: Request):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")

    content = await request.body()
    if not content:
        raise HTTPException(status_code=400, detail="未收到图片数据")
    if len(content) > 15 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片体积不能超过 15MB")

    try:
        img = Image.open(BytesIO(content))
        if img.width > 1600:
            new_h = int(img.height * (1600 / img.width))
            img = img.resize((1600, new_h), Image.Resampling.LANCZOS)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        digest = hashlib.md5(content + str(time.time()).encode()).hexdigest()[:8]
        out_name = f"{item['id']}__user_{digest}.webp"
        out_path = SCREENSHOTS_DIR / out_name
        img.save(out_path, "WEBP", quality=90)
        rel_url = f"/static/screenshots/{out_name}"
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"无效的图片文件: {e}")

    async with _DB_LOCK:
        db = load_saved_db()
        cur = db["apps"][folder]
        shots = cur.get("local_screenshots", [])
        shots.insert(0, rel_url)
        cur["local_screenshots"] = shots
        save_db(db)
        return {"ok": True, "url": rel_url, "app": cur}


@app.post("/api/apps/{folder}/delete-screenshot")
async def delete_screenshot(folder: str, payload: DeleteScreenshotPayload):
    async with _DB_LOCK:
        db = load_saved_db()
        item = db.get("apps", {}).get(folder)
        if not item:
            raise HTTPException(status_code=404, detail="未找到该应用程序")

        url = payload.url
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
        return {"ok": True, "app": item}


@app.get("/api/apps/{folder}/ai-prompt")
async def get_app_ai_prompt(folder: str, lang: str = "zh"):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    res = await asyncio.to_thread(build_ai_prompt, item, lang)
    return {"ok": True, **res}


@app.post("/api/apps/{folder}/parse-ai-reply")
async def parse_app_ai_reply(folder: str, payload: AiReplyPayload):
    db = load_saved_db()
    if folder not in db.get("apps", {}):
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    try:
        parsed = extract_ai_fields(payload.raw_text)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return {"ok": True, **parsed}


@app.post("/api/apps/{folder}/import-ai-reply")
async def import_app_ai_reply(folder: str, payload: AiReplyPayload):
    try:
        parsed = extract_ai_fields(payload.raw_text)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    fields = parsed["fields"]
    async with _DB_LOCK:
        db = load_saved_db()
        item = db.get("apps", {}).get(folder)
        if not item:
            raise HTTPException(status_code=404, detail="未找到该应用程序")
        for k, v in fields.items():
            if k == "i18n" and isinstance(v, dict):
                cur_i18n = item.setdefault("i18n", {})
                if not isinstance(cur_i18n, dict):
                    cur_i18n = {}
                    item["i18n"] = cur_i18n
                for lg, blk in v.items():
                    if lg in ("zh", "en", "ja") and isinstance(blk, dict):
                        existing_blk = cur_i18n.get(lg) if isinstance(cur_i18n.get(lg), dict) else {}
                        cur_i18n[lg] = {**existing_blk, **blk}
            else:
                item[k] = v
        item["ai_imported"] = True
        token = db.get("settings", {}).get("github_token", "")
        save_db(db)
        # Persist AI-imported software profile separately into gitignored data/user_catalog.json
        upsert_user_catalog_entry(folder, item)
        snapshot = dict(item)

    extra_notes = []
    # Optional post-import automation: check latest version & fetch screenshots
    upd_res = None
    if payload.auto_check_update and snapshot.get("update_source") in ("github_release", "web_regex"):
        try:
            upd_res = await check_single_app_update(snapshot, token=token)
            extra_notes.append("已完成最新版本检查")
        except Exception:
            pass

    shots_res = None
    if payload.auto_fetch_screenshots and (snapshot.get("github_repo") or snapshot.get("remote_screenshots")):
        try:
            shots_res = await fetch_screenshots_for_app(snapshot, max_images=3)
            if shots_res:
                extra_notes.append(f"已缓存 {len(shots_res)} 张截图")
        except Exception:
            pass

    async with _DB_LOCK:
        db = load_saved_db()
        cur = db["apps"][folder]
        if upd_res:
            cur.update(upd_res)
        if shots_res is not None:
            cur["local_screenshots"] = shots_res
        save_db(db)
        return {
            "ok": True,
            "app": _enrich_app(cur),
            "stats": _compute_stats(db),
            "warnings": parsed["warnings"],
            "field_count": parsed["field_count"],
            "post_actions": extra_notes,
        }


@app.post("/api/shortcuts/create-all")
async def api_create_all_shortcuts(lang: Optional[str] = None):
    db = load_saved_db()
    apps_list = list(db.get("apps", {}).values())
    use_lang = lang or db.get("settings", {}).get("language", "zh")
    res = await asyncio.to_thread(create_all_shortcuts, apps_list, False, use_lang)
    return res


@app.post("/api/apps/{folder}/shortcut")
async def api_create_single_shortcut(folder: str, lang: Optional[str] = None):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    use_lang = lang or db.get("settings", {}).get("language", "zh")
    try:
        res = await asyncio.to_thread(create_shortcut_for_app, item, use_lang)
        return res
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"创建快捷方式失败: {e}")


@app.post("/api/shortcuts/open-dir")
async def api_open_shortcuts_dir():
    SHORTCUTS_DIR.mkdir(parents=True, exist_ok=True)
    db = load_saved_db()
    dc_exe = _find_doublecmd(db)
    try:
        if dc_exe:
            subprocess.Popen(
                [str(dc_exe), "-C", "-T", str(SHORTCUTS_DIR)],
                cwd=str(dc_exe.parent),
            )
            return {"ok": True, "opener": "doublecmd"}
        os.startfile(str(SHORTCUTS_DIR))
        return {"ok": True, "opener": "explorer"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"打开目录失败: {e}")


@app.post("/api/apps/{folder}/vt-scan")
async def vt_scan_app(folder: str, mode: str = "local"):
    """
    mode='local' (default, zero quota!): Windows Defender scan + Authenticode signature + SHA-256 + VT web URL.
    mode='api'   (optional): query VirusTotal v3 API (auto-falls back to local scan on 429/missing key).
    """
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    exe_str = item.get("exe_path") or ""
    if not exe_str or not Path(exe_str).is_file():
        raise HTTPException(status_code=400, detail="该应用没有可查杀的主程序文件")

    prev = item.get("vt_report")
    if mode == "api":
        api_key = db.get("settings", {}).get("virustotal_api_key", "")
        report = await check_file_virustotal(Path(exe_str), api_key=api_key, existing_report=prev)
    else:
        report = await asyncio.to_thread(run_local_security_scan, Path(exe_str), prev)

    async with _DB_LOCK:
        db = load_saved_db()
        if folder in db.get("apps", {}):
            db["apps"][folder]["vt_report"] = report
            save_db(db)
            updated_app = db["apps"][folder]
        else:
            updated_app = {**item, "vt_report": report}
        return {"ok": True, "report": report, "app": _enrich_app(updated_app)}


@app.post("/api/apps/{folder}/vt-hash")
async def vt_hash_only(folder: str):
    """Instant SHA-256 + official VirusTotal web URL (no API quota used!)."""
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    exe_str = item.get("exe_path") or ""
    if not exe_str or not Path(exe_str).is_file():
        raise HTTPException(status_code=400, detail="该应用没有可执行文件")
    sha256 = await asyncio.to_thread(compute_file_sha256, Path(exe_str))
    vt_url = f"https://www.virustotal.com/gui/file/{sha256}"
    async with _DB_LOCK:
        db = load_saved_db()
        cur = db["apps"][folder]
        rep = dict(cur.get("vt_report") or {})
        if rep.get("sha256") != sha256:
            rep = {"status": "local_only", "sha256": sha256, "vt_url": vt_url, "checked_at": time.time()}
        else:
            rep["vt_url"] = vt_url
        cur["vt_report"] = rep
        save_db(db)
        return {"ok": True, "sha256": sha256, "vt_url": vt_url, "app": _enrich_app(cur)}


@app.post("/api/apps/{folder}/vt-record")
async def vt_record_manual(folder: str, payload: VtRecordPayload):
    """Record user-checked VirusTotal web report result (e.g. 0/72) without using API quota."""
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    exe_str = item.get("exe_path") or ""
    report = await asyncio.to_thread(
        record_manual_vt_result,
        Path(exe_str) if exe_str else Path(""),
        payload.malicious,
        payload.total_engines,
        item.get("vt_report"),
    )
    async with _DB_LOCK:
        db = load_saved_db()
        db["apps"][folder]["vt_report"] = report
        save_db(db)
        return {"ok": True, "report": report, "app": _enrich_app(db["apps"][folder])}


@app.post("/api/apps/{folder}/vt-upload")
async def vt_upload_app(folder: str):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")
    exe_str = item.get("exe_path") or ""
    if not exe_str or not Path(exe_str).is_file():
        raise HTTPException(status_code=400, detail="该应用没有可上传的主程序文件")

    api_key = db.get("settings", {}).get("virustotal_api_key", "")
    try:
        report = await upload_file_virustotal(Path(exe_str), api_key=api_key)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))

    async with _DB_LOCK:
        db = load_saved_db()
        if folder in db.get("apps", {}):
            db["apps"][folder]["vt_report"] = report
            save_db(db)
            updated_app = db["apps"][folder]
        else:
            updated_app = {**item, "vt_report": report}
        return {"ok": True, "report": report, "app": _enrich_app(updated_app)}


@app.put("/api/settings")
async def update_settings(payload: SettingsPayload):
    async with _DB_LOCK:
        db = load_saved_db()
        settings = db.setdefault("settings", {})
        if payload.github_token is not None:
            settings["github_token"] = payload.github_token.strip()
        if payload.virustotal_api_key is not None:
            settings["virustotal_api_key"] = payload.virustotal_api_key.strip()
        if payload.theme is not None:
            settings["theme"] = payload.theme
        if payload.language is not None and payload.language in ("zh", "en", "ja"):
            settings["language"] = payload.language
        save_db(db)
        return {
            "ok": True,
            "settings": {
                "theme": settings.get("theme", "cyber"),
                "language": settings.get("language", "zh"),
                "has_github_token": bool(settings.get("github_token")),
                "has_vt_api_key": bool(settings.get("virustotal_api_key")),
                "has_doublecmd": _find_doublecmd(db) is not None,
            },
        }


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


@app.get("/api/launcher/actions")
async def list_launcher_actions():
    db = load_saved_db()
    return {"ok": True, "actions": _merged_launcher_actions(db)}


@app.post("/api/launcher/actions")
async def create_launcher_action(payload: LauncherActionPayload):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Action 名称不能为空")
    atype = payload.type.strip().lower()
    if atype not in ("command", "url", "copy"):
        raise HTTPException(status_code=400, detail="Action 类型仅支持 command / url / copy")
    if atype == "command" and not payload.executable.strip():
        raise HTTPException(status_code=400, detail="命令类型必须填写可执行程序 (executable)")
    if atype == "url" and not payload.url.strip():
        raise HTTPException(status_code=400, detail="网页类型必须填写 URL 模板")
    if atype == "copy" and not payload.text.strip():
        raise HTTPException(status_code=400, detail="复制类型必须填写文本模板")

    action_id = f"custom_{uuid.uuid4().hex[:8]}"
    entry = {
        "id": action_id,
        "name": name,
        "subtitle": payload.subtitle.strip(),
        "icon": (payload.icon or "⚡").strip()[:4] or "⚡",
        "type": atype,
        "executable": payload.executable.strip(),
        "args": payload.args.strip(),
        "cwd": payload.cwd.strip() or "{dir}",
        "url": payload.url.strip(),
        "text": payload.text.strip(),
        "run_as_admin": bool(payload.run_as_admin),
        "terminal": bool(payload.terminal),
        "only_when": payload.only_when if payload.only_when in ("always", "has_exe", "has_homepage", "has_repo") else "always",
        "keywords": [k.strip() for k in payload.keywords if k and k.strip()],
    }

    async with _DB_LOCK:
        db = load_saved_db()
        lst = db.setdefault("launcher_actions", [])
        if not isinstance(lst, list):
            lst = []
            db["launcher_actions"] = lst
        lst.append(entry)
        save_db(db)
        return {"ok": True, "action": {**entry, "source": "user"}, "actions": _merged_launcher_actions(db)}


@app.put("/api/launcher/actions/{action_id}")
async def update_launcher_action(action_id: str, payload: LauncherActionPayload):
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="Action 名称不能为空")
    atype = payload.type.strip().lower()
    if atype not in ("command", "url", "copy"):
        raise HTTPException(status_code=400, detail="Action 类型仅支持 command / url / copy")

    entry = {
        "id": action_id,
        "name": name,
        "subtitle": payload.subtitle.strip(),
        "icon": (payload.icon or "⚡").strip()[:4] or "⚡",
        "type": atype,
        "executable": payload.executable.strip(),
        "args": payload.args.strip(),
        "cwd": payload.cwd.strip() or "{dir}",
        "url": payload.url.strip(),
        "text": payload.text.strip(),
        "run_as_admin": bool(payload.run_as_admin),
        "terminal": bool(payload.terminal),
        "only_when": payload.only_when if payload.only_when in ("always", "has_exe", "has_homepage", "has_repo") else "always",
        "keywords": [k.strip() for k in payload.keywords if k and k.strip()],
    }

    async with _DB_LOCK:
        db = load_saved_db()
        lst = db.setdefault("launcher_actions", [])
        if not isinstance(lst, list):
            lst = []
            db["launcher_actions"] = lst
        idx = next((i for i, a in enumerate(lst) if isinstance(a, dict) and a.get("id") == action_id), -1)
        if idx >= 0:
            lst[idx] = entry
        else:
            lst.append(entry)
        save_db(db)
        return {"ok": True, "action": {**entry, "source": "user"}, "actions": _merged_launcher_actions(db)}


@app.delete("/api/launcher/actions/{action_id}")
async def delete_launcher_action(action_id: str):
    async with _DB_LOCK:
        db = load_saved_db()
        lst = db.get("launcher_actions", [])
        if not isinstance(lst, list):
            lst = []
        new_lst = [a for a in lst if not (isinstance(a, dict) and a.get("id") == action_id)]
        if len(new_lst) == len(lst):
            raise HTTPException(status_code=404, detail="仅支持删除用户自定义的 Action（内置模板请在 config/launcher_actions.json 中修改）")
        db["launcher_actions"] = new_lst
        save_db(db)
        return {"ok": True, "actions": _merged_launcher_actions(db)}


@app.post("/api/apps/{folder}/run-action")
async def run_custom_launcher_action(folder: str, payload: RunActionPayload):
    db = load_saved_db()
    item = db.get("apps", {}).get(folder)
    if not item:
        raise HTTPException(status_code=404, detail="未找到该应用程序")

    actions = _merged_launcher_actions(db)
    action = next((a for a in actions if a.get("id") == payload.action_id), None)
    if not action:
        raise HTTPException(status_code=404, detail=f"未找到 Action: {payload.action_id}")

    mapping = _build_action_vars(item)
    atype = (action.get("type") or "command").lower()

    if atype == "url":
        resolved_url = _render_action_template(action.get("url", ""), mapping).strip()
        if not resolved_url:
            raise HTTPException(status_code=400, detail="该应用缺少对应的 URL 字段")
        return {"ok": True, "type": "url", "url": resolved_url, "message": f"正在打开 {resolved_url}"}

    if atype == "copy":
        resolved_text = _render_action_template(action.get("text", ""), mapping)
        return {"ok": True, "type": "copy", "text": resolved_text, "message": "已复制到剪贴板"}

    # Command execution
    exe_str = _render_action_template(action.get("executable", ""), mapping).strip()
    if not exe_str:
        raise HTTPException(status_code=400, detail="该应用未配置可执行文件，无法执行此命令")
    args_str = _render_action_template(action.get("args", ""), mapping).strip()
    cwd_str = _render_action_template(action.get("cwd", "{dir}"), mapping).strip() or mapping["dir"]
    cwd_path = Path(cwd_str)
    cwd_final = str(cwd_path) if cwd_path.is_dir() else (mapping["dir"] if Path(mapping["dir"]).is_dir() else None)

    resolved_exe = exe_str
    if not Path(exe_str).is_file():
        found_exe = shutil.which(exe_str)
        if found_exe:
            resolved_exe = found_exe

    try:
        if action.get("run_as_admin"):
            res = ctypes.windll.shell32.ShellExecuteW(
                None, "runas", resolved_exe, args_str or None, cwd_final, 1
            )
            if int(res) <= 32:
                raise RuntimeError(f"提权启动被取消或失败 (code={res})")
        else:
            parsed_args = _split_win_args(args_str)
            if Path(resolved_exe).suffix.lower() in (".bat", ".cmd"):
                argv = ["cmd.exe", "/c", resolved_exe] + parsed_args
            else:
                argv = [resolved_exe] + parsed_args
            creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if action.get("terminal") else 0
            subprocess.Popen(argv, cwd=cwd_final, creationflags=creationflags)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"执行 Action 失败: {e}")

    return {"ok": True, "type": "command", "message": f"已执行: {action.get('name', payload.action_id)}"}


@app.post("/api/merge/preview")
async def api_merge_preview(payload: MergePreviewPayload):
    try:
        res = await asyncio.to_thread(preview_merge, payload.raw_text, payload.mode)
        return {"ok": True, **res}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"预览合并失败: {e}")


@app.post("/api/merge/apply")
async def api_merge_apply(payload: MergeApplyPayload):
    async with _DB_LOCK:
        try:
            res = await asyncio.to_thread(
                apply_merge,
                payload.raw_text,
                payload.mode,
                payload.selected_keys,
                payload.merge_to_catalog,
                payload.sync_to_local_db,
                payload.target_catalog,
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"合并失败: {e}")
        db = load_saved_db()
        return {
            "ok": True,
            **res,
            "apps": _sorted_apps(db),
            "stats": _compute_stats(db),
        }


@app.get("/api/user-catalog/preview")
async def api_user_catalog_preview(mode: str = "prefer_incoming"):
    try:
        res = await asyncio.to_thread(preview_user_to_system_merge, mode)
        return {"ok": True, **res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"预览用户知识库失败: {e}")


@app.post("/api/user-catalog/promote")
async def api_user_catalog_promote(payload: PromoteUserPayload):
    async with _DB_LOCK:
        try:
            res = await asyncio.to_thread(
                apply_user_to_system_merge,
                payload.mode,
                payload.selected_keys,
                payload.clear_merged,
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"合并写入系统知识库失败: {e}")
        db = load_saved_db()
        return {
            "ok": True,
            **res,
            "apps": _sorted_apps(db),
            "stats": _compute_stats(db),
        }


@app.get("/api/i18n/missing")
async def api_i18n_missing():
    items = await asyncio.to_thread(list_missing_translations)
    return {"ok": True, "count": len(items), "items": items}


@app.post("/api/i18n/translation-prompt")
async def api_i18n_translation_prompt(payload: BatchPromptPayload):
    try:
        res = await asyncio.to_thread(
            build_batch_translation_prompt,
            payload.keys,
            payload.batch_index,
            payload.batch_size,
            payload.lang,
        )
        return {"ok": True, **res}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生成翻译 Prompt 失败: {e}")


@app.post("/api/i18n/import-translations")
async def api_i18n_import_translations(payload: BatchImportPayload):
    async with _DB_LOCK:
        try:
            res = await asyncio.to_thread(
                import_batch_translations,
                payload.raw_text,
                payload.preview_only,
                payload.target_catalog,
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"导入翻译失败: {e}")
        if payload.preview_only:
            return {"ok": True, **res}
        db = load_saved_db()
        return {
            "ok": True,
            **res,
            "apps": _sorted_apps(db),
            "stats": _compute_stats(db),
        }


def _run_with_hot_reload() -> None:
    """
    Windows-safe watchfiles hot-reload supervisor.
    Avoids Uvicorn's Win32 CTRL_C_EVENT console-group bug by managing the worker
    process directly via terminate/respawn whenever any *.py source file changes.
    """
    import sys
    from watchfiles import watch

    ignored_parts = {"data", "static", "desktop_ui", "__pycache__", ".git"}

    def _py_filter(_change, path_str: str) -> bool:
        p = Path(path_str)
        if p.suffix.lower() != ".py":
            return False
        try:
            rel_parts = set(p.relative_to(BASE_DIR).parts)
        except ValueError:
            return False
        return not bool(rel_parts & ignored_parts)

    worker_cmd = [sys.executable, str(Path(__file__).resolve()), "--worker"]

    def _spawn() -> subprocess.Popen:
        return subprocess.Popen(worker_cmd, cwd=str(BASE_DIR))

    def _stop(proc: Optional[subprocess.Popen]) -> None:
        if proc is None or proc.poll() is not None:
            return
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            try:
                proc.wait(timeout=2)
            except Exception:
                pass

    print("====================================================")
    print("  PortableHub 便携应用管理中心已启动")
    print(f"  访问地址: http://{HOST}:{PORT}")
    print(f"  管理目录: {APPS_ROOT}")
    print("  自动热加载: 已开启 (*.py / web/static/* / config/*.json)")
    print("====================================================", flush=True)

    worker = _spawn()
    try:
        for changes in watch(BASE_DIR, watch_filter=_py_filter, debounce=300):
            changed_names = sorted({Path(p).name for _, p in changes})
            print(
                f"[HotReload] 检测到源码修改: {', '.join(changed_names)}，正在热重载后端...",
                flush=True,
            )
            _stop(worker)
            worker = _spawn()
    except KeyboardInterrupt:
        print("\n[PortableHub] 正在停止服务...", flush=True)
    finally:
        _stop(worker)


if __name__ == "__main__":
    import sys

    is_worker = "--worker" in sys.argv
    enable_reload = (not is_worker) and os.environ.get("PORTABLEHUB_NO_RELOAD", "0") != "1"
    if enable_reload:
        _run_with_hot_reload()
    else:
        uvicorn.run(app, host=HOST, port=PORT, timeout_graceful_shutdown=2, log_level="info")
