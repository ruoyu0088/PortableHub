"""Trilingual i18n loader for PortableHub Desktop UI (zh / en / ja).

Parses the shared `static/i18n.js` message catalog once so Web and Desktop
editions stay 100% synchronized across all 350+ keys, plus adds desktop-only
labels (inspector drawer, theme/font/shortcut dialogs, etc.).
"""

from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Any, Dict, List

SUPPORTED_LANGS = ("zh", "en", "ja")

_DESKTOP_EXTRA: Dict[str, Dict[str, str]] = {
    "zh": {
        "dt_app_title": "PORTABLE // HUB",
        "dt_view_grid": "卡片",
        "dt_view_list": "列表",
        "dt_inspector_toggle": "切换右侧详情面板",
        "dt_shortcuts_help": "快捷键说明 (?)",
        "dt_select_app_hint": "点击左侧任意应用卡片或列表项，在此查看截图、安全体检与一键自动更新。",
        "dt_open_dc": "DoubleCmd",
        "dt_open_exp": "资源管理器",
        "dt_open_dc_tip": "使用 Double Commander 打开所在目录",
        "dt_open_exp_tip": "使用 Windows 资源管理器打开并定位文件",
        "dt_copy_path_tip": "点击复制完整路径",
        "dt_status_ready": "就绪 · 按 Ctrl+K 呼出快速启动器 · 按 / 搜索",
        "dt_status_apps": "{shown} / {total} 款应用",
        "dt_browse_json": "浏览选择 JSON 文件...",
        "dt_browse_img": "选择图片上传...",
        "dt_settings_note_fonts": "字体与 12 套配色主题可直接在顶部标题栏切换（支持实时热重载，无需重启）。",
        "dt_settings_theme_btn": "打开 12 套配色主题...",
        "dt_settings_font_btn": "打开字体与字号设置...",
        "dt_sc_group_nav": "全局导航与搜索",
        "dt_sc_group_launcher": "Flow Launcher 快速启动器 (Ctrl+K)",
        "dt_sc_open_launcher": "呼出 / 关闭快速启动器",
        "dt_sc_focus_search": "聚焦搜索框",
        "dt_sc_toggle_inspector": "展开 / 收起右侧详情面板",
        "dt_sc_help": "打开快捷键列表",
        "dt_sc_enter": "直接运行列表首项 / 选中项",
        "dt_sc_tab": "展开选中应用的操作菜单 (Action Menu)",
        "dt_sc_dc": "用 Double Commander 打开目录",
        "dt_sc_exp": "用系统资源管理器打开位置",
        "dt_sc_upd": "检查更新 / 一键自动更新 (Shift)",
        "dt_sc_alt_num": "一键直达第 1~9 项",
        "dt_btn_refresh": "刷新",
        "dt_btn_scan_all": "全量重扫",
        "dt_btn_clear": "清空",
        "dt_no_preview": "暂无本地缓存截图",
        "dt_vt_manual_title": "记录 VirusTotal 官网结果",
        "dt_vt_malicious": "报毒引擎数 (malicious)",
        "dt_vt_total": "总引擎数 (total)",
        "dt_vt_record_ok": "已记录 VirusTotal 核验结果: {m}/{tot}",
    },
    "en": {
        "dt_app_title": "PORTABLE // HUB",
        "dt_view_grid": "Cards",
        "dt_view_list": "List",
        "dt_inspector_toggle": "Toggle Detail Inspector",
        "dt_shortcuts_help": "Keyboard Shortcuts (?)",
        "dt_select_app_hint": "Select any app on the left to inspect screenshots, security audit, and 1-click auto-update.",
        "dt_open_dc": "DoubleCmd",
        "dt_open_exp": "Explorer",
        "dt_open_dc_tip": "Open folder in Double Commander",
        "dt_open_exp_tip": "Reveal file in Windows Explorer",
        "dt_copy_path_tip": "Click to copy full path",
        "dt_status_ready": "Ready · Ctrl+K Quick Launcher · / Search",
        "dt_status_apps": "{shown} / {total} apps",
        "dt_browse_json": "Browse JSON File...",
        "dt_browse_img": "Browse Image to Upload...",
        "dt_settings_note_fonts": "Switch among 12+ themes and configure UI/Mono fonts anytime from the top titlebar (zero-restart live reload).",
        "dt_settings_theme_btn": "Open Theme Picker...",
        "dt_settings_font_btn": "Open Font Settings...",
        "dt_sc_group_nav": "Global Navigation & Search",
        "dt_sc_group_launcher": "Flow Launcher Quick Palette (Ctrl+K)",
        "dt_sc_open_launcher": "Toggle Quick Launcher",
        "dt_sc_focus_search": "Focus Search Box",
        "dt_sc_toggle_inspector": "Toggle Right Detail Inspector",
        "dt_sc_help": "Open Keyboard Shortcuts",
        "dt_sc_enter": "Launch #1 / selected app immediately",
        "dt_sc_tab": "Open Action Menu for selected app",
        "dt_sc_dc": "Open folder in Double Commander",
        "dt_sc_exp": "Reveal location in Windows Explorer",
        "dt_sc_upd": "Check Update / Auto-Update (Shift)",
        "dt_sc_alt_num": "Quick launch item #1–#9",
        "dt_btn_refresh": "Refresh",
        "dt_btn_scan_all": "Full Rescan",
        "dt_btn_clear": "Clear",
        "dt_no_preview": "No local cached screenshot",
        "dt_vt_manual_title": "Record VirusTotal Result",
        "dt_vt_malicious": "Detections (malicious)",
        "dt_vt_total": "Total Engines",
        "dt_vt_record_ok": "Saved VirusTotal score: {m}/{tot}",
    },
    "ja": {
        "dt_app_title": "PORTABLE // HUB",
        "dt_view_grid": "カード",
        "dt_view_list": "一覧",
        "dt_inspector_toggle": "詳細パネルの表示切替",
        "dt_shortcuts_help": "ショートカット一覧 (?)",
        "dt_select_app_hint": "左のアプリを選択すると、スクリーンショット・セキュリティ検査・ワンクリック自動更新を表示します。",
        "dt_open_dc": "DoubleCmd",
        "dt_open_exp": "エクスプローラー",
        "dt_open_dc_tip": "Double Commander でフォルダを開く",
        "dt_open_exp_tip": "Windows エクスプローラーで場所を開く",
        "dt_copy_path_tip": "クリックでフルパスをコピー",
        "dt_status_ready": "準備完了 · Ctrl+K ランチャー · / 検索",
        "dt_status_apps": "{shown} / {total} 件のアプリ",
        "dt_browse_json": "JSON ファイルを選択...",
        "dt_browse_img": "アップロード画像を選択...",
        "dt_settings_note_fonts": "12種類以上のテーマとフォント設定は上部タイトルバーから即座に変更できます（再起動不要）。",
        "dt_settings_theme_btn": "テーマピッカーを開く...",
        "dt_settings_font_btn": "フォント設定を開く...",
        "dt_sc_group_nav": "ナビゲーション・検索",
        "dt_sc_group_launcher": "Flow Launcher 風ランチャー (Ctrl+K)",
        "dt_sc_open_launcher": "クイックランチャーを開く / 閉じる",
        "dt_sc_focus_search": "検索ボックスにフォーカス",
        "dt_sc_toggle_inspector": "右側の詳細パネルを開閉",
        "dt_sc_help": "ショートカット一覧を表示",
        "dt_sc_enter": "先頭 / 選択中のアプリを即起動",
        "dt_sc_tab": "操作メニュー (Action Menu) を開く",
        "dt_sc_dc": "Double Commander でフォルダを開く",
        "dt_sc_exp": "エクスプローラーで場所を開く",
        "dt_sc_upd": "更新確認 / 自動更新 (Shift)",
        "dt_sc_alt_num": "1〜9番目を即実行",
        "dt_btn_refresh": "再読込",
        "dt_btn_scan_all": "フル再スキャン",
        "dt_btn_clear": "クリア",
        "dt_no_preview": "ローカルにキャッシュされた画像なし",
        "dt_vt_manual_title": "VirusTotal 公式結果を記録",
        "dt_vt_malicious": "検出エンジン数 (malicious)",
        "dt_vt_total": "総エンジン数 (total)",
        "dt_vt_record_ok": "VirusTotal 結果を記録しました: {m}/{tot}",
    },
}


def _load_web_i18n_messages() -> Dict[str, Dict[str, str]]:
    """Extract zh/en/ja string tables from static/i18n.js cleanly."""
    out: Dict[str, Dict[str, str]] = {lg: dict(_DESKTOP_EXTRA[lg]) for lg in SUPPORTED_LANGS}
    js_path = Path(__file__).resolve().parent.parent / "web" / "static" / "i18n.js"
    if not js_path.is_file():
        return out
    src = js_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(
        r"\bzh:\s*\{([\s\S]*?)\n  \},\n\n  en:\s*\{([\s\S]*?)\n  \},\n\n  ja:\s*\{([\s\S]*?)\n  \},\n\};",
        src,
    )
    if not m:
        return out
    line_re = re.compile(r'^\s+([a-z0-9_]+):\s*(["\'](?:\\.|[^"\'\\])*["\']),?\s*$')
    for idx, lg in enumerate(SUPPORTED_LANGS, 1):
        for raw_line in m.group(idx).splitlines():
            lm = line_re.match(raw_line)
            if not lm:
                continue
            key, literal = lm.group(1), lm.group(2)
            try:
                val = ast.literal_eval(literal)
                if isinstance(val, str):
                    out[lg][key] = val
            except Exception:
                pass
    return out


MESSAGES: Dict[str, Dict[str, str]] = _load_web_i18n_messages()


def tr(lang: str, key: str, **params: Any) -> str:
    lg = lang if lang in SUPPORTED_LANGS else "zh"
    val = MESSAGES.get(lg, {}).get(key)
    if val is None:
        val = MESSAGES.get("zh", {}).get(key, key)
    if params:
        def _repl(match: re.Match) -> str:
            k = match.group(1)
            return str(params[k]) if k in params and params[k] is not None else match.group(0)
        return re.sub(r"\{([a-zA-Z0-9_]+)\}", _repl, val)
    return val


def get_cat_name(cat: Dict[str, Any], lang: str) -> str:
    if not cat:
        return ""
    ni = cat.get("name_i18n")
    if isinstance(ni, dict) and ni.get(lang):
        return str(ni[lang])
    return str(cat.get("name") or cat.get("id") or "")


def get_app_loc(app: Dict[str, Any], field: str, lang: str, fallback: str = "") -> str:
    if not app:
        return fallback
    i18n = app.get("i18n") if isinstance(app.get("i18n"), dict) else {}
    blk = i18n.get(lang) if isinstance(i18n.get(lang), dict) else {}
    if isinstance(blk.get(field), str) and blk[field].strip():
        return blk[field]
    if lang == "zh" and isinstance(app.get(field), str) and app[field].strip():
        return app[field]
    for fb in ("en" if lang == "ja" else "zh", "zh", "en", "ja"):
        b = i18n.get(fb) if isinstance(i18n.get(fb), dict) else {}
        if isinstance(b.get(field), str) and b[field].strip():
            return b[field]
    val = app.get(field)
    return val if isinstance(val, str) and val.strip() else fallback


def get_app_loc_list(app: Dict[str, Any], field: str, lang: str) -> List[str]:
    if not app:
        return []
    i18n = app.get("i18n") if isinstance(app.get("i18n"), dict) else {}
    blk = i18n.get(lang) if isinstance(i18n.get(lang), dict) else {}
    if isinstance(blk.get(field), list) and blk[field]:
        return [str(x) for x in blk[field]]
    if lang == "zh" and isinstance(app.get(field), list) and app[field]:
        return [str(x) for x in app[field]]
    for fb in ("en" if lang == "ja" else "zh", "zh", "en", "ja"):
        b = i18n.get(fb) if isinstance(i18n.get(fb), dict) else {}
        if isinstance(b.get(field), list) and b[field]:
            return [str(x) for x in b[field]]
    raw = app.get(field)
    return [str(x) for x in raw] if isinstance(raw, list) else []


def get_app_all_lang_text(app: Dict[str, Any]) -> str:
    if not app:
        return ""
    i18n = app.get("i18n")
    if not isinstance(i18n, dict):
        return ""
    parts: List[str] = []
    for lg in SUPPORTED_LANGS:
        b = i18n.get(lg)
        if not isinstance(b, dict):
            continue
        for k in ("subtitle", "summary", "description", "use_cases"):
            if b.get(k):
                parts.append(str(b[k]))
        if isinstance(b.get("tags"), list):
            parts.extend(str(x) for x in b["tags"])
    return " ".join(parts)


def get_auto_update_notes(app: Dict[str, Any], lang: str) -> str:
    if not app:
        return ""
    ni = app.get("auto_update_notes_i18n")
    if isinstance(ni, dict) and ni.get(lang):
        return str(ni[lang])
    return str(app.get("auto_update_notes") or "")


def get_action_loc(act: Dict[str, Any], field: str, lang: str) -> str:
    if not act:
        return ""
    ni = act.get(f"{field}_i18n")
    if isinstance(ni, dict) and ni.get(lang):
        return str(ni[lang])
    return str(act.get(field) or "")
