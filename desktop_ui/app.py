"""PortableHub Native Desktop Application Shell (imgui-bundle + imgui-kit)."""

from __future__ import annotations

import os
import sys
import webbrowser
from pathlib import Path
from typing import Any, Dict, List, Optional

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

from scanner import BASE_DIR, STATIC_DIR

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

# Custom crisp vector icons for imgui-kit IconButton (signature: dl, cx, cy, col)
def _draw_bolt_icon(dl, cx: float, cy: float, col: int) -> None:
    pts = [
        ImVec2(cx + 1.0, cy - 6.5),
        ImVec2(cx - 4.5, cy + 0.8),
        ImVec2(cx - 0.3, cy + 0.8),
        ImVec2(cx - 1.5, cy + 6.5),
        ImVec2(cx + 4.5, cy - 0.8),
        ImVec2(cx + 0.3, cy - 0.8),
    ]
    dl.add_polyline(pts, col, 1.5, imgui.ImDrawFlags_.closed)


def _draw_image_icon(dl, cx: float, cy: float, col: int) -> None:
    dl.add_rect(ImVec2(cx - 6.5, cy - 5.2), ImVec2(cx + 6.5, cy + 5.2), col, 2.0, 1.4)
    dl.add_circle_filled(ImVec2(cx - 2.6, cy - 1.8), 1.4, col)
    pts = [
        ImVec2(cx - 5.5, cy + 4.4),
        ImVec2(cx - 1.5, cy + 0.6),
        ImVec2(cx + 1.0, cy + 2.8),
        ImVec2(cx + 3.2, cy + 0.2),
        ImVec2(cx + 5.8, cy + 4.4),
    ]
    dl.add_polyline(pts, col, 1.4, 0)


def _draw_link_icon(dl, cx: float, cy: float, col: int) -> None:
    dl.add_rect(ImVec2(cx - 6.8, cy - 2.6), ImVec2(cx - 0.4, cy + 2.6), col, 2.6, 1.5)
    dl.add_rect(ImVec2(cx + 0.4, cy - 2.6), ImVec2(cx + 6.8, cy + 2.6), col, 2.6, 1.5)
    dl.add_line(ImVec2(cx - 2.4, cy), ImVec2(cx + 2.4, cy), col, 1.6)


def _draw_merge_icon(dl, cx: float, cy: float, col: int) -> None:
    dl.add_circle(ImVec2(cx - 4.2, cy - 4.2), 2.1, col, 0, 1.4)
    dl.add_circle(ImVec2(cx - 4.2, cy + 4.2), 2.1, col, 0, 1.4)
    dl.add_circle(ImVec2(cx + 4.2, cy + 3.2), 2.1, col, 0, 1.4)
    dl.add_line(ImVec2(cx - 4.2, cy - 2.0), ImVec2(cx - 4.2, cy + 2.0), col, 1.5)
    dl.add_bezier_cubic(
        ImVec2(cx - 4.2, cy - 1.8),
        ImVec2(cx - 4.2, cy + 2.2),
        ImVec2(cx + 0.5, cy + 3.2),
        ImVec2(cx + 2.0, cy + 3.2),
        col,
        1.5,
    )


def _draw_grid_icon(dl, cx: float, cy: float, col: int) -> None:
    dl.add_rect(ImVec2(cx - 5.5, cy - 5.5), ImVec2(cx - 1.0, cy - 1.0), col, 1.2, 1.4)
    dl.add_rect(ImVec2(cx + 1.0, cy - 5.5), ImVec2(cx + 5.5, cy - 1.0), col, 1.2, 1.4)
    dl.add_rect(ImVec2(cx - 5.5, cy + 1.0), ImVec2(cx - 1.0, cy + 5.5), col, 1.2, 1.4)
    dl.add_rect(ImVec2(cx + 1.0, cy + 1.0), ImVec2(cx + 5.5, cy + 5.5), col, 1.2, 1.4)


def _draw_list_icon(dl, cx: float, cy: float, col: int) -> None:
    for dy in (-4.0, 0.0, 4.0):
        dl.add_circle_filled(ImVec2(cx - 5.2, cy + dy), 1.2, col)
        dl.add_line(ImVec2(cx - 2.2, cy + dy), ImVec2(cx + 5.8, cy + dy), col, 1.6)


_ICON_PNG = STATIC_DIR / "portablehub_icon.png"


def _ensure_app_icon_png() -> str:
    """Generate a crisp hexagonal Cyber PortableHub PNG icon if not already on disk."""
    if _ICON_PNG.is_file():
        return str(_ICON_PNG)
    try:
        from PIL import Image, ImageDraw

        sz = 128
        img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
        dr = ImageDraw.Draw(img)
        dr.rounded_rectangle((6, 6, sz - 6, sz - 6), radius=28, fill=(11, 18, 34, 255), outline=(0, 240, 255, 255), width=6)
        hex_pts = [(64, 24), (98, 44), (98, 84), (64, 104), (30, 84), (30, 44)]
        dr.polygon(hex_pts, fill=(0, 240, 255, 48), outline=(168, 85, 247, 255))
        dr.line(hex_pts + [hex_pts[0]], fill=(0, 240, 255, 255), width=5)
        dr.ellipse((50, 50, 78, 78), fill=(0, 240, 255, 255))
        _ICON_PNG.parent.mkdir(parents=True, exist_ok=True)
        img.save(_ICON_PNG, "PNG")
        return str(_ICON_PNG)
    except Exception:
        return ""


class PortableHubDesktopApp(DesktopApp):
    """Native Dear ImGui Desktop Edition of PortableHub."""

    def __init__(self, *, initial_lang: Optional[str] = None, initial_theme: Optional[str] = None) -> None:
        self.backend = PortableHubBackend()
        self.backend.reload_sync(emit_signal=False)

        db_lang = self.backend.settings.get("language", "zh")
        self._lang: str = (initial_lang or db_lang or "zh")
        if self._lang not in SUPPORTED_LANGS:
            self._lang = "zh"

        icon_str = _ensure_app_icon_png()
        super().__init__(
            app_id="PortableHub.Desktop",
            title="PORTABLE // HUB",
            window_title="PortableHub",
            size=(1400, 860),
            min_size=(940, 600),
            icon_path=icon_str,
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
                    _draw_image_icon,
                    self.backend.fetch_all_screenshots_async,
                    tooltip=lambda: tr(self._lang, "btn_fetch_shots_title"),
                ),
                IconButton(
                    "##tb_lnk",
                    _draw_link_icon,
                    self.backend.create_all_shortcuts_async,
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
                    _draw_merge_icon,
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
            _draw_bolt_icon,
            self.launcher.open,
            variant="accent",
            tooltip=lambda: tr(self._lang, "launcher_btn_title"),
        )
        self.btn_view_grid = IconButton(
            "##vm_grid_ic",
            _draw_grid_icon,
            lambda: self._set_view_mode("grid"),
            active=lambda: self.view_mode == "grid",
            tooltip=lambda: tr(self._lang, "view_grid_title"),
        )
        self.btn_view_list = IconButton(
            "##vm_list_ic",
            _draw_list_icon,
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

    def on_post_init(self) -> None:
        # Incremental refresh on startup (skip heavy work if DB already populated)
        if not self.backend.apps:
            self.backend.scan_async(only_new=False)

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
        card_h = 198.0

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

                # Top-right favorite star
                imgui.set_cursor_pos(ImVec2(card_w - 32.0, 8.0))
                fav_sym = "★" if item.get("favorite") else "☆"
                imgui.push_style_color(imgui.Col_.text, th.gold if item.get("favorite") else th.text_muted)
                if imgui.small_button(f"{fav_sym}##fav"):
                    self.backend.toggle_favorite(folder)
                imgui.pop_style_color()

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
                ver_s = f"v{item['local_version']}" if item.get("local_version") else tr(lg, "ver_unknown")
                imgui.text_colored(th.text, ver_s)
                imgui.same_line(0.0, 6.0)
                imgui.text_colored(th.text_muted, item.get("size_human", ""))
                imgui.same_line(0.0, 6.0)
                ust = item.get("update_status", "unchecked")
                if ust == "update_available":
                    imgui.text_colored(th.red, f"NEW v{item.get('latest_version', '')}")
                    if item.get("auto_update_supported"):
                        imgui.same_line(0.0, 5.0)
                        with success_button(th):
                            if imgui.small_button("⚡##au"):
                                self.confirm_auto_update(item)
                        tooltip(tr(lg, "btn_auto_upd_title"))
                elif ust == "up_to_date":
                    imgui.text_colored(th.green, tr(lg, "ver_latest"))
                elif ust == "error":
                    imgui.text_colored(th.amber, tr(lg, "ver_error"))
                else:
                    imgui.text_colored(th.text_muted, tr(lg, "ver_unchecked"))

                # Row 4: Summary (clamped cleanly to available lines above bottom action bar)
                summ = " ".join(get_app_loc(item, "summary", lg).split())
                lh = max(16.0, imgui.get_text_line_height_with_spacing())
                avail_sum_h = (card_h - 40.0) - imgui.get_cursor_pos_y()
                max_lines = max(1, min(3, int(avail_sum_h // lh)))
                sum_max_w = max(100.0, card_w - 20.0)
                lines = self._wrap_clamped_lines(summ, sum_max_w, max_lines)
                cur_scr = imgui.get_cursor_screen_pos()
                clip_bottom = min(wmin.y + card_h - 38.0, cur_scr.y + max_lines * lh)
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

                # Bottom Action Bar pinned to bottom of card
                imgui.set_cursor_pos_y(card_h - 32.0)
                has_exe = bool(item.get("exe_path"))
                if has_exe:
                    with accent_button(th):
                        if imgui.small_button(f"▶ {tr(lg, 'btn_launch')}##run"):
                            self.backend.launch_app(folder)
                else:
                    if imgui.small_button(f"📂 {tr(lg, 'btn_open_dir')}##dir"):
                        self.backend.open_folder(folder, "auto")
                imgui.same_line(0.0, 5.0)
                if imgui.small_button("📂##open"):
                    self.backend.open_folder(folder, "auto")
                tooltip(tr(lg, "btn_open_dir_title"))
                imgui.same_line(0.0, 4.0)
                if imgui.small_button("↻##chk"):
                    self.backend.check_single_update_async(folder)
                tooltip(tr(lg, "btn_check_upd_title"))
                imgui.same_line(0.0, 4.0)
                if has_exe:
                    if imgui.small_button("🛡##vt"):
                        self.backend.run_security_scan_async(folder, "local")
                    tooltip(tr(lg, "detail_sec_local_btn"))
                    imgui.same_line(0.0, 4.0)
                if imgui.small_button("ⓘ##det"):
                    self.select_app(folder, open_inspector=True)
                tooltip(tr(lg, "btn_detail_title"))
                if item.get("homepage") or item.get("repo_url"):
                    imgui.same_line(0.0, 4.0)
                    if imgui.small_button("↗##web"):
                        webbrowser.open(item.get("homepage") or item.get("repo_url"))
                    tooltip(tr(lg, "detail_meta_homepage"))
                else:
                    imgui.same_line(0.0, 4.0)
                    if imgui.small_button("✨##ai"):
                        self.ai_modal.open(folder)
                    tooltip(tr(lg, "btn_ai_title"))

            imgui.end_child()
            imgui.pop_style_color(2)
            imgui.pop_id()

    def _render_compact_list(self, apps: List[Dict[str, Any]], th, lg: str) -> None:
        """Pixel-aligned compact list matching Web compact layout with ImGuiListClipper."""
        row_h = 56.0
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

                # Column layout: Identity | Stacked Version (170px) | Fixed Action Slot (230px)
                ver_w = 175.0
                act_w = 232.0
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
                    imgui.set_cursor_screen_pos(ImVec2(vx + 132.0, p0.y + 27.0))
                    with success_button(th):
                        if imgui.small_button("⚡##lau"):
                            self.confirm_auto_update(item)
                    tooltip(tr(lg, "btn_auto_upd_title"))

                # Fixed 5-slot Right Action Bar (always pixel-aligned!)
                ax = p1.x - act_w
                imgui.set_cursor_screen_pos(ImVec2(ax, p0.y + 15.0))
                has_exe = bool(item.get("exe_path"))
                if has_exe:
                    with accent_button(th):
                        if imgui.small_button(f"▶ {tr(lg, 'btn_launch')}##lrun"):
                            self.backend.launch_app(folder)
                else:
                    if imgui.small_button(f"📂 {tr(lg, 'btn_open_dir')}##ldir"):
                        self.backend.open_folder(folder, "auto")
                imgui.same_line(0.0, 5.0)
                if imgui.small_button("📂##lopen"):
                    self.backend.open_folder(folder, "auto")
                tooltip(tr(lg, "btn_open_dir_title"))
                imgui.same_line(0.0, 4.0)
                if imgui.small_button("↻##lchk"):
                    self.backend.check_single_update_async(folder)
                tooltip(tr(lg, "btn_check_upd_title"))
                imgui.same_line(0.0, 4.0)
                if imgui.small_button("🛡##lvt"):
                    if has_exe:
                        self.backend.run_security_scan_async(folder, "local")
                tooltip(tr(lg, "detail_sec_local_btn"))
                imgui.same_line(0.0, 4.0)
                fav_sym = "★" if item.get("favorite") else "☆"
                if imgui.small_button(f"{fav_sym}##lfav"):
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
