"""
PortableHub - 异步并发最新版本检查引擎
支持:
1. GitHub Releases API (含可选 Token)
2. GitHub Releases Redirect + Atom Feed 智能降级 (完全规避未登录 60次/小时 API 限流!)
3. GitHub Tags API / Atom 降级
4. 官方网页正则解析 (Sysinternals Autoruns, foobar2000, VLC, PuTTY, ES-DE, WinBin2Iso)
5. 智能语义/日期版本号对比
"""
import asyncio
import re
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

import httpx

from .scanner import clean_version_str

USER_AGENT = "PortableHub/1.0 (+https://localhost; Windows Portable App Manager)"


def parse_version_tuple(v: str) -> Tuple[int, ...]:
    """Parse version string into comparable numeric tuple."""
    if not v:
        return ()
    cleaned = clean_version_str(v)
    # Extract all numeric groups; ignore trailing commit hashes
    nums = re.findall(r"\d+", cleaned)
    if not nums:
        return ()
    # Limit to first 5 components so huge build numbers don't break things
    return tuple(int(n) for n in nums[:5])


def compare_versions(local_v: str, latest_v: str) -> str:
    """
    Compare local and latest version strings.
    Returns: 'up_to_date' | 'update_available' | 'ahead' | 'unknown'
    """
    if not latest_v:
        return "unknown"
    if not local_v:
        return "unknown"

    lt = parse_version_tuple(local_v)
    rt = parse_version_tuple(latest_v)
    if not lt or not rt:
        if clean_version_str(local_v).lower() == clean_version_str(latest_v).lower():
            return "up_to_date"
        return "unknown"

    # Pad shorter tuple with zeros for fair comparison (e.g., 1.2.11 vs 1.2.11.0)
    # Exception: if one has 4 parts where 4th is a large build/commit count (like Rufus 4.9.2256 vs 4.9)
    max_len = min(len(lt), len(rt))
    # Compare common prefix first
    if lt[:max_len] < rt[:max_len]:
        return "update_available"
    if lt[:max_len] > rt[:max_len]:
        return "ahead"

    # Common prefix equal: check extra parts
    if len(lt) == len(rt):
        return "up_to_date"
    if len(rt) > len(lt):
        extra = rt[max_len:]
        if any(x > 0 for x in extra):
            return "update_available"
        return "up_to_date"
    else:
        # local has extra build number like 4.9.2256 vs remote 4.9 -> treat as up_to_date!
        return "up_to_date"


def _extract_ver_from_tag(tag: str) -> str:
    if not tag:
        return ""
    # Only accept real dotted version strings (ignore CI tags like 'build-number-146' or 'rt10-before-fmt-split')
    t = tag.strip()
    m = re.search(r"(\d{4}\.\d{1,2}\.\d{1,2}(?:\.\d+)?|\d+\.\d+(?:\.\d+)*(?:-\d+)?)", t)
    if m:
        return clean_version_str(m.group(1))
    return ""


async def check_github_via_redirect(client: httpx.AsyncClient, repo: str) -> Optional[Dict[str, Any]]:
    """
    Ultra-fast zero-rate-limit fallback: HEAD /releases/latest and parse the 302 Location tag!
    """
    url = f"https://github.com/{repo}/releases/latest"
    try:
        resp = await client.head(url, timeout=10.0, follow_redirects=False)
        loc = resp.headers.get("location", "")
        if "/releases/tag/" in loc:
            tag = loc.rstrip("/").split("/releases/tag/")[-1]
            ver = _extract_ver_from_tag(tag)
            if ver:
                return {
                    "latest_version": ver,
                    "release_url": loc,
                    "release_date": "",
                    "release_notes": f"最新 Release 标签: {tag}",
                }
    except Exception:
        pass
    return None


async def check_github_via_atom(client: httpx.AsyncClient, repo: str) -> Optional[Dict[str, Any]]:
    """
    Fallback using GitHub's public releases.atom (or tags.atom) feed — zero API rate limit!
    """
    for feed in ("releases.atom", "tags.atom"):
        url = f"https://github.com/{repo}/{feed}"
        try:
            resp = await client.get(url, timeout=12.0, follow_redirects=True)
            if resp.status_code != 200 or "<entry>" not in resp.text:
                continue
            root = ET.fromstring(resp.text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            entries = root.findall("atom:entry", ns)
            candidates: List[Dict[str, Any]] = []
            for entry in entries[:10]:
                title_el = entry.find("atom:title", ns)
                link_el = entry.find("atom:link", ns)
                updated_el = entry.find("atom:updated", ns)
                content_el = entry.find("atom:content", ns)

                title = (title_el.text or "").strip() if title_el is not None else ""
                href = link_el.attrib.get("href", "") if link_el is not None else ""
                tag = href.rstrip("/").split("/")[-1] if "/tag/" in href else title

                # Skip obvious prerelease/nightly unless it's a nightly repo
                low = (title + " " + tag).lower()
                if "nightly" not in repo.lower() and any(
                    k in low for k in ("alpha", "beta", "rc", "nightly", "canary", "pre")
                ):
                    if len(entries) > 1:
                        continue

                ver = _extract_ver_from_tag(tag) or _extract_ver_from_tag(title)
                if not ver:
                    continue

                notes_html = (content_el.text or "") if content_el is not None else ""
                notes_plain = re.sub(r"<[^>]+>", " ", notes_html)
                notes_plain = re.sub(r"\s+", " ", notes_plain).strip()[:800]
                item = {
                    "latest_version": ver,
                    "release_url": href or f"https://github.com/{repo}/releases",
                    "release_date": (updated_el.text or "")[:10] if updated_el is not None else "",
                    "release_notes": notes_plain or f"最新标签: {tag}",
                }
                if feed == "releases.atom":
                    return item
                candidates.append(item)
            if candidates:
                # For tags.atom, pick highest version so LTS backport tags (e.g. v4.5.17) don't shadow v5.3.0
                return max(candidates, key=lambda x: parse_version_tuple(x["latest_version"]))
        except Exception:
            continue
    return None


async def check_github_release(
    client: httpx.AsyncClient, repo: str, token: str = ""
) -> Dict[str, Any]:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": USER_AGENT,
    }
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        resp = await client.get(api_url, headers=headers, timeout=12.0)
        if resp.status_code == 200:
            data = resp.json()
            tag = data.get("tag_name") or data.get("name") or ""
            ver = _extract_ver_from_tag(tag) or _extract_ver_from_tag(data.get("name", ""))
            return {
                "latest_version": ver,
                "release_url": data.get("html_url") or f"https://github.com/{repo}/releases",
                "release_date": (data.get("published_at") or "")[:10],
                "release_notes": (data.get("body") or "").strip()[:1500],
            }

        # If 404 (no formal 'latest' release, e.g. only prereleases or tags), try /releases?per_page=5
        if resp.status_code == 404:
            r2 = await client.get(
                f"https://api.github.com/repos/{repo}/releases?per_page=5",
                headers=headers,
                timeout=12.0,
            )
            if r2.status_code == 200 and r2.json():
                data = r2.json()[0]
                tag = data.get("tag_name") or data.get("name") or ""
                ver = _extract_ver_from_tag(tag)
                if ver:
                    return {
                        "latest_version": ver,
                        "release_url": data.get("html_url") or f"https://github.com/{repo}/releases",
                        "release_date": (data.get("published_at") or "")[:10],
                        "release_notes": (data.get("body") or "").strip()[:1500],
                    }

        # Rate-limited (403/429) or other non-200 -> fast 302 redirect fallback, then Atom feed!
        redir_res = await check_github_via_redirect(client, repo)
        if redir_res:
            return redir_res
        atom_res = await check_github_via_atom(client, repo)
        if atom_res:
            return atom_res

        return {"error": f"GitHub HTTP {resp.status_code}"}
    except Exception as e:
        redir_res = await check_github_via_redirect(client, repo)
        if redir_res:
            return redir_res
        atom_res = await check_github_via_atom(client, repo)
        if atom_res:
            return atom_res
        return {"error": str(e)}


async def check_web_regex(client: httpx.AsyncClient, url: str, pattern: str) -> Dict[str, Any]:
    if not url or not pattern:
        return {"error": "未配置检查规则"}
    try:
        resp = await client.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=15.0,
            follow_redirects=True,
        )
        if resp.status_code != 200:
            return {"error": f"HTTP {resp.status_code}"}
        raw_matches = re.findall(pattern, resp.text, re.I)
        versions = []
        for m in raw_matches:
            val = m[0] if isinstance(m, tuple) else m
            cleaned = clean_version_str(val)
            if cleaned and parse_version_tuple(cleaned):
                versions.append(cleaned)
        if versions:
            ver = max(set(versions), key=parse_version_tuple)
            return {
                "latest_version": ver,
                "release_url": url,
                "release_date": "",
                "release_notes": f"从官方发布源检测到最新稳定版本 {ver}。",
            }
        return {"error": "页面中未匹配到版本号"}
    except Exception as e:
        return {"error": str(e)}


async def check_single_app_update(
    app: Dict[str, Any], token: str = "", client: Optional[httpx.AsyncClient] = None
) -> Dict[str, Any]:
    """Check latest version for a single app record and return update fields."""
    source = app.get("update_source", "none")
    github_repo = (app.get("github_repo") or "").strip()
    local_ver = app.get("local_version", "")

    own_client = client is None
    if own_client:
        client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT},
            follow_redirects=True,
            timeout=15.0,
        )

    try:
        res: Dict[str, Any] = {}
        if source == "github_release" and github_repo:
            res = await check_github_release(client, github_repo, token=token)
        elif source == "web_regex" and app.get("update_url"):
            res = await check_web_regex(client, app["update_url"], app.get("update_regex", ""))
        elif github_repo:
            res = await check_github_release(client, github_repo, token=token)
        else:
            return {
                "update_status": "unknown",
                "check_error": "该项目暂未配置自动更新源",
                "last_checked": time.time(),
            }

        if res.get("error"):
            return {
                "update_status": "error",
                "check_error": res["error"],
                "last_checked": time.time(),
            }

        latest_ver = res.get("latest_version", "")
        status = compare_versions(local_ver, latest_ver)
        rel_url = res.get("release_url") or app.get("repo_url") or app.get("homepage", "")
        if "/api/" in rel_url and app.get("homepage"):
            rel_url = app["homepage"]
        return {
            "latest_version": latest_ver,
            "update_status": status,
            "release_url": rel_url,
            "release_notes": res.get("release_notes", ""),
            "release_date": res.get("release_date", ""),
            "check_error": "",
            "last_checked": time.time(),
        }
    finally:
        if own_client and client is not None:
            await client.aclose()


async def check_all_apps_updates(
    apps: List[Dict[str, Any]], token: str = "", concurrency: int = 8
) -> Dict[str, Dict[str, Any]]:
    """Concurrently check latest versions for all apps."""
    sem = asyncio.Semaphore(concurrency)
    results: Dict[str, Dict[str, Any]] = {}

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        follow_redirects=True,
        timeout=15.0,
    ) as client:

        async def worker(app: Dict[str, Any]):
            async with sem:
                res = await check_single_app_update(app, token=token, client=client)
                results[app["folder"]] = res

        await asyncio.gather(*(worker(a) for a in apps))

    return results
