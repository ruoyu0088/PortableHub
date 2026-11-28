"""
PortableHub - Windows 快捷方式 (.lnk) 批量生成与同步引擎
使用纯 Unicode 的 Windows COM IShellLinkW + IPersistFile 接口（不受系统 ANSI/日文区域设置影响），
将便携应用的主启动程序统一在 C:\\portable_apps\\shortcuts\\ 中生成标准 .lnk 快捷方式，
供 Flow Launcher / Everything / 开始菜单快速索引与一键启动。
"""
import re
from pathlib import Path
from typing import Any, Dict, List, Set

import pythoncom
from win32com.shell import shell

from scanner import APPS_ROOT

SHORTCUTS_DIR = APPS_ROOT / "shortcuts"

# Folders whose primary exe is a pure headless CLI binary (launching via Flow Launcher just flashes a console)
CLI_ONLY_FOLDERS: Set[str] = {
    "bin",
    "scripts",
    "quarto",
    "imagemagick",
    "clink",
}


def _safe_shortcut_name(app: Dict[str, Any]) -> str:
    """Create a clean, concise, Flow-Launcher-friendly .lnk filename."""
    name = (app.get("name") or app.get("folder") or "App").strip()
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


def create_shortcut_for_app(app: Dict[str, Any]) -> Dict[str, Any]:
    """Create or update a single app's .lnk shortcut in C:\\portable_apps\\shortcuts\\."""
    exe_str = app.get("exe_path") or ""
    if not exe_str or not Path(exe_str).is_file():
        raise ValueError("该应用没有配置有效的可执行文件")

    SHORTCUTS_DIR.mkdir(parents=True, exist_ok=True)
    target = Path(exe_str).resolve()

    pythoncom.CoInitialize()
    try:
        existing = _scan_existing_targets()
        norm_t = _norm_path(str(target))
        existed = norm_t in existing
        lnk_path = existing[norm_t] if existed else (SHORTCUTS_DIR / f"{_safe_shortcut_name(app)}.lnk")

        desc = f"{app.get('name', '')} - {app.get('subtitle', '')}".strip(" -")
        _write_lnk(
            lnk_path=lnk_path,
            target_path=target,
            working_dir=target.parent,
            description=desc,
        )
        return {
            "ok": True,
            "action": "updated" if existed else "created",
            "shortcut_path": str(lnk_path),
            "shortcut_name": lnk_path.name,
            "target": str(target),
        }
    finally:
        pythoncom.CoUninitialize()


def create_all_shortcuts(apps: List[Dict[str, Any]], include_cli: bool = False) -> Dict[str, Any]:
    """
    Create or update .lnk shortcuts for all launchable apps in C:\\portable_apps\\shortcuts\\,
    plus a shortcut for PortableHub itself.
    """
    SHORTCUTS_DIR.mkdir(parents=True, exist_ok=True)
    created: List[str] = []
    updated: List[str] = []
    skipped: List[Dict[str, str]] = []

    pythoncom.CoInitialize()
    try:
        existing = _scan_existing_targets()

        for app in apps:
            folder = app.get("folder", "")
            exe_str = app.get("exe_path") or ""
            if not exe_str or not Path(exe_str).is_file():
                skipped.append({"name": app.get("name", folder), "reason": "无可执行文件"})
                continue
            if not include_cli and (folder in CLI_ONLY_FOLDERS or app.get("is_cli_tool") or app.get("source_container") == "bin"):
                skipped.append({"name": app.get("name", folder), "reason": "纯命令行工具(已跳过)"})
                continue

            target = Path(exe_str).resolve()
            norm_t = _norm_path(str(target))
            existed = norm_t in existing
            lnk_path = existing[norm_t] if existed else (SHORTCUTS_DIR / f"{_safe_shortcut_name(app)}.lnk")
            desc = f"{app.get('name', '')} - {app.get('subtitle', '')}".strip(" -")

            try:
                _write_lnk(
                    lnk_path=lnk_path,
                    target_path=target,
                    working_dir=target.parent,
                    description=desc,
                )
                existing[norm_t] = lnk_path
                if existed:
                    updated.append(lnk_path.name)
                else:
                    created.append(lnk_path.name)
            except Exception as e:
                skipped.append({"name": app.get("name", folder), "reason": str(e)})

        # Also create/update a shortcut for PortableHub launcher itself
        launcher_bat = APPS_ROOT / "启动软件管理器.bat"
        if launcher_bat.is_file():
            norm_b = _norm_path(str(launcher_bat))
            existed = norm_b in existing
            lnk_path = existing[norm_b] if existed else (SHORTCUTS_DIR / "PortableHub.lnk")
            try:
                _write_lnk(
                    lnk_path=lnk_path,
                    target_path=launcher_bat,
                    working_dir=APPS_ROOT,
                    description="PortableHub - 本机免安装便携应用程序管理指挥台",
                    icon_path=r"%SystemRoot%\System32\shell32.dll",
                    icon_index=13,
                )
                if existed:
                    updated.append(lnk_path.name)
                else:
                    created.append(lnk_path.name)
            except Exception:
                pass

        return {
            "ok": True,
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
