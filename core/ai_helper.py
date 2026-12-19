"""
PortableHub - Web AI 大模型资料补全助手
功能:
1. 深度采集本地便携应用的指纹线索 (EXE 元数据、目录结构、README/copyright 摘录)
2. 生成结构化 Prompt，一键复制给任意网页版 AI (ChatGPT / Gemini / Claude / DeepSeek / Kimi 等)
3. 容错解析大模型回复中的 JSON（支持前后废话、Markdown 代码块、中文分类名映射、尾随逗号清洗、正则安全校验）
"""
import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .catalog_data import get_categories
from .scanner import get_exe_version_info

CAT_ALIAS_MAP = {
    "创意设计": "creative",
    "设计": "creative",
    "图像": "creative",
    "3d": "creative",
    "cad": "creative",
    "creative": "creative",
    "design": "creative",
    "クリエイティブ": "creative",
    "デザイン": "creative",
    "效率工具": "productivity",
    "效率": "productivity",
    "工具": "productivity",
    "productivity": "productivity",
    "efficiency": "productivity",
    "効率化": "productivity",
    "生産性": "productivity",
    "办公文档": "office",
    "办公": "office",
    "文档": "office",
    "office": "office",
    "document": "office",
    "オフィス": "office",
    "文書": "office",
    "音视频媒体": "media",
    "音视频": "media",
    "多媒体": "media",
    "媒体": "media",
    "影音": "media",
    "media": "media",
    "audio": "media",
    "video": "media",
    "マルチメディア": "media",
    "メディア": "media",
    "游戏与串流": "gaming",
    "游戏": "gaming",
    "模拟器": "gaming",
    "gaming": "gaming",
    "game": "gaming",
    "emulator": "gaming",
    "ゲーム": "gaming",
    "エミュレータ": "gaming",
    "开发与脚本": "dev",
    "开发": "dev",
    "编程": "dev",
    "开发者": "dev",
    "development": "dev",
    "developer": "dev",
    "programming": "dev",
    "開発": "dev",
    "スクリプト": "dev",
    "系统维护": "system",
    "系统": "system",
    "维护": "system",
    "system": "system",
    "utilities": "system",
    "utility": "system",
    "システム": "system",
    "网络与远程": "network",
    "网络": "network",
    "远程": "network",
    "network": "network",
    "remote": "network",
    "ネットワーク": "network",
    "リモート": "network",
}

SUPPORTED_LANGS = ("zh", "en", "ja")


def _strip_html(raw: str) -> str:
    txt = re.sub(r"<script[\s\S]*?</script>", " ", raw, flags=re.I)
    txt = re.sub(r"<style[\s\S]*?</style>", " ", txt, flags=re.I)
    txt = re.sub(r"<[^>]+>", " ", txt)
    txt = re.sub(r"&nbsp;", " ", txt)
    txt = re.sub(r"&amp;", "&", txt)
    txt = re.sub(r"&lt;", "<", txt)
    txt = re.sub(r"&gt;", ">", txt)
    txt = re.sub(r"\s+", " ", txt)
    return txt.strip()


def collect_local_clues(app: Dict[str, Any]) -> Dict[str, Any]:
    """Collect rich local metadata from the app folder to help any Web LLM identify it accurately."""
    app_path = Path(app["path"])
    exe_path = Path(app["exe_path"]) if app.get("exe_path") else None

    pe_info = get_exe_version_info(exe_path) if exe_path and exe_path.is_file() else {}

    top_files: List[str] = []
    top_dirs: List[str] = []
    doc_snippets: List[str] = []

    source_container = app.get("source_container", "")
    member_exes = app.get("member_exes") or []

    if source_container:
        # For a single tool/suite inside bin/, focus strictly on its own executables & --help output!
        top_files = list(member_exes) if member_exes else ([exe_path.name] if exe_path else [])
        if exe_path and exe_path.is_file():
            for flag in ("--help", "--version"):
                try:
                    r = subprocess.run(
                        [str(exe_path), flag],
                        capture_output=True,
                        text=True,
                        timeout=3,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                    )
                    out = (r.stdout + "\n" + r.stderr).strip()
                    if out:
                        doc_snippets.append(f"[{exe_path.name} {flag}]\n{out[:900]}")
                        break
                except Exception:
                    continue
    elif app_path.is_dir():
        try:
            for item in sorted(app_path.iterdir(), key=lambda p: p.name.lower()):
                if item.is_dir():
                    top_dirs.append(item.name)
                else:
                    top_files.append(item.name)
        except OSError:
            pass

        doc_candidates = (
            "README.md",
            "readme.md",
            "README.txt",
            "Readme.txt",
            "readme.html",
            "README.html",
            "copyright.txt",
            "LICENSE.txt",
            "LICENSE",
            "packages.txt",
        )
        for fn in doc_candidates:
            fp = app_path / fn
            if fp.is_file():
                try:
                    raw = fp.read_text(encoding="utf-8", errors="ignore")[:3000]
                    cleaned = _strip_html(raw) if fp.suffix.lower() in (".html", ".htm") else raw.strip()
                    if cleaned:
                        doc_snippets.append(f"[{fn}]\n{cleaned[:900]}")
                    if len(doc_snippets) >= 2:
                        break
                except OSError:
                    pass

    return {
        "folder": app.get("folder", ""),
        "current_name": app.get("name", ""),
        "exe_rel": app.get("exe_rel", ""),
        "local_version": app.get("local_version", ""),
        "size_human": app.get("size_human", ""),
        "file_count": app.get("file_count", 0),
        "pe_info": pe_info,
        "top_dirs": top_dirs[:15],
        "top_files": top_files[:25],
        "doc_snippets": doc_snippets,
    }


def build_ai_prompt(app: Dict[str, Any], lang: str = "zh") -> Dict[str, Any]:
    """Generate a copy-paste-ready prompt asking any Web LLM for trilingual (zh/en/ja) software metadata."""
    clues = collect_local_clues(app)
    cat_list = " / ".join(
        f'{c["id"]}({c.get("name_i18n", {}).get("zh", c["name"])} / {c.get("name_i18n", {}).get("en", c["id"])} / {c.get("name_i18n", {}).get("ja", c["name"])})'
        for c in get_categories()
        if c["id"] != "all"
    )

    clue_lines = [
        f"- Folder / File: {clues['folder']}",
        f"- Primary Executable: {clues['exe_rel'] or 'Unknown'}",
        f"- Detected Local Version: {clues['local_version'] or 'Unknown'}",
        f"- Size & File Count: {clues['size_human']} ({clues['file_count']} files)",
    ]
    if clues["pe_info"]:
        pe_str = ", ".join(
            f"{k}={v}"
            for k, v in clues["pe_info"].items()
            if k in ("ProductName", "FileDescription", "CompanyName", "ProductVersion")
        )
        if pe_str:
            clue_lines.append(f"- Windows EXE Metadata: {pe_str}")
    if clues["top_dirs"]:
        clue_lines.append(f"- Subdirectories: {', '.join(clues['top_dirs'])}")
    if clues["top_files"]:
        clue_lines.append(f"- Top-level Files: {', '.join(clues['top_files'])}")
    if clues["doc_snippets"]:
        clue_lines.append("- Local Doc Snippets:\n" + "\n\n".join(clues["doc_snippets"]))

    clues_block = "\n".join(clue_lines)

    intro_map = {
        "en": (
            "Please identify the Windows portable application below and generate a complete **trilingual** profile "
            "simultaneously in **Simplified Chinese (`zh`)**, **English (`en`)**, and **Japanese (`ja`)**. "
            "Return strictly valid JSON inside a ```json ... ``` code block (no comments, no trailing commas)."
        ),
        "ja": (
            "以下の Windows ポータブルアプリケーションを特定し、**簡体字中国語 (`zh`)・英語 (`en`)・日本語 (`ja`) の3言語同時**で"
            "詳細なソフトウェア情報を生成してください。コメントや末尾カンマを含まない厳密な JSON を ```json ... ``` コードブロックで返してください。"
        ),
        "zh": (
            "请帮我识别下面这款 Windows 免安装便携软件，并**同时生成简体中文 (`zh`)、英文 (`en`)、日文 (`ja`) 三种语言**的详尽软件档案，"
            "严格按照下方的 JSON 格式返回（放到 ```json ... ``` 代码块中，不要在 JSON 内部写注释或尾随逗号）。"
        ),
    }
    intro = intro_map.get(lang, intro_map["zh"])

    prompt = f"""{intro}

【Local App Clues / 本地线索 / ローカル情報】
{clues_block}

【Field Requirements / 字段要求】
1. `name`: Official canonical name (e.g. "Blender", "Visual Studio Code").
2. `category`: Must strictly pick ONE English ID from:
   {cat_list}
3. `homepage`: Official website URL (full `https://` link).
4. `repo_url`: Source repository or project page URL (GitHub / GitLab / Gitea).
5. `github_repo`: `"owner/repo"` if the project publishes GitHub Releases or version Tags; otherwise `""`.
6. `update_source`: One of `"github_release"`, `"web_regex"`, or `"none"`.
   - `"github_release"`: GitHub Releases or version Tags (requires `github_repo`).
   - `"web_regex"`: Direct HTML/API version extraction (requires `update_url` and Python regex `update_regex` with 1 capture group).
   - `"none"`: Cannot auto-check.
7. `update_url` & `update_regex`: Fill when `update_source == "web_regex"`, else `""`.
8. `license`: License type (e.g. `"GPL-3.0"`, `"MIT"`, `"Freeware"`).
9. `tech_stack`: Core tech stack (e.g. `"C++ / Qt6 / Vulkan"`).
10. `remote_screenshots`: 1-3 publicly accessible screenshot/banner URLs (official PNG/JPG/WebP, or `"https://opengraph.githubassets.com/1/owner/repo"`).
11. `i18n`: **MUST contain ALL THREE language blocks: `"zh"` (Simplified Chinese), `"en"` (English), and `"ja"` (Japanese)**! Each language block must include:
   - `subtitle`: Crisp one-line tagline (zh: 15-30 chars, en: 6-14 words, ja: 18-36 chars).
   - `summary`: Concise overview for card display (zh: 80-130 chars, en: 25-45 words, ja: 80-140 chars).
   - `description`: Detailed introduction (2 paragraphs separated by `\\n\\n`, covering positioning, architecture, and strengths).
   - `features`: Array of 4-6 concrete feature highlights.
   - `use_cases`: One sentence summarizing typical use cases.
   - `tags`: Array of 3-6 concise localized tags.

Output the complete JSON code block directly:
```json
{{
  "name": "",
  "category": "creative",
  "homepage": "",
  "repo_url": "",
  "github_repo": "",
  "update_source": "github_release",
  "update_url": "",
  "update_regex": "",
  "license": "",
  "tech_stack": "",
  "remote_screenshots": [],
  "i18n": {{
    "zh": {{
      "subtitle": "",
      "summary": "",
      "description": "",
      "features": [],
      "use_cases": "",
      "tags": []
    }},
    "en": {{
      "subtitle": "",
      "summary": "",
      "description": "",
      "features": [],
      "use_cases": "",
      "tags": []
    }},
    "ja": {{
      "subtitle": "",
      "summary": "",
      "description": "",
      "features": [],
      "use_cases": "",
      "tags": []
    }}
  }}
}}
```"""

    return {"prompt": prompt, "clues": clues}


def _strip_json_comments_and_trailing_commas(s: str) -> str:
    # Remove BOM and zero-width chars
    s = s.lstrip("\ufeff\u200b").strip()
    # Replace full-width quotes ONLY if JSON fails initially; keep safe helper
    # Remove trailing commas before } or ]
    s = re.sub(r",\s*([}\]])", r"\1", s)
    return s


def _extract_balanced_json_object(text: str) -> str:
    start = text.find("{")
    if start < 0:
        return ""
    depth = 0
    in_str = False
    escape = False
    for i in range(start, len(text)):
        ch = text[i]
        if escape:
            escape = False
            continue
        if ch == "\\" and in_str:
            escape = True
            continue
        if ch == '"':
            in_str = not in_str
            continue
        if not in_str:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    return text[start : i + 1]
    return text[start:]


def _repair_invalid_json_escapes(s: str) -> str:
    """Fix single backslashes from LLM regex strings like \\d, \\s, \\. that aren't valid JSON escapes."""
    # Valid JSON escapes after \ are: " \ / b f n r t u
    # Replace any \X where X is NOT one of those (and not preceded by an odd number of backslashes)
    return re.sub(r'(?<!\\)\\(?!["\\/bfnrtu])', r'\\\\', s)


def _try_parse_json(raw_text: str) -> Dict[str, Any]:
    candidates: List[str] = []

    # 1. All fenced ```json ... ``` or ``` ... ``` blocks
    for m in re.finditer(r"```(?:json|JSON)?\s*([\s\S]*?)```", raw_text):
        candidates.append(m.group(1).strip())

    # 2. Balanced { ... } in entire text
    balanced = _extract_balanced_json_object(raw_text)
    if balanced:
        candidates.append(balanced)

    # 3. Raw text itself
    candidates.append(raw_text.strip())

    last_err = "未在文本中找到合法的 JSON 对象"
    for cand in candidates:
        if not cand:
            continue
        cleaned = _strip_json_comments_and_trailing_commas(cand)
        repaired = _repair_invalid_json_escapes(cleaned)
        for attempt in (
            cleaned,
            repaired,
            repaired.replace("“", '"').replace("”", '"'),
        ):
            try:
                obj = json.loads(attempt)
                if isinstance(obj, dict):
                    return obj
            except Exception as e:
                last_err = str(e)

    raise ValueError(f"无法解析 JSON（请确保粘贴内容包含完整的大括号 JSON）：{last_err}")


def _normalize_category(val: Any) -> str:
    if not val:
        return ""
    valid_cat_ids = {c["id"] for c in get_categories() if c["id"] != "all"}
    s = str(val).strip()
    low = s.lower()
    if low in valid_cat_ids:
        return low
    # Handle formats like "creative(创意设计)"
    m = re.match(r"([a-z]+)", low)
    if m and m.group(1) in valid_cat_ids:
        return m.group(1)
    for k, target in CAT_ALIAS_MAP.items():
        if k in low or k in s:
            return target
    return ""


def _infer_github_repo(url: str) -> str:
    if not url:
        return ""
    m = re.search(r"github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", url)
    if m:
        repo = m.group(1).rstrip("/")
        if repo.endswith(".git"):
            repo = repo[:-4]
        return repo
    return ""


def _parse_tags(raw_tags: Any) -> List[str]:
    if raw_tags is None:
        return []
    if isinstance(raw_tags, str):
        tags = [t.strip() for t in re.split(r"[,，、;；]", raw_tags) if t.strip()]
    elif isinstance(raw_tags, list):
        tags = [str(t).strip() for t in raw_tags if str(t).strip()]
    else:
        tags = []
    return tags[:8]


def _parse_features(raw_feats: Any) -> List[str]:
    if raw_feats is None:
        return []
    if isinstance(raw_feats, str):
        feats = [f.strip(" -•▸*").strip() for f in raw_feats.splitlines() if f.strip()]
    elif isinstance(raw_feats, list):
        feats = [str(f).strip() for f in raw_feats if str(f).strip()]
    else:
        feats = []
    return feats[:10]


def _extract_lang_block(raw_block: Any) -> Dict[str, Any]:
    if not isinstance(raw_block, dict):
        return {}
    out: Dict[str, Any] = {}
    for k in ("subtitle", "summary", "description", "use_cases"):
        if k in raw_block and raw_block[k] is not None:
            v = str(raw_block[k]).strip()
            if v:
                out[k] = v
    tags = _parse_tags(raw_block.get("tags"))
    if tags:
        out["tags"] = tags
    feats = _parse_features(raw_block.get("features"))
    if feats:
        out["features"] = feats
    return out


def extract_ai_fields(raw_text: str) -> Dict[str, Any]:
    """
    Parse and sanitize LLM output into clean PortableHub app fields (supports both
    trilingual `i18n: {zh, en, ja}` JSON and legacy single-language JSON).
    Returns: {"fields": {...}, "warnings": [...], "field_count": int, "i18n_langs": [...]}
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("粘贴内容为空")

    data = _try_parse_json(raw_text)
    fields: Dict[str, Any] = {}
    warnings: List[str] = []

    str_keys = (
        "name",
        "subtitle",
        "homepage",
        "repo_url",
        "github_repo",
        "update_source",
        "update_url",
        "update_regex",
        "license",
        "tech_stack",
        "summary",
        "description",
        "use_cases",
        "notes",
    )
    for k in str_keys:
        if k in data and data[k] is not None:
            v = str(data[k]).strip()
            if v or k in ("github_repo", "update_url", "update_regex"):
                fields[k] = v

    # Category normalization
    if "category" in data:
        norm_cat = _normalize_category(data["category"])
        if norm_cat:
            fields["category"] = norm_cat
        else:
            warnings.append(f"无法识别分类 '{data['category']}'，已保持原分类")

    # Top-level tags & features (legacy single-language support)
    top_tags = _parse_tags(data.get("tags"))
    if top_tags:
        fields["tags"] = top_tags
    top_feats = _parse_features(data.get("features"))
    if top_feats:
        fields["features"] = top_feats

    # Trilingual i18n block (zh / en / ja)
    i18n_out: Dict[str, Dict[str, Any]] = {}
    raw_i18n = data.get("i18n")
    if isinstance(raw_i18n, dict):
        lang_aliases = {
            "zh": ("zh", "zh-cn", "zh_cn", "cn", "chinese"),
            "en": ("en", "en-us", "en_us", "english"),
            "ja": ("ja", "jp", "ja-jp", "ja_jp", "japanese"),
        }
        low_map = {str(k).strip().lower(): v for k, v in raw_i18n.items()}
        for target_lang, aliases in lang_aliases.items():
            for al in aliases:
                if al in low_map:
                    blk = _extract_lang_block(low_map[al])
                    if blk:
                        i18n_out[target_lang] = blk
                    break

    # Backfill zh block from top-level fields if legacy reply had no i18n.zh
    top_loc = _extract_lang_block(fields)
    if top_loc and "zh" not in i18n_out:
        i18n_out["zh"] = top_loc

    # Sync primary top-level fields from zh (or first available language) for backward compatibility
    if i18n_out:
        fields["i18n"] = i18n_out
        primary = i18n_out.get("zh") or i18n_out.get("en") or i18n_out.get("ja") or {}
        for k in ("subtitle", "summary", "description", "use_cases", "tags", "features"):
            if k in primary and not fields.get(k):
                fields[k] = primary[k]
        missing_langs = [lg for lg in SUPPORTED_LANGS if lg not in i18n_out]
        if missing_langs and isinstance(raw_i18n, dict):
            warnings.append(f"AI 回复缺少部分语言字段: {', '.join(missing_langs)}")

    # Normalize github_repo if full URL was pasted into github_repo
    if fields.get("github_repo"):
        inferred = _infer_github_repo(fields["github_repo"])
        if inferred:
            fields["github_repo"] = inferred
        elif "/" not in fields["github_repo"]:
            warnings.append(f"github_repo 格式不规范 ('{fields['github_repo']}')，已忽略")
            fields["github_repo"] = ""

    # Auto-infer github_repo from repo_url if update_source is github_release
    if not fields.get("github_repo") and fields.get("update_source") == "github_release":
        inferred = _infer_github_repo(fields.get("repo_url", "")) or _infer_github_repo(fields.get("homepage", ""))
        if inferred:
            fields["github_repo"] = inferred

    # Validate update_source & update_regex
    src = fields.get("update_source", "")
    if src and src not in ("github_release", "web_regex", "none"):
        warnings.append(f"未知的 update_source '{src}'，已自动修正")
        src = ""
    if not src:
        if fields.get("github_repo"):
            src = "github_release"
        elif fields.get("update_url") and fields.get("update_regex"):
            src = "web_regex"
        else:
            src = "none"
    fields["update_source"] = src

    if src == "web_regex":
        pat = fields.get("update_regex", "")
        if pat:
            try:
                compiled = re.compile(pat, re.I)
                if compiled.groups < 1:
                    warnings.append("update_regex 缺少捕获组 (...)，已自动包裹为捕获组")
                    fields["update_regex"] = f"({pat})"
            except re.error as e:
                warnings.append(f"update_regex 正则语法无效 ({e})，已忽略自动网页更新规则")
                fields["update_regex"] = ""
                fields["update_source"] = "github_release" if fields.get("github_repo") else "none"

    # Screenshots (accept both remote_screenshots and screenshots alias)
    raw_shots = data.get("remote_screenshots") or data.get("screenshots")
    shots: List[str] = []
    if isinstance(raw_shots, str) and raw_shots.strip().startswith("http"):
        shots = [raw_shots.strip()]
    elif isinstance(raw_shots, list):
        for u in raw_shots:
            us = str(u).strip()
            if us.startswith(("http://", "https://")) and us not in shots:
                shots.append(us)
    if not shots and fields.get("github_repo"):
        shots.append(f"https://opengraph.githubassets.com/1/{fields['github_repo']}")
    if shots:
        fields["remote_screenshots"] = shots[:5]

    if not fields:
        raise ValueError("JSON 中未包含任何可识别的软件信息字段")

    return {
        "fields": fields,
        "warnings": warnings,
        "field_count": len(fields),
        "i18n_langs": sorted(i18n_out.keys()),
    }
