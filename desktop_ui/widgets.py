"""Reusable crisp vector icon drawers & vertically centered compact buttons for PortableHub Desktop."""

from __future__ import annotations

import math
from typing import Optional

from imgui_bundle import ImVec2, imgui
from imgui_kit import BUILTIN_ICONS, IconDrawFn, u32


# ---------- Vector Icon Drawers (centered geometrically at (cx, cy)) ----------


def draw_bolt_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    pts = [
        ImVec2(cx + 1.0, cy - 6.5),
        ImVec2(cx - 4.5, cy + 0.5),
        ImVec2(cx - 0.5, cy + 0.5),
        ImVec2(cx - 1.5, cy + 6.5),
        ImVec2(cx + 4.5, cy - 0.5),
        ImVec2(cx + 0.5, cy - 0.5),
    ]
    dl.add_polyline(pts, col, 1.55, imgui.ImDrawFlags_.closed)


def draw_bolt_small_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    pts = [
        ImVec2(cx + 0.8, cy - 5.5),
        ImVec2(cx - 3.8, cy + 0.4),
        ImVec2(cx - 0.4, cy + 0.4),
        ImVec2(cx - 1.2, cy + 5.5),
        ImVec2(cx + 3.8, cy - 0.4),
        ImVec2(cx + 0.4, cy - 0.4),
    ]
    dl.add_polyline(pts, col, 1.45, imgui.ImDrawFlags_.closed)


def draw_image_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    dl.add_rect(ImVec2(cx - 6.5, cy - 5.0), ImVec2(cx + 6.5, cy + 5.0), col, 1.5, 1.4)
    dl.add_circle_filled(ImVec2(cx - 2.8, cy - 1.8), 1.3, col)
    dl.add_polyline(
        [ImVec2(cx - 5.2, cy + 3.8), ImVec2(cx - 1.0, cy + 0.2), ImVec2(cx + 1.8, cy + 2.4), ImVec2(cx + 3.6, cy + 0.5), ImVec2(cx + 5.5, cy + 3.8)],
        col,
        1.3,
        0,
    )


def draw_link_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    dl.add_rect(ImVec2(cx - 6.8, cy - 2.6), ImVec2(cx + 0.4, cy + 2.6), col, 2.5, 1.5)
    dl.add_rect(ImVec2(cx - 0.4, cy - 2.6), ImVec2(cx + 6.8, cy + 2.6), col, 2.5, 1.5)


def draw_merge_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    dl.add_circle(ImVec2(cx - 3.5, cy - 4.2), 1.8, col, 12, 1.4)
    dl.add_circle(ImVec2(cx - 3.5, cy + 4.2), 1.8, col, 12, 1.4)
    dl.add_circle(ImVec2(cx + 3.8, cy + 1.2), 1.8, col, 12, 1.4)
    dl.add_line(ImVec2(cx - 3.5, cy - 2.4), ImVec2(cx - 3.5, cy + 2.4), col, 1.5)
    dl.add_polyline([ImVec2(cx - 3.5, cy - 2.4), ImVec2(cx + 0.5, cy + 1.2), ImVec2(cx + 2.0, cy + 1.2)], col, 1.5, 0)


def draw_grid_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    for dx in (-4.8, 1.2):
        for dy in (-4.8, 1.2):
            dl.add_rect(ImVec2(cx + dx, cy + dy), ImVec2(cx + dx + 3.8, cy + dy + 3.8), col, 1.0, 1.4)


def draw_list_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    for dy in (-4.0, 0.0, 4.0):
        dl.add_circle_filled(ImVec2(cx - 5.2, cy + dy), 1.15, col)
        dl.add_line(ImVec2(cx - 2.2, cy + dy), ImVec2(cx + 5.8, cy + dy), col, 1.6)


def draw_play_small_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    dl.add_triangle_filled(
        ImVec2(cx - 3.0, cy - 4.4),
        ImVec2(cx + 4.6, cy),
        ImVec2(cx - 3.0, cy + 4.4),
        col,
    )


def draw_shield_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    pts = [
        ImVec2(cx, cy - 6.0),
        ImVec2(cx + 5.2, cy - 3.8),
        ImVec2(cx + 4.8, cy + 1.2),
        ImVec2(cx, cy + 6.0),
        ImVec2(cx - 4.8, cy + 1.2),
        ImVec2(cx - 5.2, cy - 3.8),
    ]
    dl.add_polyline(pts, col, 1.45, imgui.ImDrawFlags_.closed)


def draw_info_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    dl.add_circle(ImVec2(cx, cy), 5.8, col, 20, 1.4)
    dl.add_circle_filled(ImVec2(cx, cy - 2.5), 1.05, col)
    dl.add_line(ImVec2(cx, cy - 0.5), ImVec2(cx, cy + 3.2), col, 1.5)


def draw_external_link_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    # Open box (left + bottom + partial top/right)
    dl.add_polyline(
        [
            ImVec2(cx + 0.2, cy - 4.6),
            ImVec2(cx - 5.0, cy - 4.6),
            ImVec2(cx - 5.0, cy + 5.0),
            ImVec2(cx + 4.6, cy + 5.0),
            ImVec2(cx + 4.6, cy - 0.2),
        ],
        col,
        1.4,
        0,
    )
    # Arrow pointing top-right
    dl.add_line(ImVec2(cx - 0.6, cy + 0.6), ImVec2(cx + 5.2, cy - 5.2), col, 1.5)
    dl.add_polyline(
        [ImVec2(cx + 1.6, cy - 5.2), ImVec2(cx + 5.2, cy - 5.2), ImVec2(cx + 5.2, cy - 1.6)],
        col,
        1.5,
        0,
    )


def draw_sparkle_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    r_out = 5.8
    r_in = 1.8
    pts = [
        ImVec2(cx, cy - r_out),
        ImVec2(cx + r_in, cy - r_in),
        ImVec2(cx + r_out, cy),
        ImVec2(cx + r_in, cy + r_in),
        ImVec2(cx, cy + r_out),
        ImVec2(cx - r_in, cy + r_in),
        ImVec2(cx - r_out, cy),
        ImVec2(cx - r_in, cy - r_in),
    ]
    dl.add_polyline(pts, col, 1.35, imgui.ImDrawFlags_.closed)


def _star_points(cx: float, cy: float, r_out: float = 6.2, r_in: float = 2.7) -> list[ImVec2]:
    pts: list[ImVec2] = []
    # Slight +0.4px vertical optical centering for 5-point star
    cy_opt = cy + 0.4
    for i in range(10):
        ang = -math.pi / 2.0 + i * (math.pi / 5.0)
        r = r_out if i % 2 == 0 else r_in
        pts.append(ImVec2(cx + r * math.cos(ang), cy_opt + r * math.sin(ang)))
    return pts


def draw_star_outline_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    dl.add_polyline(_star_points(cx, cy), col, 1.35, imgui.ImDrawFlags_.closed)


def draw_star_filled_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    pts = _star_points(cx, cy)
    center = ImVec2(cx, cy + 0.4)
    for i in range(10):
        dl.add_triangle_filled(center, pts[i], pts[(i + 1) % 10], col)


def draw_upload_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    # Upward arrow
    dl.add_line(ImVec2(cx, cy + 2.2), ImVec2(cx, cy - 5.2), col, 1.55)
    dl.add_polyline(
        [ImVec2(cx - 3.4, cy - 2.0), ImVec2(cx, cy - 5.4), ImVec2(cx + 3.4, cy - 2.0)],
        col,
        1.55,
        0,
    )
    # Bottom tray
    dl.add_polyline(
        [ImVec2(cx - 5.2, cy + 2.4), ImVec2(cx - 5.2, cy + 5.0), ImVec2(cx + 5.2, cy + 5.0), ImVec2(cx + 5.2, cy + 2.4)],
        col,
        1.45,
        0,
    )


def draw_close_icon(dl: imgui.ImDrawList, cx: float, cy: float, col: int) -> None:
    r = 4.2
    dl.add_line(ImVec2(cx - r, cy - r), ImVec2(cx + r, cy + r), col, 1.6)
    dl.add_line(ImVec2(cx + r, cy - r), ImVec2(cx - r, cy + r), col, 1.6)


# ---------- Vertically-Centered Compact Buttons ----------


def compact_icon_button(
    id_str: str,
    icon_fn: IconDrawFn,
    size: float = 26.0,
    *,
    fg_col=None,
    bg_col=None,
    hover_col=None,
    active_col=None,
) -> bool:
    """Square button with a mathematically centered vector icon (inherits active theme/button styles)."""
    pushed = 0
    if bg_col is not None:
        imgui.push_style_color(imgui.Col_.button, bg_col)
        pushed += 1
    if hover_col is not None:
        imgui.push_style_color(imgui.Col_.button_hovered, hover_col)
        pushed += 1
    if active_col is not None:
        imgui.push_style_color(imgui.Col_.button_active, active_col)
        pushed += 1

    clicked = imgui.button(f"##{id_str}", ImVec2(size, size))

    rmin = imgui.get_item_rect_min()
    rmax = imgui.get_item_rect_max()
    cx = (rmin.x + rmax.x) * 0.5
    cy = (rmin.y + rmax.y) * 0.5
    col_u32 = u32(fg_col) if fg_col is not None else imgui.get_color_u32(imgui.Col_.text)
    icon_fn(imgui.get_window_draw_list(), cx, cy, col_u32)

    if pushed:
        imgui.pop_style_color(pushed)
    return clicked


def compact_button(
    label: str,
    height: float = 26.0,
    *,
    pad_x: float = 10.0,
    icon_fn: Optional[IconDrawFn] = None,
    min_w: float = 0.0,
) -> bool:
    """Comfortable-height compact button with exact vertical centering and optional leading vector icon."""
    vis = label.split("##", 1)[0]
    tsz = imgui.calc_text_size(vis)
    icon_slot = 16.0 if icon_fn is not None else 0.0
    w = max(min_w, tsz.x + pad_x * 2.0 + icon_slot)

    if icon_fn is not None:
        btn_id = f"##cb_{label}"
        clicked = imgui.button(btn_id, ImVec2(w, height))
        rmin = imgui.get_item_rect_min()
        rmax = imgui.get_item_rect_max()
        cy = (rmin.y + rmax.y) * 0.5
        col_u32 = imgui.get_color_u32(imgui.Col_.text)
        dl = imgui.get_window_draw_list()
        ic_x = rmin.x + pad_x + 4.5
        icon_fn(dl, ic_x, cy, col_u32)
        tx = rmin.x + pad_x + icon_slot
        ty = round(cy - tsz.y * 0.5)
        dl.add_text(ImVec2(tx, ty), col_u32, vis)
        return clicked

    imgui.push_style_var(imgui.StyleVar_.frame_padding, ImVec2(pad_x, 0.0))
    imgui.push_style_var(imgui.StyleVar_.button_text_align, ImVec2(0.5, 0.5))
    clicked = imgui.button(label, ImVec2(w, height))
    imgui.pop_style_var(2)
    return clicked


def measure_compact_button(label: str, *, pad_x: float = 10.0, has_icon: bool = False, min_w: float = 0.0) -> float:
    vis = label.split("##", 1)[0]
    tsz = imgui.calc_text_size(vis)
    return max(min_w, tsz.x + pad_x * 2.0 + (16.0 if has_icon else 0.0))


__all__ = [
    "BUILTIN_ICONS",
    "compact_button",
    "compact_icon_button",
    "draw_bolt_icon",
    "draw_bolt_small_icon",
    "draw_close_icon",
    "draw_external_link_icon",
    "draw_grid_icon",
    "draw_image_icon",
    "draw_info_icon",
    "draw_link_icon",
    "draw_list_icon",
    "draw_merge_icon",
    "draw_play_small_icon",
    "draw_shield_icon",
    "draw_sparkle_icon",
    "draw_star_filled_icon",
    "draw_star_outline_icon",
    "draw_upload_icon",
    "measure_compact_button",
]
