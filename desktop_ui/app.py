"""PortableHub Native Desktop Application Shell (imgui-bundle + imgui-kit)."""

from __future__ import annotations

import ctypes
import os
import sys
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from imgui_bundle import ImVec2, imgui
from imgui_kit import (
    DesktopApp,
    IconButton,
    MessageDialog,
    SearchInput,
    ShortcutDialog,
    SplitPane,
    StatusBadge,
    StatusBar,
    THEME_LABELS,
    ThemeConfig,
    Toolbar,
    ToolbarButton,
    accent_button,
    copy_text,
    hex_to_vec4,
    palette_from_dict,
    purple_button,
    register_theme,
    success_button,
    teal_button,
    tooltip,
    trim_label,
    u32,
    with_alpha,
)

from core.scanner import BASE_DIR, STATIC_DIR

from .backend import PortableHubBackend
from .i18n import (
    SUPPORTED_LANGS,
    get_app_all_lang_text,
    get_app_loc,
    get_app_loc_list,
    get_auto_update_notes,
    get_cat_name,
    tr,
)
from .launcher import FlowLauncherModal
from .modals import AiAssistModal, DetailInspector, EditAppModal, MergeTranslateModal, SettingsModal
from .textures import TextureCache
from .widgets import (
    BUILTIN_ICONS,
    compact_button,
    compact_icon_button,
    draw_bolt_icon,
    draw_bolt_small_icon,
    draw_external_link_icon,
    draw_grid_icon,
    draw_image_icon,
    draw_info_icon,
    draw_link_icon,
    draw_list_icon,
    draw_merge_icon,
    draw_play_small_icon,
    draw_shield_icon,
    draw_sparkle_icon,
    draw_star_filled_icon,
    draw_star_outline_icon,
)

# Register PortableHub's signature Cyber Obsidian palette into imgui-kit
CYBER_OBSIDIAN_PALETTE = palette_from_dict(
    "cyber_obsidian",
    {
        "bg": "#080D1A",
        "surface": "#0F172A",
        "surface_alt": "#1A2540",
        "input_bg": "#0B1222",
        "border": "#233554",
        "fg": "#F1F5F9",
        "fg_dim": "#94A3B8",
        "accent": "#00D4E6",
        "accent_hover": "#22E8FA",
        "accent_active": "#00A8B8",
        "cyan": "#00F0FF",
        "green": "#10B981",
        "red": "#FF2E93",
        "amber": "#F59E0B",
        "purple": "#A855F7",
        "teal": "#06B6D4",
        "gold": "#FBBF24",
    },
    display_name="Cyber Obsidian",
)
register_theme(CYBER_OBSIDIAN_PALETTE)
THEME_LABELS["cyber_obsidian"] = {
    "zh": "赛博暗夜 (Cyber)",
    "en": "Cyber Obsidian",
    "ja": "サイバー暗夜 (Cyber)",
}

DESKTOP_THEME_CONFIG = ThemeConfig(
    window_padding=(10.0, 8.0),
    frame_padding=(8.0, 4.5),
    item_spacing=(7.0, 6.0),
    item_inner_spacing=(5.0, 4.0),
    cell_padding=(6.0, 4.0),
    child_rounding=10.0,
    frame_rounding=7.0,
    popup_rounding=10.0,
    tab_rounding=7.0,
)

_ICON_PNG = STATIC_DIR / "portablehub_icon.png"
_ICON_ICO = STATIC_DIR / "portablehub_icon.ico"


def _ensure_app_icons() -> Tuple[str, str]:
    """Generate crisp 256x256 PNG + multi-size Windows ICO for both topbar and taskbar."""
    need_png = not _ICON_PNG.is_file()
    need_ico = not _ICON_ICO.is_file()
    if not need_png and not need_ico:
        return str(_ICON_PNG), str(_ICON_ICO)
    try:
        from PIL import Image, ImageDraw

        if need_png:
            # Render at 4x supersampling (1024 -> 256) for razor-sharp taskbar & HiDPI edges
            hi = 1024
            img_hi = Image.new("RGBA", (hi, hi), (0, 0, 0, 0))
            dr = ImageDraw.Draw(img_hi)
            dr.rounded_rectangle(
                (44, 44, hi - 44, hi - 44),
                radius=220,
                fill=(11, 18, 34, 255),
                outline=(0, 240, 255, 255),
                width=46,
            )
            hex_outer = [
                (512, 174),
                (805, 343),
                (805, 681),
                (512, 850),
                (219, 681),
                (219, 343),
            ]
            hex_inner = [
                (512, 224),
                (761, 368),
                (761, 656),
                (512, 800),
                (263, 656),
                (263, 368),
            ]
            dr.polygon(hex_outer, fill=(0, 240, 255, 255))
            dr.polygon(hex_inner, fill=(14, 52, 76, 255))
            dr.ellipse((392, 392, 632, 632), fill=(0, 240, 255, 255))
            img = img_hi.resize((256, 256), Image.Resampling.LANCZOS)
            _ICON_PNG.parent.mkdir(parents=True, exist_ok=True)
            img.save(_ICON_PNG, "PNG")
        else:
            img = Image.open(_ICON_PNG).convert("RGBA")

        if need_ico:
            _ICON_ICO.parent.mkdir(parents=True, exist_ok=True)
            img.save(
                _ICON_ICO,
                format="ICO",
                sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
            )
        return (
            str(_ICON_PNG) if _ICON_PNG.is_file() else "",
            str(_ICON_ICO) if _ICON_ICO.is_file() else "",
        )
    except Exception:
        return (
            str(_ICON_PNG) if _ICON_PNG.is_file() else "",
            str(_ICON_ICO) if _ICON_ICO.is_file() else "",
        )


def _find_own_pid_hwnd() -> int:
    """Find our own process's top-level GLFW/app HWND (never hijacked by Explorer/browser windows)."""
    if sys.platform != "win32":
        return 0
    try:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        my_pid = os.getpid()
        best: List[Tuple[int, int]] = []  # (priority, hwnd)
        enum_proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        cls_buf = ctypes.create_unicode_buffer(64)

        def _cb(h, _lp):
            pid = wintypes.DWORD(0)
            user32.GetWindowThreadProcessId(h, ctypes.byref(pid))
            if pid.value != my_pid:
                return True
            if user32.GetWindow(h, 4):  # GW_OWNER != 0 -> owned popup, skip
                return True
            user32.GetClassNameW(h, cls_buf, 64)
            cls = cls_buf.value
            vis = bool(user32.IsWindowVisible(h))
            prio = (10 if cls.startswith("GLFW") else 0) + (5 if vis else 0)
            best.append((prio, int(h)))
            return True

        user32.EnumWindows(enum_proc_t(_cb), 0)
        if best:
            best.sort(key=lambda x: x[0], reverse=True)
            return best[0][1]
    except Exception:
        pass
    return 0


def _set_win32_window_app_properties(hwnd: int, app_id: str, ico_path: str, display_name: str) -> None:
    """Set Win11 IPropertyStore AppUserModelID & RelaunchIconResource so Taskbar always shows our ICO."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        from ctypes import wintypes

        class _GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class _PROPERTYKEY(ctypes.Structure):
            _fields_ = [("fmtid", _GUID), ("pid", wintypes.DWORD)]

        class _PROPVARIANT_WSTR(ctypes.Structure):
            _fields_ = [
                ("vt", wintypes.WORD),
                ("wReserved1", wintypes.WORD),
                ("wReserved2", wintypes.WORD),
                ("wReserved3", wintypes.WORD),
                ("pwszVal", ctypes.c_wchar_p),
                ("_pad", ctypes.c_uint64),
            ]

        iid_ps = _GUID(0x886D8EEB, 0x8CF2, 0x4446, (ctypes.c_ubyte * 8)(0x8D, 0x02, 0xCD, 0xBA, 0x1D, 0xBD, 0xCF, 0x99))
        fmtid_aum = _GUID(0x9F4C2855, 0x9F79, 0x4B39, (ctypes.c_ubyte * 8)(0xA8, 0xD0, 0xE1, 0xD4, 0x2D, 0xE1, 0xD5, 0xF3))

        shell32 = ctypes.windll.shell32
        shell32.SHGetPropertyStoreForWindow.argtypes = [wintypes.HWND, ctypes.POINTER(_GUID), ctypes.POINTER(ctypes.c_void_p)]
        shell32.SHGetPropertyStoreForWindow.restype = ctypes.c_long

        pstore = ctypes.c_void_p()
        hr = shell32.SHGetPropertyStoreForWindow(wintypes.HWND(hwnd), ctypes.byref(iid_ps), ctypes.byref(pstore))
        if hr != 0 or not pstore.value:
            return

        # Read COM vtable pointers (Release=2, SetValue=6, Commit=7)
        vtable = ctypes.cast(ctypes.cast(pstore, ctypes.POINTER(ctypes.c_void_p)).contents, ctypes.POINTER(ctypes.c_void_p))
        fn_release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
        fn_set_value = ctypes.WINFUNCTYPE(
            ctypes.c_long, ctypes.c_void_p, ctypes.POINTER(_PROPERTYKEY), ctypes.POINTER(_PROPVARIANT_WSTR)
        )(vtable[6])
        fn_commit = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[7])

        try:
            props: List[Tuple[int, str]] = [(5, app_id)]  # PKEY_AppUserModel_ID
            if ico_path and os.path.isfile(ico_path):
                props.append((3, f"{os.path.abspath(ico_path)},0"))  # PKEY_AppUserModel_RelaunchIconResource
            if display_name:
                props.append((4, display_name))  # PKEY_AppUserModel_RelaunchDisplayNameResource
            for pid_num, val in props:
                pk = _PROPERTYKEY(fmtid_aum, pid_num)
                buf = ctypes.create_unicode_buffer(val)
                pv = _PROPVARIANT_WSTR(31, 0, 0, 0, ctypes.cast(buf, ctypes.c_wchar_p), 0)  # VT_LPWSTR = 31
                fn_set_value(pstore, ctypes.byref(pk), ctypes.byref(pv))
            fn_commit(pstore)
        finally:
            fn_release(pstore)
    except Exception:
        pass


class PortableHubDesktopApp(DesktopApp):
    """Native Dear ImGui Desktop Edition of PortableHub."""

    def __init__(self, *, initial_lang: Optional[str] = None, initial_theme: Optional[str] = None) -> None:
        self.backend = PortableHubBackend()
        self.backend.reload_sync(emit_signal=False)

        db_lang = self.backend.settings.get("language", "zh")
        self._lang: str = (initial_lang or db_lang or "zh")
        if self._lang not in SUPPORTED_LANGS:
            self._lang = "zh"

        icon_str, ico_str = _ensure_app_icons()
        self._taskbar_icon_applied: bool = False
        self._startup_frames: int = 0
        super().__init__(
            app_id="PortableHub.Desktop",
            title="PORTABLE // HUB",
            window_title="PortableHub",
            size=(1400, 860),
            min_size=(940, 600),
            icon_path=icon_str,
            ico_path=ico_str,
            default_theme=initial_theme or "cyber_obsidian",
            theme_config=DESKTOP_THEME_CONFIG,
            settings_path=str(BASE_DIR / "data" / "desktop_settings.json"),
            settings_defaults={
                "view_mode": "grid",
                "inspector_open": True,
                "inspector_width": 410,
                "lang": self._lang,
            },
            fps_idle=8.0,
            fps_max=60.0,
            ini_filename="portablehub_desktop.ini",
        )

        # Sync persisted desktop language if not overridden via CLI
        if not initial_lang:
            saved_lg = self.settings.get("lang", self._lang)
            if saved_lg in SUPPORTED_LANGS:
                self._lang = saved_lg

        # UI state
        self.view_mode: str = self.settings.get("view_mode", "grid")
        self.selected_category: str = "all"
        self.status_filter_idx: int = 0
        self.sort_idx: int = 0
        self.search_query: str = ""
        self.selected_folder: str = self.backend.apps[0]["folder"] if self.backend.apps else ""
        self.cat_map: Dict[str, Dict[str, Any]] = {}
        self._rebuild_cat_map()

        # Resources & sub-components
        self.textures = TextureCache(max_screenshots=48)
        self.inspector = DetailInspector(self)
        self.launcher = FlowLauncherModal(self)
        self.edit_modal = EditAppModal(self)
        self.ai_modal = AiAssistModal(self)
        self.merge_modal = MergeTranslateModal(self)
        self.settings_modal = SettingsModal(self)
        self.msg_dialog = MessageDialog("##ph_msg_dialog")

        self.search_input = SearchInput(
            "##ph_search",
            hint=lambda: tr(self._lang, "search_placeholder"),
            ctrl_f_focus=True,
            on_change=lambda q: setattr(self, "search_query", q),
        )

        self.shortcuts_dialog = ShortcutDialog(
            "##ph_shortcuts",
            title=lambda: tr(self._lang, "dt_shortcuts_help"),
            groups=self._shortcut_groups(),
            size=(560.0, 440.0),
            key_col_width=185.0,
        )

        # Main workspace SplitPane (App Matrix on left + Collapsible Detail Inspector on right)
        insp_w = float(self.settings.get("inspector_width", 410))
        insp_open = bool(self.settings.get("inspector_open", True))
        self.split = SplitPane(
            "##ph_main_split",
            first=self._render_apps_pane,
            second=self.inspector.render,
            orientation="horizontal",
            size=insp_w,
            fixed_pane="second",
            min_size=330.0,
            max_size=620.0,
            min_other=420.0,
            collapsed=not insp_open,
            on_resize=lambda w: self.settings.set("inspector_width", int(w)),
            on_collapsed_changed=lambda col: self.settings.set("inspector_open", not col),
        )

        # Topbar right toolbar — all compact icon buttons to save space!
        self.topbar_toolbar = Toolbar(
            [
                IconButton(
                    "##tb_chk_all",
                    "refresh",
                    self.backend.check_all_updates_async,
                    variant="accent",
                    tooltip=lambda: tr(self._lang, "btn_check_all"),
                ),
                IconButton(
                    "##tb_shots",
                    draw_image_icon,
                    self.backend.fetch_all_screenshots_async,
                    tooltip=lambda: tr(self._lang, "btn_fetch_shots_title"),
                ),
                IconButton(
                    "##tb_lnk",
                    draw_link_icon,
                    lambda: self.backend.create_all_shortcuts_async(self._lang),
                    tooltip=lambda: tr(self._lang, "btn_shortcuts_title"),
                ),
                IconButton(
                    "##tb_scan_new",
                    "plus",
                    lambda: self.backend.scan_async(only_new=True),
                    tooltip=lambda: tr(self._lang, "btn_scan_new_title"),
                ),
                IconButton(
                    "##tb_merge",
                    draw_merge_icon,
                    lambda: self.merge_modal.open("import"),
                    tooltip=lambda: tr(self._lang, "btn_merge_i18n_title"),
                ),
                "|",
                ToolbarButton(
                    "##tb_lang",
                    self._lang_cycle_label,
                    self._cycle_language,
                    tooltip=lambda: tr(self._lang, "lang_switch_title"),
                ),
                IconButton(
                    "##tb_inspector",
                    "sidebar",
                    self.split.toggle_collapsed,
                    active=lambda: not self.split.collapsed,
                    tooltip=lambda: tr(self._lang, "dt_inspector_toggle"),
                ),
                IconButton(
                    "##tb_settings",
                    "settings",
                    self.settings_modal.open,
                    tooltip=lambda: tr(self._lang, "btn_settings_title"),
                ),
            ],
            gap=5.0,
        )

        # Compact icon buttons for Quick Launcher & View Switcher
        self.btn_launcher_icon = IconButton(
            "##tb_launcher_ic",
            draw_bolt_icon,
            self.launcher.open,
            variant="accent",
            tooltip=lambda: tr(self._lang, "launcher_btn_title"),
        )
        self.btn_view_grid = IconButton(
            "##vm_grid_ic",
            draw_grid_icon,
            lambda: self._set_view_mode("grid"),
            active=lambda: self.view_mode == "grid",
            tooltip=lambda: tr(self._lang, "view_grid_title"),
        )
        self.btn_view_list = IconButton(
            "##vm_list_ic",
            draw_list_icon,
            lambda: self._set_view_mode("list"),
            active=lambda: self.view_mode == "list",
            tooltip=lambda: tr(self._lang, "view_list_title"),
        )
        self.btn_full_rescan = IconButton(
            "##btn_full_rescan_ic",
            "refresh",
            lambda: self.backend.scan_async(only_new=False),
            tooltip=lambda: tr(self._lang, "btn_rescan_title"),
        )

        self.status_bar = StatusBar(
            "##ph_status_bar",
            text=self._status_bar_text,
            tone=lambda: "info" if self.backend.task_active else "muted",
            right_items=[
                lambda: tr(self._lang, "dt_status_apps", shown=self._last_shown_count, total=len(self.backend.apps)),
                lambda: self.backend.stats.get("apps_root", ""),
            ],
            progress=lambda: self.backend.task_progress if self.backend.task_active else None,
        )
        self._last_shown_count: int = len(self.backend.apps)

        # Wire backend signals (drained safely on UI thread)
        self.backend.data_reloaded.connect(self._on_data_reloaded)
        self.backend.toast_requested.connect(lambda msg, tone: self.toast(msg, tone))
        self.backend.copy_requested.connect(copy_text)
        self.backend.ai_prompt_ready.connect(self.ai_modal.on_prompt_ready)

    # ---------- Helpers & Lifecycle ----------
    def _rebuild_cat_map(self) -> None:
        self.cat_map = {c["id"]: c for c in self.backend.categories}

    def _on_data_reloaded(self) -> None:
        self._rebuild_cat_map()
        if self.selected_folder and self.selected_folder not in self.backend.apps_by_folder:
            self.selected_folder = self.backend.apps[0]["folder"] if self.backend.apps else ""

    def _shortcut_groups(self):
        lg = self._lang
        return [
            (
                tr(lg, "dt_sc_group_nav"),
                [
                    ("Ctrl+K / Alt+K", tr(lg, "dt_sc_open_launcher")),
                    ("/  or  Ctrl+F", tr(lg, "dt_sc_focus_search")),
                    ("Ctrl+B", tr(lg, "dt_sc_toggle_inspector")),
                    ("F1", tr(lg, "dt_sc_help")),
                ],
            ),
            (
                tr(lg, "dt_sc_group_launcher"),
                [
                    ("Enter", tr(lg, "dt_sc_enter")),
                    ("Tab / Shift+Enter", tr(lg, "dt_sc_tab")),
                    ("Ctrl+Enter", tr(lg, "dt_sc_dc")),
                    ("Ctrl+Shift+Enter", tr(lg, "dt_sc_exp")),
                    ("Ctrl+U / Ctrl+Shift+U", tr(lg, "dt_sc_upd")),
                    ("Alt+1 .. Alt+9", tr(lg, "dt_sc_alt_num")),
                ],
            ),
        ]

    def _lang_cycle_label(self) -> str:
        return {"zh": "中", "en": "EN", "ja": "日"}.get(self._lang, "中")

    def _cycle_language(self) -> None:
        order = ("zh", "en", "ja")
        nxt = order[(order.index(self._lang) + 1) % len(order)]
        self.set_language(nxt)

    def set_language(self, lang: str) -> None:
        if lang not in SUPPORTED_LANGS:
            return
        self._lang = lang
        self.shortcuts_dialog.groups = self._shortcut_groups()
        self.settings.set("lang", lang)
        self.save_settings()
        self.backend.save_db_settings(language=lang)
        self.toast(tr(lang, "toast_lang_switched"), "ok")

    def select_app(self, folder: str, open_inspector: bool = False) -> None:
        self.selected_folder = folder
        if open_inspector and self.split.collapsed:
            self.split.collapsed = False
            self.settings.set("inspector_open", True)

    def confirm_auto_update(self, item: Dict[str, Any]) -> None:
        lg = self._lang
        preserve = ", ".join(item.get("auto_update_preserve") or [])
        preserve_txt = tr(lg, "confirm_auto_upd_preserve", list=preserve) if preserve else ""
        notes = get_auto_update_notes(item, lg)
        notes_txt = tr(lg, "confirm_auto_upd_notes", notes=notes) if notes else ""
        msg = tr(
            lg,
            "confirm_auto_upd",
            name=item.get("name", item["folder"]),
            path=item.get("path", ""),
            preserve=preserve_txt,
            notes=notes_txt,
        )
        folder = item["folder"]
        self.msg_dialog.confirm(
            tr(lg, "detail_auto_upd_title"),
            msg,
            confirm_label=tr(lg, "detail_auto_upd_btn"),
            on_confirm=lambda f=folder: self.backend.auto_update_async(f),
        )

    def _status_bar_text(self) -> str:
        if self.backend.task_active:
            det = f" — {self.backend.task_detail}" if self.backend.task_detail else ""
            pct = f" ({int(self.backend.task_progress * 100)}%)" if self.backend.task_progress is not None else ""
            return f"{self.backend.task_label}{det}{pct}"
        return tr(self._lang, "dt_status_ready")

    def get_ui_language(self) -> str:
        return self._lang

    def get_topbar_title(self) -> str:
        return tr(self._lang, "dt_app_title")

    def is_busy(self) -> bool:
        return self.backend.task_active or self.launcher.is_open

    def _apply_own_pid_taskbar_icon(self) -> None:
        """Apply multi-size .ico + Win11 taskbar properties strictly to our own process HWND."""
        if self._hidden or sys.platform != "win32":
            return
        own_hwnd = _find_own_pid_hwnd()
        if not own_hwnd:
            return
        # Ensure DesktopApp tracks our real PID HWND (not a same-titled Explorer/browser window)
        if self._hwnd != own_hwnd:
            self._hwnd = own_hwnd
        if not self._native_frameless.active:
            self._native_frameless.install(own_hwnd, is_dark=self.theme.is_dark)

        ico = self.ico_path
        if not ico or not os.path.isfile(ico):
            return
        try:
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            user32.LoadImageW.argtypes = [
                wintypes.HINSTANCE,
                wintypes.LPCWSTR,
                wintypes.UINT,
                ctypes.c_int,
                ctypes.c_int,
                wintypes.UINT,
            ]
            user32.LoadImageW.restype = wintypes.HANDLE
            user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
            user32.SendMessageW.restype = ctypes.c_ssize_t

            sm_x = int(user32.GetSystemMetrics(49) or 16)  # SM_CXSMICON
            sm_y = int(user32.GetSystemMetrics(50) or 16)  # SM_CYSMICON
            bg_x = int(user32.GetSystemMetrics(11) or 48)  # SM_CXICON
            bg_y = int(user32.GetSystemMetrics(12) or 48)  # SM_CYICON
            h_small = int(user32.LoadImageW(None, ico, 1, sm_x, sm_y, 0x0010) or 0)  # IMAGE_ICON=1, LR_LOADFROMFILE=0x10
            h_big = int(user32.LoadImageW(None, ico, 1, bg_x, bg_y, 0x0010) or 0)

            hwnd_w = wintypes.HWND(own_hwnd)
            if h_small:
                user32.SendMessageW(hwnd_w, 0x0080, 0, h_small)  # WM_SETICON, ICON_SMALL
                user32.SendMessageW(hwnd_w, 0x0080, 2, h_small)  # WM_SETICON, ICON_SMALL2
                if h_small not in self._icon_handles:
                    self._icon_handles.append(h_small)
            if h_big:
                user32.SendMessageW(hwnd_w, 0x0080, 1, h_big)  # WM_SETICON, ICON_BIG
                if h_big not in self._icon_handles:
                    self._icon_handles.append(h_big)

            set_cls = getattr(user32, "SetClassLongPtrW", None) or getattr(user32, "SetClassLongW", None)
            if set_cls is not None:
                set_cls.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
                set_cls.restype = ctypes.c_ssize_t
                if h_big:
                    set_cls(hwnd_w, -14, h_big)  # GCLP_HICON
                if h_small:
                    set_cls(hwnd_w, -34, h_small)  # GCLP_HICONSM

            _set_win32_window_app_properties(own_hwnd, self.app_id, ico, self.window_title)
            self._taskbar_icon_applied = True
        except Exception:
            pass

    def on_post_init(self) -> None:
        self._apply_own_pid_taskbar_icon()
        # Incremental refresh on startup (skip heavy work if DB already populated)
        if not self.backend.apps:
            self.backend.scan_async(only_new=False)

    def on_pre_new_frame(self) -> None:
        if not self._hidden and self._startup_frames < 4:
            self._startup_frames += 1
            if self._startup_frames in (2, 3):
                self._apply_own_pid_taskbar_icon()

    def on_settings_save(self) -> None:
        self.settings.set("view_mode", self.view_mode)
        self.settings.set("lang", self._lang)

    def on_before_exit(self) -> None:
        self.textures.destroy_all()

    def _set_view_mode(self, mode: str) -> None:
        self.view_mode = mode
        self.settings.set("view_mode", mode)

    # ---------- Integrated Topbar Slots ----------
    def _topbar_fav_label(self) -> str:
        return f"★ {self.backend.stats.get('favorites', 0)}"

    def _topbar_disk_label(self) -> str:
        return str(self.backend.stats.get("total_size_human", "--"))

    def measure_topbar_left(self) -> float:
        pad = imgui.get_style().frame_padding.x * 2.0
        w_bolt = self.btn_launcher_icon.measure_width()
        w_fav = imgui.calc_text_size(self._topbar_fav_label()).x + pad
        w_disk = imgui.calc_text_size(self._topbar_disk_label()).x + pad + 14.0
        return w_bolt + w_fav + w_disk + 20.0

    def render_topbar_left(self) -> None:
        th = self.theme
        lg = self._lang
        # 1. Quick Launcher icon button (Ctrl+K)
        self.btn_launcher_icon.render()
        imgui.same_line(0.0, 8.0)

        # 2. Favorites quick-toggle pill (moved from old KPI row into titlebar)
        fav_active = self.status_filter_idx == 3
        fav_lbl = f"{self._topbar_fav_label()}##tb_fav_pill"
        if fav_active:
            with accent_button(th):
                if imgui.button(fav_lbl):
                    self.status_filter_idx = 0
        else:
            imgui.push_style_color(imgui.Col_.button, th.card_bg)
            imgui.push_style_color(imgui.Col_.text, th.gold)
            if imgui.button(fav_lbl):
                self.status_filter_idx = 3
            imgui.pop_style_color(2)
        tooltip(f"{tr(lg, 'stat_favs')} · {tr(lg, 'stat_click_filter')}")
        imgui.same_line(0.0, 6.0)

        # 3. Total Disk Size compact badge (moved from old KPI row into titlebar)
        StatusBadge(
            self._topbar_disk_label,
            tone="muted",
            show_dot=True,
            tooltip=lambda: tr(lg, "stat_disk"),
        ).render()

    def measure_topbar_extra(self) -> float:
        return self.topbar_toolbar.measure_width()

    def render_topbar_extra(self) -> None:
        self.topbar_toolbar.render()

    # ---------- Global Keyboard Shortcuts ----------
    def _handle_global_shortcuts(self) -> None:
        io = imgui.get_io()
        any_modal_open = (
            imgui.is_popup_open("##edit_app_modal")
            or imgui.is_popup_open("##ai_assist_modal")
            or imgui.is_popup_open("##merge_translate_modal")
            or imgui.is_popup_open("##ph_settings_modal")
        )
        if not any_modal_open:
            if (io.key_ctrl or io.key_alt) and not io.key_shift and imgui.is_key_pressed(imgui.Key.k):
                self.launcher.toggle()
                return
            if not self.launcher.is_open:
                if io.key_ctrl and imgui.is_key_pressed(imgui.Key.b):
                    self.split.toggle_collapsed()
                elif imgui.is_key_pressed(imgui.Key.f1):
                    self.shortcuts_dialog.open()
                elif not io.want_text_input and imgui.is_key_pressed(imgui.Key.slash):
                    self.search_input._focus_next = True  # Focus SearchInput

    # ---------- Filtering & Sorting ----------
    def _get_filtered_apps(self) -> List[Dict[str, Any]]:
        lg = self._lang
        q = self.search_query.strip().lower()
        status_modes = ("all", "update_available", "up_to_date", "favorite", "unchecked", "vt_clean", "vt_alert")
        st_mode = status_modes[self.status_filter_idx] if 0 <= self.status_filter_idx < len(status_modes) else "all"

        def _matches_q(a: Dict[str, Any]) -> bool:
            if not q:
                return True
            hay = " ".join(
                [
                    a.get("name", ""),
                    a.get("folder", ""),
                    a.get("path", ""),
                    a.get("exe_rel", ""),
                    " ".join(a.get("member_exes") or []),
                    a.get("subtitle", ""),
                    a.get("summary", ""),
                    a.get("tech_stack", ""),
                    a.get("notes", ""),
                    " ".join(a.get("tags") or []),
                    get_app_all_lang_text(a),
                ]
            ).lower()
            return q in hay

        filtered: List[Dict[str, Any]] = []
        for a in self.backend.apps:
            if self.selected_category != "all" and a.get("category") != self.selected_category:
                continue
            if st_mode == "favorite" and not a.get("favorite"):
                continue
            if st_mode == "update_available" and a.get("update_status") != "update_available":
                continue
            if st_mode == "up_to_date" and a.get("update_status") != "up_to_date":
                continue
            if st_mode == "unchecked" and a.get("update_status") != "unchecked":
                continue
            vt_st = (a.get("vt_report") or {}).get("status", "")
            if st_mode == "vt_clean" and vt_st != "clean":
                continue
            if st_mode == "vt_alert" and vt_st not in ("warning", "malicious"):
                continue
            if _matches_q(a):
                filtered.append(a)

        # Auto-fallback to global search if facet filter hid all matches
        if q and not filtered and (self.selected_category != "all" or st_mode != "all"):
            filtered = [a for a in self.backend.apps if _matches_q(a)]

        # Sort
        if self.sort_idx == 1:  # name
            filtered.sort(key=lambda a: (a.get("name") or "").lower())
        elif self.sort_idx == 2:  # updates
            filtered.sort(key=lambda a: (0 if a.get("update_status") == "update_available" else (1 if a.get("favorite") else 2), (a.get("name") or "").lower()))
        elif self.sort_idx == 3:  # size
            filtered.sort(key=lambda a: -(a.get("size_bytes") or 0))
        elif self.sort_idx == 4:  # recent
            filtered.sort(key=lambda a: -(a.get("mtime") or 0))
        elif self.sort_idx == 5:  # launches
            filtered.sort(key=lambda a: (-(a.get("launch_count") or 0), (a.get("name") or "").lower()))
        else:  # default: favorite first then name
            filtered.sort(key=lambda a: (0 if a.get("favorite") else 1, (a.get("name") or "").lower()))

        return filtered

    # ---------- Main Body Rendering ----------
    def render_body(self) -> None:
        self._handle_global_shortcuts()

        # 1. Single Unified Search & Filter Row (Category Combo + Updates Pill + Status + Sort + View + Rescan)
        self._render_filter_toolbar()

        # 2. Main SplitPane (Left: Card Grid or Compact List; Right: Collapsible Detail Inspector)
        sb_h = self.status_bar.measure_height()
        gap = imgui.get_style().item_spacing.y
        main_h = max(160.0, imgui.get_content_region_avail().y - sb_h - gap)
        self.split.render(0.0, main_h)

        # 3. Bottom StatusBar
        self.status_bar.render(height=sb_h)

    def _render_filter_toolbar(self) -> None:
        th = self.theme
        lg = self._lang
        st = self.backend.stats
        counts = st.get("category_counts", {})
        upd_cnt = int(st.get("updates_available", 0))

        # Build Category Combo items ("全部应用 (64)", "创意设计 (14)", ...)
        cats = self.backend.categories
        cat_ids = [c["id"] for c in cats]
        cat_labels = [f"{get_cat_name(c, lg)} ({counts.get(c['id'], 0)})" for c in cats]
        cat_idx = cat_ids.index(self.selected_category) if self.selected_category in cat_ids else 0

        # Measure right-side controls dynamically so single row never clips
        upd_lbl = f"↑ {upd_cnt}"
        upd_btn_w = imgui.calc_text_size(upd_lbl).x + imgui.get_style().frame_padding.x * 2.0 + 4.0
        cat_w = 162.0
        status_w = 148.0
        sort_w = 164.0
        icons_w = (
            self.btn_view_grid.measure_width()
            + self.btn_view_list.measure_width()
            + self.btn_full_rescan.measure_width()
            + 14.0
        )
        avail_w = imgui.get_content_region_avail().x
        search_w = max(140.0, avail_w - cat_w - upd_btn_w - status_w - sort_w - icons_w - 36.0)

        # 1. Search Box
        self.search_input.render(width=search_w)
        imgui.same_line(0.0, 6.0)

        # 2. Category Dropdown (includes total app count on "All Apps (64)")
        imgui.set_next_item_width(cat_w)
        cat_changed, new_cat_idx = imgui.combo("##ph_cat_combo", cat_idx, cat_labels)
        if cat_changed and 0 <= new_cat_idx < len(cat_ids):
            self.selected_category = cat_ids[new_cat_idx]
        tooltip(tr(lg, "stat_total"))
        imgui.same_line(0.0, 6.0)

        # 3. Updates Available quick-toggle pill (moved from old KPI row)
        upd_active = self.status_filter_idx == 1
        if upd_active:
            with accent_button(th):
                if imgui.button(f"{upd_lbl}##upd_pill", ImVec2(upd_btn_w, 0.0)):
                    self.status_filter_idx = 0
        else:
            bg_col = with_alpha(th.red, 0.18) if upd_cnt > 0 else th.card_bg
            txt_col = th.red if upd_cnt > 0 else th.text_muted
            imgui.push_style_color(imgui.Col_.button, bg_col)
            imgui.push_style_color(imgui.Col_.button_hovered, with_alpha(th.red, 0.28) if upd_cnt > 0 else th.surface_alt)
            imgui.push_style_color(imgui.Col_.text, txt_col)
            if imgui.button(f"{upd_lbl}##upd_pill", ImVec2(upd_btn_w, 0.0)):
                self.status_filter_idx = 1
            imgui.pop_style_color(3)
        tooltip(f"{tr(lg, 'stat_updates')}: {upd_cnt} · {tr(lg, 'stat_click_filter')}")
        imgui.same_line(0.0, 6.0)

        # 4. Status Filter Dropdown
        imgui.set_next_item_width(status_w)
        status_labels = [
            tr(lg, "filter_all"),
            tr(lg, "filter_update_avail"),
            tr(lg, "filter_up_to_date"),
            tr(lg, "filter_favorite"),
            tr(lg, "filter_unchecked"),
            tr(lg, "filter_vt_clean"),
            tr(lg, "filter_vt_alert"),
        ]
        _, self.status_filter_idx = imgui.combo("##ph_status_f", self.status_filter_idx, status_labels)
        imgui.same_line(0.0, 6.0)

        # 5. Sort Dropdown
        imgui.set_next_item_width(sort_w)
        sort_labels = [
            tr(lg, "sort_default"),
            tr(lg, "sort_name"),
            tr(lg, "sort_updates"),
            tr(lg, "sort_size"),
            tr(lg, "sort_recent"),
            tr(lg, "sort_launches"),
        ]
        _, self.sort_idx = imgui.combo("##ph_sort_f", self.sort_idx, sort_labels)
        imgui.same_line(0.0, 6.0)

        # 6. Compact Grid / List Icon Toggle + Full Rescan Icon
        self.btn_view_grid.render()
        imgui.same_line(0.0, 3.0)
        self.btn_view_list.render()
        imgui.same_line(0.0, 6.0)
        self.btn_full_rescan.render()

    # ---------- App Matrix Pane (Card Grid OR Compact List) ----------
    def _render_apps_pane(self) -> None:
        apps = self._get_filtered_apps()
        self._last_shown_count = len(apps)
        th = self.theme
        lg = self._lang

        if imgui.begin_child("##ph_apps_scroll", ImVec2(0.0, 0.0)):
            if not apps:
                imgui.dummy(ImVec2(0.0, 36.0))
                imgui.text_colored(th.text_muted, tr(lg, "empty_state"))
                if imgui.button(tr(lg, "btn_reset_filters")):
                    self.selected_category = "all"
                    self.status_filter_idx = 0
                    self.search_query = ""
                    self.search_input.clear()
            elif self.view_mode == "list":
                self._render_compact_list(apps, th, lg)
            else:
                self._render_card_grid(apps, th, lg)
        imgui.end_child()

    def _vt_badge_color_and_symbol(self, app: Dict[str, Any], th):
        vt = app.get("vt_report")
        if not isinstance(vt, dict) or not vt.get("status") or vt.get("status") == "local_only":
            return th.text_muted, "○"
        st = vt.get("status")
        if st == "clean":
            return th.green, "🛡"
        if st == "warning":
            return th.amber, "⚠"
        if st == "malicious":
            return th.red, "☣"
        return th.text_muted, "○"

    def _to_rel_path(self, app: Dict[str, Any]) -> str:
        full = app.get("exe_path") if (app.get("source_container") and app.get("exe_path")) else (app.get("path") or app.get("folder", ""))
        root = str(self.backend.stats.get("apps_root", "")).rstrip("\\/")
        if root and full.lower().startswith(root.lower()):
            return full[len(root) :].lstrip("\\/") or "."
        return full

    @staticmethod
    def _wrap_clamped_lines(text: str, max_w: float, max_lines: int) -> List[str]:
        if not text or max_lines <= 0:
            return []
        if imgui.calc_text_size(text).x <= max_w:
            return [text]
        lines: List[str] = []
        rest = text
        for line_i in range(max_lines):
            if not rest:
                break
            if line_i == max_lines - 1:
                lines.append(trim_label(rest, max_w))
                break
            if imgui.calc_text_size(rest).x <= max_w:
                lines.append(rest)
                break
            # Binary search max prefix fitting in max_w
            lo, hi = 1, len(rest)
            while lo < hi:
                mid = (lo + hi + 1) // 2
                if imgui.calc_text_size(rest[:mid]).x <= max_w:
                    lo = mid
                else:
                    hi = mid - 1
            cut = lo
            # For ASCII/Latin text, prefer breaking at the last space if reasonable
            if cut < len(rest) and rest[cut - 1].isascii() and rest[cut].isascii() and not rest[cut].isspace():
                sp = rest.rfind(" ", 0, cut)
                if sp > max(1, cut // 2):
                    cut = sp
            lines.append(rest[:cut].rstrip())
            rest = rest[cut:].lstrip()
        return lines

    def _render_card_grid(self, apps: List[Dict[str, Any]], th, lg: str) -> None:
        avail_w = imgui.get_content_region_avail().x
        gap = 10.0
        cols = max(1, min(4, int((avail_w + gap) // 295.0)))
        card_w = max(220.0, (avail_w - gap * (cols - 1)) / cols)
        card_h = 208.0

        no_scroll = imgui.WindowFlags_.no_scrollbar | imgui.WindowFlags_.no_scroll_with_mouse
        for idx, item in enumerate(apps):
            col_i = idx % cols
            if col_i > 0:
                imgui.same_line(0.0, gap)
            folder = item["folder"]
            is_sel = folder == self.selected_folder
            cat = self.cat_map.get(item.get("category", ""), {"id": item.get("category", ""), "name": item.get("category", ""), "color": "#00f0ff"})
            cat_col = hex_to_vec4(cat.get("color", "#00f0ff"))

            imgui.push_id(f"card_{folder}")
            imgui.push_style_color(imgui.Col_.child_bg, th.card_bg)
            imgui.push_style_color(imgui.Col_.border, th.accent if is_sel else th.border)
            if imgui.begin_child("##c", ImVec2(card_w, card_h), imgui.ChildFlags_.borders, no_scroll):
                dl = imgui.get_window_draw_list()
                wmin = imgui.get_window_pos()
                wmax = ImVec2(wmin.x + card_w, wmin.y + card_h)
                # Top colored accent bar
                dl.add_rect_filled(ImVec2(wmin.x + 1, wmin.y + 1), ImVec2(wmax.x - 1, wmin.y + 4), u32(cat_col), 2.0)

                # Click card surface -> select & show detail inspector
                if imgui.is_window_hovered() and imgui.is_mouse_clicked(0) and not imgui.is_any_item_hovered():
                    self.select_app(folder, open_inspector=True)
                if imgui.is_window_hovered() and imgui.is_mouse_double_clicked(0) and not imgui.is_any_item_hovered():
                    self.backend.launch_app(folder)

                # Row 1: Icon + Shield + Name + Fav Star
                p0 = imgui.get_cursor_screen_pos()
                ic_sz = 34.0
                tex = self.textures.get_icon(item.get("icon_url", ""))
                if tex and tex.tex_id:
                    dl.add_image(imgui.ImTextureRef(tex.tex_id), p0, ImVec2(p0.x + ic_sz, p0.y + ic_sz))
                else:
                    dl.add_rect_filled(p0, ImVec2(p0.x + ic_sz, p0.y + ic_sz), u32(th.surface_alt), 7.0)
                    dl.add_text(ImVec2(p0.x + 11.0, p0.y + 8.0), u32(th.accent), (item.get("name") or "?")[0].upper())
                imgui.dummy(ImVec2(ic_sz, ic_sz))
                imgui.same_line(0.0, 8.0)

                vt_col, vt_sym = self._vt_badge_color_and_symbol(item, th)
                imgui.begin_group()
                imgui.text_colored(vt_col, vt_sym)
                imgui.same_line(0.0, 4.0)
                title_max_w = max(80.0, card_w - ic_sz - 92.0)
                sub_max_w = max(90.0, card_w - ic_sz - 36.0)
                nm = trim_label(item.get("name", folder), title_max_w)
                imgui.text_colored(th.text, nm)
                sub = trim_label(get_app_loc(item, "subtitle", lg), sub_max_w)
                imgui.text_colored(th.text_muted, sub)
                imgui.end_group()

                # Top-right favorite star (26x26 centered vector icon)
                imgui.set_cursor_pos(ImVec2(card_w - 34.0, 8.0))
                is_fav = bool(item.get("favorite"))
                if compact_icon_button(
                    "fav",
                    draw_star_filled_icon if is_fav else draw_star_outline_icon,
                    size=26.0,
                    fg_col=th.gold if is_fav else th.text_muted,
                ):
                    self.backend.toggle_favorite(folder)
                tooltip(tr(lg, "btn_fav_title"))

                # Row 2: Relative path + category + size
                imgui.set_cursor_pos_y(50.0)
                rel_p = trim_label(self._to_rel_path(item), max(100.0, card_w - 44.0))
                with self.fonts.use_mono():
                    imgui.text_colored(th.text_muted, f"📁 {rel_p}")
                if imgui.is_item_clicked():
                    copy_text(item.get("path", ""))
                    self.toast(tr(lg, "toast_copied", val=item.get("path", "")), "ok")
                tooltip(tr(lg, "dt_copy_path_tip"))

                # Row 3: Version + update status + inline ⚡ auto-update
                row3_y = imgui.get_cursor_pos_y()
                ver_s = f"v{item['local_version']}" if item.get("local_version") else tr(lg, "ver_unknown")
                imgui.text_colored(th.text, ver_s)
                imgui.same_line(0.0, 6.0)
                imgui.text_colored(th.text_muted, item.get("size_human", ""))
                imgui.same_line(0.0, 6.0)
                ust = item.get("update_status", "unchecked")
                if ust == "update_available":
                    imgui.text_colored(th.red, f"NEW v{item.get('latest_version', '')}")
                    if item.get("auto_update_supported"):
                        imgui.same_line(0.0, 6.0)
                        imgui.set_cursor_pos_y(max(0.0, row3_y - 2.0))
                        with success_button(th):
                            if compact_icon_button("au", draw_bolt_small_icon, size=22.0):
                                self.confirm_auto_update(item)
                        tooltip(tr(lg, "btn_auto_upd_title"))
                elif ust == "up_to_date":
                    imgui.text_colored(th.green, tr(lg, "ver_latest"))
                elif ust == "error":
                    imgui.text_colored(th.amber, tr(lg, "ver_error"))
                else:
                    imgui.text_colored(th.text_muted, tr(lg, "ver_unchecked"))

                # Row 4: Summary (clamped cleanly to available lines above bottom action bar)
                imgui.set_cursor_pos_y(max(imgui.get_cursor_pos_y(), row3_y + 24.0))
                summ = " ".join(get_app_loc(item, "summary", lg).split())
                lh = max(16.0, imgui.get_text_line_height_with_spacing())
                avail_sum_h = (card_h - 44.0) - imgui.get_cursor_pos_y()
                max_lines = max(1, min(3, int(avail_sum_h // lh)))
                sum_max_w = max(100.0, card_w - 20.0)
                lines = self._wrap_clamped_lines(summ, sum_max_w, max_lines)
                cur_scr = imgui.get_cursor_screen_pos()
                clip_bottom = min(wmin.y + card_h - 42.0, cur_scr.y + max_lines * lh)
                imgui.push_clip_rect(
                    ImVec2(wmin.x + 6.0, cur_scr.y),
                    ImVec2(wmax.x - 6.0, max(cur_scr.y + 4.0, clip_bottom)),
                    True,
                )
                imgui.push_style_color(imgui.Col_.text, th.text_muted)
                for ln in lines:
                    imgui.text_unformatted(ln)
                imgui.pop_style_color()
                imgui.pop_clip_rect()

                # Bottom Action Bar pinned to bottom of card (26px tall, pixel-centered icons)
                imgui.set_cursor_pos_y(card_h - 35.0)
                has_exe = bool(item.get("exe_path"))
                if has_exe:
                    with accent_button(th):
                        if compact_button(f"{tr(lg, 'btn_launch')}##run", height=26.0, pad_x=9.0, icon_fn=draw_play_small_icon):
                            self.backend.launch_app(folder)
                else:
                    if compact_button(f"{tr(lg, 'btn_open_dir')}##dir", height=26.0, pad_x=9.0, icon_fn=BUILTIN_ICONS["folder"]):
                        self.backend.open_folder(folder, "auto")
                imgui.same_line(0.0, 5.0)
                if compact_icon_button("open", BUILTIN_ICONS["folder"], size=26.0):
                    self.backend.open_folder(folder, "auto")
                tooltip(tr(lg, "btn_open_dir_title"))
                imgui.same_line(0.0, 5.0)
                if compact_icon_button("chk", BUILTIN_ICONS["refresh"], size=26.0):
                    self.backend.check_single_update_async(folder)
                tooltip(tr(lg, "btn_check_upd_title"))
                imgui.same_line(0.0, 5.0)
                if has_exe:
                    if compact_icon_button("vt", draw_shield_icon, size=26.0):
                        self.backend.run_security_scan_async(folder, "local")
                    tooltip(tr(lg, "detail_sec_local_btn"))
                    imgui.same_line(0.0, 5.0)
                if compact_icon_button("det", draw_info_icon, size=26.0):
                    self.select_app(folder, open_inspector=True)
                tooltip(tr(lg, "btn_detail_title"))
                if item.get("homepage") or item.get("repo_url"):
                    imgui.same_line(0.0, 5.0)
                    if compact_icon_button("web", draw_external_link_icon, size=26.0):
                        webbrowser.open(item.get("homepage") or item.get("repo_url"))
                    tooltip(tr(lg, "detail_meta_homepage"))
                else:
                    imgui.same_line(0.0, 5.0)
                    if compact_icon_button("ai", draw_sparkle_icon, size=26.0):
                        self.ai_modal.open(folder)
                    tooltip(tr(lg, "btn_ai_title"))

            imgui.end_child()
            imgui.pop_style_color(2)
            imgui.pop_id()

    def _render_compact_list(self, apps: List[Dict[str, Any]], th, lg: str) -> None:
        """Pixel-aligned compact list matching Web compact layout with ImGuiListClipper."""
        row_h = 58.0
        clipper = imgui.ListClipper()
        clipper.begin(len(apps), row_h + 4.0)
        dl = imgui.get_window_draw_list()

        while clipper.step():
            for idx in range(clipper.display_start, clipper.display_end):
                item = apps[idx]
                folder = item["folder"]
                is_sel = folder == self.selected_folder
                avail_w = imgui.get_content_region_avail().x

                imgui.push_id(f"lrow_{folder}")
                p0 = imgui.get_cursor_screen_pos()
                p1 = ImVec2(p0.x + avail_w, p0.y + row_h)

                bg = with_alpha(th.accent, 0.14) if is_sel else th.card_bg
                bdr = th.accent if is_sel else th.border
                dl.add_rect_filled(p0, p1, u32(bg), 9.0)
                dl.add_rect(p0, p1, u32(bdr), 9.0)

                # Column layout: Identity | Stacked Version (175px) | Fixed Action Slot (236px)
                ver_w = 175.0
                act_w = 236.0
                id_w = max(180.0, avail_w - ver_w - act_w - 24.0)

                # Clickable hit area for left + middle columns
                if imgui.invisible_button("##row_sel", ImVec2(id_w + ver_w, row_h)):
                    self.select_app(folder, open_inspector=True)
                if imgui.is_item_hovered() and imgui.is_mouse_double_clicked(0):
                    self.backend.launch_app(folder)

                # Icon (32x32)
                ic_p0 = ImVec2(p0.x + 10.0, p0.y + (row_h - 32.0) * 0.5)
                ic_p1 = ImVec2(ic_p0.x + 32.0, ic_p0.y + 32.0)
                tex = self.textures.get_icon(item.get("icon_url", ""))
                if tex and tex.tex_id:
                    dl.add_image(imgui.ImTextureRef(tex.tex_id), ic_p0, ic_p1)
                else:
                    dl.add_rect_filled(ic_p0, ic_p1, u32(th.surface_alt), 7.0)
                    dl.add_text(ImVec2(ic_p0.x + 11.0, ic_p0.y + 8.0), u32(th.accent), (item.get("name") or "?")[0].upper())

                # Leading security icon + Title + Subtitle + Path
                vt_col, vt_sym = self._vt_badge_color_and_symbol(item, th)
                tx = ic_p1.x + 10.0
                dl.add_text(ImVec2(tx, p0.y + 7.0), u32(vt_col), vt_sym)
                title_txt = item.get("name", folder)
                sub_txt = get_app_loc(item, "subtitle", lg)
                dl.add_text(ImVec2(tx + 18.0, p0.y + 7.0), u32(th.text), title_txt)
                tw = imgui.calc_text_size(title_txt).x
                rem_sub_w = (p0.x + id_w - 12.0) - (tx + 28.0 + tw)
                if rem_sub_w > 40.0:
                    dl.add_text(ImVec2(tx + 28.0 + tw, p0.y + 7.0), u32(th.text_muted), trim_label(sub_txt, rem_sub_w))
                rel_p = trim_label(self._to_rel_path(item), max(100.0, (p0.x + id_w - 12.0) - tx - 22.0))
                dl.add_text(ImVec2(tx, p0.y + 30.0), u32(th.text_muted), f"📁 {rel_p}")

                # Stacked Version Column (top: local + size, bottom: status + inline ⚡)
                vx = p0.x + id_w + 8.0
                ver_s = f"v{item['local_version']}" if item.get("local_version") else tr(lg, "ver_unknown")
                dl.add_text(ImVec2(vx, p0.y + 8.0), u32(th.text), f"{ver_s}  ·  {item.get('size_human', '')}")
                ust = item.get("update_status", "unchecked")
                if ust == "update_available":
                    dl.add_text(ImVec2(vx, p0.y + 30.0), u32(th.red), f"NEW v{item.get('latest_version', '')}")
                elif ust == "up_to_date":
                    dl.add_text(ImVec2(vx, p0.y + 30.0), u32(th.green), tr(lg, "ver_latest"))
                elif ust == "error":
                    dl.add_text(ImVec2(vx, p0.y + 30.0), u32(th.amber), tr(lg, "ver_error"))
                else:
                    dl.add_text(ImVec2(vx, p0.y + 30.0), u32(th.text_muted), tr(lg, "ver_unchecked"))

                # Inline ⚡ button right after NEW version (without shifting right action bar!)
                if ust == "update_available" and item.get("auto_update_supported"):
                    imgui.set_cursor_screen_pos(ImVec2(vx + 132.0, p0.y + 28.0))
                    with success_button(th):
                        if compact_icon_button("lau", draw_bolt_small_icon, size=22.0):
                            self.confirm_auto_update(item)
                    tooltip(tr(lg, "btn_auto_upd_title"))

                # Fixed 5-slot Right Action Bar (26px tall, pixel-centered vertically!)
                ax = p1.x - act_w
                imgui.set_cursor_screen_pos(ImVec2(ax, p0.y + (row_h - 26.0) * 0.5))
                has_exe = bool(item.get("exe_path"))
                if has_exe:
                    with accent_button(th):
                        if compact_button(
                            f"{tr(lg, 'btn_launch')}##lrun",
                            height=26.0,
                            pad_x=9.0,
                            icon_fn=draw_play_small_icon,
                            min_w=82.0,
                        ):
                            self.backend.launch_app(folder)
                else:
                    if compact_button(
                        f"{tr(lg, 'btn_open_dir')}##ldir",
                        height=26.0,
                        pad_x=9.0,
                        icon_fn=BUILTIN_ICONS["folder"],
                        min_w=82.0,
                    ):
                        self.backend.open_folder(folder, "auto")
                imgui.same_line(0.0, 6.0)
                if compact_icon_button("lopen", BUILTIN_ICONS["folder"], size=26.0):
                    self.backend.open_folder(folder, "auto")
                tooltip(tr(lg, "btn_open_dir_title"))
                imgui.same_line(0.0, 5.0)
                if compact_icon_button("lchk", BUILTIN_ICONS["refresh"], size=26.0):
                    self.backend.check_single_update_async(folder)
                tooltip(tr(lg, "btn_check_upd_title"))
                imgui.same_line(0.0, 5.0)
                if compact_icon_button("lvt", draw_shield_icon, size=26.0):
                    if has_exe:
                        self.backend.run_security_scan_async(folder, "local")
                tooltip(tr(lg, "detail_sec_local_btn"))
                imgui.same_line(0.0, 5.0)
                is_fav = bool(item.get("favorite"))
                if compact_icon_button(
                    "lfav",
                    draw_star_filled_icon if is_fav else draw_star_outline_icon,
                    size=26.0,
                    fg_col=th.gold if is_fav else th.text_muted,
                ):
                    self.backend.toggle_favorite(folder)
                tooltip(tr(lg, "btn_fav_title"))

                imgui.set_cursor_screen_pos(ImVec2(p0.x, p1.y))
                imgui.dummy(ImVec2(0.0, 4.0))
                imgui.pop_id()
        clipper.end()

    # ---------- Modals ----------
    def render_modals(self) -> None:
        self.launcher.render()
        self.inspector.render_popups()
        self.edit_modal.render()
        self.ai_modal.render()
        self.merge_modal.render()
        self.settings_modal.render()
        self.shortcuts_dialog.render()
        self.msg_dialog.render()


def run_desktop_app(
    *,
    theme: Optional[str] = None,
    lang: Optional[str] = None,
    hidden: bool = False,
    smoke_frames: int = 0,
) -> None:
    app = PortableHubDesktopApp(initial_lang=lang, initial_theme=theme)
    app.run(hidden=hidden, smoke_frames=smoke_frames, force_theme=theme)
