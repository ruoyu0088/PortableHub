"""Flow Launcher-style Quick Command Palette & Custom Action Manager for PortableHub Desktop."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Callable, Dict, List, Optional

from imgui_bundle import ImVec2, imgui
from imgui_kit import (
    accent_button,
    copy_text,
    current_lang,
    current_theme,
    danger_button,
    tooltip,
    u32,
    with_alpha,
)

from .i18n import (
    get_action_loc,
    get_app_all_lang_text,
    get_app_loc,
    get_app_loc_list,
    get_auto_update_notes,
    tr,
)
from .widgets import compact_button

if TYPE_CHECKING:
    from .app import PortableHubDesktopApp


def _extract_acronym(text: str) -> str:
    if not text:
        return ""
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", str(text))
    parts = [p for p in re.split(r"[\s\-_.:/\\()]+", spaced) if p]
    return "".join(p[0] for p in parts).lower()


def _fuzzy_subseq_score(target: str, query: str) -> int:
    ti = 0
    qi = 0
    streak = 0
    score = 0
    first_hit = -1
    tlen, qlen = len(target), len(query)
    while ti < tlen and qi < qlen:
        if target[ti] == query[qi]:
            if first_hit < 0:
                first_hit = ti
            streak += 1
            score += 10 + streak * 4
            if ti == 0 or target[ti - 1] in " -_./\\":
                score += 8
            qi += 1
        else:
            streak = 0
        ti += 1
    if qi < qlen:
        return 0
    return max(1, score - min(25, first_hit))


def score_launcher_app(app: Dict[str, Any], raw_query: str, lang: str) -> int:
    q = raw_query.strip().lower()
    usage_boost = min(40, int(app.get("launch_count") or 0) * 6) + (18 if app.get("favorite") else 0) + (6 if app.get("exe_path") else 0)
    if not q:
        return 100 + usage_boost

    name = (app.get("name") or "").lower()
    folder = (app.get("folder") or "").lower()
    exe_name = (app.get("exe_rel") or "").replace("\\", "/").split("/")[-1].lower()
    exe_stem = re.sub(r"\.(exe|bat|cmd)$", "", exe_name)
    subtitle = get_app_loc(app, "subtitle", lang).lower()
    tags = " ".join(get_app_loc_list(app, "tags", lang)).lower()
    all_lang = get_app_all_lang_text(app).lower()
    members = " ".join(app.get("member_exes") or []).lower()

    best = 0
    if name == q or folder == q or exe_stem == q:
        best = max(best, 1000)
    if name.startswith(q):
        best = max(best, 860 - min(80, len(name) - len(q)))
    if exe_stem and exe_stem.startswith(q):
        best = max(best, 840 - min(80, len(exe_stem) - len(q)))
    if folder.startswith(q):
        best = max(best, 820 - min(80, len(folder) - len(q)))

    ac_name = _extract_acronym(app.get("name") or "")
    ac_exe = _extract_acronym(exe_stem)
    if ac_name and ac_name.startswith(q):
        best = max(best, 760 - min(40, len(ac_name) - len(q)))
    if ac_exe and ac_exe.startswith(q):
        best = max(best, 740 - min(40, len(ac_exe) - len(q)))

    idx_n = name.find(q)
    if idx_n >= 0:
        best = max(best, 660 - min(80, idx_n * 4))
    idx_e = exe_stem.find(q)
    if idx_e >= 0:
        best = max(best, 640 - min(80, idx_e * 4))
    idx_f = folder.find(q)
    if idx_f >= 0:
        best = max(best, 620 - min(80, idx_f * 4))
    if q in members:
        best = max(best, 560)
    if q in tags:
        best = max(best, 500)
    if q in subtitle:
        best = max(best, 460)
    if q in all_lang:
        best = max(best, 430)

    if best == 0 and len(q) >= 2:
        fz = max(_fuzzy_subseq_score(name, q), _fuzzy_subseq_score(exe_stem, q), _fuzzy_subseq_score(folder, q))
        if fz > 0:
            best = 240 + fz

    if best == 0 and " " in q:
        words = [w for w in q.split() if w]
        hay = f"{name} {folder} {exe_name} {members} {subtitle} {tags} {all_lang}"
        if all(w in hay for w in words):
            best = 420

    return (best + usage_boost) if best > 0 else 0


class FlowLauncherModal:
    """Flow Launcher-style overlay modal with Action Menu & Custom Action Editor."""

    def __init__(self, app: PortableHubDesktopApp) -> None:
        self.app = app
        self.is_open: bool = False
        self._want_open: bool = False
        self._want_close: bool = False
        self._opened_frame: int = -1
        self._focus_input: bool = False

        self.mode: str = "apps"  # "apps" | "actions" | "manage"
        self.query: str = ""
        self.saved_app_query: str = ""
        self.selected_idx: int = 0
        self.selected_app: Optional[Dict[str, Any]] = None

        # Custom Action form state
        self._edit_id: str = ""
        self._la_name: str = ""
        self._la_icon: str = "⚡"
        self._la_type_idx: int = 0  # 0=command, 1=url, 2=copy
        self._la_scope_idx: int = 0  # 0=always, 1=has_exe, 2=has_homepage
        self._la_exe: str = ""
        self._la_args: str = ""
        self._la_cwd: str = "{dir}"
        self._la_url: str = ""
        self._la_text: str = ""
        self._la_sub: str = ""
        self._la_kw: str = ""
        self._la_admin: bool = False
        self._la_terminal: bool = False

    def open(self, initial_query: str = "") -> None:
        self.mode = "apps"
        self.selected_app = None
        self.query = initial_query
        self.saved_app_query = initial_query
        self.selected_idx = 0
        self.is_open = True
        self._want_open = True
        self._want_close = False
        self._opened_frame = -1
        self._focus_input = True

    def close(self) -> None:
        self.is_open = False
        self._want_open = False
        self._want_close = True
        self.mode = "apps"
        self.selected_app = None

    def toggle(self) -> None:
        if self.is_open or imgui.is_popup_open("##flow_launcher_modal"):
            self.close()
        else:
            self.open()

    def _enter_actions(self, app_item: Dict[str, Any]) -> None:
        self.saved_app_query = self.query
        self.selected_app = app_item
        self.mode = "actions"
        self.query = ""
        self.selected_idx = 0
        self._focus_input = True

    def _exit_actions(self) -> None:
        self.mode = "apps"
        self.selected_app = None
        self.query = self.saved_app_query
        self.selected_idx = 0
        self._focus_input = True

    def _build_actions_for_app(self, item: Dict[str, Any], lang: str) -> List[Dict[str, Any]]:
        be = self.app.backend
        has_exe = bool(item.get("exe_path"))
        has_home = bool(item.get("homepage") or item.get("repo_url"))
        folder = item["folder"]
        name = item.get("name", folder)

        actions: List[Dict[str, Any]] = [
            {
                "id": "__launch",
                "icon": "▶",
                "name": tr(lang, "la_act_launch", name=name),
                "subtitle": tr(lang, "la_act_launch_sub", exe=item.get("exe_rel")) if item.get("exe_rel") else tr(lang, "la_act_launch_sub_def"),
                "shortcut": "Enter",
                "keywords": "run launch start open 运行 启动 起動",
                "disabled": not has_exe,
                "exec": lambda: (self.close(), be.launch_app(folder)),
            },
            {
                "id": "__dc",
                "icon": "📂",
                "name": tr(lang, "la_act_dc"),
                "subtitle": item.get("path", ""),
                "shortcut": "Ctrl+Enter",
                "keywords": "dc double doublecmd commander dir folder 目录 フォルダ",
                "exec": lambda: (self.close(), be.open_folder(folder, "doublecmd")),
            },
            {
                "id": "__exp",
                "icon": "🗂",
                "name": tr(lang, "la_act_explorer"),
                "subtitle": tr(lang, "la_act_explorer_sub", exe=item.get("exe_rel") or folder) if has_exe else item.get("path", ""),
                "shortcut": "Ctrl+Shift+Enter",
                "keywords": "explorer exp win folder dir reveal 资源管理器 エクスプローラー",
                "exec": lambda: (self.close(), be.open_folder(folder, "explorer")),
            },
            {
                "id": "__check",
                "icon": "↻",
                "name": tr(lang, "la_act_check"),
                "subtitle": tr(lang, "la_act_check_sub", ver=item["local_version"]) if item.get("local_version") else tr(lang, "la_act_check_sub_none"),
                "shortcut": "Ctrl+U",
                "keywords": "check update version ver 检查 更新 確認",
                "exec": lambda: (self.close(), be.check_single_update_async(folder)),
            },
        ]

        if item.get("auto_update_supported"):
            is_hot = item.get("update_status") == "update_available"
            actions.append(
                {
                    "id": "__auto_upd",
                    "icon": "⚡",
                    "name": tr(lang, "la_act_auto_hot", ver=item.get("latest_version", "")) if is_hot else tr(lang, "la_act_auto"),
                    "subtitle": get_auto_update_notes(item, lang) or tr(lang, "la_act_auto_sub_def"),
                    "badge": "NEW" if is_hot else "AUTO",
                    "badge_hot": is_hot,
                    "shortcut": "Ctrl+Shift+U",
                    "keywords": "auto upgrade update install 自动更新 升级 自動更新",
                    "exec": lambda: (self.close(), self.app.confirm_auto_update(item)),
                }
            )

        actions.extend(
            [
                {
                    "id": "__vt",
                    "icon": "🛡",
                    "name": tr(lang, "la_act_vt"),
                    "subtitle": tr(lang, "la_act_vt_sub"),
                    "keywords": "vt virus scan defender security 安全 查杀 検査",
                    "disabled": not has_exe,
                    "exec": lambda: (self.close(), be.run_security_scan_async(folder, "local")),
                },
                {
                    "id": "__copy",
                    "icon": "📋",
                    "name": tr(lang, "la_act_copy_exe") if has_exe else tr(lang, "la_act_copy_dir"),
                    "subtitle": item.get("exe_path") or item.get("path", ""),
                    "keywords": "copy path clipboard exe 复制 路径 コピー",
                    "exec": lambda: (
                        copy_text(item.get("exe_path") or item.get("path", "")),
                        self.app.toast(tr(lang, "toast_copied", val=item.get("exe_path") or item.get("path", "")), "ok"),
                        self.close(),
                    ),
                },
                {
                    "id": "__detail",
                    "icon": "🔎",
                    "name": tr(lang, "la_act_detail"),
                    "subtitle": tr(lang, "la_act_detail_sub"),
                    "keywords": "detail info edit 详情 编辑 詳細",
                    "exec": lambda: (self.close(), self.app.select_app(folder, open_inspector=True)),
                },
            ]
        )

        # Custom & config actions
        for act in be.launcher_actions:
            cond = act.get("only_when", "always")
            if cond == "has_exe" and not has_exe:
                continue
            if cond in ("has_homepage", "has_repo") and not has_home:
                continue
            a_name = get_action_loc(act, "name", lang)
            a_sub = get_action_loc(act, "subtitle", lang)
            kw = " ".join(act.get("keywords") or []) + f" {act.get('type', '')} {act.get('executable', '')} {act.get('name', '')}"
            actions.append(
                {
                    "id": act["id"],
                    "icon": act.get("icon") or "⚡",
                    "name": a_name,
                    "subtitle": a_sub or act.get("url") or act.get("text") or f"{act.get('executable', '')} {act.get('args', '')}".strip(),
                    "badge": tr(lang, "la_badge_user") if act.get("source") == "user" else tr(lang, "la_badge_config"),
                    "keywords": kw,
                    "exec": (lambda a=act: (self.close(), be.run_custom_action(folder, a))),
                }
            )

        actions.append(
            {
                "id": "__manage_actions",
                "icon": "＋",
                "name": tr(lang, "la_act_add"),
                "subtitle": tr(lang, "la_act_add_sub"),
                "keywords": "add new custom action manage 添加 新增 自定义 追加",
                "exec": lambda: setattr(self, "mode", "manage"),
            }
        )
        return actions

    def _reset_form(self) -> None:
        self._edit_id = ""
        self._la_name = ""
        self._la_icon = "⚡"
        self._la_type_idx = 0
        self._la_scope_idx = 0
        self._la_exe = ""
        self._la_args = ""
        self._la_cwd = "{dir}"
        self._la_url = ""
        self._la_text = ""
        self._la_sub = ""
        self._la_kw = ""
        self._la_admin = False
        self._la_terminal = False

    def _load_action_to_form(self, act: Dict[str, Any]) -> None:
        types = ("command", "url", "copy")
        scopes = ("always", "has_exe", "has_homepage")
        self._edit_id = act.get("id", "")
        self._la_name = act.get("name", "")
        self._la_icon = act.get("icon", "⚡")
        self._la_type_idx = types.index(act.get("type", "command")) if act.get("type") in types else 0
        self._la_scope_idx = scopes.index(act.get("only_when", "always")) if act.get("only_when") in scopes else 0
        self._la_exe = act.get("executable", "")
        self._la_args = act.get("args", "")
        self._la_cwd = act.get("cwd", "{dir}")
        self._la_url = act.get("url", "")
        self._la_text = act.get("text", "")
        self._la_sub = act.get("subtitle", "")
        self._la_kw = ", ".join(act.get("keywords") or [])
        self._la_admin = bool(act.get("run_as_admin", False))
        self._la_terminal = bool(act.get("terminal", False))

    def _apply_preset(self, preset: str) -> None:
        self._reset_form()
        if preset == "vscode":
            self._la_name = "用 VS Code 打开目录"
            self._la_icon = "📝"
            self._la_type_idx = 0
            self._la_exe = "code"
            self._la_args = '"{dir}"'
            self._la_sub = "VS Code: {dir}"
            self._la_kw = "vscode, code, edit"
        elif preset == "cmd":
            self._la_name = "在此处打开 CMD"
            self._la_icon = "⬛"
            self._la_type_idx = 0
            self._la_exe = "cmd.exe"
            self._la_args = '/K cd /d "{dir}"'
            self._la_terminal = True
            self._la_sub = "CMD: {dir}"
            self._la_kw = "cmd, dos, shell"
        elif preset == "google":
            self._la_name = "Google Search"
            self._la_icon = "🔍"
            self._la_type_idx = 1
            self._la_url = "https://www.google.com/search?q={name}"
            self._la_sub = "Search {name}"
            self._la_kw = "google, search, 搜索"
        elif preset == "copy_cd":
            self._la_name = "Copy cd Command"
            self._la_icon = "📋"
            self._la_type_idx = 2
            self._la_text = 'cd /d "{dir}"'
            self._la_sub = 'cd /d "{dir}"'
            self._la_kw = "cd, copy, dir"

    def render(self) -> None:
        if self._want_open:
            imgui.open_popup("##flow_launcher_modal")
            self._want_open = False
            self._want_close = False
            self._opened_frame = imgui.get_frame_count()

        if not self.is_open and not self._want_close and not imgui.is_popup_open("##flow_launcher_modal"):
            return

        th = current_theme()
        lang = current_lang()
        vp = imgui.get_main_viewport()
        modal_w = min(760.0, max(540.0, vp.work_size.x * 0.62))
        modal_h = min(560.0, max(380.0, vp.work_size.y * 0.72))

        imgui.set_next_window_pos(
            ImVec2(vp.work_pos.x + (vp.work_size.x - modal_w) * 0.5, vp.work_pos.y + vp.work_size.y * 0.10),
            imgui.Cond_.always,
        )
        imgui.set_next_window_size(ImVec2(modal_w, modal_h), imgui.Cond_.always)

        flags = (
            imgui.WindowFlags_.no_title_bar
            | imgui.WindowFlags_.no_resize
            | imgui.WindowFlags_.no_move
            | imgui.WindowFlags_.no_scrollbar
            | imgui.WindowFlags_.no_scroll_with_mouse
        )
        imgui.push_style_var(imgui.StyleVar_.window_padding, ImVec2(14.0, 12.0))
        imgui.push_style_var(imgui.StyleVar_.window_rounding, 12.0)
        imgui.push_style_color(imgui.Col_.popup_bg, th.card_bg)
        imgui.push_style_color(imgui.Col_.border, th.accent)

        opened, _ = imgui.begin_popup_modal("##flow_launcher_modal", None, flags)
        if opened:
            # Deferred close requested from outside (e.g. Ctrl+K toggle)
            if self._want_close:
                self._want_close = False
                self.is_open = False
                imgui.close_current_popup()
                imgui.end_popup()
                imgui.pop_style_color(2)
                imgui.pop_style_var(2)
                return

            # Close on backdrop click (check mouse outside modal rect, skip opening frame)
            if imgui.get_frame_count() > self._opened_frame and imgui.is_mouse_clicked(0):
                wp = imgui.get_window_pos()
                ws = imgui.get_window_size()
                mp = imgui.get_mouse_pos()
                outside = mp.x < wp.x or mp.x > wp.x + ws.x or mp.y < wp.y or mp.y > wp.y + ws.y
                if outside:
                    self.close()
                    self._want_close = False
                    imgui.close_current_popup()
                    imgui.end_popup()
                    imgui.pop_style_color(2)
                    imgui.pop_style_var(2)
                    return

            # Keyboard ESC (works even when input_text is focused!)
            if imgui.is_key_pressed(imgui.Key.escape, False):
                if self.mode == "manage":
                    self.mode = "actions" if self.selected_app else "apps"
                    self._focus_input = True
                elif self.mode == "actions":
                    self._exit_actions()
                else:
                    self.close()
                    self._want_close = False
                    imgui.close_current_popup()
                    imgui.end_popup()
                    imgui.pop_style_color(2)
                    imgui.pop_style_var(2)
                    return

            self._render_header(th, lang)
            imgui.separator()

            footer_h = 28.0
            body_h = max(120.0, imgui.get_content_region_avail().y - footer_h - 8.0)

            if not self._want_close:
                if self.mode == "manage":
                    self._render_manage_view(th, lang, body_h)
                elif self.mode == "actions" and self.selected_app is not None:
                    self._render_actions_view(th, lang, body_h)
                else:
                    self._render_apps_view(th, lang, body_h)

            if self._want_close:
                self._want_close = False
                self.is_open = False
                imgui.close_current_popup()
                imgui.end_popup()
                imgui.pop_style_color(2)
                imgui.pop_style_var(2)
                return

            imgui.separator()
            self._render_footer(th, lang)
            imgui.end_popup()
        else:
            self.is_open = False
            self._want_close = False

        imgui.pop_style_color(2)
        imgui.pop_style_var(2)

    def _render_header(self, th, lang: str) -> None:
        # Left indicator or back chip
        if self.mode == "actions" and self.selected_app:
            with accent_button(th):
                if imgui.button(f"← {self.selected_app.get('name', '')}##la_back"):
                    self._exit_actions()
            imgui.same_line(0.0, 8.0)
        else:
            imgui.text_colored(th.accent, "⚡")
            imgui.same_line(0.0, 8.0)

        # Right side buttons width calculation
        btn_lbl = tr(lang, "launcher_back_btn") if self.mode == "manage" else tr(lang, "launcher_add_action_btn")
        btn_w = imgui.calc_text_size(btn_lbl).x + 20.0
        close_w = 28.0
        input_w = max(120.0, imgui.get_content_region_avail().x - btn_w - close_w - 16.0)

        if self.mode != "manage":
            if self._focus_input:
                imgui.set_keyboard_focus_here()
                self._focus_input = False
            imgui.set_next_item_width(input_w)
            ph = tr(lang, "launcher_ph_actions") if self.mode == "actions" else tr(lang, "launcher_ph_apps")
            changed, new_q = imgui.input_text_with_hint("##launcher_query", ph, self.query)
            if changed:
                self.query = new_q
                self.selected_idx = 0
        else:
            imgui.text_colored(th.text, tr(lang, "launcher_manage_title"))
            imgui.same_line(imgui.get_window_width() - btn_w - close_w - 28.0)

        if self.mode != "manage":
            imgui.same_line(0.0, 8.0)
        if imgui.button(f"{btn_lbl}##la_manage_btn", ImVec2(btn_w, 0.0)):
            if self.mode == "manage":
                self.mode = "actions" if self.selected_app else "apps"
                self._focus_input = True
            else:
                self.mode = "manage"
        imgui.same_line(0.0, 6.0)
        if imgui.button("×##la_close", ImVec2(close_w, 0.0)):
            self.close()

    def _render_apps_view(self, th, lang: str, body_h: float) -> None:
        apps = self.app.backend.apps
        scored = []
        for a in apps:
            s = score_launcher_app(a, self.query, lang)
            if s > 0:
                scored.append((s, a))
        scored.sort(key=lambda x: (-x[0], (x[1].get("name") or "").lower()))
        results = [a for _, a in scored[:24]]

        if results:
            self.selected_idx = max(0, min(self.selected_idx, len(results) - 1))
        else:
            self.selected_idx = 0

        io = imgui.get_io()
        ctrl = io.key_ctrl
        shift = io.key_shift
        alt = io.key_alt

        # Navigation & action hotkeys
        if results:
            if imgui.is_key_pressed(imgui.Key.down_arrow) or (ctrl and imgui.is_key_pressed(imgui.Key.n)):
                self.selected_idx = (self.selected_idx + 1) % len(results)
            elif imgui.is_key_pressed(imgui.Key.up_arrow) or (ctrl and imgui.is_key_pressed(imgui.Key.p)):
                self.selected_idx = (self.selected_idx - 1) % len(results)

            cur_app = results[self.selected_idx]

            # Alt+1 .. Alt+9 direct launch
            if alt and not ctrl:
                num_keys = [
                    imgui.Key._1, imgui.Key._2, imgui.Key._3, imgui.Key._4, imgui.Key._5,
                    imgui.Key._6, imgui.Key._7, imgui.Key._8, imgui.Key._9,
                ]
                for idx_k, key_code in enumerate(num_keys):
                    if idx_k < len(results) and imgui.is_key_pressed(key_code):
                        target = results[idx_k]
                        self.close()
                        self.app.backend.launch_app(target["folder"])
                        return

            if imgui.is_key_pressed(imgui.Key.tab) or (shift and not ctrl and imgui.is_key_pressed(imgui.Key.enter)):
                self._enter_actions(cur_app)
                return
            if ctrl and shift and (imgui.is_key_pressed(imgui.Key.enter) or imgui.is_key_pressed(imgui.Key.keypad_enter)):
                self.close()
                self.app.backend.open_folder(cur_app["folder"], "explorer")
                return
            if ctrl and not shift and (imgui.is_key_pressed(imgui.Key.enter) or imgui.is_key_pressed(imgui.Key.keypad_enter)):
                self.close()
                self.app.backend.open_folder(cur_app["folder"], "doublecmd")
                return
            if ctrl and imgui.is_key_pressed(imgui.Key.u):
                self.close()
                if shift and cur_app.get("auto_update_supported"):
                    self.app.confirm_auto_update(cur_app)
                else:
                    self.app.backend.check_single_update_async(cur_app["folder"])
                return
            if not ctrl and not shift and (imgui.is_key_pressed(imgui.Key.enter) or imgui.is_key_pressed(imgui.Key.keypad_enter)):
                self.close()
                self.app.backend.launch_app(cur_app["folder"])
                return

        if imgui.begin_child("##la_apps_list", ImVec2(0.0, body_h)):
            if not results:
                imgui.dummy(ImVec2(0, 28))
                imgui.text_colored(th.text_muted, tr(lang, "launcher_empty_apps", q=self.query))
            else:
                row_h = 52.0
                dl = imgui.get_window_draw_list()
                for idx, item in enumerate(results):
                    is_sel = idx == self.selected_idx
                    p0 = imgui.get_cursor_screen_pos()
                    avail_w = imgui.get_content_region_avail().x
                    p1 = ImVec2(p0.x + avail_w, p0.y + row_h)

                    imgui.push_id(f"la_app_{idx}")
                    clicked = imgui.invisible_button("##row_hit", ImVec2(avail_w, row_h))
                    hovered = imgui.is_item_hovered()
                    right_clicked = hovered and imgui.is_mouse_clicked(1)

                    if hovered and (io.mouse_delta.x != 0 or io.mouse_delta.y != 0):
                        self.selected_idx = idx
                        is_sel = True

                    # Row background
                    if is_sel:
                        dl.add_rect_filled(p0, p1, u32(with_alpha(th.accent, 0.22)), 9.0)
                        dl.add_rect(p0, p1, u32(with_alpha(th.accent, 0.72)), 9.0)
                    elif hovered:
                        dl.add_rect_filled(p0, p1, u32(with_alpha(th.surface_alt, 0.55)), 9.0)

                    # Icon (32x32)
                    ic_p0 = ImVec2(p0.x + 10.0, p0.y + (row_h - 32.0) * 0.5)
                    ic_p1 = ImVec2(ic_p0.x + 32.0, ic_p0.y + 32.0)
                    tex = self.app.textures.get_icon(item.get("icon_url", ""))
                    if tex and tex.tex_id:
                        dl.add_image(imgui.ImTextureRef(tex.tex_id), ic_p0, ic_p1)
                    else:
                        dl.add_rect_filled(ic_p0, ic_p1, u32(th.surface_alt), 7.0)
                        ch = (item.get("name") or "?")[0].upper()
                        dl.add_text(ImVec2(ic_p0.x + 11.0, ic_p0.y + 8.0), u32(th.accent), ch)

                    # Title + version / update badge
                    tx = ic_p1.x + 12.0
                    title = item.get("name", item["folder"])
                    ver_tag = f"  v{item['local_version']}" if item.get("local_version") else ""
                    hot_tag = f"  [NEW v{item['latest_version']}]" if item.get("update_status") == "update_available" else ""
                    auto_tag = "  ⚡" if item.get("auto_update_supported") else ""
                    dl.add_text(ImVec2(tx, p0.y + 7.0), u32(th.text), f"{title}{ver_tag}")
                    if hot_tag or auto_tag:
                        t_w = imgui.calc_text_size(f"{title}{ver_tag}").x
                        dl.add_text(
                            ImVec2(tx + t_w, p0.y + 7.0),
                            u32(th.red if hot_tag else th.cyan),
                            f"{hot_tag}{auto_tag}",
                        )

                    # Subtitle / path line
                    sub = f"{item.get('exe_rel') or item['folder']}  ·  {get_app_loc(item, 'subtitle', lang)}"
                    dl.add_text(ImVec2(tx, p0.y + 28.0), u32(th.text_muted), sub[:95])

                    # Right shortcut badge (Enter / Alt+N)
                    hint = "↵" if idx == 0 else (f"Alt+{idx + 1}" if idx < 9 else "")
                    if hint:
                        hw = imgui.calc_text_size(hint).x
                        dl.add_text(
                            ImVec2(p1.x - hw - 12.0, p0.y + (row_h - imgui.get_text_line_height()) * 0.5),
                            u32(th.accent if is_sel else th.text_muted),
                            hint,
                        )

                    if right_clicked:
                        self._enter_actions(item)
                    elif clicked:
                        if shift:
                            self._enter_actions(item)
                        else:
                            self.close()
                            self.app.backend.launch_app(item["folder"])
                    imgui.pop_id()
        imgui.end_child()

    def _render_actions_view(self, th, lang: str, body_h: float) -> None:
        assert self.selected_app is not None
        all_actions = self._build_actions_for_app(self.selected_app, lang)
        q = self.query.strip().lower()
        if q:
            filtered = [
                a for a in all_actions
                if q in f"{a['name']} {a.get('subtitle', '')} {a.get('keywords', '')}".lower()
                or _fuzzy_subseq_score(f"{a['name']} {a.get('keywords', '')}".lower(), q) > 0
            ]
        else:
            filtered = all_actions

        if filtered:
            self.selected_idx = max(0, min(self.selected_idx, len(filtered) - 1))
        else:
            self.selected_idx = 0

        io = imgui.get_io()
        if not self.query and imgui.is_key_pressed(imgui.Key.backspace):
            self._exit_actions()
            return
        if filtered:
            if imgui.is_key_pressed(imgui.Key.down_arrow) or (io.key_ctrl and imgui.is_key_pressed(imgui.Key.n)):
                self.selected_idx = (self.selected_idx + 1) % len(filtered)
            elif imgui.is_key_pressed(imgui.Key.up_arrow) or (io.key_ctrl and imgui.is_key_pressed(imgui.Key.p)):
                self.selected_idx = (self.selected_idx - 1) % len(filtered)
            elif imgui.is_key_pressed(imgui.Key.enter) or imgui.is_key_pressed(imgui.Key.keypad_enter):
                act = filtered[self.selected_idx]
                if not act.get("disabled"):
                    act["exec"]()
                else:
                    self.app.toast(tr(lang, "toast_no_exe_action"), "warn")
                return

        if imgui.begin_child("##la_actions_list", ImVec2(0.0, body_h)):
            if not filtered:
                imgui.dummy(ImVec2(0, 24))
                imgui.text_colored(th.text_muted, tr(lang, "launcher_empty_actions", q=self.query))
            else:
                row_h = 48.0
                dl = imgui.get_window_draw_list()
                for idx, act in enumerate(filtered):
                    is_sel = idx == self.selected_idx
                    disabled = bool(act.get("disabled"))
                    p0 = imgui.get_cursor_screen_pos()
                    avail_w = imgui.get_content_region_avail().x
                    p1 = ImVec2(p0.x + avail_w, p0.y + row_h)

                    imgui.push_id(f"la_act_{idx}")
                    clicked = imgui.invisible_button("##act_hit", ImVec2(avail_w, row_h))
                    hovered = imgui.is_item_hovered()
                    if hovered and (io.mouse_delta.x != 0 or io.mouse_delta.y != 0):
                        self.selected_idx = idx
                        is_sel = True

                    if is_sel:
                        dl.add_rect_filled(p0, p1, u32(with_alpha(th.accent, 0.22)), 9.0)
                        dl.add_rect(p0, p1, u32(with_alpha(th.accent, 0.72)), 9.0)
                    elif hovered:
                        dl.add_rect_filled(p0, p1, u32(with_alpha(th.surface_alt, 0.55)), 9.0)

                    dl.add_text(ImVec2(p0.x + 14.0, p0.y + 14.0), u32(th.accent if not disabled else th.text_muted), act.get("icon", "⚡"))
                    txt_col = u32(th.text_muted if disabled else th.text)
                    dl.add_text(ImVec2(p0.x + 42.0, p0.y + 6.0), txt_col, act["name"])
                    if act.get("badge"):
                        nw = imgui.calc_text_size(act["name"]).x
                        b_col = th.red if act.get("badge_hot") else th.purple
                        dl.add_text(ImVec2(p0.x + 50.0 + nw, p0.y + 6.0), u32(b_col), f"[{act['badge']}]")
                    dl.add_text(ImVec2(p0.x + 42.0, p0.y + 26.0), u32(th.text_muted), str(act.get("subtitle", ""))[:95])

                    if act.get("shortcut"):
                        sw = imgui.calc_text_size(act["shortcut"]).x
                        dl.add_text(
                            ImVec2(p1.x - sw - 12.0, p0.y + (row_h - imgui.get_text_line_height()) * 0.5),
                            u32(th.accent if is_sel else th.text_muted),
                            act["shortcut"],
                        )

                    if clicked:
                        if not disabled:
                            act["exec"]()
                        else:
                            self.app.toast(tr(lang, "toast_no_exe_action"), "warn")
                    imgui.pop_id()
        imgui.end_child()

    def _render_manage_view(self, th, lang: str, body_h: float) -> None:
        if imgui.begin_child("##la_manage_scroll", ImVec2(0.0, body_h)):
            imgui.text_colored(th.text_muted, tr(lang, "launcher_manage_sub"))
            imgui.spacing()

            # Existing actions list
            for act in self.app.backend.launcher_actions:
                is_user = act.get("source") == "user"
                imgui.push_id(f"la_exist_{act['id']}")
                imgui.text_unformatted(f"{act.get('icon', '⚡')} {get_action_loc(act, 'name', lang)}")
                imgui.same_line(0.0, 8.0)
                badge_lbl = tr(lang, "la_badge_user") if is_user else tr(lang, "la_badge_config")
                imgui.text_colored(th.purple if is_user else th.text_muted, f"[{badge_lbl}]")
                imgui.same_line(max(280.0, imgui.get_content_region_avail().x - 140.0))
                if compact_button(tr(lang, "la_btn_edit") if is_user else tr(lang, "la_btn_fork"), height=25.0):
                    self._load_action_to_form(act)
                if is_user:
                    imgui.same_line(0.0, 6.0)
                    with danger_button(th):
                        if compact_button(tr(lang, "la_btn_del"), height=25.0):
                            self.app.backend.delete_launcher_action(act["id"])
                            self.app.toast(tr(lang, "toast_action_deleted"), "info")
                imgui.pop_id()

            imgui.spacing()
            imgui.separator()
            imgui.spacing()

            # Quick presets row
            title = tr(lang, "launcher_form_edit", name=self._la_name) if self._edit_id else tr(lang, "launcher_form_add")
            imgui.text_colored(th.accent, title)
            imgui.same_line(0.0, 14.0)
            for p_key, p_lbl in (
                ("vscode", "VS Code"),
                ("cmd", "CMD"),
                ("google", "Google"),
                ("copy_cd", "Copy cd"),
            ):
                if compact_button(f"{p_lbl}##pre_{p_key}", height=25.0, pad_x=9.0):
                    self._apply_preset(p_key)
                imgui.same_line(0.0, 5.0)
            imgui.new_line()

            _, self._la_name = imgui.input_text(tr(lang, "la_name"), self._la_name)
            _, self._la_icon = imgui.input_text(tr(lang, "la_icon"), self._la_icon)
            _, self._la_type_idx = imgui.combo(
                tr(lang, "la_type"),
                self._la_type_idx,
                [tr(lang, "la_type_cmd"), tr(lang, "la_type_url"), tr(lang, "la_type_copy")],
            )
            _, self._la_scope_idx = imgui.combo(
                tr(lang, "la_scope"),
                self._la_scope_idx,
                [tr(lang, "la_scope_all"), tr(lang, "la_scope_exe"), tr(lang, "la_scope_home")],
            )

            if self._la_type_idx == 0:
                _, self._la_exe = imgui.input_text(tr(lang, "la_exe"), self._la_exe)
                _, self._la_args = imgui.input_text(tr(lang, "la_args"), self._la_args)
                _, self._la_cwd = imgui.input_text(tr(lang, "la_cwd"), self._la_cwd)
                _, self._la_admin = imgui.checkbox(tr(lang, "la_admin"), self._la_admin)
                imgui.same_line(0.0, 14.0)
                _, self._la_terminal = imgui.checkbox(tr(lang, "la_terminal"), self._la_terminal)
            elif self._la_type_idx == 1:
                _, self._la_url = imgui.input_text(tr(lang, "la_url"), self._la_url)
            else:
                _, self._la_text = imgui.input_text(tr(lang, "la_text"), self._la_text)

            _, self._la_sub = imgui.input_text(tr(lang, "la_sub"), self._la_sub)
            _, self._la_kw = imgui.input_text(tr(lang, "la_kw"), self._la_kw)

            imgui.text_colored(th.text_muted, f"{tr(lang, 'la_vars')} {{exe}}  {{exe_name}}  {{dir}}  {{name}}  {{folder}}  {{version}}  {{homepage}}")
            imgui.spacing()

            if imgui.button(tr(lang, "la_reset")):
                self._reset_form()
            imgui.same_line(0.0, 8.0)
            with accent_button(th):
                save_lbl = tr(lang, "la_save_edit") if self._edit_id else tr(lang, "la_save_new")
                if imgui.button(save_lbl):
                    types = ("command", "url", "copy")
                    scopes = ("always", "has_exe", "has_homepage")
                    atype = types[self._la_type_idx]
                    if not self._la_name.strip():
                        self.app.toast("Action name is required", "err")
                    elif atype == "command" and not self._la_exe.strip():
                        self.app.toast("Executable is required", "err")
                    elif atype == "url" and not self._la_url.strip():
                        self.app.toast("URL template is required", "err")
                    elif atype == "copy" and not self._la_text.strip():
                        self.app.toast("Text template is required", "err")
                    else:
                        self.app.backend.save_launcher_action(
                            {
                                "name": self._la_name,
                                "icon": self._la_icon,
                                "type": atype,
                                "only_when": scopes[self._la_scope_idx],
                                "executable": self._la_exe,
                                "args": self._la_args,
                                "cwd": self._la_cwd,
                                "url": self._la_url,
                                "text": self._la_text,
                                "subtitle": self._la_sub,
                                "run_as_admin": self._la_admin,
                                "terminal": self._la_terminal,
                                "keywords": [k.strip() for k in re.split(r"[,，]", self._la_kw) if k.strip()],
                            },
                            edit_id=self._edit_id,
                        )
                        self.app.toast(tr(lang, "toast_action_updated" if self._edit_id else "toast_action_saved"), "ok")
                        self._reset_form()
        imgui.end_child()

    def _render_footer(self, th, lang: str) -> None:
        if self.mode == "apps":
            txt = (
                f"[Enter] {tr(lang, 'la_hint_run')}  "
                f"[↑↓] {tr(lang, 'la_hint_move')}  "
                f"[Tab/⇧↵] {tr(lang, 'la_hint_menu')}  "
                f"[Ctrl+↵] {tr(lang, 'la_hint_dc')}  "
                f"[Ctrl+⇧↵] {tr(lang, 'la_hint_exp')}  "
                f"[Ctrl+U] {tr(lang, 'la_hint_upd')}  "
                f"[Alt+1~9] {tr(lang, 'la_hint_jump')}  "
                f"[Esc] {tr(lang, 'la_hint_close')}"
            )
        elif self.mode == "actions":
            txt = (
                f"[Enter] {tr(lang, 'la_hint_exec')}  "
                f"[↑↓] {tr(lang, 'la_hint_move')}  "
                f"[Backspace] {tr(lang, 'la_hint_back')}  "
                f"[Esc] {tr(lang, 'la_hint_return')}"
            )
        else:
            txt = tr(lang, "la_hint_manage_tip")
        imgui.text_colored(th.text_muted, txt)
