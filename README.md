# PortableHub

管理 `C:\portable_apps` 目录下所有免安装便携应用程序的本地 Web 管理指挥台。

## 启动方式与热加载
- 双击上级目录的 `C:\portable_apps\启动软件管理器.bat`，或直接运行本目录下的 `start.bat`。
- 默认使用 `C:\pixi_env\.pixi\envs\default\python.exe` 启动 FastAPI 服务并自动打开浏览器访问 `http://127.0.0.1:8765`。
- **全栈自动热加载**：
  - 修改任意 `*.py` 源码，Uvicorn (`watchfiles`) 自动热重载后端（排除 `data/` 与 `static/`，运行写入不误触发重启）。
  - 修改 `config/*.json`，内存配置缓存自动热重载。
  - 修改 `static/styles.css`，前端无刷新热替换样式；修改 `static/index.html` / `static/app.js`，浏览器自动同步刷新。

## 数据与配置分离
- `config/app_config.json`：分类列表、扫描忽略目录、多应用目录（如 `bin`）、套件聚合规则与纯 CLI 目录名单（支持热重载，修改后无需重启服务）。
- `config/catalog.json`：全部内置软件档案知识库（独立于 Python 源码）。
- `data/apps_db.json`：本机运行时扫描库、用户自定义编辑、AI 补全资料与设置（已加入 `.gitignore`）。

## 核心特性
- **本地扫描与版本探测** (`scanner.py`)：自动扫描便携应用、探测 PE/CLI/文件名版本（自动绕过 Chocolatey/Scoop 垫片）、提取高清 `.exe` 图标与磁盘占用。
- **并发最新版本检查** (`updater.py`)：支持 GitHub Releases API、无频率限制的 302 Redirect / Atom Feed 降级，以及官网正则与官方公开 API 解析。
- **截图画廊与本地缓存** (`screenshots.py`)：自动解析 GitHub README 真实截图并压缩缓存为 WebP，支持本地自定义上传与全屏灯箱预览。
- **Web AI 资料补全助手** (`ai_helper.py`)：无需 API Key，一键复制本机软件指纹提示词发给任意网页版大模型，粘贴回复即可自动提取并保存完整档案。
- **Double Commander 联动 & Flow Launcher 快捷方式同步** (`server.py`, `shortcuts_mgr.py`)：优先用 Double Commander 新标签页打开软件目录；一键通过纯 Unicode `IShellLinkW` 在 `C:\portable_apps\shortcuts\` 生成/同步全部应用快捷方式。
- **赛博玻璃拟态界面** (`static/`)：支持赛博暗夜 / 极光深蓝 / 晴空玻璃三套主题、卡片追光动效、全局智能搜索与卡片/列表双视图。
