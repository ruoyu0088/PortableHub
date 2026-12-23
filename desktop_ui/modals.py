"""Desktop Inspector Drawer & Modals for PortableHub (Detail, Edit, AI, Merge/i18n, Settings)."""

from __future__ import annotations

import re
import time
import webbrowser
from pathlib import Path
from typing import TYPE_CHECKING, Any, Dict, List, Optional

from imgui_bundle import ImVec2, imgui
from imgui_kit import (
    Card,
    FormGrid,
    StatusBadge,
    accent_button,
    center_next_modal,
    copy_text,
    current_lang,
    current_theme,
    danger_button,
    hex_to_vec4,
    int_stepper,
    purple_button,
    success_button,
    teal_button,
    tooltip,
    trim_label,
    u32,
    with_alpha,
)

from .i18n import (
    SUPPORTED_LANGS,
    get_app_loc,
    get_app_loc_list,
    get_auto_update_notes,
    get_cat_name,
    tr,
)
from .widgets import (
    BUILTIN_ICONS,
    compact_button,
    compact_icon_button,
    draw_close_icon,
    draw_play_small_icon,
    draw_star_filled_icon,
    draw_star_outline_icon,
    draw_upload_icon,
    measure_compact_button,
)

if TYPE_CHECKING:
    from .app import PortableHubDesktopApp


def _fmt_date(ts: Any, lang: str) -> str:
    if not ts:
        return tr(lang, "never")
    try:
        lt = time.localtime(float(ts))
        return time.strftime("%Y-%m-%d %H:%M", lt)
    except Exception:
        return "--"


# ==========================================================================
# 1. Right-Side Detail Inspector Panel
# ==========================================================================
class DetailInspector:
    """Collapsible right-hand inspector showing screenshots, actions, update, security & metadata."""

    def __init__(self, app: PortableHubDesktopApp) -> None:
        self.app = app
        self.gallery_idx: int = 0
        self._last_folder: str = ""
        # Manual VT record popup state
        self._vt_popup_want: bool = False
        self._vt_folder: str = ""
        self._vt_mal: int = 0
        self._vt_tot: int = 72

    def _open_vt_manual_popup(self, folder: str) -> None:
        self._vt_folder = folder
        self._vt_mal = 0
        self._vt_tot = 72
        self._vt_popup_want = True

    def render(self) -> None:
        th = current_theme()
        lang = current_lang()
        folder = self.app.selected_folder
        item = self.app.backend.apps_by_folder.get(folder) if folder else None

        if folder != self._last_folder:
            self.gallery_idx = 0
            self._last_folder = folder or ""

        if item is None:
            if imgui.begin_child("##inspector_empty", ImVec2(0.0, 0.0), imgui.ChildFlags_.borders):
                imgui.dummy(ImVec2(0.0, 40.0))
                imgui.text_wrapped(tr(lang, "dt_select_app_hint"))
            imgui.end_child()
            return

        be = self.app.backend
        cat = self.app.cat_map.get(item.get("category", ""), {"id": item.get("category", ""), "name": item.get("category", ""), "color": "#00f0ff"})
        cat_name = get_cat_name(cat, lang)
        loc_sub = get_app_loc(item, "subtitle", lang)
        loc_desc = get_app_loc(item, "description", lang) or get_app_loc(item, "summary", lang)
        loc_use = get_app_loc(item, "use_cases", lang)
        loc_feats = get_app_loc_list(item, "features", lang)
        loc_tags = get_app_loc_list(item, "tags", lang)
        loc_auto_notes = get_auto_update_notes(item, lang)
        has_exe = bool(item.get("exe_path"))

        if imgui.begin_child("##inspector_scroll", ImVec2(0.0, 0.0), imgui.ChildFlags_.borders):
            # --- Header: Icon + Name + Category + Close ---
            p0 = imgui.get_cursor_screen_pos()
            dl = imgui.get_window_draw_list()
            ic_tex = self.app.textures.get_icon(item.get("icon_url", ""))
            ic_sz = 44.0
            if ic_tex and ic_tex.tex_id:
                dl.add_image(imgui.ImTextureRef(ic_tex.tex_id), p0, ImVec2(p0.x + ic_sz, p0.y + ic_sz))
            else:
                dl.add_rect_filled(p0, ImVec2(p0.x + ic_sz, p0.y + ic_sz), u32(th.surface_alt), 9.0)
                ch = (item.get("name") or "?")[0].upper()
                dl.add_text(ImVec2(p0.x + 15.0, p0.y + 13.0), u32(th.accent), ch)

            imgui.dummy(ImVec2(ic_sz, ic_sz))
            imgui.same_line(0.0, 10.0)
            hdr_max_w = max(120.0, imgui.get_content_region_avail().x)
            imgui.begin_group()
            imgui.text_colored(th.text, trim_label(item.get("name", folder), max(80.0, hdr_max_w - 110.0)))
            imgui.same_line(0.0, 8.0)
            StatusBadge(cat_name, tone="info", show_dot=True).render()
            imgui.text_colored(th.text_muted, trim_label(loc_sub, hdr_max_w))
            imgui.end_group()

            imgui.spacing()

            # --- Auto-wrapping CTA Action Bars (never clip on narrow inspector!) ---
            def _wrap_btn(
                label: str,
                action,
                *,
                style_ctx=None,
                small: bool = False,
                tip: str = "",
                first_in_row: bool = False,
                icon_fn=None,
            ) -> None:
                if small:
                    bw = measure_compact_button(label, pad_x=10.0, has_icon=icon_fn is not None)
                else:
                    pad_x = imgui.get_style().frame_padding.x * 2.0
                    bw = imgui.calc_text_size(label.split("##", 1)[0]).x + pad_x + (16.0 if icon_fn else 4.0)
                if not first_in_row:
                    prev_end = imgui.get_item_rect_max().x
                    win_right = imgui.get_window_pos().x + imgui.get_window_width() - imgui.get_style().window_padding.x - 10.0
                    if prev_end + 6.0 + bw <= win_right:
                        imgui.same_line(0.0, 6.0)
                btn_h = 26.0 if small else max(28.0, imgui.get_frame_height())
                if style_ctx is not None:
                    with style_ctx:
                        clicked = compact_button(label, height=btn_h, pad_x=10.0, icon_fn=icon_fn) if (small or icon_fn) else imgui.button(label)
                else:
                    clicked = compact_button(label, height=btn_h, pad_x=10.0, icon_fn=icon_fn) if (small or icon_fn) else imgui.button(label)
                if tip:
                    tooltip(tip)
                if clicked:
                    action()

            first_p = True
            if has_exe:
                _wrap_btn(f"{tr(lang, 'btn_launch')}##ins_run", lambda: be.launch_app(folder), style_ctx=accent_button(th), icon_fn=draw_play_small_icon, first_in_row=first_p)
                first_p = False
            if be.has_doublecmd:
                _wrap_btn(f"{tr(lang, 'dt_open_dc')}##ins_dc", lambda: be.open_folder(folder, "doublecmd"), icon_fn=BUILTIN_ICONS["folder"], tip=tr(lang, "dt_open_dc_tip"), first_in_row=first_p)
                first_p = False
            _wrap_btn(f"{tr(lang, 'dt_open_exp')}##ins_exp", lambda: be.open_folder(folder, "explorer"), icon_fn=BUILTIN_ICONS["folder"], tip=tr(lang, "dt_open_exp_tip"), first_in_row=first_p)
            fav_sz = max(28.0, imgui.get_frame_height())
            prev_end = imgui.get_item_rect_max().x
            win_right = imgui.get_window_pos().x + imgui.get_window_width() - imgui.get_style().window_padding.x - 10.0
            if prev_end + 6.0 + fav_sz <= win_right:
                imgui.same_line(0.0, 6.0)
            is_fav = bool(item.get("favorite"))
            if compact_icon_button(
                "ins_fav",
                draw_star_filled_icon if is_fav else draw_star_outline_icon,
                size=fav_sz,
                fg_col=th.gold if is_fav else th.text_muted,
            ):
                be.toggle_favorite(folder)
            tooltip(tr(lang, "btn_fav_title"))

            # Secondary CTA row (auto-wraps cleanly)
            first_s = True
            if has_exe:
                _wrap_btn(
                    f"🔗 {tr(lang, 'btn_shortcut_one')}##ins_lnk",
                    lambda: be.create_single_shortcut(folder, lang),
                    small=True,
                    first_in_row=first_s,
                )
                first_s = False
            if item.get("homepage"):
                _wrap_btn(f"🌐 {tr(lang, 'detail_meta_homepage')}##ins_home", lambda: webbrowser.open(item["homepage"]), small=True, first_in_row=first_s)
                first_s = False
            if item.get("repo_url") and item.get("repo_url") != item.get("homepage"):
                _wrap_btn(f"⌘ {tr(lang, 'detail_meta_repo')}##ins_repo", lambda: webbrowser.open(item["repo_url"]), small=True, first_in_row=first_s)
                first_s = False
            _wrap_btn(f"{tr(lang, 'detail_ai_btn')}##ins_ai", lambda: self.app.ai_modal.open(folder), style_ctx=purple_button(th), small=True, first_in_row=first_s)
            _wrap_btn(f"✎ {tr(lang, 'btn_edit')}##ins_edit", lambda: self.app.edit_modal.open(item), small=True, first_in_row=False)

            imgui.spacing()

            # --- Screenshot Gallery Card ---
            local_shots = [s for s in (item.get("local_screenshots") or []) if s]
            if self.gallery_idx >= len(local_shots):
                self.gallery_idx = 0
            active_shot = local_shots[self.gallery_idx] if local_shots else ""

            def _shot_header_tools() -> None:
                if compact_icon_button("fetch_sh", BUILTIN_ICONS["refresh"], size=24.0):
                    be.fetch_screenshots_one_async(folder)
                tooltip(tr(lang, "detail_fetch_shots"))
                imgui.same_line(0.0, 5.0)
                if compact_icon_button("up_sh", draw_upload_icon, size=24.0):
                    self.app.dialogs.open_file(
                        tr(lang, "dt_browse_img"),
                        filters=["Images", "*.png *.jpg *.jpeg *.webp *.bmp", "All Files", "*.*"],
                        callback=lambda p, f=folder: be.upload_screenshot_file(f, p) if p else None,
                    )
                tooltip(tr(lang, "detail_upload_shot"))
                if active_shot:
                    imgui.same_line(0.0, 5.0)
                    with danger_button(th):
                        if compact_icon_button("del_sh", draw_close_icon, size=24.0):
                            be.delete_screenshot(folder, active_shot)
                    tooltip(tr(lang, "detail_delete_shot"))

            with Card("##ins_gallery", tr(lang, "detail_shots_title"), header_extra=_shot_header_tools, auto_height=True):
                avail_w = max(120.0, imgui.get_content_region_avail().x)
                stage_h = min(210.0, avail_w * 0.54)
                tex = self.app.textures.get_screenshot(active_shot, max_dim=800) if active_shot else None
                sp0 = imgui.get_cursor_screen_pos()
                sdl = imgui.get_window_draw_list()
                sdl.add_rect_filled(sp0, ImVec2(sp0.x + avail_w, sp0.y + stage_h), u32(th.stats_bg), 8.0)
                if tex and tex.tex_id and tex.width > 0 and tex.height > 0:
                    scale = min((avail_w - 8.0) / tex.width, (stage_h - 8.0) / tex.height)
                    dw, dh = tex.width * scale, tex.height * scale
                    ix = sp0.x + (avail_w - dw) * 0.5
                    iy = sp0.y + (stage_h - dh) * 0.5
                    sdl.add_image(imgui.ImTextureRef(tex.tex_id), ImVec2(ix, iy), ImVec2(ix + dw, iy + dh))
                else:
                    msg = tr(lang, "dt_no_preview")
                    msz = imgui.calc_text_size(msg)
                    sdl.add_text(
                        ImVec2(sp0.x + max(6.0, (avail_w - msz.x) * 0.5), sp0.y + (stage_h - msz.y) * 0.5),
                        u32(th.text_muted),
                        msg,
                    )
                imgui.dummy(ImVec2(avail_w, stage_h))
                if len(local_shots) > 1:
                    imgui.spacing()
                    for idx_s in range(len(local_shots)):
                        if idx_s > 0:
                            imgui.same_line(0.0, 5.0)
                        if idx_s == self.gallery_idx:
                            with accent_button(th):
                                compact_button(f"#{idx_s + 1}##sh_tab_{idx_s}", height=24.0, pad_x=9.0)
                        else:
                            if compact_button(f"#{idx_s + 1}##sh_tab_{idx_s}", height=24.0, pad_x=9.0):
                                self.gallery_idx = idx_s

            imgui.spacing()

            # --- Version & Auto-Update Card ---
            with Card("##ins_ver", tr(lang, "detail_release_notes_title"), auto_height=True):
                with FormGrid("##ins_ver_fg", label_width=105.0) as fg:
                    fg.kv(tr(lang, "detail_meta_local_ver"), f"v{item['local_version']}" if item.get("local_version") else tr(lang, "ver_unknown"))
                    fg.kv(tr(lang, "detail_meta_latest_ver"), f"v{item['latest_version']}" if item.get("latest_version") else tr(lang, "ver_unchecked"))
                    fg.kv(tr(lang, "detail_meta_checked"), _fmt_date(item.get("last_checked"), lang))
                imgui.spacing()
                _wrap_btn(f"↻ {tr(lang, 'btn_check_upd_title')}##ins_chk", lambda: be.check_single_update_async(folder), small=True, first_in_row=True)
                if item.get("auto_update_supported"):
                    _wrap_btn(
                        f"{tr(lang, 'detail_auto_upd_btn')}##ins_au",
                        lambda: self.app.confirm_auto_update(item),
                        style_ctx=success_button(th),
                        small=True,
                        tip=loc_auto_notes or tr(lang, "btn_auto_upd_title"),
                        first_in_row=False,
                    )
                if item.get("release_url"):
                    _wrap_btn(
                        f"{tr(lang, 'detail_open_release')}##ins_rel",
                        lambda: webbrowser.open(item["release_url"]),
                        small=True,
                        first_in_row=False,
                    )
                if item.get("auto_update_supported"):
                    if item.get("auto_update_preserve"):
                        imgui.text_colored(th.text_muted, f"{tr(lang, 'detail_auto_upd_preserve')}{', '.join(item['auto_update_preserve'])}")
                    if loc_auto_notes:
                        imgui.push_style_color(imgui.Col_.text, th.text_muted)
                        imgui.text_wrapped(loc_auto_notes)
                        imgui.pop_style_color()
                if item.get("release_notes"):
                    imgui.spacing()
                    if imgui.begin_child("##ins_rel_notes", ImVec2(0.0, 96.0), imgui.ChildFlags_.borders):
                        with self.app.fonts.use_mono():
                            imgui.text_wrapped(str(item["release_notes"])[:1800])
                    imgui.end_child()

            imgui.spacing()

            # --- Security Audit Card ---
            with Card("##ins_sec", f"🛡 {tr(lang, 'detail_security_title')}", auto_height=True):
                vt = item.get("vt_report")
                if isinstance(vt, dict):
                    st = vt.get("status", "")
                    tone = "ok" if st == "clean" else ("warn" if st == "warning" else ("err" if st == "malicious" else "muted"))
                    lbl = (
                        f"0 / {vt['total_engines']}" if (st == "clean" and vt.get("total_engines"))
                        else (tr(lang, "detail_sec_defender_clean") if st == "clean" else st or "--")
                    )
                    StatusBadge(lbl, tone=tone).render()
                    if vt.get("sig_status"):
                        imgui.same_line(0.0, 8.0)
                        sig_lbl = (
                            f"{tr(lang, 'detail_sec_sig_valid')} ({vt.get('signer', '')})"
                            if vt["sig_status"] == "Valid"
                            else tr(lang, "detail_sec_sig_none")
                        )
                        imgui.text_colored(th.green if vt["sig_status"] == "Valid" else th.text_muted, sig_lbl)
                    if vt.get("sha256"):
                        sha = vt["sha256"]
                        with self.app.fonts.use_mono():
                            imgui.text_colored(th.text_muted, f"SHA256: {sha[:18]}...{sha[-10:]}")
                        if imgui.is_item_clicked():
                            copy_text(sha)
                            self.app.toast(tr(lang, "toast_copied", val=sha), "ok")
                        tooltip(tr(lang, "dt_copy_path_tip"))
                else:
                    imgui.push_style_color(imgui.Col_.text, th.text_muted)
                    imgui.text_wrapped(tr(lang, "detail_sec_unchecked"))
                    imgui.pop_style_color()
                imgui.spacing()
                if has_exe:
                    with teal_button(th):
                        if compact_button(f"{tr(lang, 'detail_sec_local_btn')}##ins_vtl", height=26.0):
                            be.run_security_scan_async(folder, "local")
                    imgui.same_line(0.0, 6.0)
                    if compact_button(f"{tr(lang, 'detail_sec_vt_web')}##ins_vtw", height=26.0):
                        be.open_vt_web_report_async(folder)
                    if compact_button("✅ 0/72##ins_vt0", height=26.0):
                        be.record_vt_manual(folder, 0, 72)
                    imgui.same_line(0.0, 6.0)
                    if compact_button(f"{tr(lang, 'detail_sec_vt_record')}##ins_vtm", height=26.0):
                        self._open_vt_manual_popup(folder)
                else:
                    imgui.text_colored(th.text_muted, tr(lang, "detail_sec_no_exe"))

            imgui.spacing()

            # --- Overview, Features & Notes ---
            with Card("##ins_desc", tr(lang, "detail_intro_title"), auto_height=True):
                imgui.text_wrapped(loc_desc or "--")
                if loc_use:
                    imgui.spacing()
                    imgui.text_colored(th.accent, f"{tr(lang, 'detail_use_cases_title')}:")
                    imgui.text_wrapped(loc_use)
                if loc_feats:
                    imgui.spacing()
                    imgui.text_colored(th.accent, f"✦ {tr(lang, 'detail_features_title')}")
                    for feat in loc_feats:
                        imgui.bullet_text(feat)
                if item.get("notes"):
                    imgui.spacing()
                    imgui.text_colored(th.amber, f"📝 {tr(lang, 'detail_notes_title')}")
                    imgui.text_wrapped(str(item["notes"]))

            imgui.spacing()

            # --- Technical Metadata Table ---
            with Card("##ins_meta", tr(lang, "detail_meta_title"), auto_height=True):
                with FormGrid("##ins_meta_fg", label_width=105.0) as fg:
                    fg.kv(tr(lang, "detail_meta_folder"), item.get("folder", ""), copyable=True)
                    fg.kv(tr(lang, "detail_meta_path"), item.get("path", ""), copyable=True)
                    fg.kv(tr(lang, "detail_meta_exe"), item.get("exe_rel") or "--", copyable=bool(item.get("exe_rel")))
                    fg.kv(tr(lang, "detail_meta_size"), f"{item.get('size_human', '--')} ({tr(lang, 'files_count', n=item.get('file_count', 0))})")
                    fg.kv(tr(lang, "detail_meta_stack"), item.get("tech_stack") or "--")
                    fg.kv(tr(lang, "detail_meta_license"), item.get("license") or "--")
                    fg.kv(tr(lang, "detail_meta_launches"), tr(lang, "launches_count", n=item.get("launch_count", 0)))
                    fg.kv(tr(lang, "detail_meta_mtime"), _fmt_date(item.get("mtime"), lang))
                if loc_tags:
                    imgui.spacing()
                    for ti, tg in enumerate(loc_tags):
                        if ti > 0:
                            imgui.same_line(0.0, 5.0)
                        StatusBadge(tg, tone="muted", show_dot=False).render()

        imgui.end_child()

    def render_popups(self) -> None:
        th = current_theme()
        lang = current_lang()
        if self._vt_popup_want:
            imgui.open_popup("##vt_manual_popup")
            self._vt_popup_want = False
        if not imgui.is_popup_open("##vt_manual_popup"):
            return
        center_next_modal((340.0, 0.0))
        opened, _ = imgui.begin_popup_modal("##vt_manual_popup", None, imgui.WindowFlags_.always_auto_resize)
        if opened:
            imgui.text_colored(th.accent, tr(lang, "dt_vt_manual_title"))
            imgui.separator()
            _, self._vt_mal = int_stepper("##vt_mal", self._vt_mal, 0, 100, step=1)
            imgui.same_line(0.0, 8.0)
            imgui.text_unformatted(tr(lang, "dt_vt_malicious"))
            _, self._vt_tot = int_stepper("##vt_tot", self._vt_tot, 1, 100, step=1)
            imgui.same_line(0.0, 8.0)
            imgui.text_unformatted(tr(lang, "dt_vt_total"))
            imgui.spacing()
            if imgui.button(tr(lang, "btn_cancel")):
                imgui.close_current_popup()
            imgui.same_line(0.0, 8.0)
            with accent_button(th):
                if imgui.button(tr(lang, "btn_save")):
                    self.app.backend.record_vt_manual(self._vt_folder, self._vt_mal, self._vt_tot)
                    imgui.close_current_popup()
            imgui.end_popup()


# ==========================================================================
# 2. Trilingual Edit App Modal
# ==========================================================================
class EditAppModal:
    def __init__(self, app: PortableHubDesktopApp) -> None:
        self.app = app
        self._want_open: bool = False
        self._folder: str = ""
        self._name: str = ""
        self._cat_idx: int = 0
        self._cat_ids: List[str] = []
        self._homepage: str = ""
        self._repo_url: str = ""
        self._github_repo: str = ""
        self._manual_ver: str = ""
        self._exe_rel: str = ""
        self._notes: str = ""
        self._edit_lang: str = "zh"
        self._draft: Dict[str, Dict[str, str]] = {}

    def open(self, item: Dict[str, Any]) -> None:
        self._folder = item["folder"]
        self._name = item.get("name", "")
        self._cat_ids = [c["id"] for c in self.app.backend.categories if c["id"] != "all"]
        cur_cat = item.get("category", "system")
        self._cat_idx = self._cat_ids.index(cur_cat) if cur_cat in self._cat_ids else 0
        self._homepage = item.get("homepage", "")
        self._repo_url = item.get("repo_url", "")
        self._github_repo = item.get("github_repo", "")
        self._manual_ver = item.get("manual_version", "")
        self._exe_rel = item.get("exe_rel", "")
        self._notes = item.get("notes", "")
        self._edit_lang = current_lang()
        src = item.get("i18n") if isinstance(item.get("i18n"), dict) else {}
        self._draft = {}
        for lg in SUPPORTED_LANGS:
            b = src.get(lg) if isinstance(src.get(lg), dict) else {}
            self._draft[lg] = {
                "subtitle": b.get("subtitle") or (item.get("subtitle", "") if lg == "zh" else ""),
                "tags": ", ".join(b.get("tags") or (item.get("tags", []) if lg == "zh" else [])),
                "summary": b.get("summary") or (item.get("summary", "") if lg == "zh" else ""),
                "description": b.get("description") or (item.get("description", "") if lg == "zh" else ""),
                "features": "\n".join(b.get("features") or (item.get("features", []) if lg == "zh" else [])),
                "use_cases": b.get("use_cases") or (item.get("use_cases", "") if lg == "zh" else ""),
            }
        self._want_open = True

    def render(self) -> None:
        if self._want_open:
            imgui.open_popup("##edit_app_modal")
            self._want_open = False
        if not imgui.is_popup_open("##edit_app_modal"):
            return

        th = current_theme()
        lang = current_lang()
        center_next_modal((740.0, 620.0))
        opened, _ = imgui.begin_popup_modal("##edit_app_modal", None, imgui.WindowFlags_.no_resize)
        if opened:
            imgui.text_colored(th.accent, f"✎ {tr(lang, 'edit_modal_title')} · {self._folder}")
            imgui.same_line(max(300.0, imgui.get_window_width() - 260.0))
            with purple_button(th):
                if compact_button(tr(lang, "detail_ai_btn"), height=26.0):
                    imgui.close_current_popup()
                    self.app.ai_modal.open(self._folder)
            imgui.separator()

            body_h = max(200.0, imgui.get_content_region_avail().y - 42.0)
            if imgui.begin_child("##edit_body", ImVec2(0.0, body_h)):
                _, self._name = imgui.input_text(tr(lang, "edit_name"), self._name)
                cat_labels = [
                    get_cat_name(self.app.cat_map.get(cid, {"id": cid}), lang) for cid in self._cat_ids
                ]
                _, self._cat_idx = imgui.combo(tr(lang, "edit_category"), self._cat_idx, cat_labels)
                _, self._homepage = imgui.input_text(tr(lang, "edit_homepage"), self._homepage)
                _, self._repo_url = imgui.input_text(tr(lang, "edit_repo"), self._repo_url)
                _, self._github_repo = imgui.input_text(tr(lang, "edit_github_repo"), self._github_repo)
                _, self._manual_ver = imgui.input_text(tr(lang, "edit_manual_ver"), self._manual_ver)
                _, self._exe_rel = imgui.input_text(tr(lang, "edit_exe_rel"), self._exe_rel)

                imgui.spacing()
                imgui.separator()
                imgui.spacing()

                # Language tabs
                imgui.text_colored(th.accent, tr(lang, "edit_lang_section"))
                for lg, lbl in (("zh", "简体中文"), ("en", "English"), ("ja", "日本語")):
                    if lg != "zh":
                        imgui.same_line(0.0, 6.0)
                    if self._edit_lang == lg:
                        with accent_button(th):
                            imgui.button(f"{lbl}##el_{lg}")
                    else:
                        if imgui.button(f"{lbl}##el_{lg}"):
                            self._edit_lang = lg

                d = self._draft[self._edit_lang]
                imgui.spacing()
                _, d["subtitle"] = imgui.input_text(f"{tr(lang, 'edit_subtitle')}##esub", d["subtitle"])
                _, d["tags"] = imgui.input_text(f"{tr(lang, 'edit_tags')}##etag", d["tags"])
                _, d["summary"] = imgui.input_text_multiline(f"{tr(lang, 'edit_summary')}##esum", d["summary"], ImVec2(-1.0, 56.0))
                _, d["description"] = imgui.input_text_multiline(f"{tr(lang, 'edit_description')}##edesc", d["description"], ImVec2(-1.0, 100.0))
                _, d["features"] = imgui.input_text_multiline(f"{tr(lang, 'edit_features')}##efeat", d["features"], ImVec2(-1.0, 82.0))
                _, d["use_cases"] = imgui.input_text(f"{tr(lang, 'edit_use_cases')}##euse", d["use_cases"])

                imgui.spacing()
                _, self._notes = imgui.input_text_multiline(tr(lang, "edit_notes"), self._notes, ImVec2(-1.0, 60.0))
            imgui.end_child()

            imgui.separator()
            if imgui.button(tr(lang, "btn_cancel")):
                imgui.close_current_popup()
            imgui.same_line(0.0, 8.0)
            with accent_button(th):
                if imgui.button(tr(lang, "btn_save")):
                    i18n_payload: Dict[str, Dict[str, Any]] = {}
                    for lg in SUPPORTED_LANGS:
                        b = self._draft[lg]
                        i18n_payload[lg] = {
                            "subtitle": b["subtitle"].strip(),
                            "tags": [s.strip() for s in re.split(r"[,，、]", b["tags"]) if s.strip()],
                            "summary": b["summary"].strip(),
                            "description": b["description"].strip(),
                            "features": [s.strip() for s in b["features"].splitlines() if s.strip()],
                            "use_cases": b["use_cases"].strip(),
                        }
                    self.app.backend.save_app_edits(
                        self._folder,
                        {
                            "name": self._name.strip(),
                            "category": self._cat_ids[self._cat_idx] if self._cat_ids else "system",
                            "homepage": self._homepage.strip(),
                            "repo_url": self._repo_url.strip(),
                            "github_repo": self._github_repo.strip(),
                            "manual_version": self._manual_ver.strip(),
                            "exe_rel": self._exe_rel.strip(),
                            "notes": self._notes.strip(),
                            "i18n": i18n_payload,
                        },
                    )
                    self.app.toast(tr(lang, "toast_saved"), "ok")
                    imgui.close_current_popup()
            imgui.end_popup()


# ==========================================================================
# 3. AI Trilingual Profile Assistant Modal
# ==========================================================================
class AiAssistModal:
    def __init__(self, app: PortableHubDesktopApp) -> None:
        self.app = app
        self._want_open: bool = False
        self._folder: str = ""
        self._prompt: str = ""
        self._reply: str = ""
        self._preview_text: str = ""
        self._preview_err: str = ""
        self._auto_upd: bool = True
        self._auto_shots: bool = True
        self._show_prompt: bool = False

    def open(self, folder: str) -> None:
        self._folder = folder
        self._prompt = tr(current_lang(), "ai_prompt_loading")
        self._reply = ""
        self._preview_text = ""
        self._preview_err = ""
        self._show_prompt = False
        self._want_open = True
        self.app.backend.build_ai_prompt_async(folder, current_lang())

    def on_prompt_ready(self, folder: str, res: Dict[str, Any]) -> None:
        if folder == self._folder:
            self._prompt = res.get("prompt", "")

    def render(self) -> None:
        if self._want_open:
            imgui.open_popup("##ai_assist_modal")
            self._want_open = False
        if not imgui.is_popup_open("##ai_assist_modal"):
            return

        th = current_theme()
        lang = current_lang()
        center_next_modal((760.0, 620.0))
        opened, _ = imgui.begin_popup_modal("##ai_assist_modal", None, imgui.WindowFlags_.no_resize)
        if opened:
            imgui.text_colored(th.accent, f"{tr(lang, 'ai_modal_title')} · {self._folder}")
            imgui.push_style_color(imgui.Col_.text, th.text_muted)
            imgui.text_wrapped(tr(lang, "ai_modal_desc"))
            imgui.pop_style_color()
            imgui.separator()

            body_h = max(200.0, imgui.get_content_region_avail().y - 42.0)
            if imgui.begin_child("##ai_body", ImVec2(0.0, body_h)):
                # Step 1: Copy prompt
                with Card("##ai_s1", f"STEP 1 · {tr(lang, 'ai_step1_title')}", auto_height=True):
                    with accent_button(th):
                        if imgui.button(tr(lang, "ai_copy_prompt_btn")):
                            copy_text(self._prompt)
                            self.app.toast(tr(lang, "tr_copied_prompt"), "ok")
                    imgui.same_line(0.0, 8.0)
                    if imgui.button(tr(lang, "ai_toggle_preview")):
                        self._show_prompt = not self._show_prompt
                    if self._show_prompt:
                        imgui.spacing()
                        with self.app.fonts.use_mono():
                            imgui.input_text_multiline("##ai_prompt_ro", self._prompt, ImVec2(-1.0, 150.0), imgui.InputTextFlags_.read_only)

                imgui.spacing()
                # Step 2: Paste reply
                with Card("##ai_s2", f"STEP 2 · {tr(lang, 'ai_step2_title')}", auto_height=True):
                    with self.app.fonts.use_mono():
                        _, self._reply = imgui.input_text_multiline("##ai_reply_in", self._reply, ImVec2(-1.0, 160.0))
                    if imgui.button(tr(lang, "ai_paste_btn")):
                        clip = imgui.get_clipboard_text() or ""
                        if clip:
                            self._reply = clip
                            self._do_preview(lang)
                    imgui.same_line(0.0, 6.0)
                    if imgui.button(tr(lang, "ai_preview_btn")):
                        self._do_preview(lang)
                    imgui.same_line(0.0, 6.0)
                    if imgui.button(tr(lang, "ai_clear_btn")):
                        self._reply = ""
                        self._preview_text = ""
                        self._preview_err = ""

                if self._preview_err:
                    imgui.spacing()
                    imgui.text_colored(th.red, f"✕ {self._preview_err}")
                elif self._preview_text:
                    imgui.spacing()
                    imgui.text_colored(th.green, self._preview_text)

                imgui.spacing()
                _, self._auto_upd = imgui.checkbox(tr(lang, "ai_opt_update"), self._auto_upd)
                imgui.same_line(0.0, 16.0)
                _, self._auto_shots = imgui.checkbox(tr(lang, "ai_opt_shots"), self._auto_shots)
            imgui.end_child()

            imgui.separator()
            if imgui.button(tr(lang, "btn_cancel")):
                imgui.close_current_popup()
            imgui.same_line(0.0, 8.0)
            with accent_button(th):
                if imgui.button(tr(lang, "ai_import_btn")):
                    if not self._reply.strip():
                        self.app.toast("Please paste AI reply first", "warn")
                    else:
                        self.app.backend.import_ai_reply_async(self._folder, self._reply, self._auto_upd, self._auto_shots)
                        imgui.close_current_popup()
            imgui.end_popup()

    def _do_preview(self, lang: str) -> None:
        self._preview_err = ""
        self._preview_text = ""
        try:
            res = self.app.backend.parse_ai_reply(self._reply)
            langs = ", ".join(res.get("i18n_langs") or [])
            f = res.get("fields") or {}
            self._preview_text = (
                f"✓ {tr(lang, 'ai_preview_ok', count=res['field_count'])}  "
                f"[{tr(lang, 'ai_preview_langs')}{langs or 'zh'}]\n"
                f"Name: {f.get('name', '--')}  |  Category: {f.get('category', '--')}"
            )
        except Exception as e:
            self._preview_err = str(e)


# ==========================================================================
# 4. Cross-PC JSON Merge & AI Batch Multilingual Translation Modal
# ==========================================================================
class MergeTranslateModal:
    def __init__(self, app: PortableHubDesktopApp) -> None:
        self.app = app
        self._want_open: bool = False
        self._tab: str = "import"  # "import" | "translate"

        # Import tab state
        self._file_path: str = ""
        self._raw_text: str = ""
        self._mode_idx: int = 0  # 0=fill_missing, 1=prefer_incoming, 2=new_only
        self._merge_cat: bool = True
        self._merge_to_sys: bool = False  # Default: write to gitignored data/user_catalog.json
        self._sync_db: bool = True
        self._preview: Optional[Dict[str, Any]] = None
        self._selected: set[str] = set()

        # Promote User -> System (Git) tab state
        self._prom_mode_idx: int = 1  # default: prefer_incoming
        self._prom_clear_merged: bool = True
        self._prom_preview: Optional[Dict[str, Any]] = None
        self._prom_selected: set[str] = set()
        self._prom_count: int = 0

        # Batch Translate tab state
        self._missing_count: int = 0
        self._batch_size_idx: int = 1  # 0->8, 1->12, 2->20, 3->0(all)
        self._batch_index: int = 0
        self._total_batches: int = 1
        self._batch_keys: List[str] = []
        self._tr_prompt: str = ""
        self._tr_reply: str = ""
        self._tr_to_sys: bool = False  # Default: write to gitignored data/user_catalog.json
        self._tr_preview_msg: str = ""
        self._tr_preview_err: str = ""

    def open(self, tab: str = "import") -> None:
        self._tab = tab
        self._want_open = True
        self._refresh_missing()
        self._refresh_promote()

    def _refresh_promote(self) -> None:
        modes = ("fill_missing", "prefer_incoming", "new_only")
        try:
            prev = self.app.backend.preview_user_to_system(modes[self._prom_mode_idx])
            self._prom_preview = prev
            self._prom_count = int(prev.get("total_user", 0))
            self._prom_selected = {
                it["incoming_key"]
                for it in prev.get("items", [])
                if it.get("status") in ("new", "update")
            }
        except Exception as e:
            self._prom_preview = None
            self._prom_count = 0
            self.app.toast(str(e), "err")

    def _refresh_missing(self) -> None:
        items = self.app.backend.get_missing_translations()
        self._missing_count = len(items)
        if self._missing_count > 0:
            self._load_batch_prompt()
        else:
            self._tr_prompt = ""
            self._batch_keys = []

    def _load_batch_prompt(self) -> None:
        sizes = (8, 12, 20, 0)
        bs = sizes[self._batch_size_idx]
        res = self.app.backend.build_batch_tr_prompt(self._batch_index, bs, current_lang())
        self._total_batches = res["total_batches"]
        self._batch_index = res["batch_index"]
        self._batch_keys = res["batch_keys"]
        self._tr_prompt = res["prompt"]

    def _on_file_picked(self, path: str) -> None:
        if not path:
            return
        try:
            self._file_path = path
            self._raw_text = Path(path).read_text(encoding="utf-8")
            self._run_preview()
        except Exception as e:
            self.app.toast(f"读取 JSON 失败: {e}", "err")

    def _run_preview(self) -> None:
        if not self._raw_text:
            return
        modes = ("fill_missing", "prefer_incoming", "new_only")
        try:
            prev = self.app.backend.preview_merge_json(self._raw_text, modes[self._mode_idx])
            self._preview = prev
            self._selected = {
                it["incoming_key"]
                for it in prev["items"]
                if it["status"] in ("new", "update") or it.get("local_will_update")
            }
        except Exception as e:
            self._preview = None
            self.app.toast(str(e), "err")

    def render(self) -> None:
        if self._want_open:
            imgui.open_popup("##merge_translate_modal")
            self._want_open = False
        if not imgui.is_popup_open("##merge_translate_modal"):
            return

        th = current_theme()
        lang = current_lang()
        center_next_modal((840.0, 640.0))
        opened, _ = imgui.begin_popup_modal("##merge_translate_modal", None, imgui.WindowFlags_.no_resize)
        if opened:
            imgui.text_colored(th.accent, tr(lang, "merge_modal_title"))
            imgui.same_line(imgui.get_window_width() - 40.0)
            if compact_icon_button("mt_close", draw_close_icon, size=24.0):
                imgui.close_current_popup()
            imgui.push_style_color(imgui.Col_.text, th.text_muted)
            imgui.text_wrapped(tr(lang, "merge_modal_desc"))
            imgui.pop_style_color()
            imgui.spacing()

            # Top Tab Switcher
            tabs = (
                ("import", tr(lang, "merge_tab_import")),
                ("translate", f"{tr(lang, 'merge_tab_translate')} ({self._missing_count})" if self._missing_count else tr(lang, "merge_tab_translate")),
                ("promote", f"{tr(lang, 'merge_tab_promote')} ({self._prom_count})" if self._prom_count else tr(lang, "merge_tab_promote")),
            )
            for idx_t, (tk, tlbl) in enumerate(tabs):
                if idx_t > 0:
                    imgui.same_line(0.0, 8.0)
                if self._tab == tk:
                    with accent_button(th):
                        imgui.button(f"{tlbl}##mt_tab_{tk}")
                else:
                    if imgui.button(f"{tlbl}##mt_tab_{tk}"):
                        self._tab = tk
                        if tk == "translate":
                            self._refresh_missing()
                        elif tk == "promote":
                            self._refresh_promote()
            imgui.separator()

            body_h = max(200.0, imgui.get_content_region_avail().y - 38.0)
            if self._tab == "import":
                self._render_import_tab(th, lang, body_h)
            elif self._tab == "translate":
                self._render_translate_tab(th, lang, body_h)
            else:
                self._render_promote_tab(th, lang, body_h)

            imgui.separator()
            if imgui.button(tr(lang, "btn_close")):
                imgui.close_current_popup()
            imgui.end_popup()

    def _render_import_tab(self, th, lang: str, body_h: float) -> None:
        if imgui.begin_child("##mt_imp_body", ImVec2(0.0, body_h)):
            with accent_button(th):
                if imgui.button(f"📂 {tr(lang, 'dt_browse_json')}"):
                    self.app.dialogs.open_file(
                        tr(lang, "dt_browse_json"),
                        filters=["JSON Files", "*.json", "All Files", "*.*"],
                        callback=self._on_file_picked,
                    )
            if self._file_path:
                imgui.same_line(0.0, 10.0)
                imgui.text_colored(th.cyan, Path(self._file_path).name)
            else:
                imgui.same_line(0.0, 10.0)
                imgui.text_colored(th.text_muted, tr(lang, "merge_pick_hint"))

            imgui.spacing()
            mode_changed, self._mode_idx = imgui.combo(
                tr(lang, "merge_mode_label"),
                self._mode_idx,
                [tr(lang, "merge_mode_fill"), tr(lang, "merge_mode_incoming"), tr(lang, "merge_mode_new")],
            )
            if mode_changed and self._raw_text:
                self._run_preview()

            _, self._merge_cat = imgui.checkbox(tr(lang, "merge_target_cat"), self._merge_cat)
            if self._merge_cat:
                imgui.same_line(0.0, 14.0)
                _, self._merge_to_sys = imgui.checkbox(tr(lang, "merge_target_sys"), self._merge_to_sys)
            _, self._sync_db = imgui.checkbox(tr(lang, "merge_target_db"), self._sync_db)

            if self._preview:
                imgui.spacing()
                c = self._preview["counts"]
                summary = tr(
                    lang,
                    "merge_summary_fmt",
                    fmt="apps_db.json" if self._preview["detected_format"] == "apps_db" else "catalog.json",
                    total=self._preview["total_incoming"],
                    nNew=c["new"],
                    nUpd=c["update"],
                    nSame=c["unchanged"],
                    nTr=c["needs_translation"],
                )
                imgui.text_colored(th.accent, summary)
                if compact_button(tr(lang, "merge_select_changed"), height=26.0):
                    self._selected = {
                        it["incoming_key"]
                        for it in self._preview["items"]
                        if it["status"] in ("new", "update") or it.get("local_will_update")
                    }
                imgui.same_line(0.0, 6.0)
                if compact_button(tr(lang, "merge_select_none"), height=26.0):
                    self._selected.clear()
                imgui.same_line(0.0, 16.0)
                with success_button(th):
                    if compact_button(tr(lang, "merge_btn_apply"), height=26.0):
                        self._apply_merge(lang)

                imgui.spacing()
                order = {"new": 0, "update": 1, "unchanged": 2}
                items = sorted(self._preview["items"], key=lambda x: (order.get(x["status"], 9), x["name"].lower()))
                if imgui.begin_child("##mt_items", ImVec2(0.0, max(160.0, imgui.get_content_region_avail().y - 4.0)), imgui.ChildFlags_.borders):
                    for it in items:
                        k = it["incoming_key"]
                        chk = k in self._selected
                        changed, chk = imgui.checkbox(f"##mchk_{k}", chk)
                        if changed:
                            if chk:
                                self._selected.add(k)
                            else:
                                self._selected.discard(k)
                        imgui.same_line(0.0, 8.0)
                        st = it["status"]
                        st_tone = "ok" if st == "new" else ("info" if st == "update" else "muted")
                        st_lbl = tr(lang, f"merge_status_{st}")
                        StatusBadge(st_lbl, tone=st_tone, show_dot=False).render()
                        imgui.same_line(0.0, 6.0)
                        imgui.text_unformatted(f"{it['name']} ({k})")
                        if it.get("missing_langs"):
                            imgui.same_line(0.0, 6.0)
                            imgui.text_colored(th.amber, f"[{tr(lang, 'merge_badge_untrans')}]")
                        if it.get("subtitle"):
                            imgui.same_line(0.0, 8.0)
                            imgui.text_colored(th.text_muted, str(it["subtitle"])[:48])
                imgui.end_child()
        imgui.end_child()

    def _apply_merge(self, lang: str) -> None:
        if not self._selected:
            self.app.toast("Select at least 1 item", "warn")
            return
        modes = ("fill_missing", "prefer_incoming", "new_only")
        tgt = "system" if self._merge_to_sys else "user"
        try:
            res = self.app.backend.apply_merge_json(
                self._raw_text,
                modes[self._mode_idx],
                list(self._selected),
                self._merge_cat,
                self._sync_db,
                target_catalog=tgt,
            )
            self.app.toast(
                tr(
                    lang,
                    "merge_done_toast",
                    added=len(res["added_to_catalog"]),
                    updCat=len(res["updated_in_catalog"]),
                    updDb=len(res["updated_in_local_db"]),
                ),
                "ok",
            )
            self._run_preview()
            self._refresh_missing()
            self._refresh_promote()
            if res.get("needs_translation_keys"):
                self.app.toast(tr(lang, "merge_need_tr_hint", n=len(res["needs_translation_keys"])), "info")
                self._tab = "translate"
        except Exception as e:
            self.app.toast(str(e), "err")

    def _render_promote_tab(self, th, lang: str, body_h: float) -> None:
        if imgui.begin_child("##mt_prom_body", ImVec2(0.0, body_h)):
            imgui.push_style_color(imgui.Col_.text, th.text_muted)
            imgui.text_wrapped(tr(lang, "promote_desc"))
            imgui.pop_style_color()
            imgui.spacing()

            if compact_button(tr(lang, "promote_refresh_btn"), height=26.0):
                self._refresh_promote()
            imgui.same_line(0.0, 12.0)
            imgui.set_next_item_width(340.0)
            m_ch, self._prom_mode_idx = imgui.combo(
                tr(lang, "merge_mode_label"),
                self._prom_mode_idx,
                [tr(lang, "merge_mode_fill"), tr(lang, "merge_mode_incoming"), tr(lang, "merge_mode_new")],
            )
            if m_ch:
                self._refresh_promote()

            _, self._prom_clear_merged = imgui.checkbox(tr(lang, "promote_clear_merged"), self._prom_clear_merged)
            imgui.spacing()

            prev = self._prom_preview
            if not prev or not prev.get("items"):
                imgui.text_colored(th.text_muted, tr(lang, "promote_empty"))
            else:
                c = prev["counts"]
                summary = tr(
                    lang,
                    "promote_summary_fmt",
                    total=prev["total_user"],
                    nNew=c["new"],
                    nUpd=c["update"],
                    nSame=c["unchanged"],
                    nTr=c["needs_translation"],
                )
                imgui.text_colored(th.accent, summary)
                if compact_button(tr(lang, "merge_select_changed"), height=26.0):
                    self._prom_selected = {
                        it["incoming_key"] for it in prev["items"] if it["status"] in ("new", "update")
                    }
                imgui.same_line(0.0, 6.0)
                if compact_button(tr(lang, "merge_select_none"), height=26.0):
                    self._prom_selected.clear()
                imgui.same_line(0.0, 14.0)
                with success_button(th):
                    if compact_button(tr(lang, "promote_btn_apply"), height=26.0):
                        self._apply_promote(lang)

                imgui.spacing()
                order = {"new": 0, "update": 1, "unchanged": 2}
                items = sorted(prev["items"], key=lambda x: (order.get(x["status"], 9), x["name"].lower()))
                if imgui.begin_child("##mt_prom_items", ImVec2(0.0, max(160.0, imgui.get_content_region_avail().y - 4.0)), imgui.ChildFlags_.borders):
                    for it in items:
                        k = it["incoming_key"]
                        chk = k in self._prom_selected
                        changed, chk = imgui.checkbox(f"##pchk_{k}", chk)
                        if changed:
                            if chk:
                                self._prom_selected.add(k)
                            else:
                                self._prom_selected.discard(k)
                        imgui.same_line(0.0, 8.0)
                        st = it["status"]
                        st_tone = "ok" if st == "new" else ("info" if st == "update" else "muted")
                        StatusBadge(tr(lang, f"merge_status_{st}"), tone=st_tone, show_dot=False).render()
                        imgui.same_line(0.0, 6.0)
                        imgui.text_unformatted(f"{it['name']} ({k})")
                        if it.get("missing_langs"):
                            imgui.same_line(0.0, 6.0)
                            imgui.text_colored(th.amber, f"[{tr(lang, 'merge_badge_untrans')}]")
                        if it.get("changed_fields") and st == "update":
                            imgui.same_line(0.0, 8.0)
                            flds = ", ".join(it["changed_fields"][:5])
                            imgui.text_colored(th.text_muted, f"[{flds}]")
                imgui.end_child()
        imgui.end_child()

    def _apply_promote(self, lang: str) -> None:
        if not self._prom_selected:
            self.app.toast("Select at least 1 item", "warn")
            return
        modes = ("fill_missing", "prefer_incoming", "new_only")
        try:
            res = self.app.backend.apply_user_to_system(
                mode=modes[self._prom_mode_idx],
                selected_keys=list(self._prom_selected),
                clear_merged=self._prom_clear_merged,
            )
            self.app.toast(
                tr(
                    lang,
                    "promote_done_toast",
                    added=len(res["added_to_system"]),
                    upd=len(res["updated_in_system"]),
                    rem=res["remaining_user_count"],
                ),
                "ok",
            )
            self._refresh_promote()
            self._refresh_missing()
        except Exception as e:
            self.app.toast(str(e), "err")

    def _render_translate_tab(self, th, lang: str, body_h: float) -> None:
        if imgui.begin_child("##mt_tr_body", ImVec2(0.0, body_h)):
            if compact_button(tr(lang, "tr_refresh_btn"), height=26.0):
                self._refresh_missing()
            imgui.same_line(0.0, 12.0)
            if self._missing_count == 0:
                imgui.text_colored(th.green, tr(lang, "tr_all_done"))
            else:
                imgui.text_colored(th.amber, tr(lang, "tr_missing_banner", n=self._missing_count))
                imgui.spacing()

                imgui.set_next_item_width(90.0)
                ch, self._batch_size_idx = imgui.combo(
                    tr(lang, "tr_batch_size"), self._batch_size_idx, ["8", "12", "20", tr(lang, "tr_batch_all")]
                )
                if ch:
                    self._batch_index = 0
                    self._load_batch_prompt()
                imgui.same_line(0.0, 10.0)
                if compact_button(tr(lang, "tr_prev_batch"), height=26.0) and self._batch_index > 0:
                    self._batch_index -= 1
                    self._load_batch_prompt()
                imgui.same_line(0.0, 6.0)
                imgui.text_colored(
                    th.accent,
                    tr(lang, "tr_batch_label", cur=self._batch_index + 1, total=self._total_batches, count=len(self._batch_keys)),
                )
                imgui.same_line(0.0, 6.0)
                if compact_button(tr(lang, "tr_next_batch"), height=26.0) and self._batch_index < self._total_batches - 1:
                    self._batch_index += 1
                    self._load_batch_prompt()
                imgui.same_line(0.0, 12.0)
                with accent_button(th):
                    if compact_button(tr(lang, "tr_copy_prompt"), height=26.0):
                        copy_text(self._tr_prompt)
                        self.app.toast(tr(lang, "tr_copied_prompt"), "ok")

                imgui.text_colored(th.text_muted, ", ".join(self._batch_keys))
                with self.app.fonts.use_mono():
                    imgui.input_text_multiline("##tr_prompt_ro", self._tr_prompt, ImVec2(-1.0, 140.0), imgui.InputTextFlags_.read_only)

                imgui.spacing()
                imgui.text_colored(th.accent, tr(lang, "tr_paste_title"))
                with self.app.fonts.use_mono():
                    _, self._tr_reply = imgui.input_text_multiline("##tr_reply_in", self._tr_reply, ImVec2(-1.0, 130.0))

                _, self._tr_to_sys = imgui.checkbox(tr(lang, "merge_target_sys"), self._tr_to_sys)
                if imgui.button(tr(lang, "tr_paste_clip")):
                    clip = imgui.get_clipboard_text() or ""
                    if clip:
                        self._tr_reply = clip
                imgui.same_line(0.0, 6.0)
                if imgui.button(tr(lang, "tr_preview_btn")):
                    self._do_tr_import(preview_only=True, lang=lang)
                imgui.same_line(0.0, 6.0)
                with success_button(th):
                    if imgui.button(tr(lang, "tr_import_btn")):
                        self._do_tr_import(preview_only=False, lang=lang)

                if self._tr_preview_err:
                    imgui.text_colored(th.red, f"✕ {self._tr_preview_err}")
                elif self._tr_preview_msg:
                    imgui.text_colored(th.green, self._tr_preview_msg)
        imgui.end_child()

    def _do_tr_import(self, preview_only: bool, lang: str) -> None:
        self._tr_preview_err = ""
        self._tr_preview_msg = ""
        if not self._tr_reply.strip():
            self._tr_preview_err = "Empty JSON"
            return
        try:
            tgt = "system" if self._tr_to_sys else "user"
            res = self.app.backend.import_batch_tr(self._tr_reply, preview_only=preview_only, target_catalog=tgt)
            if preview_only:
                keys_s = ", ".join(e["key"] for e in res["entries"][:8])
                self._tr_preview_msg = f"{tr(lang, 'tr_preview_ok', count=res['matched_count'])} [{keys_s}]"
            else:
                self._tr_reply = ""
                self.app.toast(tr(lang, "tr_import_done", count=res["matched_count"], rem=res["remaining_missing"]), "ok")
                self._refresh_missing()
                self._refresh_promote()
        except Exception as e:
            self._tr_preview_err = str(e)


# ==========================================================================
# 5. Settings Modal
# ==========================================================================
class SettingsModal:
    def __init__(self, app: PortableHubDesktopApp) -> None:
        self.app = app
        self._want_open: bool = False
        self._gh_token: str = ""
        self._vt_key: str = ""

    def open(self) -> None:
        self._gh_token = ""
        self._vt_key = ""
        self._want_open = True

    def render(self) -> None:
        if self._want_open:
            imgui.open_popup("##ph_settings_modal")
            self._want_open = False
        if not imgui.is_popup_open("##ph_settings_modal"):
            return

        th = current_theme()
        lang = current_lang()
        center_next_modal((560.0, 0.0))
        opened, _ = imgui.begin_popup_modal("##ph_settings_modal", None, imgui.WindowFlags_.always_auto_resize)
        if opened:
            imgui.text_colored(th.accent, f"⚙ {tr(lang, 'settings_title')}")
            imgui.separator()
            imgui.spacing()

            # Language switcher
            imgui.text_unformatted(tr(lang, "settings_lang_label"))
            for lg, lbl in (("zh", "简体中文"), ("en", "English"), ("ja", "日本語")):
                if lg != "zh":
                    imgui.same_line(0.0, 8.0)
                if lang == lg:
                    with accent_button(th):
                        imgui.button(f"{lbl}##set_lg_{lg}")
                else:
                    if imgui.button(f"{lbl}##set_lg_{lg}"):
                        self.app.set_language(lg)

            imgui.spacing()
            imgui.text_colored(th.text_muted, tr(lang, "dt_settings_note_fonts"))
            if imgui.button(tr(lang, "dt_settings_theme_btn")):
                imgui.close_current_popup()
                self.app.open_theme_popup()
            imgui.same_line(0.0, 8.0)
            if imgui.button(tr(lang, "dt_settings_font_btn")):
                imgui.close_current_popup()
                self.app.fonts.open_modal()

            imgui.spacing()
            imgui.separator()
            imgui.spacing()

            # GitHub Token
            imgui.text_unformatted(tr(lang, "settings_gh_label"))
            imgui.set_next_item_width(-1.0)
            _, self._gh_token = imgui.input_text("##set_gh", self._gh_token, imgui.InputTextFlags_.password)
            has_gh = bool(self.app.backend.settings.get("github_token"))
            imgui.push_style_color(imgui.Col_.text, th.green if has_gh else th.text_muted)
            imgui.text_wrapped(tr(lang, "settings_gh_saved" if has_gh else "settings_gh_hint"))
            imgui.pop_style_color()

            imgui.spacing()

            # VirusTotal Key
            imgui.text_unformatted(tr(lang, "settings_vt_label"))
            imgui.set_next_item_width(-1.0)
            _, self._vt_key = imgui.input_text("##set_vt", self._vt_key, imgui.InputTextFlags_.password)
            has_vt = bool(self.app.backend.settings.get("virustotal_api_key"))
            imgui.push_style_color(imgui.Col_.text, th.green if has_vt else th.text_muted)
            imgui.text_wrapped(tr(lang, "settings_vt_saved" if has_vt else "settings_vt_hint"))
            imgui.pop_style_color()

            imgui.spacing()
            imgui.separator()
            if imgui.button(tr(lang, "btn_close")):
                imgui.close_current_popup()
            imgui.same_line(0.0, 8.0)
            with accent_button(th):
                if imgui.button(tr(lang, "settings_save")):
                    self.app.backend.save_db_settings(
                        language=lang,
                        github_token=self._gh_token or None,
                        virustotal_api_key=self._vt_key or None,
                    )
                    self.app.toast(tr(lang, "toast_settings_saved"), "ok")
                    imgui.close_current_popup()
            imgui.end_popup()
