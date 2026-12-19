"""
PortableHub - 本地安全体检 + VirusTotal 双引擎模块
1. 本地零额度无限次安全检查:
   - Windows Defender 官方命令行病毒扫描 (MpCmdRun.exe)
   - Windows Authenticode 数字签名证书核验 (Get-AuthenticodeSignature)
   - 流式 SHA-256 哈希计算 + VirusTotal 官方网页报告直达链接 (不受 1次/天 API 限流!)
2. VirusTotal 网页结果快捷记录 (看完官方网页一键标记安全/报毒数)
3. 可选 VirusTotal API v3 查询与上传 (保留支持)
"""
import hashlib
import json
import os
import re
import subprocess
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


def _find_mpcmdrun() -> Path:
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    cand = Path(pf) / "Windows Defender" / "MpCmdRun.exe"
    return cand


def _check_authenticode_signature(file_path: Path) -> Dict[str, str]:
    """Verify Windows Authenticode signature via PowerShell Get-AuthenticodeSignature."""
    ps_script = (
        "$s = Get-AuthenticodeSignature -LiteralPath $env:PH_SIG_TARGET; "
        "$sub = if($s.SignerCertificate){$s.SignerCertificate.Subject}else{''}; "
        "@{status=[string]$s.Status; subject=$sub; msg=[string]$s.StatusMessage} | ConvertTo-Json -Compress"
    )
    env = dict(os.environ)
    env["PH_SIG_TARGET"] = str(file_path)
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            timeout=15,
            env=env,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        raw = (r.stdout or "").strip()
        if raw.startswith("{"):
            data = json.loads(raw)
            subject = str(data.get("subject") or "")
            cn_match = re.search(r"CN=([^,]+)", subject)
            signer_cn = cn_match.group(1).strip().strip('"') if cn_match else subject[:80]
            return {
                "sig_status": str(data.get("status") or "Unknown"),
                "signer": signer_cn,
                "sig_message": str(data.get("msg") or ""),
            }
    except Exception:
        pass
    return {"sig_status": "Unknown", "signer": "", "sig_message": ""}


def _run_windows_defender_scan(file_path: Path) -> Dict[str, Any]:
    """Scan a single executable with Windows Defender CLI (MpCmdRun.exe)."""
    mp = _find_mpcmdrun()
    if not mp.is_file():
        return {"defender_status": "unavailable", "defender_output": "未找到 Windows Defender (MpCmdRun.exe)"}
    try:
        r = subprocess.run(
            [str(mp), "-Scan", "-ScanType", "3", "-File", str(file_path), "-DisableRemediation"],
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        out = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
        if r.returncode == 0 and "found no threats" in out.lower():
            return {"defender_status": "clean", "defender_output": "Windows Defender 未发现威胁"}
        if r.returncode == 2 or "threat" in out.lower() and "no threats" not in out.lower():
            return {"defender_status": "threat", "defender_output": out[:400]}
        if r.returncode == 0:
            return {"defender_status": "clean", "defender_output": "Windows Defender 扫描通过"}
        return {"defender_status": "error", "defender_output": out[:300] or f"退出码 {r.returncode}"}
    except subprocess.TimeoutExpired:
        return {"defender_status": "error", "defender_output": "Windows Defender 扫描超时"}
    except Exception as e:
        return {"defender_status": "error", "defender_output": str(e)}


def run_local_security_scan(file_path: Path, existing_report: Dict[str, Any] = None) -> Dict[str, Any]:
    """
    Free, unlimited local security audit:
    1. Streaming SHA-256 + direct VirusTotal web report URL
    2. Windows Defender official antivirus scan
    3. Windows Authenticode digital signature verification
    Preserves previously recorded VirusTotal multi-engine counts if SHA-256 hasn't changed.
    """
    if not file_path.is_file():
        raise FileNotFoundError(f"目标文件不存在: {file_path}")

    file_size = file_path.stat().st_size
    sha256 = compute_file_sha256(file_path)
    vt_url = f"https://www.virustotal.com/gui/file/{sha256}"

    sig = _check_authenticode_signature(file_path)
    defender = _run_windows_defender_scan(file_path)

    # Preserve VT web/API numbers if the file hash is unchanged
    prev = existing_report if (existing_report and existing_report.get("sha256") == sha256) else {}
    malicious = int(prev.get("malicious", 0))
    suspicious = int(prev.get("suspicious", 0))
    clean_count = int(prev.get("clean_count", 0))
    total_engines = int(prev.get("total_engines", 0))
    flagged = list(prev.get("flagged_engines") or [])

    # Determine overall status combining Defender + Signature + VT
    if defender["defender_status"] == "threat" or sig["sig_status"] == "HashMismatch" or malicious >= 3:
        status = "malicious"
    elif malicious > 0 or suspicious > 0:
        status = "warning"
    elif defender["defender_status"] == "clean":
        status = "clean"
    else:
        status = prev.get("status") or "local_only"

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    sig_label = (
        f"有效数字签名（{sig['signer']}）"
        if sig["sig_status"] == "Valid" and sig["signer"]
        else ("签名校验异常！" if sig["sig_status"] == "HashMismatch" else "无数字签名（开源/个人编译软件常见）")
    )
    msg = f"{defender['defender_output']} · {sig_label}。可点击下方按钮免 API 直接打开 VirusTotal 官方完整报告。"

    return {
        "status": status,
        "source": prev.get("source") or "local_defender",
        "sha256": sha256,
        "file_size": file_size,
        "vt_url": vt_url,
        "defender_status": defender["defender_status"],
        "defender_output": defender["defender_output"],
        "sig_status": sig["sig_status"],
        "signer": sig["signer"] or prev.get("signer", ""),
        "malicious": malicious,
        "suspicious": suspicious,
        "clean_count": clean_count,
        "total_engines": total_engines,
        "flagged_engines": flagged,
        "meaningful_name": file_path.name,
        "analysis_date": prev.get("analysis_date") or now_str,
        "checked_at": time.time(),
        "message": msg,
    }


def record_manual_vt_result(
    file_path: Path,
    malicious: int,
    total_engines: int,
    existing_report: Dict[str, Any] = None,
) -> Dict[str, Any]:
    """Save user-verified result from the official VirusTotal web page without spending API quota."""
    sha256 = compute_file_sha256(file_path) if file_path.is_file() else (existing_report or {}).get("sha256", "")
    vt_url = f"https://www.virustotal.com/gui/file/{sha256}" if sha256 else ""
    base = dict(existing_report or {})
    malicious = max(0, int(malicious))
    total_engines = max(malicious, int(total_engines))
    clean_count = max(0, total_engines - malicious)

    if malicious >= 3 or base.get("defender_status") == "threat":
        status = "malicious"
    elif malicious > 0:
        status = "warning"
    else:
        status = "clean"

    base.update(
        {
            "status": status,
            "source": "vt_web_verified",
            "sha256": sha256,
            "vt_url": vt_url,
            "malicious": malicious,
            "suspicious": 0,
            "clean_count": clean_count,
            "total_engines": total_engines,
            "analysis_date": datetime.now().strftime("%Y-%m-%d %H:%M"),
            "checked_at": time.time(),
            "message": f"已记录 VirusTotal 官网查杀结果：{malicious} / {total_engines} 报毒。",
        }
    )
    return base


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
        "status": status,
        "source": "vt_api",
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


async def check_file_virustotal(file_path: Path, api_key: str = "", existing_report: Dict[str, Any] = None) -> Dict[str, Any]:
    """Query VirusTotal v3 API if api_key is given; otherwise run free unlimited local Defender + Signature + SHA-256 scan."""
    if not file_path.is_file():
        raise FileNotFoundError(f"目标文件不存在: {file_path}")

    key = (api_key or "").strip()
    if not key:
        return run_local_security_scan(file_path, existing_report=existing_report)

    file_size = file_path.stat().st_size
    sha256 = compute_file_sha256(file_path)
    vt_url = f"https://www.virustotal.com/gui/file/{sha256}"
    headers = {"x-apikey": key, "User-Agent": USER_AGENT, "Accept": "application/json"}

    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(f"{VT_API_BASE}/files/{sha256}", headers=headers)
            if resp.status_code == 200:
                attrs = (resp.json().get("data") or {}).get("attributes") or {}
                rep = _parse_vt_attributes(sha256, attrs, file_size)
                # Preserve any local defender info
                if existing_report and existing_report.get("sha256") == sha256:
                    for k in ("defender_status", "defender_output", "sig_status"):
                        if existing_report.get(k):
                            rep[k] = existing_report[k]
                return rep
            if resp.status_code == 404:
                rep = run_local_security_scan(file_path, existing_report=existing_report)
                rep["vt_not_found"] = True
                rep["message"] = f"VirusTotal 尚未收录此哈希；已完成本地检查：{rep['defender_output']}。"
                return rep
            if resp.status_code == 429:
                rep = run_local_security_scan(file_path, existing_report=existing_report)
                rep["message"] = f"VirusTotal API 额度已达上限（已自动回退本地安全体检：{rep['defender_output']}），请直接点下方按钮打开官方网页查看完整报告。"
                return rep
            if resp.status_code == 401:
                msg = "VirusTotal API Key 无效，已自动回退本地查杀。"
            else:
                msg = f"VirusTotal API 返回 HTTP {resp.status_code}，已自动回退本地查杀。"
            rep = run_local_security_scan(file_path, existing_report=existing_report)
            rep["message"] = f"{msg} {rep['defender_output']}"
            return rep
    except Exception as e:
        rep = run_local_security_scan(file_path, existing_report=existing_report)
        rep["message"] = f"VirusTotal 网络不可达 ({e})，已完成本地体检：{rep['defender_output']}"
        return rep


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
            "source": "vt_api",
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
            "message": "文件已上传至 VirusTotal 云端队列，等待 15-60 秒后可直接在官网查看结果。",
        }
