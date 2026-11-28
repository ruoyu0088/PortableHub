"""
PortableHub - 本地便携应用扫描器、版本探测器、体积统计与高分辨率图标提取引擎
"""
import ctypes
import json
import os
import re
import subprocess
import time
from ctypes import wintypes
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image
import win32api
import win32con
import win32gui
import win32ui

from catalog_data import CATALOG, IGNORED_DIRS

BASE_DIR = Path(__file__).resolve().parent
APPS_ROOT = BASE_DIR.parent
STATIC_DIR = BASE_DIR / "static"
ICONS_DIR = STATIC_DIR / "icons"
SCREENSHOTS_DIR = STATIC_DIR / "screenshots"
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "apps_db.json"

for _d in (ICONS_DIR, SCREENSHOTS_DIR, DATA_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def sanitize_id(name: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "_", name).strip("_") or "app"


def clean_version_str(ver: Optional[str]) -> str:
    if not ver:
        return ""
    s = ver.strip()
    # Strip leading "Release ", "v", "V"
    s = re.sub(r"^(?:Release\s+|Version\s+|v|V)", "", s, flags=re.I)
    # Remove trailing parenthetical build notes like " (with embedded help)" or " (d3c043624)"
    s = re.sub(r"\s*\([^)]*\)$", "", s).strip()
    # Replace commas with dots (e.g. "3,4,1" -> "3.4.1")
    s = re.sub(r"\s*,\s*", ".", s)
    # Remove quotes and extra trailing labels like '0.8.0"Windows 64bit"'
    s = re.sub(r'["\'].*$', "", s).strip()
    # Strip +gitcommit metadata
    s = re.sub(r"\+[0-9a-fA-F]{7,}.*$", "", s).strip()
    # Strip -fossil-...
    s = re.sub(r"-fossil-[0-9a-fA-F]+.*$", "", s).strip()
    # Normalize trailing .0 if 4-part like 6.1.0.0 -> keep 3 parts if last is 0, or keep clean
    parts = s.split(".")
    if len(parts) == 4 and parts[3] == "0" and all(p.isdigit() for p in parts):
        s = ".".join(parts[:3])
    return s


def get_exe_version_info(exe_path: Path) -> Dict[str, str]:
    """Read Windows PE VersionInfo reliably via win32api."""
    result: Dict[str, str] = {}
    if not exe_path.is_file():
        return result
    try:
        path_str = str(exe_path)
        fixed = win32api.GetFileVersionInfo(path_str, "\\")
        ms, ls = fixed["FileVersionMS"], fixed["FileVersionLS"]
        fver = f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
        if fver != "0.0.0.0":
            result["fixed_file_version"] = fver
        pms, pls = fixed["ProductVersionMS"], fixed["ProductVersionLS"]
        pver = f"{pms >> 16}.{pms & 0xFFFF}.{pls >> 16}.{pls & 0xFFFF}"
        if pver != "0.0.0.0":
            result["fixed_product_version"] = pver

        trans = win32api.GetFileVersionInfo(path_str, "\\VarFileInfo\\Translation")
        if trans:
            lang, cp = trans[0]
            for key in ("ProductVersion", "FileVersion", "ProductName", "FileDescription", "CompanyName"):
                try:
                    val = win32api.GetFileVersionInfo(
                        path_str, f"\\StringFileInfo\\{lang:04X}{cp:04X}\\{key}"
                    )
                    if val and str(val).strip():
                        result[key] = str(val).strip()
                except Exception:
                    pass
    except Exception:
        pass
    return result


def extract_version_from_name(name: str) -> str:
    """Extract version like 2.43.1 or 2026.10.30 or 4.9 from folder/file name."""
    m = re.search(r"(?:^|[-_.\s])v?(\d{4}\.\d{1,2}\.\d{1,2}|\d+\.\d+(?:\.\d+){0,2})", name)
    if m:
        return m.group(1)
    return ""


def detect_local_version(app_path: Path, exe_path: Optional[Path], meta: Dict[str, Any]) -> str:
    """Multi-strategy local version detector."""
    # 1. Explicit version_file + regex
    vfile = meta.get("version_file")
    vregex = meta.get("version_regex")
    if vfile and vregex:
        fp = app_path / vfile
        if fp.is_file():
            try:
                txt = fp.read_text(encoding="utf-8", errors="ignore")[:8192]
                m = re.search(vregex, txt, re.I)
                if m:
                    return clean_version_str(m.group(1))
            except Exception:
                pass

    # 2. Explicit version_cmd (fast CLI tools like quarto, uv, pixi)
    vcmd = meta.get("version_cmd")
    if vcmd and app_path.is_dir():
        cmd = [str(app_path / vcmd[0])] + list(vcmd[1:])
        if Path(cmd[0]).is_file():
            try:
                r = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=3,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                out = (r.stdout + "\n" + r.stderr).strip()
                if vregex:
                    m = re.search(vregex, out, re.I)
                    if m:
                        return clean_version_str(m.group(1))
                elif out:
                    return clean_version_str(out.splitlines()[0])
            except Exception:
                pass

    # 3. Windows PE VersionInfo from exe
    if exe_path and exe_path.is_file() and exe_path.suffix.lower() == ".exe":
        vinfo = get_exe_version_info(exe_path)
        for key in ("ProductVersion", "FileVersion", "fixed_product_version", "fixed_file_version"):
            raw = vinfo.get(key, "")
            cleaned = clean_version_str(raw)
            if cleaned and cleaned.lower() not in ("trunk", "0.0.0", "1.0.0.0", "0.0"):
                if meta.get("pe_compact_minor"):
                    raw_nums = re.findall(r"\d+", raw)
                    if len(raw_nums) >= 3 and len(raw_nums[1]) == 1 and len(raw_nums[2]) == 1:
                        compact = f"{raw_nums[0]}.{raw_nums[1]}{raw_nums[2]}"
                        if len(raw_nums) >= 4 and raw_nums[3] != "0":
                            compact += f".{raw_nums[3]}"
                        return compact
                return cleaned
        for key in ("ProductVersion", "FileVersion", "fixed_product_version", "fixed_file_version"):
            cleaned = clean_version_str(vinfo.get(key, ""))
            if cleaned:
                return cleaned

    # 4. Version from folder name or exe filename
    from_dir = extract_version_from_name(app_path.name)
    if from_dir:
        return from_dir
    if exe_path:
        from_exe = extract_version_from_name(exe_path.stem)
        if from_exe:
            return from_exe

    # 5. Check README / ChangeLog header
    if app_path.is_dir():
        for doc in ("README.txt", "Readme.txt", "README.md", "ChangeLog.txt", "ChangeLog.md"):
            fp = app_path / doc
            if fp.is_file():
                try:
                    txt = fp.read_text(encoding="utf-8", errors="ignore")[:1500]
                    m = re.search(r"(?:Version|Release|ES-DE release:)\s*[:\r\n\s]*v?(\d+\.\d+(?:\.\d+)?)", txt, re.I)
                    if m:
                        return clean_version_str(m.group(1))
                except Exception:
                    pass

    return ""


def _is_shim_exe(exe_path: Path) -> bool:
    if not exe_path.is_file() or exe_path.suffix.lower() != ".exe":
        return False
    vi = get_exe_version_info(exe_path)
    joined = (vi.get("ProductName", "") + " " + vi.get("FileDescription", "")).lower()
    return "shimgen" in joined or "chocolatey shim" in joined or "scoop shim" in joined


def find_primary_exe(app_path: Path, meta: Dict[str, Any]) -> Optional[Path]:
    """Locate the main executable or launcher for an app."""
    if app_path.is_file():
        return app_path

    preferred = meta.get("exe")
    if preferred is not None:
        if preferred == "":
            return None
        p = app_path / preferred
        if p.is_file():
            return p

    # Fallback heuristic: scan top-level and 1-level deep executables
    candidates: List[Path] = []
    try:
        for f in sorted(app_path.iterdir()):
            if f.is_file() and f.suffix.lower() in (".exe", ".bat", ".cmd"):
                candidates.append(f)
    except Exception:
        return None

    # Always also look into bin/ or matching subfolder so we can bypass top-level shims
    for sub in sorted(app_path.iterdir()):
        if sub.is_dir() and sub.name.lower() in ("bin", app_path.name.lower()):
            try:
                for f in sorted(sub.iterdir()):
                    if f.is_file() and f.suffix.lower() == ".exe":
                        candidates.append(f)
            except Exception:
                pass

    # Prefer matching folder name, avoid uninstaller/updater/cli/shims
    folder_low = app_path.name.lower()
    def score(p: Path) -> Tuple[int, str]:
        nl = p.stem.lower()
        s = 0
        if p.suffix.lower() == ".exe":
            s -= 10
        if nl == folder_low or folder_low.startswith(nl) or nl.startswith(folder_low):
            s -= 20
        if any(bad in nl for bad in ("unins", "update", "setup", "helper", "crash", "elevate", "cli", "proxy", "cmd")):
            s += 30
        if _is_shim_exe(p):
            s += 40
        if "64" in nl:
            s -= 2
        return (s, nl)

    if candidates:
        candidates.sort(key=score)
        return candidates[0]
    return None


def extract_exe_icon(exe_path: Optional[Path], app_id: str) -> Optional[str]:
    """
    Extract high-resolution PNG icon from an .exe file using PrivateExtractIconsW / ExtractIconEx
    and save to static/icons/{app_id}.png. Returns relative URL or None.
    """
    if not exe_path or not exe_path.is_file() or exe_path.suffix.lower() != ".exe":
        return None

    out_path = ICONS_DIR / f"{app_id}.png"
    if out_path.is_file() and out_path.stat().st_size > 200:
        return f"/static/icons/{app_id}.png"

    try:
        user32 = ctypes.windll.user32
        hicon = wintypes.HICON()
        icon_id = wintypes.UINT()
        # Try 128x128 first, fallback to 64x64 then 48x48
        extracted = False
        for size in (128, 64, 48, 32):
            count = user32.PrivateExtractIconsW(
                str(exe_path), 0, size, size, ctypes.byref(hicon), ctypes.byref(icon_id), 1, 0
            )
            if count > 0 and hicon.value:
                extracted = True
                icon_size = size
                break

        if not extracted:
            large, small = win32gui.ExtractIconEx(str(exe_path), 0, 1)
            if large:
                hicon = wintypes.HICON(large[0])
                icon_size = 32
                extracted = True
                for h in small:
                    win32gui.DestroyIcon(h)
            elif small:
                hicon = wintypes.HICON(small[0])
                icon_size = 16
                extracted = True

        if not extracted or not hicon.value:
            return None

        try:
            hdc_screen = win32gui.GetDC(0)
            hdc = win32ui.CreateDCFromHandle(hdc_screen)
            hbmp = win32ui.CreateBitmap()
            hbmp.CreateCompatibleBitmap(hdc, icon_size, icon_size)
            hdc_mem = hdc.CreateCompatibleDC()
            hdc_mem.SelectObject(hbmp)

            # Clear to transparent/black
            win32gui.DrawIconEx(
                hdc_mem.GetHandleOutput(),
                0,
                0,
                hicon.value,
                icon_size,
                icon_size,
                0,
                0,
                win32con.DI_NORMAL,
            )

            bmpinfo = hbmp.GetInfo()
            bmpstr = hbmp.GetBitmapBits(True)
            img = Image.frombuffer(
                "RGBA",
                (bmpinfo["bmWidth"], bmpinfo["bmHeight"]),
                bmpstr,
                "raw",
                "BGRA",
                0,
                1,
            )

            # If alpha channel is all zero (legacy 24-bit icon), reconstruct alpha from mask
            if img.getextrema()[3][1] == 0:
                hbmp_mask = win32ui.CreateBitmap()
                hbmp_mask.CreateCompatibleBitmap(hdc, icon_size, icon_size)
                hdc_mask = hdc.CreateCompatibleDC()
                hdc_mask.SelectObject(hbmp_mask)
                hdc_mask.FillSolidRect((0, 0, icon_size, icon_size), 0xFFFFFF)
                win32gui.DrawIconEx(
                    hdc_mask.GetHandleOutput(),
                    0,
                    0,
                    hicon.value,
                    icon_size,
                    icon_size,
                    0,
                    0,
                    win32con.DI_MASK,
                )
                mask_bits = hbmp_mask.GetBitmapBits(True)
                mask_img = Image.frombuffer(
                    "RGBA",
                    (icon_size, icon_size),
                    mask_bits,
                    "raw",
                    "BGRA",
                    0,
                    1,
                ).convert("L")
                # Mask white (255) = transparent, black (0) = opaque
                alpha = mask_img.point(lambda p: 255 - p)
                img.putalpha(alpha)
                hdc_mask.DeleteDC()
                win32gui.DeleteObject(hbmp_mask.GetHandle())

            img.save(out_path, "PNG")

            hdc_mem.DeleteDC()
            hdc.DeleteDC()
            win32gui.ReleaseDC(0, hdc_screen)
            win32gui.DeleteObject(hbmp.GetHandle())
            return f"/static/icons/{app_id}.png"
        finally:
            win32gui.DestroyIcon(hicon.value)
    except Exception:
        return None


def compute_size_and_stats(path: Path) -> Tuple[int, int, float]:
    """Return (total_bytes, file_count, latest_mtime) quickly."""
    if path.is_file():
        st = path.stat()
        return st.st_size, 1, st.st_mtime

    total_bytes = 0
    file_count = 0
    latest_mtime = path.stat().st_mtime
    try:
        stack = [str(path)]
        while stack:
            cur = stack.pop()
            try:
                with os.scandir(cur) as it:
                    for entry in it:
                        try:
                            if entry.is_symlink():
                                continue
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            else:
                                st = entry.stat(follow_symlinks=False)
                                total_bytes += st.st_size
                                file_count += 1
                                if st.st_mtime > latest_mtime:
                                    latest_mtime = st.st_mtime
                        except OSError:
                            continue
            except OSError:
                continue
    except OSError:
        pass
    return total_bytes, file_count, latest_mtime


def format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    for unit in ("KB", "MB", "GB", "TB"):
        num_bytes /= 1024.0
        if num_bytes < 1024.0:
            return f"{num_bytes:.1f} {unit}"
    return f"{num_bytes:.1f} PB"


def load_saved_db() -> Dict[str, Any]:
    if DB_PATH.is_file():
        try:
            return json.loads(DB_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"apps": {}, "settings": {"github_token": "", "theme": "cyber"}}


def save_db(db: Dict[str, Any]) -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp = DB_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(db, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(DB_PATH)


def scan_all_apps(compute_sizes: bool = True, extract_icons: bool = True) -> Dict[str, Any]:
    """
    Scan c:\\portable_apps, merge with CATALOG and user overrides in apps_db.json,
    detect real local versions, icons, local cached screenshots, and folder stats.
    """
    db = load_saved_db()
    existing_apps: Dict[str, Any] = db.get("apps", {})
    found_keys = set()

    entries = sorted(APPS_ROOT.iterdir(), key=lambda p: p.name.lower())
    for entry in entries:
        folder_name = entry.name
        if folder_name in IGNORED_DIRS:
            continue
        if entry.is_file() and entry.suffix.lower() not in (".exe",):
            continue

        found_keys.add(folder_name)
        app_id = sanitize_id(folder_name)
        catalog_meta = CATALOG.get(folder_name, {})
        saved = existing_apps.get(folder_name, {})
        # Purge previously auto-saved Chocolatey/Scoop shim metadata if encountered
        if saved.get("name") and "shimgen" in saved["name"].lower():
            saved = {}

        # Merge priority: saved user edits > catalog_meta > auto-detected
        merged_meta = {**catalog_meta}
        exe_path = find_primary_exe(entry, catalog_meta)
        if saved.get("exe_rel"):
            custom_exe = entry / saved["exe_rel"] if entry.is_dir() else entry
            if custom_exe.is_file() and not _is_shim_exe(custom_exe):
                exe_path = custom_exe

        local_ver = detect_local_version(entry, exe_path, merged_meta)
        if saved.get("manual_version"):
            local_ver = saved["manual_version"]

        # Auto-info from exe if not in catalog
        auto_name = folder_name
        auto_desc = f"位于 `{folder_name}` 的绿色免安装便携应用程序。"
        if not catalog_meta and exe_path and exe_path.suffix.lower() == ".exe" and not _is_shim_exe(exe_path):
            vi = get_exe_version_info(exe_path)
            if vi.get("ProductName"):
                auto_name = vi["ProductName"]
            if vi.get("FileDescription"):
                auto_desc = vi["FileDescription"]

        # Icon extraction
        icon_url = saved.get("icon_url")
        if extract_icons:
            extracted = extract_exe_icon(exe_path, app_id)
            if extracted:
                icon_url = extracted
        # Special case: check ArtCraft app PNG icons inside folder if exe icon failed
        if not icon_url and entry.is_dir():
            for cand in entry.glob("*.ico"):
                icon_url = None
                break

        # Gather local cached screenshots in static/screenshots/{app_id}_*
        local_shots: List[str] = []
        for sf in sorted(SCREENSHOTS_DIR.glob(f"{app_id}__*")):
            if sf.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                local_shots.append(f"/static/screenshots/{sf.name}")

        # Merge screenshots: local cached/uploaded first, then saved remote, then catalog remote
        remote_shots = saved.get("remote_screenshots")
        if remote_shots is None:
            remote_shots = list(catalog_meta.get("screenshots", []))

        # Size & stats
        if compute_sizes or "size_bytes" not in saved:
            size_bytes, file_count, mtime = compute_size_and_stats(entry)
        else:
            size_bytes = saved.get("size_bytes", 0)
            file_count = saved.get("file_count", 0)
            mtime = saved.get("mtime", entry.stat().st_mtime)

        exe_rel = ""
        if exe_path:
            exe_rel = exe_path.name if entry.is_file() else str(exe_path.relative_to(entry))

        app_record = {
            "id": app_id,
            "folder": folder_name,
            "path": str(entry),
            "is_single_file": entry.is_file(),
            "exe_rel": exe_rel,
            "exe_path": str(exe_path) if exe_path else "",
            "name": saved.get("name") or catalog_meta.get("name") or auto_name,
            "subtitle": saved.get("subtitle") or catalog_meta.get("subtitle") or "便携免安装应用程序",
            "category": saved.get("category") or catalog_meta.get("category") or "system",
            "tags": saved.get("tags") if saved.get("tags") is not None else list(catalog_meta.get("tags", ["便携版"])),
            "homepage": saved.get("homepage") if saved.get("homepage") is not None else catalog_meta.get("homepage", ""),
            "repo_url": saved.get("repo_url") if saved.get("repo_url") is not None else catalog_meta.get("repo_url", ""),
            "github_repo": saved.get("github_repo") if saved.get("github_repo") is not None else catalog_meta.get("github_repo", ""),
            "update_source": saved.get("update_source") or catalog_meta.get("update_source", "github_release" if catalog_meta.get("github_repo") else "none"),
            "update_url": saved.get("update_url") if saved.get("ai_imported") else (catalog_meta.get("update_url") or saved.get("update_url", "")),
            "update_regex": saved.get("update_regex") if saved.get("ai_imported") else (catalog_meta.get("update_regex") or saved.get("update_regex", "")),
            "ai_imported": bool(saved.get("ai_imported", False)),
            "license": saved.get("license") or catalog_meta.get("license", "Unknown"),
            "tech_stack": saved.get("tech_stack") or catalog_meta.get("tech_stack", "Windows Portable"),
            "accent": saved.get("accent") or catalog_meta.get("accent", "#00f0ff"),
            "summary": saved.get("summary") or catalog_meta.get("summary") or auto_desc,
            "description": saved.get("description") or catalog_meta.get("description") or auto_desc,
            "features": saved.get("features") if saved.get("features") is not None else list(catalog_meta.get("features", [])),
            "use_cases": saved.get("use_cases") or catalog_meta.get("use_cases", ""),
            "notes": saved.get("notes", ""),
            "favorite": bool(saved.get("favorite", False)),
            "launch_count": int(saved.get("launch_count", 0)),
            "last_launched": saved.get("last_launched"),
            "local_version": local_ver,
            "manual_version": saved.get("manual_version", ""),
            "icon_url": icon_url or "",
            "local_screenshots": local_shots,
            "remote_screenshots": remote_shots,
            "size_bytes": size_bytes,
            "size_human": format_size(size_bytes),
            "file_count": file_count,
            "mtime": mtime,
            # Preserve latest update check fields
            "latest_version": saved.get("latest_version", ""),
            "update_status": saved.get("update_status", "unchecked"),  # unchecked | up_to_date | update_available | ahead | unknown | error
            "release_url": saved.get("release_url", ""),
            "release_notes": saved.get("release_notes", ""),
            "release_date": saved.get("release_date", ""),
            "last_checked": saved.get("last_checked"),
            "check_error": saved.get("check_error", ""),
        }
        existing_apps[folder_name] = app_record

    # Remove entries whose folders were deleted on disk
    for k in list(existing_apps.keys()):
        if k not in found_keys:
            del existing_apps[k]

    db["apps"] = existing_apps
    db["last_scan"] = time.time()
    save_db(db)
    return db
