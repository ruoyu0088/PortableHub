"""
PortableHub - 截图获取与本地缓存引擎
功能:
1. 自动解析 GitHub 仓库 README.md 中的真实界面截图（智能过滤 shields.io/badge/icon 等小徽章）
2. 自动下载并本地缓存 OpenGraph 封面图与官方界面截图到 static/screenshots/
3. 支持用户手动上传自定义截图或删除截图
"""
import asyncio
import hashlib
import re
from io import BytesIO
from pathlib import Path
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx
from PIL import Image

from .scanner import SCREENSHOTS_DIR

USER_AGENT = "PortableHub/1.0 (+https://localhost)"

BADGE_PATTERNS = (
    "shields.io",
    "badgen.net",
    "badge",
    "travis-ci",
    "coveralls",
    "codecov",
    "github.com/workflows",
    "actions/workflows",
    "buymeacoffee",
    "ko-fi",
    "patreon",
    "paypal",
    "sponsor",
    "discord.com/api",
    "star-history",
    "repobeats",
    "contrib.rocks",
    "opencollective",
    "hitcounter",
    "komarev.com",
    "logo-white.svg",
    "artcraft-logo",
    ".svg",
)


def _is_likely_screenshot_url(url: str) -> bool:
    u = url.lower().strip()
    if not u.startswith(("http://", "https://")):
        return False
    for bad in BADGE_PATTERNS:
        if bad in u:
            return False
    # Allow GitHub user-attachments / user-images / raw images / common image extensions
    if any(
        k in u
        for k in (
            "user-images.githubusercontent.com",
            "github.com/user-attachments/assets",
            "raw.githubusercontent.com",
            ".png",
            ".jpg",
            ".jpeg",
            ".webp",
            ".gif",
        )
    ):
        return True
    return False


def _extract_readme_image_urls(markdown_text: str, repo: str, branch: str = "main") -> List[str]:
    urls: List[str] = []
    # Markdown images ![alt](url)
    for m in re.finditer(r"!\[[^\]]*\]\(([^)\s]+)", markdown_text):
        urls.append(m.group(1).strip("<>\"'"))
    # HTML <img src="url">
    for m in re.finditer(r'<img[^>]+src=["\']([^"\']+)["\']', markdown_text, re.I):
        urls.append(m.group(1).strip())

    raw_base = f"https://raw.githubusercontent.com/{repo}/{branch}/"
    cleaned: List[str] = []
    seen = set()
    for raw in urls:
        u = raw
        if not u.startswith(("http://", "https://")):
            u = urljoin(raw_base, u.lstrip("/"))
        # Convert github blob links to raw links
        if "github.com/" in u and "/blob/" in u:
            u = u.replace("github.com/", "raw.githubusercontent.com/").replace("/blob/", "/")
        if u not in seen and _is_likely_screenshot_url(u):
            seen.add(u)
            cleaned.append(u)
    return cleaned


async def _download_and_save_image(
    client: httpx.AsyncClient, url: str, app_id: str, prefix: str = "auto"
) -> Optional[str]:
    """Download an image, validate dimensions (>= 260x140 so we skip tiny icons/badges), save as webp/png."""
    try:
        resp = await client.get(url, timeout=15.0, follow_redirects=True)
        if resp.status_code != 200 or len(resp.content) < 4000:
            return None
        ctype = resp.headers.get("content-type", "").lower()
        if "svg" in ctype or "html" in ctype or "text" in ctype:
            return None

        img = Image.open(BytesIO(resp.content))
        w, h = img.size
        # Reject tiny icons or ultra-thin banners/badges
        if w < 260 or h < 140:
            return None
        if w / max(h, 1) > 5.5:
            return None

        # Resize very huge images down to max 1280px wide for fast dashboard loading
        if w > 1280:
            new_h = int(h * (1280 / w))
            img = img.resize((1280, new_h), Image.Resampling.LANCZOS)

        digest = hashlib.md5(url.encode("utf-8")).hexdigest()[:8]
        out_name = f"{app_id}__{prefix}_{digest}.webp"
        out_path = SCREENSHOTS_DIR / out_name
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        img.save(out_path, "WEBP", quality=86)
        return f"/static/screenshots/{out_name}"
    except Exception:
        return None


async def fetch_screenshots_for_app(
    app: Dict[str, Any], max_images: int = 3, client: Optional[httpx.AsyncClient] = None
) -> List[str]:
    """
    Fetch real UI screenshots from GitHub README + configured remote screenshot URLs,
    cache locally in static/screenshots/, and return list of local URLs.
    """
    app_id = app["id"]
    github_repo = (app.get("github_repo") or "").strip()
    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True)

    saved_urls: List[str] = []
    candidate_urls: List[str] = []

    try:
        # 1. Try reading README.md directly from raw.githubusercontent.com (no API rate limit!)
        if github_repo:
            for branch in ("main", "master", "dev"):
                for fname in ("README.md", "readme.md", "Readme.md"):
                    readme_url = f"https://raw.githubusercontent.com/{github_repo}/{branch}/{fname}"
                    try:
                        r = await client.get(readme_url, timeout=10.0)
                        if r.status_code == 200 and len(r.text) > 100:
                            found = _extract_readme_image_urls(r.text, github_repo, branch)
                            candidate_urls.extend(found[:8])
                            break
                    except Exception:
                        continue
                if candidate_urls:
                    break

        # 2. Add curated remote screenshots (official site screenshots + GitHub OpenGraph card)
        for u in app.get("remote_screenshots", []):
            if u not in candidate_urls:
                candidate_urls.append(u)

        # Download up to max_images valid screenshots
        for idx, url in enumerate(candidate_urls):
            if len(saved_urls) >= max_images:
                break
            prefix = "readme" if "opengraph.githubassets.com" not in url else "og"
            local_url = await _download_and_save_image(client, url, app_id, prefix=f"{prefix}{idx}")
            if local_url and local_url not in saved_urls:
                saved_urls.append(local_url)

        # Always collect all existing local screenshots for this app
        all_local = [
            f"/static/screenshots/{sf.name}"
            for sf in sorted(SCREENSHOTS_DIR.glob(f"{app_id}__*"))
            if sf.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".gif")
        ]
        return all_local
    finally:
        if own_client and client is not None:
            await client.aclose()


async def fetch_screenshots_batch(apps: List[Dict[str, Any]], concurrency: int = 6) -> Dict[str, List[str]]:
    sem = asyncio.Semaphore(concurrency)
    results: Dict[str, List[str]] = {}
    async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True) as client:
        async def worker(app: Dict[str, Any]):
            async with sem:
                results[app["folder"]] = await fetch_screenshots_for_app(app, max_images=2, client=client)

        await asyncio.gather(*(worker(a) for a in apps))
    return results
