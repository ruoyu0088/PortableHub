<div align="center">
  <img src="docs/assets/portablehub_icon.png" alt="PortableHub Logo" width="84" />
  <h1>PortableHub</h1>
  <p>
    <strong>A sleek, zero-bloat Native Desktop &amp; Web command center for managing Windows portable applications.</strong><br/>
    <strong>一款高颜值、开箱即用的 Windows 免安装便携应用本地桌面版 &amp; Web 管理指挥台。</strong><br/>
    <strong>Windows ポータブルアプリを一元管理・自動更新・即起動できるネイティブデスクトップ＆Web コマンドセンター。</strong>
  </p>
  <p>
    <a href="https://ruoyu0088.github.io/PortableHub/"><strong>🌐 Project Website</strong></a> &nbsp;·&nbsp;
    <a href="#english">English</a> &nbsp;·&nbsp;
    <a href="#简体中文">简体中文</a> &nbsp;·&nbsp;
    <a href="#日本語">日本語</a>
  </p>
</div>

<p align="center">
  <img src="docs/assets/desktop-cyber-grid.png" alt="PortableHub Native Desktop Edition — Cyber Obsidian Grid &amp; Detail Inspector" width="100%" />
</p>

<details open>
<summary><strong>📸 More Native Desktop Screenshots (Compact List · Ctrl+K Flow Launcher · Light Mode)</strong></summary>
<br/>
<table>
  <tr>
    <td align="center" width="50%">
      <img src="docs/assets/desktop-cyber-list.png" alt="Compact List View" width="100%" /><br/>
      <sub><strong>Pixel-Aligned Compact List &amp; Inspector</strong> (Cyber Obsidian · EN)</sub>
    </td>
    <td align="center" width="50%">
      <img src="docs/assets/desktop-launcher.png" alt="Flow Launcher Command Palette" width="100%" /><br/>
      <sub><strong>Flow Launcher Style Quick Palette (<code>Ctrl+K</code>)</strong></sub>
    </td>
  </tr>
  <tr>
    <td align="center" colspan="2">
      <img src="docs/assets/desktop-light-zh.png" alt="Light Theme Chinese UI" width="88%" /><br/>
      <sub><strong>Light Theme &amp; Trilingual UI</strong> (简体中文 / English / 日本語 — 13 Built-In Themes)</sub>
    </td>
  </tr>
</table>
</details>

---

<a id="english"></a>

## English

**PortableHub** automatically discovers, organizes, audits, checks updates for, and safely auto-updates all portable apps located in its parent directory (e.g. `C:\portable_apps\PortableHub` manages everything inside `C:\portable_apps\`).

It ships with **two full-featured frontends** sharing the exact same Python core engine (`core/`), config (`config/`), and local database (`data/`):

1. **Native Desktop Edition (`desktop_ui/`, powered by `imgui-bundle` + [`imgui-kit`](https://pypi.org/project/imgui-kit/))** — instant native Windows 11 app with zero web server overhead.
2. **Local Web Edition (`web/`, powered by FastAPI)** — glassmorphic browser UI with full-stack hot reload.

### Native Desktop Edition Highlights (`desktop_ui/`)

- **Native Borderless Windows 11 Chrome**: Custom frameless Win32 subclass with full Aero Snap (`Win+Up/Down/Left/Right`, snap layouts, 8-way resize), rounded corners, and a crisp multi-resolution `.ico` taskbar & `Alt+Tab` icon (`AppUserModelID`).
- **Space-Efficient Icon Topbar & Unified Filter Row**: Favorites quick-toggle (`★ N`) and total disk usage live inside the titlebar; search, category dropdown with counts, one-click updates filter (`↑ N`), status filter, sorting, and Grid/List switcher sit in a single compact toolbar.
- **Card Grid + Pixel-Aligned Compact List + Collapsible Detail Inspector**: Switch between visual cards and high-density virtualized rows (`ImGuiListClipper`), paired with a resizable right-hand inspector showing screenshots, release notes, auto-update controls, security audit, and full metadata.
- **Built-In Flow Launcher (`Ctrl+K`) & Custom Actions**: Fuzzy & acronym search across Chinese, English, and Japanese names/descriptions; press `Enter` to launch the #1 match, `Alt+2..8` for quick launches, or `Tab` / `Shift+Enter` for the Action Menu (Double Commander, Explorer, Update Check, Auto-Update, Defender Scan, and user-defined custom actions).
- **13 Built-In Themes, Live Font Reload & Instant Trilingual UI**: Switch between Cyber Obsidian, Light, Nord, Dracula, Catppuccin, and more, adjust UI & CJK/monospace fonts live (`Aa`), and toggle `中 / EN / 日` without restarting.

### Core Engine Features (`core/`)

- **Smart Discovery & Version Detection (`core/scanner.py`)**
  - Automatically scans portable app folders, splits multi-tool directories (e.g. `bin/`) into individual apps or suites, and ignores non-app folders (`scripts`, `shortcuts`, etc.).
  - Detects local versions via Windows PE metadata, CLI flags, and folder/file patterns while bypassing Chocolatey/Scoop shims; extracts high-resolution `.exe` icons and calculates disk usage incrementally.
- **Concurrent Update Checker (`core/updater.py`)**
  - Checks latest releases via GitHub Releases API, rate-limit-free `302 Redirect` / Atom Feed fallbacks, Gitea APIs, and custom website regex parsers.
- **Safe One-Click Auto-Update Engine (`core/installer.py` + `config/auto_update.json`)**
  - **27 pre-configured recipes** (VS Code, Blender, FreeCAD, Krita, Double Commander, AutoHotkey v2, CudaText, WinMerge, PCSX2, Rufus, Clink, ScreenToGif, MusicPlayer2, Autoruns, uv, Pandoc, PhoneBox, KuroCat, Jwno, and the Craft suite).
  - Supports `zip_replace`, `zip_overlay`, `single_exe_replace`, `zip_extract_files`, `dir_index` (e.g. official Blender release directory), multi-threaded 7-Zip extraction for huge `.7z` archives (e.g. FreeCAD), and **silent 7-Zip unpacking of NSIS setup `.exe` installers without ever executing them**.
  - Built-in safety guards: running-process lock checks (`psutil`), Zip-Slip path traversal protection, `MZ` PE header verification, local config/plugin preservation (`preserve` rules), and automatic backup/rollback on error.
- **Zero-Quota Local Security Audit (`core/virustotal.py`)**
  - Scans executables offline via **Windows Defender (`MpCmdRun.exe`)**, inspects **Authenticode digital signatures**, computes SHA-256 hashes, opens direct VirusTotal web reports, and lets you record verified results in one click.
- **Cross-PC JSON Merge & Trilingual AI Helper (`core/merger.py`, `core/ai_helper.py`)**
  - Merge catalog/database JSON exports from another PC with diff preview, and generate batch trilingual (`zh` / `en` / `ja`) translation prompts for any web LLM — no API key required.
- **Double Commander & Flow Launcher Shortcuts (`core/shortcuts_mgr.py`)**
  - Opens app directories directly in Double Commander (`-C -T` new tab) when available, and syncs clean Unicode `.lnk` shortcuts (`IShellLinkW`) into `<apps_root>\shortcuts\`.

### Project Structure

```text
PortableHub/
├── start_desktop.bat        # Launch Native Desktop Edition (recommended)
├── start_web.bat            # Launch Local Web Edition (http://127.0.0.1:18765)
├── core/                    # Shared core engine (scanner, updater, installer, virustotal, merger, ...)
├── desktop_ui/              # Native Dear ImGui desktop app (main.py, app.py, backend.py, launcher.py, ...)
├── web/                     # FastAPI Web edition (server.py, open_browser.py, static/)
├── config/                  # Hot-reloaded JSON configs (app_config, catalog, auto_update, launcher_actions)
├── static/                  # Shared extracted icons, screenshots & PortableHub app icons (.png/.ico)
├── data/                    # Runtime local DB, desktop settings & temp downloads (gitignored)
└── docs/                    # GitHub Pages English showcase site & screenshots
```

### Quick Start

1. **Requirements**: Windows 10/11, Python 3.10+ (optional: [7-Zip](https://www.7-zip.org/) for fast `.7z` & NSIS `.exe` unpacking). Both [`imgui-kit`](https://pypi.org/project/imgui-kit/) and `imgui-bundle` are installed directly from PyPI via `requirements.txt`.
2. **Place `PortableHub` inside your portable apps root folder**, for example:
   ```text
   C:\portable_apps\
   ├── PortableHub\     <-- clone this repo here
   ├── vscode\
   ├── doublecmd\
   └── bin\
   ```
3. **Install dependencies** (installs FastAPI, `imgui-bundle`, and [`imgui-kit`](https://pypi.org/project/imgui-kit/) directly from PyPI):
   ```powershell
   cd C:\portable_apps\PortableHub
   pip install -r requirements.txt
   ```
4. **Launch**:
   - **Native Desktop Edition**: Double-click `start_desktop.bat` (or run `python desktop_ui/main.py`).
   - **Web Edition**: Double-click `start_web.bat` (or run `python web/server.py`) — opens `http://127.0.0.1:18765`.

### Configuration

All rules and metadata are separated from Python source code and **hot-reload automatically**:

| Location | Purpose |
| --- | --- |
| Desktop / Web `⚙ Settings` | Optional GitHub Token (raises GitHub API limit from 60 to 5,000 req/hr), optional VirusTotal API Key, language & theme. Stored in `data/apps_db.json` (gitignored). |
| `config/app_config.json` | Categories, `ignored_dirs`, `multi_app_dirs` (e.g. `bin`), `bin_suites`, and `cli_only_folders`. |
| `config/catalog.json` | Built-in trilingual (`zh`/`en`/`ja`) app metadata, descriptions, tags, and update-check rules. |
| `config/auto_update.json` | 27 declarative auto-update recipes (`github_asset`, `rss_regex`, `dir_index`, `json_api`, `direct_url`, `preserve` rules). |
| `config/launcher_actions.json` | Built-in & extensible Flow Launcher actions (`{exe}`, `{dir}`, `{homepage}`, etc.). |
| `start_web.bat` | Centralized `PORTABLEHUB_HOST`, `PORTABLEHUB_PORT` (default `18765`), and optional `PORTABLEHUB_PYTHON` override. |

---

<a id="简体中文"></a>

## 简体中文

**PortableHub** 是一款面向 Windows 便携软件（绿色软件）的本地应用管理指挥台。只需将本项目放在你的便携软件根目录下（例如 `C:\portable_apps\PortableHub`），即可自动接管同级目录 `C:\portable_apps\` 内的全部便携应用。

项目同时提供 **原生本地桌面版（Dear ImGui）** 与 **本地 Web 版（FastAPI）** 两套界面，共用同一套 `core/` 核心引擎、`config/` 配置与 `data/` 本地数据库。

### 本地桌面版特性（`desktop_ui/`，基于 `imgui-bundle` + [`imgui-kit`](https://pypi.org/project/imgui-kit/)）

- **零服务端开销，原生 Win11 无边框窗口**：双击 `start_desktop.bat` 秒开，支持完整的原生 Aero Snap 贴靠（`Win+方向键`、八向缩放）、Win11 圆角边框与多分辨率 `.ico` 任务栏图标（`AppUserModelID`）。
- **高信息密度紧凑布局**：
  - 标题栏左侧集成 `⚡` 快速启动器、`★ N` 收藏筛选胶囊与磁盘总占用徽章，右侧所有工具按钮全部矢量图标化（检查更新、抓取截图、同步快捷方式、扫描新应用、合并/翻译、语言切换、详情侧栏、设置、主题、字号）。
  - 关键词搜索、带数量的应用分类下拉框、`↑ N` 可更新快捷筛选、状态/排序筛选与网格/列表切换融合成清爽单行工具栏。
- **网格卡片 / 紧凑列表 + 可折叠右侧详情面板**：
  - 卡片视图与像素级对齐的虚拟滚动列表视图一键切换，所有操作按钮采用 26px 居中矢量图标。
  - 右侧详情抽屉集成了真实截图画廊（支持拉取/上传/删除）、版本日志与一键自动更新、Windows Defender + VirusTotal 安全审计、三语资料编辑与免 API Key 的 AI 补全助手。
- **内置 Flow Launcher 风格快速启动器（`Ctrl+K`）**：支持中/英/日模糊与首字母缩写检索，`Enter` 秒启首位应用，`Alt+2..8` 快捷启动，`Tab` / `Shift+Enter` 呼出动作菜单（Double Commander、资源管理器、检查更新、一键更新及自定义 Action）。
- **13 套主题 + 字体热重载 + 三语无缝切换**：内置赛博暗夜（Cyber Obsidian）、极简浅色等 13 套主题，支持实时调整中英文字体与字号（`Aa`），`中 / EN / 日` 即点即切。

### 核心引擎特性（`core/`）

- **本地扫描与版本探测（`core/scanner.py`）**：自动拆分 `bin/` 等多工具目录或套件，综合 PE 元数据 / CLI / 路径规则探测本地版本（绕过 Chocolatey / Scoop 垫片），提取高清图标与磁盘体积。
- **并发更新检查（`core/updater.py`）**：支持 GitHub Releases API、无频率限制 `302 Redirect` / Atom Feed 降级、Gitea API 与官网正则抓取。
- **安全一键自动更新引擎（`core/installer.py` + `config/auto_update.json`）**：
  - 内置 **27 款软件自动更新配方**（含 VS Code、Blender、FreeCAD、Krita、Double Commander、AutoHotkey v2、CudaText、WinMerge、PCSX2、Rufus、Clink、ScreenToGif、MusicPlayer2、Autoruns、uv、Pandoc、PhoneBox、KuroCat 等）。
  - 支持 `zip_replace`、`zip_overlay`、单文件替换、精选文件提取、`dir_index` 官方发布目录解析、大型 `.7z` 多线程 7-Zip 快速解包，以及 **7-Zip 静默解包 NSIS setup `.exe` 安装包（绝不运行安装程序）**。
  - 全流程防护：进程占用检测、Zip-Slip 防穿越、本地配置与插件保护（`preserve` 白名单）以及失败自动回滚。
- **零配额本地安全审计（`core/virustotal.py`）**：本机 Windows Defender（`MpCmdRun.exe`）查杀 + Authenticode 数字签名验证 + SHA-256 直达 VirusTotal 官网报告 + 一键录入结果。
- **跨电脑 JSON 合并 & 三语 AI 批量翻译（`core/merger.py`、`core/ai_helper.py`）**：支持导入另一台电脑的 `apps_db.json` / `catalog.json` 差异合并，并生成批量三语翻译 Prompt。
- **Double Commander 联动 & Unicode 快捷方式同步（`core/shortcuts_mgr.py`）**：优先用 Double Commander 新标签页（`-C -T`）打开目录，并在 `<根目录>\shortcuts\` 生成纯 Unicode `.lnk` 快捷方式供 Flow Launcher 索引。

### 快速开始

1. **环境要求**：Windows 10/11，Python 3.10+（推荐安装 [7-Zip](https://www.7-zip.org/) 用于大包 `.7z` 与 NSIS `.exe` 解包）。
2. **放置目录**：将本项目克隆到便携软件总目录内（如 `C:\portable_apps\PortableHub`）。
3. **安装依赖**（自动从 PyPI 安装全部依赖，包含 [`imgui-kit`](https://pypi.org/project/imgui-kit/) 与 `imgui-bundle`，无需单独克隆仓库）：
   ```powershell
   cd C:\portable_apps\PortableHub
   pip install -r requirements.txt
   ```
4. **启动方式**：
   - **本地桌面版（推荐）**：双击运行 `start_desktop.bat`（或 `python desktop_ui/main.py`）。
   - **Web 版**：双击运行 `start_web.bat`（或 `python web/server.py`），自动打开浏览器 `http://127.0.0.1:18765`。

---

<a id="日本語"></a>

## 日本語

**PortableHub** は Windows ポータブル（インストール不要）アプリケーションを一元管理できるローカルコマンドセンターです。ポータブルアプリをまとめたフォルダ内に配置するだけ（例：`C:\portable_apps\PortableHub`）で、親ディレクトリ内の全アプリを自動検出・管理します。

共通のコアエンジン（`core/`）上で **ネイティブデスクトップ版（Dear ImGui / `imgui-bundle` + [`imgui-kit`](https://pypi.org/project/imgui-kit/)）** と **ローカル Web 版（FastAPI）** の2つの UI を提供します。

### ネイティブデスクトップ版の特長（`desktop_ui/`）

- **ローカルサーバー不要の高速ネイティブ Win11 ウィンドウ**：Aero Snap、角丸ウィンドウ、マルチ解像度 `.ico` タスクバーアイコンに対応し、`start_desktop.bat` から瞬時に起動します。
- **高密度コンパクトレイアウト**：お気に入りフィルタとディスク総容量をタイトルバーに統合し、検索・カテゴリ選択・更新ありフィルタ・並び替え・グリッド/リスト切替を1行に集約。折りたたみ可能な詳細インスペクタでスクリーンショット、更新履歴、自動更新、セキュリティ検査を一覧できます。
- **Flow Launcher 風クイックランチャー（`Ctrl+K`）**：中・英・日キーワードや頭文字略称で高速検索し、`Enter` で即起動、`Tab` / `Shift+Enter` でアクションメニュー（Double Commander・エクスプローラー・更新確認・自動更新・カスタム Action）を実行できます。
- **13 テーマ・フォントホットリロード・3言語即時切替**：Cyber Obsidian やライトテーマなど 13 テーマ、ライブフォント変更、`中 / EN / 日` 即時切替に対応。
- **27 種の安全なワンクリック自動更新（`core/installer.py` + `config/auto_update.json`）**：VS Code、Blender、FreeCAD、Krita、Double Commander、AutoHotkey v2、CudaText、WinMerge、PCSX2 などのローカル設定・プラグインを自動保護しながら更新（失敗時は自動ロールバック）。

### クイックスタート

1. **動作環境**：Windows 10/11、Python 3.10+（`.7z` / NSIS `.exe` の高速展開には [7-Zip](https://www.7-zip.org/) 推奨）。
2. **配置**：ポータブルアプリのルートフォルダ内に `PortableHub` をクローンします。
3. **依存パッケージ導入**（[`imgui-kit`](https://pypi.org/project/imgui-kit/) および `imgui-bundle` を含め PyPI から一括インストール）：
   ```powershell
   cd C:\portable_apps\PortableHub
   pip install -r requirements.txt
   ```
4. **起動**：
   - **デスクトップ版（推奨）**：`start_desktop.bat` をダブルクリック（または `python desktop_ui/main.py`）。
   - **Web 版**：`start_web.bat` をダブルクリック（または `python web/server.py`）で `http://127.0.0.1:18765` を開きます。
