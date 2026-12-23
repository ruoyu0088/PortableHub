"""
PortableHub - 外部 JSON 配置与软件档案加载器
分层架构（系统 Git 维护 vs 用户本地独立维护）:
- 系统维护（受 Git 管理）:
  - config/app_config.json        (分类、忽略目录、多应用目录与套件规则)
  - config/catalog.json           (内置软件知识库)
  - config/auto_update.json       (一键自动更新配方)
  - config/launcher_actions.json  (内置快速启动器动作)
- 用户维护（不入 Git，由 .gitignore 忽略）:
  - data/user_catalog.json        (用户新增/编辑/AI导入/外部合并的软件档案；可按需合并写入 config/catalog.json)

支持按文件修改时间自动热重载：编辑 JSON 后无需重启服务即可生效。
"""
import json
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

BASE_DIR = Path(__file__).resolve().parent.parent
CONFIG_DIR = BASE_DIR / "config"
DATA_DIR = BASE_DIR / "data"

APP_CONFIG_PATH = CONFIG_DIR / "app_config.json"
CATALOG_PATH = CONFIG_DIR / "catalog.json"  # Git-tracked system catalog
USER_CATALOG_PATH = DATA_DIR / "user_catalog.json"  # Git-ignored user-added/edited catalog
AUTO_UPDATE_PATH = CONFIG_DIR / "auto_update.json"
LAUNCHER_ACTIONS_PATH = CONFIG_DIR / "launcher_actions.json"

_CONFIG_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_SYS_CATALOG_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_USER_CATALOG_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_MERGED_CATALOG_CACHE: Tuple[Tuple[float, float], Dict[str, Any]] = ((-1.0, -1.0), {})
_AUTO_UPDATE_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})
_LAUNCHER_ACTIONS_CACHE: Tuple[float, Dict[str, Any]] = (-1.0, {})

PORTABLE_CATALOG_STR_FIELDS = (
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


def _merge_catalog_entry(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep-merge a user catalog entry on top of a system catalog entry without dropping other i18n langs."""
    merged = dict(base)
    for k, v in override.items():
        if k == "i18n" and isinstance(v, dict):
            base_i18n = merged.get("i18n") if isinstance(merged.get("i18n"), dict) else {}
            new_i18n: Dict[str, Any] = {
                lg: dict(blk) for lg, blk in base_i18n.items() if isinstance(blk, dict)
            }
            for lg, blk in v.items():
                if lg in ("zh", "en", "ja") and isinstance(blk, dict):
                    cur_blk = new_i18n.get(lg, {})
                    new_i18n[lg] = {**cur_blk, **{fk: fv for fk, fv in blk.items() if fv not in (None, "", [])}}
            merged["i18n"] = new_i18n
        elif v not in (None, ""):
            merged[k] = v
    return merged


def get_app_config() -> Dict[str, Any]:
    global _CONFIG_CACHE
    _CONFIG_CACHE = _read_json_cached(APP_CONFIG_PATH, _CONFIG_CACHE)
    return _CONFIG_CACHE[1]


def get_system_catalog() -> Dict[str, Any]:
    """Return ONLY the Git-tracked system catalog (config/catalog.json)."""
    global _SYS_CATALOG_CACHE
    _SYS_CATALOG_CACHE = _read_json_cached(CATALOG_PATH, _SYS_CATALOG_CACHE)
    return _SYS_CATALOG_CACHE[1]


def get_user_catalog() -> Dict[str, Any]:
    """Return ONLY the user-maintained catalog (data/user_catalog.json, gitignored)."""
    global _USER_CATALOG_CACHE
    _USER_CATALOG_CACHE = _read_json_cached(USER_CATALOG_PATH, _USER_CATALOG_CACHE)
    return _USER_CATALOG_CACHE[1]


def save_user_catalog(data: Dict[str, Any]) -> None:
    """Persist user-maintained software catalog to data/user_catalog.json (gitignored)."""
    global _USER_CATALOG_CACHE, _MERGED_CATALOG_CACHE
    USER_CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    sorted_data = {k: data[k] for k in sorted(data.keys(), key=lambda s: s.lower())}
    USER_CATALOG_PATH.write_text(json.dumps(sorted_data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    _USER_CATALOG_CACHE = (-1.0, {})
    _MERGED_CATALOG_CACHE = ((-1.0, -1.0), {})


def extract_portable_catalog_entry(item: Dict[str, Any]) -> Dict[str, Any]:
    """Extract clean, machine-independent software profile fields suitable for user_catalog.json / catalog.json."""
    out: Dict[str, Any] = {}
    for k in PORTABLE_CATALOG_STR_FIELDS:
        v = item.get(k)
        if v is not None and str(v).strip():
            out[k] = str(v).strip()

    exe_val = item.get("exe") or item.get("exe_rel") or ""
    if str(exe_val).strip():
        out["exe"] = str(exe_val).strip()

    tags = item.get("tags")
    if isinstance(tags, list):
        clean_tags = [str(t).strip() for t in tags if str(t).strip()]
        if clean_tags:
            out["tags"] = clean_tags

    feats = item.get("features")
    if isinstance(feats, list):
        clean_feats = [str(f).strip() for f in feats if str(f).strip()]
        if clean_feats:
            out["features"] = clean_feats

    raw_shots = item.get("screenshots") if "screenshots" in item else item.get("remote_screenshots")
    if isinstance(raw_shots, list):
        shots = [str(u).strip() for u in raw_shots if str(u).strip().startswith(("http://", "https://"))]
        if shots:
            out["screenshots"] = shots[:5]

    if isinstance(item.get("i18n"), dict):
        clean_i18n: Dict[str, Dict[str, Any]] = {}
        for lg in ("zh", "en", "ja"):
            blk = item["i18n"].get(lg)
            if isinstance(blk, dict):
                cleaned_blk = {fk: fv for fk, fv in blk.items() if fv not in (None, "", [])}
                if cleaned_blk:
                    clean_i18n[lg] = cleaned_blk
        if clean_i18n:
            out["i18n"] = clean_i18n

    return out


def upsert_user_catalog_entry(key: str, item: Dict[str, Any]) -> Dict[str, Any]:
    """Save or update a single app's user-edited/added profile in data/user_catalog.json (never touches Git)."""
    if not key or not key.strip():
        return {}
    entry = extract_portable_catalog_entry(item)
    if not entry:
        return {}
    user_cat = dict(get_user_catalog())
    existing = user_cat.get(key)
    merged = _merge_catalog_entry(existing, entry) if isinstance(existing, dict) else entry
    user_cat[key] = merged
    save_user_catalog(user_cat)
    return merged


def get_catalog() -> Dict[str, Any]:
    """Return effective catalog: Git-tracked config/catalog.json overlaid with data/user_catalog.json."""
    global _MERGED_CATALOG_CACHE
    sys_cat = get_system_catalog()
    user_cat = get_user_catalog()
    sig = (_SYS_CATALOG_CACHE[0], _USER_CATALOG_CACHE[0])
    if _MERGED_CATALOG_CACHE[0] == sig and _MERGED_CATALOG_CACHE[1]:
        return _MERGED_CATALOG_CACHE[1]

    if not user_cat:
        _MERGED_CATALOG_CACHE = (sig, sys_cat)
        return sys_cat

    merged: Dict[str, Any] = {k: dict(v) if isinstance(v, dict) else v for k, v in sys_cat.items()}
    lower_map = {k.lower(): k for k in merged.keys()}
    for uk, uv in user_cat.items():
        if not isinstance(uv, dict):
            continue
        target_k = uk if uk in merged else lower_map.get(uk.lower(), uk)
        if target_k in merged and isinstance(merged[target_k], dict):
            merged[target_k] = _merge_catalog_entry(merged[target_k], uv)
        else:
            merged[target_k] = dict(uv)
    _MERGED_CATALOG_CACHE = (sig, merged)
    return merged


def get_catalog_mtime() -> float:
    s_mt = CATALOG_PATH.stat().st_mtime if CATALOG_PATH.is_file() else -1.0
    u_mt = USER_CATALOG_PATH.stat().st_mtime if USER_CATALOG_PATH.is_file() else -1.0
    return s_mt + u_mt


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
