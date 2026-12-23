"""
PortableHub - Windows 快捷方式 (.lnk) 批量生成与同步引擎
使用纯 Unicode 的 Windows COM IShellLinkW + IPersistFile 接口（不受系统 ANSI/日文区域设置影响），
按当前界面语言 (zh / en / ja) 将便携应用的主启动程序统一在 <apps_root>\\shortcuts\\ 中生成标准 .lnk 快捷方式，
供 Flow Launcher / Everything / 开始菜单快速索引与一键启动。
"""
import re
from pathlib import Path
from typing import Any, Dict, List

import pythoncom
from win32com.shell import shell

from .catalog_data import get_cli_only_folders
from .scanner import APPS_ROOT, BASE_DIR, STATIC_DIR

SHORTCUTS_DIR = APPS_ROOT / "shortcuts"

_SUPPORTED_LANGS = ("zh", "en", "ja")

_SELF_SHORTCUT_DESC = {
    "zh": "PortableHub - 本机免安装便携应用程序管理指挥台",
    "en": "PortableHub - Local Command Center for Windows Portable Apps",
    "ja": "PortableHub - Windows ポータブルアプリ管理コマンドセンター",
}

_ERR_NO_EXE = {
    "zh": "该应用没有配置有效的可执行文件",
    "en": "No valid executable configured for this application",
    "ja": "有効な実行ファイルが設定されていません",
}

_SKIP_NO_EXE = {
    "zh": "无可执行文件",
    "en": "No executable",
    "ja": "実行ファイルなし",
}

_SKIP_CLI = {
    "zh": "纯命令行工具(已跳过)",
    "en": "CLI tool (skipped)",
    "ja": "CLIツール（スキップ）",
}


def _norm_lang(lang: str) -> str:
    lg = (lang or "zh").strip().lower()
    return lg if lg in _SUPPORTED_LANGS else "zh"


def _localized_app_name(app: Dict[str, Any], lang: str = "zh") -> str:
    lg = _norm_lang(lang)
    i18n = app.get("i18n") if isinstance(app.get("i18n"), dict) else {}
    blk = i18n.get(lg) if isinstance(i18n.get(lg), dict) else {}
    return str(blk.get("name") or app.get("name") or app.get("folder") or "App").strip()


def _localized_app_subtitle(app: Dict[str, Any], lang: str = "zh") -> str:
    lg = _norm_lang(lang)
    i18n = app.get("i18n") if isinstance(app.get("i18n"), dict) else {}
    blk = i18n.get(lg) if isinstance(i18n.get(lg), dict) else {}
    val = blk.get("subtitle")
    if isinstance(val, str) and val.strip():
        return val.strip()
    return str(app.get("subtitle") or "").strip()


def _safe_shortcut_name(app: Dict[str, Any], lang: str = "zh") -> str:
    """Create a clean, concise, Flow-Launcher-friendly .lnk filename using the current language."""
    name = _localized_app_name(app, lang)
    # Keep concise primary name before parentheticals (full name & subtitle go into Description)
    if "(" in name:
        base = name.split("(", 1)[0].strip()
        if len(base) >= 3:
            name = base
    # Replace Windows illegal filename chars
    name = re.sub(r'[<>:"/\\|?*]+', " ", name)
    name = re.sub(r"\s+", " ", name).strip(" .")
    return name or app.get("folder", "App")


def _norm_path(p: str) -> str:
    try:
        return str(Path(p).resolve()).lower()
    except Exception:
        return (p or "").strip().lower()


def _read_lnk_target(lnk_path: Path) -> str:
    """Read TargetPath from an existing .lnk via Unicode IShellLinkW."""
    link = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink,
        None,
        pythoncom.CLSCTX_INPROC_SERVER,
        shell.IID_IShellLink,
    )
    pf = link.QueryInterface(pythoncom.IID_IPersistFile)
    pf.Load(str(lnk_path))
    target, _ = link.GetPath(shell.SLGP_RAWPATH)
    return target or ""


def _scan_existing_targets() -> Dict[str, Path]:
    """Map normalized TargetPath -> existing .lnk Path to prevent duplicates."""
    existing: Dict[str, Path] = {}
    if not SHORTCUTS_DIR.is_dir():
        return existing
    for f in SHORTCUTS_DIR.glob("*.lnk"):
        try:
            tp = _read_lnk_target(f)
            if tp:
                existing[_norm_path(tp)] = f
        except Exception:
            continue
    return existing


def _write_lnk(
    lnk_path: Path,
    target_path: Path,
    working_dir: Path,
    description: str = "",
    icon_path: str = "",
    icon_index: int = 0,
) -> None:
    """Write a .lnk file using full UTF-16 Unicode IShellLinkW + IPersistFile."""
    link = pythoncom.CoCreateInstance(
        shell.CLSID_ShellLink,
        None,
        pythoncom.CLSCTX_INPROC_SERVER,
        shell.IID_IShellLink,
    )
    link.SetPath(str(target_path))
    link.SetWorkingDirectory(str(working_dir))
    if description:
        link.SetDescription(description[:240])
    if icon_path:
        link.SetIconLocation(icon_path, icon_index)
    elif target_path.suffix.lower() == ".exe":
        link.SetIconLocation(str(target_path), 0)

    pf = link.QueryInterface(pythoncom.IID_IPersistFile)
    pf.Save(str(lnk_path), 0)


def _resolve_lnk_path(existing: Dict[str, Path], norm_t: str, desired_name: str) -> tuple[Path, bool, Path | None]:
    """Return (target_lnk_path, existed, old_path_to_remove_if_renamed)."""
    desired_path = SHORTCUTS_DIR / f"{desired_name}.lnk"
    if norm_t in existing:
        old_path = existing[norm_t]
        if old_path.name.lower() != desired_path.name.lower():
            return desired_path, True, old_path
        return old_path, True, None
    return desired_path, False, None


def create_shortcut_for_app(app: Dict[str, Any], lang: str = "zh") -> Dict[str, Any]:
    """Create or update a single app's .lnk shortcut in <apps_root>\\shortcuts\\ using `lang`."""
    lg = _norm_lang(lang)
    exe_str = app.get("exe_path") or ""
    if not exe_str or not Path(exe_str).is_file():
        raise ValueError(_ERR_NO_EXE[lg])

    SHORTCUTS_DIR.mkdir(parents=True, exist_ok=True)
    target = Path(exe_str).resolve()

    pythoncom.CoInitialize()
    try:
        existing = _scan_existing_targets()
        norm_t = _norm_path(str(target))
        desired_name = _safe_shortcut_name(app, lg)
        lnk_path, existed, old_path = _resolve_lnk_path(existing, norm_t, desired_name)

        loc_name = _localized_app_name(app, lg)
        loc_sub = _localized_app_subtitle(app, lg)
        desc = f"{loc_name} - {loc_sub}".strip(" -")
        _write_lnk(
            lnk_path=lnk_path,
            target_path=target,
            working_dir=target.parent,
            description=desc,
        )
        if old_path and old_path.is_file() and old_path.resolve() != lnk_path.resolve():
            try:
                old_path.unlink()
            except OSError:
                pass
        return {
            "ok": True,
            "action": "updated" if existed else "created",
            "lang": lg,
            "shortcut_path": str(lnk_path),
            "shortcut_name": lnk_path.name,
            "description": desc,
            "target": str(target),
        }
    finally:
        pythoncom.CoUninitialize()


def create_all_shortcuts(apps: List[Dict[str, Any]], include_cli: bool = False, lang: str = "zh") -> Dict[str, Any]:
    """
    Create or update .lnk shortcuts for all launchable apps in <apps_root>\\shortcuts\\
    using the active UI language (`lang`), plus a shortcut for PortableHub itself.
    """
    lg = _norm_lang(lang)
    SHORTCUTS_DIR.mkdir(parents=True, exist_ok=True)
    created: List[str] = []
    updated: List[str] = []
    skipped: List[Dict[str, str]] = []

    pythoncom.CoInitialize()
    try:
        existing = _scan_existing_targets()
        cli_only_folders = get_cli_only_folders()

        for app in apps:
            folder = app.get("folder", "")
            loc_name = _localized_app_name(app, lg)
            exe_str = app.get("exe_path") or ""
            if not exe_str or not Path(exe_str).is_file():
                skipped.append({"name": loc_name, "reason": _SKIP_NO_EXE[lg]})
                continue
            if not include_cli and (folder in cli_only_folders or app.get("is_cli_tool") or app.get("source_container") == "bin"):
                skipped.append({"name": loc_name, "reason": _SKIP_CLI[lg]})
                continue

            target = Path(exe_str).resolve()
            norm_t = _norm_path(str(target))
            desired_name = _safe_shortcut_name(app, lg)
            lnk_path, existed, old_path = _resolve_lnk_path(existing, norm_t, desired_name)
            loc_sub = _localized_app_subtitle(app, lg)
            desc = f"{loc_name} - {loc_sub}".strip(" -")

            try:
                _write_lnk(
                    lnk_path=lnk_path,
                    target_path=target,
                    working_dir=target.parent,
                    description=desc,
                )
                if old_path and old_path.is_file() and old_path.resolve() != lnk_path.resolve():
                    try:
                        old_path.unlink()
                    except OSError:
                        pass
                existing[norm_t] = lnk_path
                if existed:
                    updated.append(lnk_path.name)
                else:
                    created.append(lnk_path.name)
            except Exception as e:
                skipped.append({"name": loc_name, "reason": str(e)})

        # Also create/update a shortcut for PortableHub launcher itself
        desktop_bat = BASE_DIR / "start_desktop.bat"
        legacy_bat = APPS_ROOT / "启动软件管理器.bat"
        launcher_bat = desktop_bat if desktop_bat.is_file() else legacy_bat
        if launcher_bat.is_file():
            norm_b = _norm_path(str(launcher_bat))
            existed = norm_b in existing
            lnk_path = existing[norm_b] if existed else (SHORTCUTS_DIR / "PortableHub.lnk")
            ico_file = STATIC_DIR / "portablehub_icon.ico"
            try:
                _write_lnk(
                    lnk_path=lnk_path,
                    target_path=launcher_bat,
                    working_dir=launcher_bat.parent,
                    description=_SELF_SHORTCUT_DESC[lg],
                    icon_path=str(ico_file) if ico_file.is_file() else r"%SystemRoot%\System32\shell32.dll",
                    icon_index=0 if ico_file.is_file() else 13,
                )
                if existed:
                    updated.append(lnk_path.name)
                else:
                    created.append(lnk_path.name)
            except Exception:
                pass

        return {
            "ok": True,
            "lang": lg,
            "shortcuts_dir": str(SHORTCUTS_DIR),
            "created_count": len(created),
            "updated_count": len(updated),
            "skipped_count": len(skipped),
            "total_synced": len(created) + len(updated),
            "created": created,
            "updated": updated,
            "skipped": skipped,
        }
    finally:
        pythoncom.CoUninitialize()
