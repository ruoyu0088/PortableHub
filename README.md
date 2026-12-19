# PortableHub

> **A sleek, zero-bloat local Web command center for managing Windows portable applications.**  
> **一款高颜值、开箱即用的 Windows 免安装便携应用本地 Web 管理指挥台。**  
> **Windows ポータブルアプリを一元管理・更新・起動できるローカル Web コマンドセンター。**

[English](#english) | [简体中文](#简体中文) | [日本語](#日本語)

---

<a id="english"></a>

## English

**PortableHub** automatically discovers, organizes, audits, checks updates for, and safely auto-updates all portable apps located in its parent directory (e.g. `C:\portable_apps\PortableHub` manages everything inside `C:\portable_apps\`).

### Key Features

- **Smart Discovery & Version Detection (`scanner.py`)**
  - Automatically scans portable app folders, splits multi-tool directories (e.g. `bin/`) into individual apps or suites, and ignores non-app folders (`scripts`, `shortcuts`, etc.).
  - Detects local versions via Windows PE metadata, CLI flags, and folder/file patterns while bypassing Chocolatey/Scoop shims.
  - Extracts high-resolution `.exe` icons and calculates folder sizes with incremental scan support.
- **Concurrent Update Checker (`updater.py`)**
  - Checks latest releases via GitHub Releases API, rate-limit-free `302 Redirect` / Atom Feed fallbacks, Gitea APIs, and custom website regex parsers.
- **Safe One-Click Auto-Update Engine (`installer.py` + `config/auto_update.json`)**
  - Supports **21+ pre-configured recipes** across multiple install modes: full archive replace, partial overlay, single `.exe` replace, selective extraction, and **silent 7-Zip unpacking of NSIS setup `.exe` installers without ever executing them**.
  - Built-in safety guards: running-process lock checks, Zip-Slip path traversal protection, `MZ` PE header verification, local config/plugin preservation (`preserve` rules), and automatic backup/rollback on error.
- **Zero-Quota Local Security Audit (`virustotal.py`)**
  - Scans executables offline via **Windows Defender (`MpCmdRun.exe`)**, inspects **Authenticode digital signatures**, computes SHA-256 hashes, and provides 1-click links to official VirusTotal reports (with optional VT API v3 support).
- **Flow Launcher & Double Commander Integration (`shortcuts_mgr.py`, `web/server.py`)**
  - Generates and syncs clean Unicode `.lnk` shortcuts (`IShellLinkW`) into `<apps_root>\shortcuts\` for instant indexing by Flow Launcher, Everything, or the Start Menu.
  - Opens app directories directly in Double Commander (`-C -T` new tab) when available, falling back to Windows Explorer.
- **Screenshots Gallery & No-API-Key AI Helper (`screenshots.py`, `ai_helper.py`)**
  - Fetches real project screenshots from GitHub READMEs (cached locally as WebP) or accepts local uploads with a fullscreen lightbox.
  - Copies structured app fingerprint prompts for any web LLM and parses replies back into rich app profiles.
- **Modern Glassmorphic UI & Full-Stack Hot Reload (`web/static/`, `web/server.py`)**
  - Three built-in themes (Cyber Obsidian / Aurora Blue / Clear Glass), Card & pixel-aligned Compact List views, smart search, and favorites.
  - Auto-reloads Python backend (`watchfiles`), external JSON configs (mtime-cached), and frontend assets without manual restarts.

### Quick Start

1. **Requirements**: Windows 10/11, Python 3.10+ (optional: [7-Zip](https://www.7-zip.org/) for unpacking NSIS `.exe` installers).
2. **Place `PortableHub` inside your portable apps root folder**, for example:
   ```text
   C:\portable_apps\
   ├── PortableHub\     <-- clone this repo here
   ├── VSCode\
   ├── DoubleCommander\
   └── bin\
   ```
3. **Install dependencies**:
   ```powershell
   cd C:\portable_apps\PortableHub
   pip install -r requirements.txt
   ```
4. **Launch**:
   - **Native Desktop Edition (Dear ImGui / `imgui-bundle` + `imgui-kit`)**: Double-click `start_desktop.bat` (or run `python desktop_ui/main.py`) — native borderless Win11 window with zero web server overhead, 13 themes, live font reloading, collapsible detail inspector, and Flow Launcher (`Ctrl+K`).
   - **Web Edition**: Double-click `start_web.bat` (or run `python web/server.py`) — opens `http://127.0.0.1:18765`.

### Configuration

All rules and metadata are cleanly separated from Python source code and **hot-reload automatically**:

| Location | Purpose |
| --- | --- |
| Web UI `⚙ Settings` | Optional GitHub Token (raises GitHub API rate limit from 60 to 5,000 req/hr), optional VirusTotal API Key, and UI theme. Saved locally in `data/apps_db.json` (gitignored). |
| `config/app_config.json` | Categories, `ignored_dirs`, `multi_app_dirs` (e.g. `bin`), `bin_suites`, and `cli_only_folders`. |
| `config/catalog.json` | Built-in app metadata, descriptions, tags, and update-check rules. |
| `config/auto_update.json` | One-click auto-update recipes (`github_asset`, `regex_page`, `direct_url`, `preserve` paths, extraction modes). |
| `start_web.bat` | Centralized `PORTABLEHUB_HOST`, `PORTABLEHUB_PORT` (default `18765`), and optional `PORTABLEHUB_PYTHON` override. |

- **Flow Launcher Style Quick Launcher (`Ctrl+K`) & Custom Actions (`config/launcher_actions.json`)**
  - Press `Ctrl+K` (or `Alt+K`) anywhere to fuzzy/acronym search across Chinese, English, and Japanese names/descriptions, press `Enter` to launch the #1 match, or `Tab` / `Shift+Enter` for the Action Menu (Double Commander, Explorer, Update Check, Auto-Update, Defender Scan, and user-defined custom actions).
- **Trilingual UI & Software Catalog (`zh` / `en` / `ja`)**
  - Instant 1-click switching between Simplified Chinese, English, and Japanese with zero page reload, full trilingual catalog metadata, and a Web AI assistant that generates all 3 languages simultaneously.

### Roadmap
- [x] Multi-language UI & trilingual app catalog / AI generator (中文 / English / 日本語)
- [x] Flow Launcher style Quick Command Palette & extensible custom actions
- [ ] Custom multi-root directory scanning & external single-app registration

---

<a id="简体中文"></a>

## 简体中文

**PortableHub** 是一款面向 Windows 便携软件（绿色软件）的本地 Web 管理指挥台。只需将本项目放在你的便携软件根目录下（例如 `C:\portable_apps\PortableHub`），即可自动接管同级目录 `C:\portable_apps\` 内的全部便携应用。

### 核心特性

- **本地扫描与版本探测（`scanner.py`）**
  - 自动扫描便携应用目录，支持将 `bin/` 等多工具目录按单个应用或套件拆分管理，自动忽略非软件目录（如 `scripts`、`shortcuts`）。
  - 综合 PE 元数据、CLI 参数与文件名精准探测本地版本（自动绕过 Chocolatey / Scoop 垫片），支持高清 `.exe` 图标提取、体积统计与增量扫描新应用。
- **并发最新版本检查（`updater.py`）**
  - 支持 GitHub Releases API、无频率限制的 `302 Redirect` / Atom Feed 降级、Gitea API 以及官网正则抓取。
- **安全一键自动更新引擎（`installer.py` + `config/auto_update.json`）**
  - 内置 **21+ 款软件的自动更新配方**，支持整包替换、部分覆盖、单 `.exe` 替换、精选文件提取，以及**通过 7-Zip 静默解包 NSIS setup `.exe` 安装包（绝不运行安装程序）**。
  - 全流程安全防护：运行中进程锁检测、Zip-Slip 路径穿越校验、`MZ` PE 文件头验证、本地配置与插件保护（`preserve` 规则）以及失败自动回滚。
- **零配额本地安全查杀（`virustotal.py`）**
  - 默认零配额：调用本机 **Windows Defender（`MpCmdRun.exe`）** 离线查杀 + **Authenticode 数字签名**检测 + SHA-256 校验，并支持一键直达官方 VirusTotal 报告页（也兼容可选 VT API v3）。
- **Double Commander 联动 & Flow Launcher 快捷方式同步（`shortcuts_mgr.py`、`web/server.py`）**
  - 打开目录时优先调用 Double Commander 新标签页（`-C -T`），未安装时回退到系统资源管理器。
  - 使用纯 Unicode 的 `IShellLinkW` 接口（不受非中文系统区域设置影响）在 `<根目录>\shortcuts\` 生成/同步 `.lnk` 快捷方式，供 Flow Launcher / Everything 一键检索启动。
- **截图画廊 & 免 API Key 的 AI 资料助手（`screenshots.py`、`ai_helper.py`）**
  - 自动拉取 GitHub README 真实截图并本地缓存为 WebP，支持本地拖拽/上传与全屏灯箱预览。
  - 一键复制软件指纹提示词发给任意网页版大模型，粘贴回复即可自动提取并入库完整介绍。
- **玻璃拟态界面与全栈自动热重载（`web/static/`、`web/server.py`）**
  - 内置赛博暗夜 / 极光深蓝 / 晴空玻璃三套主题，支持卡片视图与像素级对齐的紧凑列表视图、智能搜索与收藏筛选。
  - 修改 `*.py`、`config/*.json`、`web/static/*` 均自动热重载，开发与调优无需手动重启。

### 快速开始

1. **环境要求**：Windows 10/11，Python 3.10+（如需解包 NSIS `.exe` 安装包，建议安装 [7-Zip](https://www.7-zip.org/)）。
2. **放置目录**：将本项目克隆到你的便携软件总目录内，例如：
   ```text
   C:\portable_apps\
   ├── PortableHub\     <-- 放在这里
   ├── VSCode\
   ├── DoubleCommander\
   └── bin\
   ```
3. **安装依赖**：
   ```powershell
   cd C:\portable_apps\PortableHub
   pip install -r requirements.txt
   ```
4. **启动方式**：
   - **本地桌面版（`imgui-bundle` + `imgui-kit`）**：双击运行 `start_desktop.bat`（或 `python desktop_ui/main.py`），无需启动网页服务，原生无边框 Win11 窗口、13 套主题（含赛博暗夜）、实时字体热重载、可折叠右侧详情面板与 `Ctrl+K` 快速启动器。
   - **Web 版**：双击运行 `start_web.bat`（或直接运行 `python web/server.py`），自动在浏览器打开 `http://127.0.0.1:18765`。

### 配置说明

所有数据与规则均独立于 Python 源码，修改 `config/*.json` 后**自动热生效**：

| 配置位置 | 说明 |
| --- | --- |
| 网页右上角 `⚙ 设置` | 可选填 GitHub Token（将 GitHub API 限额从 60 次/小时提升到 5000 次/小时）、可选 VirusTotal API Key、界面主题；保存在本机 `data/apps_db.json`（已加入 `.gitignore`，不会上传隐私）。 |
| `config/app_config.json` | 分类列表、忽略目录（`ignored_dirs`）、多应用目录（`multi_app_dirs`）、套件聚合（`bin_suites`）与纯命令行目录（`cli_only_folders`）。 |
| `config/catalog.json` | 内置软件知识库（中文简介、主页、更新源配置等）。 |
| `config/auto_update.json` | 一键自动更新配方（下载正则、安装模式、更新时需保护的本地配置目录 `preserve`）。 |
| `start_web.bat` | 统一配置监听地址与端口（`PORTABLEHUB_PORT`，默认 `18765`），自动探测 `.venv` / `pixi_env` / 系统 `PATH` 中的 Python（也支持通过环境变量 `PORTABLEHUB_PYTHON` 手动指定）。 |

### 后续计划
- [x] 中 / 英 / 日三语界面、三语软件库与 AI 三语同步生成
- [x] Flow Launcher 风格快速启动器（`Ctrl+K`）与可扩展自定义 Action
- [ ] 支持自定义多根目录扫描与手动添加外部独立应用

---

<a id="日本語"></a>

## 日本語

**PortableHub** は Windows ポータブル（インストール不要）アプリケーション向けのローカル Web 管理コマンドセンターです。ポータブルアプリをまとめたフォルダ内に配置するだけ（例：`C:\portable_apps\PortableHub`）で、親ディレクトリ内の全アプリを自動検出・管理します。

### 主な機能

- **多言語対応（中文 / English / 日本語）＆ AI 3言語同時生成**
  - ヘッダーの `中 / EN / 日` スイッチャーでリロードなしに即座に表示言語を切替可能。収録済みの全アプリ情報（概要・詳細・機能・タグ・用途）が3言語に対応し、Web AI 補完も3言語を同時に出力・インポートします。
- **Flow Launcher 風クイックランチャー（`Ctrl+K`）＆ カスタム Action**
  - ホームページ上で `Ctrl+K`（または `Alt+K`）を押すとランチャーが開き、中・英・日キーワードや頭文字略称で即座に検索。`Enter` で先頭アプリを即起動、`Tab` / `Shift+Enter` で操作メニュー（Double Commander・エクスプローラー・更新確認・自動更新・ユーザー追加のカスタム Action）を開けます。
- **安全なワンクリック自動更新エンジン（`installer.py` + `config/auto_update.json`）**
  - ローカル設定・プラグインを保護しながら安全に更新し、失敗時は自動ロールバック。NSIS インストーラ `.exe` も実行せずに 7-Zip で静かに展開抽出できます。
- **無料・無制限のローカルセキュリティ検査（`virustotal.py`）**
  - Windows Defender（`MpCmdRun.exe`）＋ Authenticode デジタル署名検証 ＋ SHA-256 ハッシュ計算＆ VirusTotal 公式レポート直リンクに対応。
- **Double Commander 連携 ＆ Flow Launcher 用 Unicode `.lnk` ショートカット同期**
  - `shortcuts/` に文字化けしない Unicode ショートカットを一括生成・同期します。

### クイックスタート

1. **動作環境**：Windows 10/11、Python 3.10+（NSIS `.exe` の展開には [7-Zip](https://www.7-zip.org/) 推奨）。
2. **配置**：ポータブルアプリのルートフォルダ内に `PortableHub` をクローンします。
3. **依存パッケージ導入**：
   ```powershell
   cd C:\portable_apps\PortableHub
   pip install -r requirements.txt
   ```
4. **起動**：
   - **デスクトップ版（`imgui-bundle` + `imgui-kit`）**：`start_desktop.bat` をダブルクリック（または `python desktop_ui/main.py`）でローカルサーバー不要のネイティブ Win11 アプリとして起動できます。
   - **Web 版**：`start_web.bat` をダブルクリック（または `python web/server.py`）すると自動的に `http://127.0.0.1:18765` が開きます。

