"""
PortableHub - 安全便携应用自动更新引擎
支持从 config/auto_update.json 读取声明式更新配方，执行：
1. 运行进程占用预检 (psutil)
2. 流式下载 + 实时进度回报 + SHA-256 / PE / ZIP 完整性校验
3. Zip Slip 安全防路径穿越 + 顶层单目录自动解包
4. 用户数据目录/配置白名单保护 (preserve) + 失败自动回滚 (backup -> restore)
5. 支持三种核心策略: zip_replace / single_exe_replace / zip_extract_files
"""
import asyncio
import fnmatch
import hashlib
import os
import re
import shutil
import subprocess
import time
import zipfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import unquote, urljoin, urlparse

import httpx
import psutil

from .catalog_data import get_auto_update_recipes
from .scanner import DATA_DIR, format_size
from .updater import parse_version_tuple

DOWNLOADS_ROOT = DATA_DIR / "downloads"
USER_AGENT = "PortableHub/1.0 (+https://localhost; Windows Portable Auto-Updater)"


def find_auto_update_recipe(app: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Match an app record against external config/auto_update.json recipes."""
    recipes = get_auto_update_recipes()
    folder = app.get("folder", "")
    if folder in recipes:
        return {"recipe_key": folder, **recipes[folder]}

    gh = (app.get("github_repo") or "").strip().lower()
    if gh:
        for k, r in recipes.items():
            if (r.get("github_repo") or "").strip().lower() == gh:
                return {"recipe_key": k, **r}

    tokens = set(app.get("identity_tokens") or [])
    if tokens:
        for k, r in recipes.items():
            rt = set(r.get("match_tokens") or [])
            if rt and (tokens & rt):
                return {"recipe_key": k, **r}

    return None


def _is_preserved(name: str, preserve_patterns: List[str]) -> bool:
    low = name.lower()
    for pat in preserve_patterns:
        if fnmatch.fnmatch(low, pat.lower()):
            return True
    return False


def find_running_processes(
    target_dir: Path,
    only_filenames: Optional[List[str]] = None,
) -> List[str]:
    """Detect running processes whose executable is inside target_dir (or matches only_filenames)."""
    try:
        dir_resolved = str(target_dir.resolve()).lower()
    except OSError:
        dir_resolved = str(target_dir).lower()
    if not dir_resolved.endswith("\\"):
        dir_resolved += "\\"

    only_set = {f.lower() for f in (only_filenames or [])}
    running: List[str] = []
    seen = set()

    for proc in psutil.process_iter(["pid", "name", "exe"]):
        try:
            exe = proc.info.get("exe")
            if not exe:
                continue
            exe_low = str(Path(exe).resolve()).lower()
            if not exe_low.startswith(dir_resolved):
                continue
            pname = proc.info.get("name") or Path(exe).name
            if only_set and Path(exe).name.lower() not in only_set:
                continue
            if pname.lower() not in seen:
                seen.add(pname.lower())
                running.append(pname)
        except (psutil.NoSuchProcess, psutil.AccessDenied, OSError):
            continue
    return running


async def _resolve_github_asset(
    client: httpx.AsyncClient,
    repo: str,
    asset_regex: str,
    token: str = "",
    include_prerelease: bool = False,
) -> Dict[str, Any]:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT}
    if token:
        headers["Authorization"] = f"Bearer {token.strip()}"

    pat = re.compile(asset_regex, re.I)

    # 1. Try official GitHub Releases API
    api_url = (
        f"https://api.github.com/repos/{repo}/releases?per_page=5"
        if include_prerelease
        else f"https://api.github.com/repos/{repo}/releases/latest"
    )
    resp = await client.get(api_url, headers=headers, timeout=15.0)
    if resp.status_code == 200:
        raw_data = resp.json()
        releases = raw_data if isinstance(raw_data, list) else [raw_data]
        for data in releases:
            tag = data.get("tag_name") or ""
            for asset in data.get("assets", []):
                aname = asset.get("name", "")
                if pat.search(aname):
                    return {
                        "download_url": asset["browser_download_url"],
                        "filename": aname,
                        "version": tag,
                        "expected_sha256": "",
                        "expected_size": int(asset.get("size") or 0),
                    }
        first_rel = releases[0] if releases else {}
        avail = [a.get("name", "") for a in first_rel.get("assets", [])][:8]
        raise RuntimeError(f"在 GitHub 最新版本 ({first_rel.get('tag_name', '')}) 中未匹配到资产正则 `{asset_regex}`，可用文件: {avail}")

    # 2. Zero-rate-limit fallback: resolve tag via Atom (for prerelease) or HEAD /releases/latest
    tag = ""
    if include_prerelease:
        atom = await client.get(f"https://github.com/{repo}/releases.atom", headers={"User-Agent": USER_AGENT}, timeout=12.0)
        if atom.status_code == 200:
            m_tag = re.search(r'/releases/tag/([^"]+)"', atom.text)
            if m_tag:
                tag = unquote(m_tag.group(1))
    if not tag:
        head = await client.head(f"https://github.com/{repo}/releases/latest", follow_redirects=False, timeout=12.0)
        loc = head.headers.get("location", "")
        if "/releases/tag/" not in loc:
            raise RuntimeError(f"GitHub API 返回 HTTP {resp.status_code} 且无法解析最新版本标签")
        tag = loc.rstrip("/").split("/releases/tag/")[-1]

    exp_url = f"https://github.com/{repo}/releases/expanded_assets/{tag}"
    exp = await client.get(exp_url, headers={"User-Agent": USER_AGENT}, timeout=15.0)
    if exp.status_code != 200:
        raise RuntimeError(f"无法获取 GitHub 资产列表 (HTTP {exp.status_code})")

    for m in re.finditer(r'href="(/[^"]+/releases/download/[^"]+)"', exp.text):
        rel_href = m.group(1)
        fname = unquote(rel_href.rstrip("/").split("/")[-1])
        if pat.search(fname):
            return {
                "download_url": f"https://github.com{rel_href}",
                "filename": fname,
                "version": tag,
                "expected_sha256": "",
                "expected_size": 0,
            }
    raise RuntimeError(f"在 GitHub 资产页 ({tag}) 中未找到匹配 `{asset_regex}` 的安装包")


async def resolve_download_info(
    client: httpx.AsyncClient,
    recipe: Dict[str, Any],
    token: str = "",
) -> Dict[str, Any]:
    stype = recipe.get("source_type", "")
    if stype == "json_api":
        api_url = recipe["api_url"]
        r = await client.get(api_url, headers={"User-Agent": USER_AGENT}, timeout=15.0)
        if r.status_code != 200:
            raise RuntimeError(f"官方更新接口返回 HTTP {r.status_code}")
        data = r.json()
        url = data.get(recipe.get("url_field", "url"))
        if not url:
            raise RuntimeError("官方更新接口响应中缺少下载地址")
        fname = unquote(Path(urlparse(url).path).name) or "update.zip"
        return {
            "download_url": url,
            "filename": fname,
            "version": str(data.get(recipe.get("version_field", "version"), "")),
            "expected_sha256": str(data.get(recipe.get("sha256_field", ""), "") or "").lower(),
            "expected_size": 0,
        }

    if stype == "github_asset":
        return await _resolve_github_asset(
            client,
            repo=recipe["github_repo"],
            asset_regex=recipe["asset_regex"],
            token=token,
            include_prerelease=bool(recipe.get("include_prerelease", False)),
        )

    if stype == "rss_regex":
        feed_url = recipe["feed_url"]
        r = await client.get(feed_url, headers={"User-Agent": USER_AGENT}, timeout=15.0)
        if r.status_code != 200:
            raise RuntimeError(f"订阅源返回 HTTP {r.status_code}")
        url_pat = re.compile(recipe["url_regex"], re.I)
        matches = []
        seen = set()
        for m in url_pat.finditer(r.text):
            u = m.group(1) if m.groups() else m.group(0)
            if u not in seen:
                seen.add(u)
                ver_m = re.search(recipe.get("version_regex", r"(\d+\.\d+(?:\.\d+)+)"), u)
                ver_str = ver_m.group(1) if ver_m else ""
                matches.append((u, ver_str))
        if not matches:
            raise RuntimeError(f"在订阅源中未匹配到下载链接正则 `{recipe['url_regex']}`")
        # Pick highest semantic version if version numbers found, else first entry
        best_url, best_ver = max(matches, key=lambda x: parse_version_tuple(x[1])) if any(m[1] for m in matches) else matches[0]
        raw_path = urlparse(best_url).path.rstrip("/")
        if raw_path.lower().endswith("/download"):
            raw_path = raw_path[:-9]
        fname = unquote(Path(raw_path).name) or "update.zip"
        return {
            "download_url": best_url,
            "filename": fname,
            "version": best_ver,
            "expected_sha256": "",
            "expected_size": 0,
        }

    if stype == "dir_index":
        index_url = recipe["index_url"]
        r = await client.get(index_url, headers={"User-Agent": USER_AGENT}, timeout=15.0)
        if r.status_code != 200:
            raise RuntimeError(f"官方发布目录返回 HTTP {r.status_code}")

        subdir_regex = recipe.get("subdir_regex", "")
        candidate_dirs: List[str] = []
        if subdir_regex:
            sub_pat = re.compile(subdir_regex, re.I)
            sub_matches: List[Tuple[str, str]] = []
            seen_sub = set()
            for m in sub_pat.finditer(r.text):
                href = m.group(1) if m.groups() else m.group(0)
                ver_s = m.group(2) if len(m.groups()) >= 2 else href
                if href not in seen_sub:
                    seen_sub.add(href)
                    sub_matches.append((href, ver_s))
            if not sub_matches:
                raise RuntimeError(f"在发布目录中未匹配到版本子目录正则 `{subdir_regex}`")
            sub_matches.sort(key=lambda x: parse_version_tuple(x[1]), reverse=True)
            candidate_dirs = [urljoin(index_url, href) for href, _ in sub_matches[:4]]
        else:
            candidate_dirs = [index_url]

        file_pat = re.compile(recipe["file_regex"], re.I)
        for dir_url in candidate_dirs:
            rd = r if dir_url == index_url else await client.get(dir_url, headers={"User-Agent": USER_AGENT}, timeout=15.0)
            if rd.status_code != 200:
                continue
            f_matches: List[Tuple[str, str]] = []
            seen_f = set()
            for m in file_pat.finditer(rd.text):
                href = m.group(1) if m.groups() else m.group(0)
                ver_s = m.group(2) if len(m.groups()) >= 2 else ""
                if not ver_s:
                    vm = re.search(recipe.get("version_regex", r"(\d+\.\d+(?:\.\d+)*)"), href)
                    ver_s = vm.group(1) if vm else ""
                if href not in seen_f:
                    seen_f.add(href)
                    f_matches.append((href, ver_s))
            if f_matches:
                best_href, best_ver = max(f_matches, key=lambda x: parse_version_tuple(x[1]))
                full_url = urljoin(dir_url, best_href)
                fname = unquote(Path(urlparse(full_url).path).name) or "update.zip"
                return {
                    "download_url": full_url,
                    "filename": fname,
                    "version": best_ver,
                    "expected_sha256": "",
                    "expected_size": 0,
                }
        raise RuntimeError(f"在官方发布目录中未找到匹配 `{recipe['file_regex']}` 的安装包")

    if stype == "direct_url":
        url = recipe["download_url"]
        fname = recipe.get("filename") or unquote(Path(urlparse(url).path).name) or "update.zip"
        return {
            "download_url": url,
            "filename": fname,
            "version": "",
            "expected_sha256": "",
            "expected_size": 0,
        }

    raise RuntimeError(f"不支持的下载源类型: {stype}")


async def download_file_stream(
    client: httpx.AsyncClient,
    url: str,
    dest_path: Path,
    expected_sha256: str = "",
    progress_cb: Optional[Callable[[int, int], None]] = None,
) -> Path:
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    hasher = hashlib.sha256()
    downloaded = 0

    async with client.stream("GET", url, headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60.0) as resp:
        if resp.status_code != 200:
            raise RuntimeError(f"下载失败: HTTP {resp.status_code}")
        total = int(resp.headers.get("content-length") or 0)
        with open(dest_path, "wb") as f:
            async for chunk in resp.aiter_bytes(chunk_size=262144):
                if not chunk:
                    continue
                f.write(chunk)
                hasher.update(chunk)
                downloaded += len(chunk)
                if progress_cb:
                    progress_cb(downloaded, total)

    if downloaded < 1024:
        raise RuntimeError(f"下载文件异常过小 ({downloaded} bytes)，已中止替换")

    if expected_sha256:
        actual = hasher.hexdigest().lower()
        if actual != expected_sha256.lower():
            raise RuntimeError(f"SHA-256 校验失败！预期 {expected_sha256[:12]}...，实际 {actual[:12]}...")

    return dest_path


def _find_7z_exe() -> Optional[Path]:
    """Locate installed or portable 7-Zip CLI (7z.exe) for NSIS/SFX/7z/MSI extraction."""
    w = shutil.which("7z") or shutil.which("7z.exe")
    if w and Path(w).is_file():
        return Path(w)
    for cand in (
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "7-Zip" / "7z.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "7-Zip" / "7z.exe",
    ):
        if cand.is_file():
            return cand
    return None


def _safe_extract_with_7z(archive_path: Path, dest_dir: Path) -> None:
    """Safely inspect and extract NSIS setup .exe / .7z / .msi via 7-Zip without ever executing the installer."""
    seven_z = _find_7z_exe()
    if not seven_z:
        raise RuntimeError(f"无法解包 {archive_path.name}：本机未找到 7-Zip (7z.exe)")

    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()

    list_res = subprocess.run(
        [str(seven_z), "l", "-slt", str(archive_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if list_res.returncode != 0:
        raise RuntimeError(f"7-Zip 校验安装包失败: {(list_res.stderr or list_res.stdout).strip()[:220]}")

    # Validate every entry path inside the archive against Zip Slip
    seen_sep = False
    for line in (list_res.stdout or "").splitlines():
        if line.startswith("----------"):
            seen_sep = True
            continue
        if not seen_sep or not line.startswith("Path = "):
            continue
        entry_name = line[7:].strip()
        if not entry_name:
            continue
        if entry_name.startswith(("/", "\\")) or re.match(r"^[a-zA-Z]:", entry_name):
            raise RuntimeError(f"检测到不安全的安装包路径: {entry_name}")
        member_path = (dest_dir / entry_name).resolve()
        if not str(member_path).startswith(str(dest_resolved)):
            raise RuntimeError(f"检测到不安全的安装包路径穿越: {entry_name}")

    ext_res = subprocess.run(
        [str(seven_z), "x", "-y", f"-o{dest_dir}", str(archive_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=420,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if ext_res.returncode != 0:
        raise RuntimeError(f"7-Zip 解包 {archive_path.name} 失败: {(ext_res.stderr or ext_res.stdout).strip()[:240]}")


def _safe_extract_zip(archive_path: Path, dest_dir: Path) -> None:
    """
    Extract ZIP, 7z, tar, or NSIS/SFX setup .exe safely with Zip Slip protection.
    NEVER executes .exe files — only unpacks their archive payload.
    """
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest_resolved = dest_dir.resolve()
    suf = archive_path.suffix.lower()

    if suf == ".zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"压缩包损坏，校验失败文件: {bad}")
            for member in zf.infolist():
                member_path = (dest_dir / member.filename).resolve()
                if not str(member_path).startswith(str(dest_resolved)):
                    raise RuntimeError(f"检测到不安全的压缩包路径: {member.filename}")
            zf.extractall(dest_dir)
        return

    if suf in (".exe", ".msi"):
        _safe_extract_with_7z(archive_path, dest_dir)
        return

    # For .7z archives, prefer multi-threaded 7z.exe when installed (much faster for huge archives like FreeCAD)
    if suf == ".7z" and _find_7z_exe():
        _safe_extract_with_7z(archive_path, dest_dir)
        return

    # Support .7z / .tar.gz / .tar.xz / .tar.zst via Windows 11 built-in bsdtar (libarchive)
    tar_exe = shutil.which("tar") or r"C:\Windows\System32\tar.exe"
    if not Path(tar_exe).is_file():
        raise RuntimeError(f"无法解压 {suf} 格式：系统未找到 tar.exe")

    list_res = subprocess.run(
        [tar_exe, "-tf", str(archive_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if list_res.returncode != 0:
        raise RuntimeError(f"压缩包检验失败 ({suf}): {(list_res.stderr or list_res.stdout).strip()[:200]}")

    for line in (list_res.stdout or "").splitlines():
        entry_name = line.strip()
        if not entry_name:
            continue
        if entry_name.startswith(("/", "\\")) or re.match(r"^[a-zA-Z]:", entry_name):
            raise RuntimeError(f"检测到不安全的压缩包绝对路径: {entry_name}")
        member_path = (dest_dir / entry_name).resolve()
        if not str(member_path).startswith(str(dest_resolved)):
            raise RuntimeError(f"检测到不安全的压缩包路径穿越: {entry_name}")

    ext_res = subprocess.run(
        [tar_exe, "-xf", str(archive_path), "-C", str(dest_dir)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=420,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    if ext_res.returncode != 0:
        raise RuntimeError(f"解压 {archive_path.name} 失败: {(ext_res.stderr or ext_res.stdout).strip()[:240]}")


def _apply_zip_replace(
    zip_path: Path,
    target_dir: Path,
    work_dir: Path,
    preserve: List[str],
    strip_top_dir: Any = "auto",
) -> int:
    """
    Stage-extract ZIP, move old non-preserved files to backup, move new files in,
    and automatically roll back if anything fails mid-replacement.
    """
    staged_dir = work_dir / "staged"
    backup_dir = work_dir / "backup"
    for d in (staged_dir, backup_dir):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)

    _safe_extract_zip(zip_path, staged_dir)

    # Unwrap single top-level directory inside archive if requested or "auto"
    source_root = staged_dir
    top_items = list(staged_dir.iterdir())
    if (strip_top_dir is True or strip_top_dir == "auto") and len(top_items) == 1 and top_items[0].is_dir():
        source_root = top_items[0]

    new_items = list(source_root.iterdir())
    if not new_items:
        raise RuntimeError("解压后的更新包为空，已中止替换")

    moved_old: List[Tuple[Path, Path]] = []
    moved_new: List[Path] = []
    try:
        # 1. Move non-preserved existing entries out of target_dir into backup_dir
        for existing in list(target_dir.iterdir()):
            if _is_preserved(existing.name, preserve):
                continue
            dst_bak = backup_dir / existing.name
            shutil.move(str(existing), str(dst_bak))
            moved_old.append((dst_bak, existing))

        # 2. Move staged new entries into target_dir
        for item in new_items:
            dst = target_dir / item.name
            if dst.exists() and _is_preserved(item.name, preserve):
                continue
            if dst.exists():
                if dst.is_dir():
                    shutil.rmtree(dst)
                else:
                    dst.unlink()
            shutil.move(str(item), str(dst))
            moved_new.append(dst)

        return len(moved_new)
    except Exception as exc:
        # Automatic rollback!
        for np in moved_new:
            try:
                if np.is_dir():
                    shutil.rmtree(np, ignore_errors=True)
                elif np.exists():
                    np.unlink()
            except OSError:
                pass
        for bak_p, orig_p in reversed(moved_old):
            try:
                if bak_p.exists() and not orig_p.exists():
                    shutil.move(str(bak_p), str(orig_p))
            except OSError:
                pass
        raise RuntimeError(f"替换文件时发生错误（已自动回滚到原版本）: {exc}") from exc


def _apply_zip_overlay(
    zip_path: Path,
    target_dir: Path,
    work_dir: Path,
    preserve: List[str],
    strip_top_dir: Any = "auto",
) -> int:
    """
    Additive overlay-merge ZIP update (ideal for apps like CudaText / DoubleCmd where user
    plugins and configs live inside subdirectories alongside built-in files):
    - Never deletes existing user plugins/themes/extra files in target_dir.
    - Completely skips anything matching `preserve` (e.g. `settings`, `*.log`).
    - Backs up every overwritten file and automatically rolls back on any error.
    """
    staged_dir = work_dir / "staged"
    backup_dir = work_dir / "backup"
    for d in (staged_dir, backup_dir):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)

    _safe_extract_zip(zip_path, staged_dir)

    source_root = staged_dir
    top_items = list(staged_dir.iterdir())
    if (strip_top_dir is True or strip_top_dir == "auto") and len(top_items) == 1 and top_items[0].is_dir():
        source_root = top_items[0]

    staged_files = [p for p in source_root.rglob("*") if p.is_file()]
    if not staged_files:
        raise RuntimeError("解压后的更新包中没有文件，已中止更新")

    backed_up: List[Tuple[Path, Path]] = []
    created_new: List[Path] = []
    updated_count = 0

    try:
        for src_file in staged_files:
            rel = src_file.relative_to(source_root)
            rel_posix = rel.as_posix()
            # Check top-level component or full relative path against preserve patterns
            if _is_preserved(rel.parts[0], preserve) or _is_preserved(rel_posix, preserve):
                continue

            dst_file = target_dir / rel
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            if dst_file.exists():
                bak_file = backup_dir / rel
                bak_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(dst_file), str(bak_file))
                backed_up.append((bak_file, dst_file))
            else:
                created_new.append(dst_file)

            shutil.move(str(src_file), str(dst_file))
            updated_count += 1

        return updated_count
    except Exception as exc:
        # Roll back newly created files and restore overwritten files
        for nf in created_new:
            try:
                if nf.exists():
                    nf.unlink()
            except OSError:
                pass
        for bak_f, orig_f in reversed(backed_up):
            try:
                if orig_f.exists():
                    orig_f.unlink()
                if bak_f.exists():
                    shutil.move(str(bak_f), str(orig_f))
            except OSError:
                pass
        raise RuntimeError(f"覆盖更新文件失败（已自动回滚）: {exc}") from exc


def _apply_single_exe_replace(
    downloaded_exe: Path,
    target_dir: Path,
    work_dir: Path,
    recipe: Dict[str, Any],
    current_exe: Optional[Path],
) -> Path:
    # Verify PE header ("MZ")
    with open(downloaded_exe, "rb") as f:
        magic = f.read(2)
    if magic != b"MZ":
        raise RuntimeError("下载的文件不是有效的 Windows 可执行程序 (缺少 MZ 文件头)")

    backup_dir = work_dir / "backup"
    if backup_dir.exists():
        shutil.rmtree(backup_dir, ignore_errors=True)
    backup_dir.mkdir(parents=True, exist_ok=True)

    target_name = recipe.get("target_filename") or downloaded_exe.name
    dst_exe = target_dir / target_name

    old_to_remove: List[Path] = []
    glob_pat = recipe.get("remove_old_glob")
    if glob_pat:
        old_to_remove.extend(target_dir.glob(glob_pat))
    if current_exe and current_exe.is_file() and current_exe.parent.resolve() == target_dir.resolve():
        if current_exe not in old_to_remove:
            old_to_remove.append(current_exe)
    if dst_exe.is_file() and dst_exe not in old_to_remove:
        old_to_remove.append(dst_exe)

    moved_old: List[Tuple[Path, Path]] = []
    try:
        for old_f in old_to_remove:
            if old_f.is_file():
                bak_f = backup_dir / old_f.name
                shutil.move(str(old_f), str(bak_f))
                moved_old.append((bak_f, old_f))

        shutil.move(str(downloaded_exe), str(dst_exe))
        return dst_exe
    except Exception as exc:
        if dst_exe.exists():
            try:
                dst_exe.unlink()
            except OSError:
                pass
        for bak_f, orig_f in reversed(moved_old):
            try:
                if bak_f.exists() and not orig_f.exists():
                    shutil.move(str(bak_f), str(orig_f))
            except OSError:
                pass
        raise RuntimeError(f"替换可执行文件失败（已自动回滚）: {exc}") from exc


def _apply_zip_extract_files(
    archive_path: Path,
    target_dir: Path,
    work_dir: Path,
    extract_files: List[str],
) -> List[Path]:
    """
    Extract only specified files from a ZIP / 7z / NSIS setup .exe (at any depth)
    into target_dir with backup & automatic rollback. NEVER executes setup .exe files.
    """
    staged_dir = work_dir / "staged"
    backup_dir = work_dir / "backup"
    for d in (staged_dir, backup_dir):
        if d.exists():
            shutil.rmtree(d, ignore_errors=True)
        d.mkdir(parents=True, exist_ok=True)

    wanted = {f.lower(): f for f in extract_files}
    found_staged: Dict[str, Path] = {}

    if archive_path.suffix.lower() == ".zip":
        with zipfile.ZipFile(archive_path, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                raise RuntimeError(f"压缩包损坏: {bad}")
            for info in zf.infolist():
                if info.is_dir():
                    continue
                bname = Path(info.filename).name
                if bname.lower() in wanted and bname.lower() not in found_staged:
                    out_f = staged_dir / wanted[bname.lower()]
                    with zf.open(info, "r") as src, open(out_f, "wb") as dst:
                        shutil.copyfileobj(src, dst)
                    found_staged[bname.lower()] = out_f
    else:
        raw_dir = work_dir / "raw_extract"
        if raw_dir.exists():
            shutil.rmtree(raw_dir, ignore_errors=True)
        _safe_extract_zip(archive_path, raw_dir)
        for p in raw_dir.rglob("*"):
            if not p.is_file():
                continue
            # Ignore NSIS installer temp plugins directory
            if any(part.lower() == "$pluginsdir" for part in p.relative_to(raw_dir).parts):
                continue
            bname = p.name
            if bname.lower() in wanted and bname.lower() not in found_staged:
                out_f = staged_dir / wanted[bname.lower()]
                shutil.move(str(p), str(out_f))
                found_staged[bname.lower()] = out_f

    if not found_staged:
        raise RuntimeError(f"安装包中未找到目标文件: {extract_files}")

    # Sanity check extracted .exe files start with MZ PE header
    for fpath in found_staged.values():
        if fpath.suffix.lower() == ".exe":
            with open(fpath, "rb") as fh:
                if fh.read(2) != b"MZ":
                    raise RuntimeError(f"解包出的 {fpath.name} 不是有效的 Windows 可执行文件")

    moved_old: List[Tuple[Path, Path]] = []
    replaced: List[Path] = []
    try:
        for low_name, staged_file in found_staged.items():
            dst = target_dir / staged_file.name
            if dst.is_file():
                bak = backup_dir / dst.name
                shutil.move(str(dst), str(bak))
                moved_old.append((bak, dst))
            shutil.move(str(staged_file), str(dst))
            replaced.append(dst)
        return replaced
    except Exception as exc:
        for rp in replaced:
            try:
                if rp.exists():
                    rp.unlink()
            except OSError:
                pass
        for bak, orig in reversed(moved_old):
            try:
                if bak.exists() and not orig.exists():
                    shutil.move(str(bak), str(orig))
            except OSError:
                pass
        raise RuntimeError(f"更新目标文件失败（已自动回滚）: {exc}") from exc


async def run_auto_update(
    app: Dict[str, Any],
    recipe: Dict[str, Any],
    token: str = "",
    status_cb: Optional[Callable[[Dict[str, Any]], None]] = None,
) -> Dict[str, Any]:
    """
    Execute full safe auto-update workflow for an app.
    Calls status_cb with live stage/progress updates.
    """
    def _emit(stage: str, percent: int = 0, detail: str = ""):
        if status_cb:
            status_cb({"stage": stage, "percent": percent, "detail": detail})

    target_dir = Path(app["path"])
    if not target_dir.is_dir():
        raise RuntimeError(f"暂不支持非目录路径的自动更新: {target_dir}")

    mode = recipe.get("install_mode", "zip_replace")
    preserve = list(recipe.get("preserve", []))
    extract_files = list(recipe.get("extract_files", []))

    # 1. Pre-flight process check
    _emit("检查运行进程", 5, "正在检测是否有文件被运行中进程占用...")
    only_fnames = extract_files if mode == "zip_extract_files" else None
    running = await asyncio.to_thread(find_running_processes, target_dir, only_fnames)
    if running:
        raise RuntimeError(f"检测到程序正在运行（{', '.join(running)}），请先关闭它后再点击自动更新！")

    work_dir = DOWNLOADS_ROOT / f"{app['id']}_{int(time.time())}"
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        async with httpx.AsyncClient(headers={"User-Agent": USER_AGENT}, follow_redirects=True, timeout=60.0) as client:
            # 2. Resolve download URL
            _emit("解析官方下载地址", 10, "正在获取最新便携版安装源...")
            dl_info = await resolve_download_info(client, recipe, token=token)
            dl_url = dl_info["download_url"]
            dl_name = dl_info["filename"]
            expected_sha256 = dl_info.get("expected_sha256", "")

            # 3. Stream download with live progress (15% -> 75%)
            dl_file = work_dir / dl_name
            last_report = [0.0]

            def _dl_prog(done: int, total: int):
                now = time.monotonic()
                if now - last_report[0] < 0.25 and done != total:
                    return
                last_report[0] = now
                if total > 0:
                    pct = 15 + int((done / total) * 60)
                    _emit("正在下载最新版本", min(pct, 75), f"{format_size(done)} / {format_size(total)} ({int(done * 100 / total)}%)")
                else:
                    _emit("正在下载最新版本", 45, f"已下载 {format_size(done)}")

            _emit("正在下载最新版本", 15, f"准备下载 {dl_name}...")
            await download_file_stream(client, dl_url, dl_file, expected_sha256=expected_sha256, progress_cb=_dl_prog)

        # 4. Apply update safely with rollback protection
        _emit("校验并安全替换文件", 82, f"正在解压并应用更新（模式: {mode}）...")
        if mode == "zip_replace":
            count = await asyncio.to_thread(
                _apply_zip_replace,
                dl_file,
                target_dir,
                work_dir,
                preserve,
                recipe.get("strip_top_dir", "auto"),
            )
            summary = f"已安全替换 {count} 个顶层项目" + (f"（已保护: {', '.join(preserve)}）" if preserve else "")
        elif mode == "zip_overlay":
            count = await asyncio.to_thread(
                _apply_zip_overlay,
                dl_file,
                target_dir,
                work_dir,
                preserve,
                recipe.get("strip_top_dir", "auto"),
            )
            summary = f"已安全覆盖更新 {count} 个程序文件（所有本地插件与配置完好保留）"
        elif mode == "single_exe_replace":
            cur_exe = Path(app["exe_path"]) if app.get("exe_path") else None
            new_exe = await asyncio.to_thread(_apply_single_exe_replace, dl_file, target_dir, work_dir, recipe, cur_exe)
            summary = f"已替换为新版程序 {new_exe.name}"
        elif mode == "zip_extract_files":
            replaced = await asyncio.to_thread(_apply_zip_extract_files, dl_file, target_dir, work_dir, extract_files)
            summary = f"已安全更新 {', '.join(p.name for p in replaced)}"
        else:
            raise RuntimeError(f"不支持的安装模式: {mode}")

        _emit("刷新本地版本与图标", 94, summary)
        return {
            "ok": True,
            "filename": dl_name,
            "target_version": dl_info.get("version", ""),
            "summary": summary,
            "mode": mode,
        }
    finally:
        # Clean up temporary downloads/backups on completion or failure
        shutil.rmtree(work_dir, ignore_errors=True)
