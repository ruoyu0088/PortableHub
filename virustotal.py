"""
PortableHub - VirusTotal v3 安全查杀引擎
支持:
1. 计算本地主程序的流式 SHA-256 哈希
2. 通过 VirusTotal API v3 (/api/v3/files/{sha256}) 秒级查询 70+ 杀毒引擎检出结果（无需上传文件）
3. 未配置 API Key 时仍返回精确 SHA-256 与官方报告直达链接，零门槛一键网页查杀
4. 对未收录文件 (404) 支持用户显式触发上传扫描 (<= 32 MB)
"""
import hashlib
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

import httpx

VT_API_BASE = "https://www.virustotal.com/api/v3"
VT_MAX_UPLOAD_BYTES = 32 * 1024 * 1024
USER_AGENT = "PortableHub/1.0 (+https://localhost)"


def compute_file_sha256(file_path: Path) -> str:
    h = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest().lower()


def _parse_vt_attributes(sha256: str, attrs: Dict[str, Any], file_size: int) -> Dict[str, Any]:
    stats = attrs.get("last_analysis_stats") or {}
    malicious = int(stats.get("malicious", 0))
    suspicious = int(stats.get("suspicious", 0))
    harmless = int(stats.get("harmless", 0))
    undetected = int(stats.get("undetected", 0))
    total = malicious + suspicious + harmless + undetected

    results = attrs.get("last_analysis_results") or {}
    flagged: List[Dict[str, str]] = []
    for engine, detail in results.items():
        cat = (detail.get("category") or "").lower()
        if cat in ("malicious", "suspicious"):
            flagged.append(
                {
                    "engine": engine,
                    "category": cat,
                    "result": str(detail.get("result") or cat),
                }
            )
    flagged.sort(key=lambda x: (0 if x["category"] == "malicious" else 1, x["engine"].lower()))

    if malicious >= 3:
        status = "malicious"
    elif malicious > 0 or suspicious > 0:
        status = "warning"
    elif total > 0:
        status = "clean"
    else:
        status = "queued"

    ts = attrs.get("last_analysis_date")
    analysis_date = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M") if ts else ""

    sig = attrs.get("signature_info") or {}
    signer = sig.get("signers") or sig.get("verified") or ""
    if isinstance(signer, list):
        signer = ", ".join(str(x) for x in signer[:2])

    return {
        "status": status,  # clean | warning | malicious | not_found | queued | no_api_key | rate_limited | error
        "sha256": sha256,
        "file_size": file_size,
        "vt_url": f"https://www.virustotal.com/gui/file/{sha256}",
        "malicious": malicious,
        "suspicious": suspicious,
        "clean_count": harmless + undetected,
        "total_engines": total,
        "flagged_engines": flagged[:20],
        "signer": str(signer)[:120],
        "meaningful_name": str(attrs.get("meaningful_name") or ""),
        "analysis_date": analysis_date,
        "checked_at": time.time(),
        "message": "",
    }


async def check_file_virustotal(file_path: Path, api_key: str = "") -> Dict[str, Any]:
    """Compute SHA-256 and query VirusTotal v3 API (or return hash-only web link if no API key)."""
    if not file_path.is_file():
        raise FileNotFoundError(f"目标文件不存在: {file_path}")

    file_size = file_path.stat().st_size
    sha256 = compute_file_sha256(file_path)
    vt_url = f"https://www.virustotal.com/gui/file/{sha256}"

    key = (api_key or "").strip()
    if not key:
        return {
            "status": "no_api_key",
            "sha256": sha256,
            "file_size": file_size,
            "vt_url": vt_url,
            "malicious": 0,
            "suspicious": 0,
            "clean_count": 0,
            "total_engines": 0,
            "flagged_engines": [],
            "signer": "",
            "meaningful_name": file_path.name,
            "analysis_date": "",
            "checked_at": time.time(),
            "message": "已计算本地文件 SHA-256，可直接点击「查看官方报告」在网页查看；在右上角设置中填入免费 VirusTotal API Key 后即可在站内直接显示 70+ 引擎查杀结果。",
        }

    headers = {"x-apikey": key, "User-Agent": USER_AGENT, "Accept": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(f"{VT_API_BASE}/files/{sha256}", headers=headers)
            if resp.status_code == 200:
                attrs = (resp.json().get("data") or {}).get("attributes") or {}
                return _parse_vt_attributes(sha256, attrs, file_size)
            if resp.status_code == 404:
                return {
                    "status": "not_found",
                    "sha256": sha256,
                    "file_size": file_size,
                    "vt_url": vt_url,
                    "malicious": 0,
                    "suspicious": 0,
                    "clean_count": 0,
                    "total_engines": 0,
                    "flagged_engines": [],
                    "signer": "",
                    "meaningful_name": file_path.name,
                    "analysis_date": "",
                    "checked_at": time.time(),
                    "message": "VirusTotal 尚未收录该文件哈希，可点击「上传文件扫描」提交云端多引擎查杀（限 32MB 以内）。",
                }
            if resp.status_code == 401:
                msg = "VirusTotal API Key 无效或未授权，请在右上角设置中重新核对。"
                st = "error"
            elif resp.status_code == 429:
                msg = "触发 VirusTotal 免费 API 速率限制（4次/分钟），请稍等十几秒后再试。"
                st = "rate_limited"
            else:
                msg = f"VirusTotal API 返回 HTTP {resp.status_code}"
                st = "error"
            return {
                "status": st,
                "sha256": sha256,
                "file_size": file_size,
                "vt_url": vt_url,
                "malicious": 0,
                "suspicious": 0,
                "clean_count": 0,
                "total_engines": 0,
                "flagged_engines": [],
                "signer": "",
                "meaningful_name": file_path.name,
                "analysis_date": "",
                "checked_at": time.time(),
                "message": msg,
            }
    except Exception as e:
        return {
            "status": "error",
            "sha256": sha256,
            "file_size": file_size,
            "vt_url": vt_url,
            "malicious": 0,
            "suspicious": 0,
            "clean_count": 0,
            "total_engines": 0,
            "flagged_engines": [],
            "signer": "",
            "meaningful_name": file_path.name,
            "analysis_date": "",
            "checked_at": time.time(),
            "message": f"网络请求失败: {e}",
        }


async def upload_file_virustotal(file_path: Path, api_key: str) -> Dict[str, Any]:
    """Explicitly upload an unindexed executable (<=32 MB) to VirusTotal v3 for scanning."""
    if not file_path.is_file():
        raise FileNotFoundError(f"目标文件不存在: {file_path}")
    key = (api_key or "").strip()
    if not key:
        raise ValueError("上传扫描需要先在设置中配置 VirusTotal API Key")

    file_size = file_path.stat().st_size
    if file_size > VT_MAX_UPLOAD_BYTES:
        raise ValueError(f"文件体积 ({file_size / 1024 / 1024:.1f} MB) 超过 VirusTotal 标准接口 32 MB 上传限制")

    sha256 = compute_file_sha256(file_path)
    vt_url = f"https://www.virustotal.com/gui/file/{sha256}"
    headers = {"x-apikey": key, "User-Agent": USER_AGENT}

    async with httpx.AsyncClient(timeout=90.0) as client:
        with open(file_path, "rb") as f:
            resp = await client.post(
                f"{VT_API_BASE}/files",
                headers=headers,
                files={"file": (file_path.name, f, "application/octet-stream")},
            )
        if resp.status_code not in (200, 201):
            raise RuntimeError(f"VirusTotal 上传失败 (HTTP {resp.status_code})")
        analysis_id = (resp.json().get("data") or {}).get("id", "")
        return {
            "status": "queued",
            "sha256": sha256,
            "file_size": file_size,
            "vt_url": vt_url,
            "analysis_id": analysis_id,
            "malicious": 0,
            "suspicious": 0,
            "clean_count": 0,
            "total_engines": 0,
            "flagged_engines": [],
            "signer": "",
            "meaningful_name": file_path.name,
            "analysis_date": "",
            "checked_at": time.time(),
            "message": "文件已上传至 VirusTotal 云端队列，等待 15-60 秒后再次点击「VirusTotal 查杀」即可获取多引擎扫描结果。",
        }
