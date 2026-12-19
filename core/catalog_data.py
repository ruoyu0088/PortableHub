"""
PortableHub - 外部 JSON 配置与软件档案加载器
所有应用程序信息、分类、扫描忽略目录、多应用目录与套件分组规则均存放在
config/app_config.json 与 config/catalog.json 中（完全独立于 Python 源码）。
支持按文件修改时间自动热重载：编辑 JSON 后无需重启服务即可生效。
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
APP_CONFIG_PATH = CONFIG_DIR / "app_config.json"
CATALOG_PATH = CONFIG_DIR / "catalog.json"
AUTO_UPDATE_PATH = CONFIG_DIR / "auto_update.json"
LAUNCHER_ACTIONS_PATH = CONFIG_DIR / "launcher_actions.json"

_CONFIG_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_CATALOG_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_AUTO_UPDATE_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_LAUNCHER_ACTIONS_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})


def _read_json_cached(path: Path, cache: Tuple[float, Dict[str, Any]]) -> Tuple[float, Dict[str, Any]]:
    if not path.is_file():
        return (-1.0, {})
    mtime = path.stat().st_mtime
    if cache[0] == mtime:
        return cache
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return (mtime, data)
    except Exception:
        pass
    return cache


def get_app_config() -> Dict[str, Any]:
    global _CONFIG_CACHE
    _CONFIG_CACHE = _read_json_cached(APP_CONFIG_PATH, _CONFIG_CACHE)
    return _CONFIG_CACHE[1]


def get_catalog() -> Dict[str, Any]:
    global _CATALOG_CACHE
    _CATALOG_CACHE = _read_json_cached(CATALOG_PATH, _CATALOG_CACHE)
    return _CATALOG_CACHE[1]


def get_catalog_mtime() -> float:
    return CATALOG_PATH.stat().st_mtime if CATALOG_PATH.is_file() else -1.0


def get_categories() -> List[Dict[str, Any]]:
    return list(get_app_config().get("categories", []))


def get_ignored_dirs() -> Set[str]:
    return set(get_app_config().get("ignored_dirs", ["PortableHub", ".git", "__pycache__"]))


def get_multi_app_dirs() -> Set[str]:
    return set(get_app_config().get("multi_app_dirs", []))


def get_cli_only_folders() -> Set[str]:
    return set(get_app_config().get("cli_only_folders", []))


def get_auto_update_recipes() -> Dict[str, Dict[str, Any]]:
    global _AUTO_UPDATE_CACHE
    _AUTO_UPDATE_CACHE = _read_json_cached(AUTO_UPDATE_PATH, _AUTO_UPDATE_CACHE)
    return dict(_AUTO_UPDATE_CACHE[1].get("recipes", {}))


def get_launcher_actions() -> List[Dict[str, Any]]:
    global _LAUNCHER_ACTIONS_CACHE
    _LAUNCHER_ACTIONS_CACHE = _read_json_cached(LAUNCHER_ACTIONS_PATH, _LAUNCHER_ACTIONS_CACHE)
    raw = _LAUNCHER_ACTIONS_CACHE[1].get("actions", [])
    return [dict(a) for a in raw if isinstance(a, dict) and a.get("id")]


def get_bin_suites() -> Dict[str, Dict[str, Any]]:
    raw = get_app_config().get("bin_suites", {})
    suites: Dict[str, Dict[str, Any]] = {}
    for k, v in raw.items():
        entry = dict(v)
        entry["members"] = {str(m).lower() for m in entry.get("members", [])}
        suites[k] = entry
    return suites
