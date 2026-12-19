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

from .catalog_data import (
    get_bin_suites,
    get_catalog,
    get_catalog_mtime,
    get_ignored_dirs,
    get_multi_app_dirs,
)

BASE_DIR = Path(__file__).resolve().parent.parent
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


def normalize_token(s: str) -> str:
    """
    Normalize a folder name, exe stem, or PE ProductName into a version/arch-agnostic
    identity token so renamed or version-suffixed folders still match the same app.
    """
    if not s:
        return ""
    t = s.lower().strip()
    # Strip trailing .exe / .bat / .cmd
    t = re.sub(r"\.(?:exe|bat|cmd)$", "", t)
    # Remove version numbers like 2.43.1, 2026.10.30, v4.9, 4.9p (treat _ as separator too!)
    t = re.sub(r"(?:^|[-_.\s])v?\d{4}\.\d{1,2}\.\d{1,2}(?=$|[-_.\s])", "", t)
    t = re.sub(r"(?:^|[-_.\s])v?\d+(?:\.\d+)+p?(?=$|[-_.\s])", "", t)
    # Remove common portable / arch / edition suffixes (loop in case multiple consecutive suffixes)
    suffix_pat = re.compile(
        r"(?:^|[-_.\s])(?:portable|light|lite|win64|win32|windows|x64|x86|amd64|arm64|64bit|32bit|setup|installer|release|nightly|clone|desktop|gui|qt|cli|suite|application|app)(?=$|[-_.\s])"
    )
    while True:
        nt = suffix_pat.sub("", t)
        if nt == t:
            break
        t = nt
    # Remove trailing standalone 64 / 32 / _p / -p (e.g., mpc-hc64, WinBin2Iso_p, AutoHotkey64)
    t = re.sub(r"(?:[_-]p|64|32)$", "", t)
    # Keep only lowercase alphanumeric characters
    t = re.sub(r"[^a-z0-9]+", "", t)
    return t


_CATALOG_INDEX_CACHE: Tuple[float, Optional[Dict[str, Dict[str, str]]]] = (-1.0, None)


def _get_catalog_indexes() -> Dict[str, Dict[str, str]]:
    global _CATALOG_INDEX_CACHE
    mtime = get_catalog_mtime()
    if _CATALOG_INDEX_CACHE[1] is not None and _CATALOG_INDEX_CACHE[0] == mtime:
        return _CATALOG_INDEX_CACHE[1]
    catalog = get_catalog()
    by_exe: Dict[str, str] = {}
    by_name: Dict[str, str] = {}
    by_dir: Dict[str, str] = {}
    for k, meta in catalog.items():
        exe = meta.get("exe") or ""
        if exe:
            nt = normalize_token(Path(exe).stem)
            if nt and nt not in by_exe:
                by_exe[nt] = k
        nm = normalize_token(meta.get("name", ""))
        if nm and nm not in by_name:
            by_name[nm] = k
        dk = normalize_token(k.split("::")[-1])
        if dk and dk not in by_dir:
            by_dir[dk] = k
    idx = {"exe": by_exe, "name": by_name, "dir": by_dir}
    _CATALOG_INDEX_CACHE = (mtime, idx)
    return idx


def match_catalog_entry(
    entry_key: str,
    exe_path: Optional[Path],
    pe_info: Dict[str, str],
    suite_catalog_key: str = "",
) -> Tuple[str, Dict[str, Any]]:
    """
    Match a discovered app against external catalog.json using multi-dimensional identity
    (exact key -> suite hint -> normalized exe -> PE ProductName -> normalized folder).
    """
    catalog = get_catalog()
    if entry_key in catalog:
        return entry_key, catalog[entry_key]
    if suite_catalog_key and suite_catalog_key in catalog:
        return suite_catalog_key, catalog[suite_catalog_key]

    idx = _get_catalog_indexes()
    if exe_path:
        nt_exe = normalize_token(exe_path.stem)
        if nt_exe and nt_exe in idx["exe"]:
            ck = idx["exe"][nt_exe]
            return ck, catalog[ck]
    pn = pe_info.get("ProductName", "")
    if pn and "shimgen" not in pn.lower():
        nt_pn = normalize_token(pn)
        if nt_pn and nt_pn in idx["name"]:
            ck = idx["name"][nt_pn]
            return ck, catalog[ck]
        if nt_pn and nt_pn in idx["dir"]:
            ck = idx["dir"][nt_pn]
            return ck, catalog[ck]

    raw_name = entry_key.split("::")[-1]
    nt_dir = normalize_token(raw_name)
    if nt_dir and nt_dir in idx["dir"]:
        ck = idx["dir"][nt_dir]
        return ck, catalog[ck]
    if nt_dir and nt_dir in idx["name"]:
        ck = idx["name"][nt_dir]
        return ck, catalog[ck]
    return "", {}


def compute_identity_tokens(
    entry_key: str,
    exe_path: Optional[Path],
    pe_info: Dict[str, str],
    source_container: str = "",
) -> List[str]:
    """Compute stable identity tokens (exe / PE ProductName / normalized dir) for rename & dedup matching."""
    tokens: List[str] = []
    if exe_path:
        nt_exe = normalize_token(exe_path.stem)
        if nt_exe:
            tokens.append(f"exe:{nt_exe}")
    pn = pe_info.get("ProductName", "")
    if pn and "shimgen" not in pn.lower():
        nt_pn = normalize_token(pn)
        if nt_pn and len(nt_pn) >= 3:
            tokens.append(f"pe:{nt_pn}")
    if source_container:
        sub = normalize_token(entry_key.split("::")[-1])
        if sub:
            tokens.append(f"suite:{source_container}:{sub}")
    else:
        nt_dir = normalize_token(entry_key)
        if nt_dir and len(nt_dir) >= 3:
            tokens.append(f"dir:{nt_dir}")
    # Preserve order while deduplicating
    seen = set()
    return [t for t in tokens if not (t in seen or seen.add(t))]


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

    # 2. Explicit version_cmd (fast CLI tools like quarto, uv, pixi, pandoc, mpatch, ffprobe)
    vcmd = meta.get("version_cmd")
    if vcmd and app_path.is_dir():
        cmd = [str(app_path / vcmd[0])] + list(vcmd[1:])
        if Path(cmd[0]).is_file():
            try:
                r = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=5,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                )
                out = (r.stdout + "\n" + r.stderr).strip()
                if vregex:
                    m = re.search(vregex, out, re.I)
                    if m:
                        grp = next((g for g in m.groups() if g), m.group(0))
                        return clean_version_str(grp)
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


def _probe_cli_version(exe_path: Path) -> str:
    """Safely run `--version` on standalone CLI tools inside multi-app dirs (e.g., bin/)."""
    if not exe_path.is_file() or exe_path.suffix.lower() != ".exe":
        return ""
    for flag in ("--version", "-V"):
        try:
            r = subprocess.run(
                [str(exe_path), flag],
                capture_output=True,
                text=True,
                timeout=3,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
            out = (r.stdout + "\n" + r.stderr).strip()
            if out:
                first_lines = "\n".join(out.splitlines()[:3])
                m = re.search(r"(?:^|[\s/vV])(\d{4}\.\d{1,2}\.\d{1,2}|\d+\.\d+(?:\.\d+){0,2})", first_lines)
                if m:
                    return clean_version_str(m.group(1))
        except Exception:
            continue
    return ""


def discover_multi_app_dir(container_dir: Path) -> List[Dict[str, Any]]:
    """
    Split a multi-app toolbox directory (such as `bin/`) into distinct logical apps:
    1. Group known multi-binary suites via BIN_SUITES (ImageMagick, FFmpeg, uv, Pandoc, mpatch, etc.)
    2. Group remaining executables that share the same non-empty PE ProductName
    3. Treat every remaining standalone .exe as its own independent app entry (`bin::<norm_stem>`)
    """
    container_name = container_dir.name
    exes: List[Path] = []
    try:
        for f in sorted(container_dir.iterdir(), key=lambda x: x.name.lower()):
            if f.is_file() and f.suffix.lower() == ".exe":
                exes.append(f)
    except OSError:
        return []

    targets: List[Dict[str, Any]] = []
    used: set = set()

    # 1. Known suites (loaded from config/app_config.json)
    for suite_id, cfg in get_bin_suites().items():
        members_set = {m.lower() for m in cfg.get("members", set())}
        matched = [f for f in exes if f.stem.lower() in members_set and f not in used]
        if not matched:
            continue
        for m in matched:
            used.add(m)

        # Pick primary exe
        primary: Optional[Path] = None
        pref_names = [cfg.get("primary", "")] + list(cfg.get("fallback_primaries", []))
        for pn in pref_names:
            if not pn:
                continue
            cand = next((f for f in matched if f.name.lower() == pn.lower()), None)
            if cand:
                primary = cand
                break
        if primary is None:
            primary = matched[0]

        targets.append(
            {
                "entry_key": f"{container_name}::{suite_id}",
                "path": container_dir,
                "exe_path": primary,
                "member_exes": [f.name for f in matched],
                "member_paths": matched,
                "source_container": container_name,
                "suite_catalog_key": cfg.get("catalog_key", ""),
                "is_cli_tool": True,
            }
        )

    # 2. Remaining .exe files: group by shared PE ProductName if multiple share the same ProductName
    remaining = [f for f in exes if f not in used]
    pe_groups: Dict[str, List[Path]] = {}
    pe_cache: Dict[Path, Dict[str, str]] = {}
    standalone: List[Path] = []

    for f in remaining:
        vi = get_exe_version_info(f)
        pe_cache[f] = vi
        pn = (vi.get("ProductName") or "").strip()
        if pn and "shimgen" not in pn.lower():
            key = normalize_token(pn)
            if key:
                pe_groups.setdefault(key, []).append(f)
                continue
        standalone.append(f)

    for grp_key, files in pe_groups.items():
        if len(files) >= 2:
            # Prefer exe matching group key or largest
            files_sorted = sorted(
                files,
                key=lambda x: (0 if normalize_token(x.stem) == grp_key else 1, -x.stat().st_size),
            )
            primary = files_sorted[0]
            targets.append(
                {
                    "entry_key": f"{container_name}::{grp_key}",
                    "path": container_dir,
                    "exe_path": primary,
                    "member_exes": [f.name for f in files],
                    "member_paths": files,
                    "source_container": container_name,
                    "suite_catalog_key": "",
                    "is_cli_tool": True,
                }
            )
        else:
            standalone.extend(files)

    # 3. Remaining standalone .exe tools inside bin/
    for f in sorted(standalone, key=lambda x: x.name.lower()):
        norm = normalize_token(f.stem) or sanitize_id(f.stem).lower()
        targets.append(
            {
                "entry_key": f"{container_name}::{norm}",
                "path": container_dir,
                "exe_path": f,
                "member_exes": [f.name],
                "member_paths": [f],
                "source_container": container_name,
                "suite_catalog_key": "",
                "is_cli_tool": True,
            }
        )

    return targets


def discover_all_targets() -> List[Dict[str, Any]]:
    """Discover all top-level portable apps AND individual apps inside multi-app dirs (config/app_config.json)."""
    ignored_dirs = get_ignored_dirs()
    multi_app_dirs = get_multi_app_dirs()
    targets: List[Dict[str, Any]] = []
    entries = sorted(APPS_ROOT.iterdir(), key=lambda p: p.name.lower())
    for entry in entries:
        folder_name = entry.name
        if folder_name in ignored_dirs:
            continue
        if entry.is_file() and entry.suffix.lower() not in (".exe",):
            continue
        if entry.is_dir() and folder_name in multi_app_dirs:
            targets.extend(discover_multi_app_dir(entry))
            continue
        targets.append(
            {
                "entry_key": folder_name,
                "path": entry,
                "exe_path": None,
                "member_exes": [],
                "member_paths": [],
                "source_container": "",
                "suite_catalog_key": "",
                "is_cli_tool": False,
            }
        )
    return targets


def _record_exists_on_disk(record: Dict[str, Any]) -> bool:
    """Check whether an existing DB record still exists on disk."""
    p = Path(record.get("path", ""))
    if not p.exists():
        return False
    if record.get("source_container"):
        ep = Path(record.get("exe_path", ""))
        return ep.is_file()
    return True


def _strong_tokens(tokens: List[str]) -> set:
    """Return high-confidence identity tokens (exe & PE ProductName) safe for rename migration."""
    return {t for t in tokens if t.startswith(("exe:", "pe:"))}


def scan_apps(
    only_new: bool = False,
    compute_sizes: bool = True,
    extract_icons: bool = True,
) -> Dict[str, Any]:
    """
    Scan c:\\portable_apps (including multi-app toolboxes like `bin/`).
    - Uses multi-dimensional identity fingerprinting (exe stem, PE ProductName, normalized dir)
      so renamed/version-suffixed folders still match catalog metadata AND migrate user edits!
    - When `only_new=True`, skips all already-tracked apps (instant incremental scan) and only
      scans newly added apps (plus migrates renamed folders whose old path disappeared).
    Returns: {"db": db, "added": [...], "migrated": [...], "removed": [...]}
    """
    db = load_saved_db()
    existing_apps: Dict[str, Any] = db.get("apps", {})

    # Backfill identity tokens on legacy existing records so rename matching works seamlessly
    missing_old_keys: Dict[str, Dict[str, Any]] = {}
    for k, rec in existing_apps.items():
        if not rec.get("identity_tokens"):
            ep = Path(rec["exe_path"]) if rec.get("exe_path") else None
            vi = get_exe_version_info(ep) if ep and ep.is_file() else {}
            rec["identity_tokens"] = compute_identity_tokens(k, ep, vi, rec.get("source_container", ""))
        if not _record_exists_on_disk(rec):
            missing_old_keys[k] = rec

    targets = discover_all_targets()
    found_keys = {t["entry_key"] for t in targets}
    top_level_catalog_names = set()

    # Check if we have split multi-app entries — if so, retire legacy monolithic container key (e.g. "bin")
    multi_app_dirs = get_multi_app_dirs()
    retired_containers = [
        c for c in multi_app_dirs if c in existing_apps and any(k.startswith(f"{c}::") for k in found_keys)
    ]

    added_list: List[Dict[str, str]] = []
    migrated_list: List[Dict[str, str]] = []
    removed_list: List[str] = []
    migrated_old_keys_used: set = set()

    # Track top-level names to disambiguate duplicate suite inside bin/ (e.g., ImageMagick vs ImageMagick (bin))
    for k, rec in existing_apps.items():
        if not rec.get("source_container") and rec.get("name"):
            top_level_catalog_names.add(rec["name"].lower())

    for target in targets:
        entry_key = target["entry_key"]
        entry: Path = target["path"]
        source_container: str = target["source_container"]
        is_multi_child = bool(source_container)

        # FAST PATH for incremental scan (`only_new=True`): skip already tracked entries completely!
        if only_new and entry_key in existing_apps:
            continue

        saved = existing_apps.get(entry_key, {})
        # Purge previously auto-saved Chocolatey/Scoop shim metadata if encountered
        if saved.get("name") and "shimgen" in saved["name"].lower():
            saved = {}

        # Determine primary executable BEFORE catalog match so exe/PE fingerprints work!
        if is_multi_child:
            exe_path: Optional[Path] = target["exe_path"]
        else:
            # Preliminary catalog hint by exact folder name first, else heuristic exe finder
            prelim_meta = get_catalog().get(entry_key, {})
            exe_path = find_primary_exe(entry, prelim_meta)
            if saved.get("exe_rel"):
                custom_exe = entry / saved["exe_rel"] if entry.is_dir() else entry
                if custom_exe.is_file() and not _is_shim_exe(custom_exe):
                    exe_path = custom_exe

        pe_info = (
            get_exe_version_info(exe_path)
            if exe_path and exe_path.is_file() and exe_path.suffix.lower() == ".exe" and not _is_shim_exe(exe_path)
            else {}
        )

        # Multi-dimensional catalog lookup (folder -> suite -> exe -> PE ProductName -> normalized dir)
        matched_cat_key, catalog_meta = match_catalog_entry(
            entry_key, exe_path, pe_info, suite_catalog_key=target["suite_catalog_key"]
        )
        # If matched catalog specifies a better exe inside a normal folder (e.g. FreeCAD -> bin\FreeCAD.exe), honor it
        if not is_multi_child and not saved.get("exe_rel") and catalog_meta.get("exe"):
            cand_exe = entry / catalog_meta["exe"] if entry.is_dir() else entry
            if cand_exe.is_file():
                exe_path = cand_exe
                if exe_path.suffix.lower() == ".exe" and not _is_shim_exe(exe_path):
                    pe_info = get_exe_version_info(exe_path)

        id_tokens = compute_identity_tokens(entry_key, exe_path, pe_info, source_container=source_container)
        is_brand_new = entry_key not in existing_apps
        migrated_from = ""

        # If this is a new folder key, check if it's actually a RENAMED / UPGRADED version of a disappeared app!
        if is_brand_new and not is_multi_child and missing_old_keys:
            cur_strong = _strong_tokens(id_tokens)
            for old_k, old_rec in missing_old_keys.items():
                if old_k in migrated_old_keys_used or old_rec.get("source_container"):
                    continue
                old_strong = _strong_tokens(old_rec.get("identity_tokens", []))
                if cur_strong and old_strong and (cur_strong & old_strong):
                    saved = dict(old_rec)
                    # Clear old path/version-tied fields so new folder & new version are detected freshly
                    saved.pop("exe_rel", None)
                    saved.pop("manual_version", None)
                    migrated_from = old_k
                    migrated_old_keys_used.add(old_k)
                    break

        app_id = sanitize_id(entry_key)
        merged_meta = {**catalog_meta}

        local_ver = detect_local_version(entry, exe_path, merged_meta)
        if not local_ver and is_multi_child and exe_path:
            local_ver = _probe_cli_version(exe_path)
        if saved.get("manual_version"):
            local_ver = saved["manual_version"]

        # Auto-info from exe if not in catalog
        display_fallback = entry_key.split("::")[-1] if is_multi_child else entry_key
        auto_name = display_fallback
        auto_desc = (
            f"位于 `{source_container}/` 工具箱目录中的便携命令行程序（主程序 `{exe_path.name}`）。"
            if is_multi_child and exe_path
            else f"位于 `{entry_key}` 的绿色免安装便携应用程序。"
        )
        if not catalog_meta and pe_info:
            if pe_info.get("ProductName"):
                auto_name = pe_info["ProductName"]
            if pe_info.get("FileDescription"):
                auto_desc = pe_info["FileDescription"]

        # Disambiguate name if same tool also exists as standalone folder (e.g. bin::imagemagick vs imagemagick)
        resolved_name = saved.get("name") or catalog_meta.get("name") or auto_name
        if is_multi_child and not saved.get("name"):
            if resolved_name.lower() in top_level_catalog_names or (
                matched_cat_key and matched_cat_key in found_keys and matched_cat_key != entry_key
            ):
                resolved_name = f"{resolved_name} ({source_container})"
        elif not is_multi_child:
            top_level_catalog_names.add(resolved_name.lower())

        # Icon extraction
        icon_url = saved.get("icon_url")
        if extract_icons:
            extracted = extract_exe_icon(exe_path, app_id)
            if extracted:
                icon_url = extracted

        # Gather local cached screenshots in static/screenshots/{app_id}_*
        local_shots: List[str] = []
        for sf in sorted(SCREENSHOTS_DIR.glob(f"{app_id}__*")):
            if sf.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
                local_shots.append(f"/static/screenshots/{sf.name}")
        if migrated_from and saved.get("local_screenshots"):
            for s in saved["local_screenshots"]:
                if s not in local_shots:
                    local_shots.append(s)

        # Merge screenshots: local cached/uploaded first, then saved remote, then catalog remote
        remote_shots = saved.get("remote_screenshots")
        if remote_shots is None:
            remote_shots = list(catalog_meta.get("screenshots", []))

        # Size & stats
        if is_multi_child:
            member_paths: List[Path] = target["member_paths"]
            size_bytes = sum(p.stat().st_size for p in member_paths if p.is_file())
            file_count = len(member_paths)
            mtime = max((p.stat().st_mtime for p in member_paths if p.is_file()), default=entry.stat().st_mtime)
        elif compute_sizes or "size_bytes" not in saved or migrated_from:
            size_bytes, file_count, mtime = compute_size_and_stats(entry)
        else:
            size_bytes = saved.get("size_bytes", 0)
            file_count = saved.get("file_count", 0)
            mtime = saved.get("mtime", entry.stat().st_mtime)

        exe_rel = ""
        if exe_path:
            exe_rel = exe_path.name if entry.is_file() else str(exe_path.relative_to(entry))

        # Deep-merge trilingual i18n metadata (catalog base + saved user/AI overrides)
        merged_i18n: Dict[str, Dict[str, Any]] = {}
        cat_i18n = catalog_meta.get("i18n") if isinstance(catalog_meta.get("i18n"), dict) else {}
        sav_i18n = saved.get("i18n") if isinstance(saved.get("i18n"), dict) else {}
        for lg in ("zh", "en", "ja"):
            c_blk = cat_i18n.get(lg) if isinstance(cat_i18n.get(lg), dict) else {}
            s_blk = sav_i18n.get(lg) if isinstance(sav_i18n.get(lg), dict) else {}
            if c_blk or s_blk:
                merged_i18n[lg] = {**c_blk, **s_blk}

        app_record = {
            "id": app_id,
            "folder": entry_key,
            "path": str(entry),
            "source_container": source_container,
            "member_exes": target["member_exes"],
            "is_cli_tool": bool(target["is_cli_tool"] or saved.get("is_cli_tool", False)),
            "is_single_file": entry.is_file() or (is_multi_child and len(target["member_exes"]) == 1),
            "identity_tokens": id_tokens,
            "exe_rel": exe_rel,
            "exe_path": str(exe_path) if exe_path else "",
            "name": resolved_name,
            "subtitle": saved.get("subtitle")
            or catalog_meta.get("subtitle")
            or (f"位于 {source_container}/ 的便携命令行工具" if is_multi_child else "便携免安装应用程序"),
            "category": saved.get("category") or catalog_meta.get("category") or ("dev" if is_multi_child else "system"),
            "tags": saved.get("tags")
            if saved.get("tags") is not None
            else list(catalog_meta.get("tags", ["CLI", source_container] if is_multi_child else ["便携版"])),
            "homepage": saved.get("homepage") if saved.get("homepage") is not None else catalog_meta.get("homepage", ""),
            "repo_url": saved.get("repo_url") if saved.get("repo_url") is not None else catalog_meta.get("repo_url", ""),
            "github_repo": saved.get("github_repo") if saved.get("github_repo") is not None else catalog_meta.get("github_repo", ""),
            "update_source": saved.get("update_source")
            or catalog_meta.get("update_source", "github_release" if catalog_meta.get("github_repo") else "none"),
            "update_url": saved.get("update_url")
            if saved.get("ai_imported")
            else (catalog_meta.get("update_url") or saved.get("update_url", "")),
            "update_regex": saved.get("update_regex")
            if saved.get("ai_imported")
            else (catalog_meta.get("update_regex") or saved.get("update_regex", "")),
            "ai_imported": bool(saved.get("ai_imported", False)),
            "license": saved.get("license") or catalog_meta.get("license", "Unknown"),
            "tech_stack": saved.get("tech_stack") or catalog_meta.get("tech_stack", "Windows Portable"),
            "accent": saved.get("accent") or catalog_meta.get("accent", "#00f0ff"),
            "summary": saved.get("summary") or catalog_meta.get("summary") or auto_desc,
            "description": saved.get("description") or catalog_meta.get("description") or auto_desc,
            "features": saved.get("features") if saved.get("features") is not None else list(catalog_meta.get("features", [])),
            "use_cases": saved.get("use_cases") or catalog_meta.get("use_cases", ""),
            "i18n": merged_i18n,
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
            "update_status": saved.get("update_status", "unchecked"),
            "release_url": saved.get("release_url", ""),
            "release_notes": saved.get("release_notes", ""),
            "release_date": saved.get("release_date", ""),
            "last_checked": saved.get("last_checked"),
            "check_error": saved.get("check_error", ""),
            "vt_report": saved.get("vt_report"),
        }
        existing_apps[entry_key] = app_record

        if migrated_from:
            migrated_list.append({"from": migrated_from, "to": entry_key, "name": resolved_name})
        elif is_brand_new:
            added_list.append({"folder": entry_key, "name": resolved_name})

    # Clean up migrated old keys & retired monolithic multi-app container keys (e.g. legacy "bin")
    for old_k in migrated_old_keys_used:
        existing_apps.pop(old_k, None)
    for c_key in retired_containers:
        existing_apps.pop(c_key, None)

    # In full scan mode, also prune entries whose folders/exes were deleted on disk
    if not only_new:
        for k in list(existing_apps.keys()):
            if k not in found_keys:
                removed_list.append(existing_apps[k].get("name", k))
                del existing_apps[k]

    db["apps"] = existing_apps
    db["last_scan"] = time.time()
    save_db(db)
    return {
        "db": db,
        "added": added_list,
        "migrated": migrated_list,
        "removed": removed_list,
    }


def refresh_app_local_state(item: Dict[str, Any]) -> Dict[str, Any]:
    """
    Re-detect an existing app's live local version (and primary exe if replaced on disk,
    e.g. rufus-4.9p.exe -> rufus-4.16p.exe) right before an update check.
    """
    entry = Path(item.get("path", ""))
    if not entry.exists():
        return {}

    entry_key = item.get("folder", entry.name)
    source_container = item.get("source_container", "")
    is_multi_child = bool(source_container)

    exe_path: Optional[Path] = Path(item["exe_path"]) if item.get("exe_path") else None
    if not is_multi_child and (not exe_path or not exe_path.is_file()):
        prelim_meta = get_catalog().get(entry_key, {})
        exe_path = find_primary_exe(entry, prelim_meta)

    pe_info = (
        get_exe_version_info(exe_path)
        if exe_path and exe_path.is_file() and exe_path.suffix.lower() == ".exe" and not _is_shim_exe(exe_path)
        else {}
    )
    _, catalog_meta = match_catalog_entry(entry_key, exe_path, pe_info)

    local_ver = detect_local_version(entry, exe_path, catalog_meta)
    if not local_ver and is_multi_child and exe_path:
        local_ver = _probe_cli_version(exe_path)
    if item.get("manual_version"):
        local_ver = item["manual_version"]

    updates: Dict[str, Any] = {}
    if local_ver:
        updates["local_version"] = local_ver
    if exe_path and exe_path.is_file():
        updates["exe_path"] = str(exe_path)
        updates["exe_rel"] = exe_path.name if entry.is_file() else str(exe_path.relative_to(entry))
        try:
            updates["mtime"] = max(item.get("mtime", 0), exe_path.stat().st_mtime)
        except OSError:
            pass
    if entry.is_file():
        try:
            sz = entry.stat().st_size
            updates["size_bytes"] = sz
            updates["size_human"] = format_size(sz)
        except OSError:
            pass
    return updates


def scan_all_apps(compute_sizes: bool = True, extract_icons: bool = True) -> Dict[str, Any]:
    """Backwards-compatible full scan returning the updated db dict."""
    return scan_apps(only_new=False, compute_sizes=compute_sizes, extract_icons=extract_icons)["db"]
