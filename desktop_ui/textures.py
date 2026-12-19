"""Lazy OpenGL texture cache for app icons (.png) and screenshots (.webp/.png/.jpg).

Uses imgui-kit's GLTexture with Pillow fallback for WebP images and automatic
downscaling of large screenshots so memory stays low and rendering stays 60 FPS.
"""

from __future__ import annotations

from pathlib import Path
from typing import Dict, Optional, Tuple

from imgui_kit import GLTexture

from core.scanner import STATIC_DIR


class TextureCache:
    """Lazy, bounded OpenGL texture cache owned by the main UI thread."""

    def __init__(self, max_screenshots: int = 48) -> None:
        self._icons: Dict[str, Optional[GLTexture]] = {}
        self._shots: Dict[str, Optional[GLTexture]] = {}
        self._shot_order: list[str] = []
        self._max_shots = max(8, int(max_screenshots))

    def _resolve_static_path(self, url_or_path: str) -> Optional[Path]:
        if not url_or_path:
            return None
        s = url_or_path.strip()
        if s.startswith("/static/"):
            rel = s[len("/static/") :].split("?", 1)[0]
            p = STATIC_DIR / rel
            return p if p.is_file() else None
        p = Path(s)
        return p if p.is_file() else None

    def _load_texture(self, path: Path, max_dim: int = 0) -> Optional[GLTexture]:
        tex = GLTexture(nearest=False)
        suf = path.suffix.lower()
        try:
            # Prefer PIL for .webp or when downscaling is requested
            if suf in (".webp", ".ico") or max_dim > 0:
                from PIL import Image

                with Image.open(path) as im:
                    rgba = im.convert("RGBA")
                    if max_dim > 0 and (rgba.width > max_dim or rgba.height > max_dim):
                        rgba.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
                    tex.update_from_pil(rgba)
                    return tex
            if tex.update_from_file(str(path)):
                return tex
            # Fallback to PIL for edge-case PNG/JPG
            from PIL import Image

            with Image.open(path) as im:
                tex.update_from_pil(im.convert("RGBA"))
                return tex
        except Exception:
            tex.destroy()
            return None

    def get_icon(self, icon_url: str) -> Optional[GLTexture]:
        if not icon_url:
            return None
        if icon_url in self._icons:
            return self._icons[icon_url]
        path = self._resolve_static_path(icon_url)
        if not path:
            self._icons[icon_url] = None
            return None
        tex = self._load_texture(path, max_dim=96)
        self._icons[icon_url] = tex
        return tex

    def get_screenshot(self, shot_url: str, max_dim: int = 960) -> Optional[GLTexture]:
        if not shot_url or shot_url.startswith(("http://", "https://")):
            return None
        cache_key = f"{shot_url}@{max_dim}"
        if cache_key in self._shots:
            return self._shots[cache_key]
        path = self._resolve_static_path(shot_url)
        if not path:
            self._shots[cache_key] = None
            return None
        tex = self._load_texture(path, max_dim=max_dim)
        self._shots[cache_key] = tex
        self._shot_order.append(cache_key)
        # Evict oldest screenshot textures if cache exceeds bound
        while len(self._shot_order) > self._max_shots:
            old_k = self._shot_order.pop(0)
            old_t = self._shots.pop(old_k, None)
            if old_t is not None:
                old_t.destroy()
        return tex

    def invalidate(self, url: str = "") -> None:
        if not url:
            self.destroy_all()
            return
        old = self._icons.pop(url, None)
        if old is not None:
            old.destroy()
        for k in [k for k in list(self._shots.keys()) if k.startswith(url)]:
            t = self._shots.pop(k, None)
            if t is not None:
                t.destroy()
            if k in self._shot_order:
                self._shot_order.remove(k)

    def destroy_all(self) -> None:
        for t in self._icons.values():
            if t is not None:
                t.destroy()
        for t in self._shots.values():
            if t is not None:
                t.destroy()
        self._icons.clear()
        self._shots.clear()
        self._shot_order.clear()
