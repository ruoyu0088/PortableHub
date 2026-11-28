"""
PortableHub - 详尽的便携应用程序知识库
包含本机 c:\\portable_apps 中所有免安装应用的深度中文简介、核心特性、
项目官网/GitHub 仓库地址、更新检查源、可执行文件路径、分类与默认截图配置。
"""

IGNORED_DIRS = {
    "PortableHub",
    "icons",
    "shortcuts",
    "Office",
    "__pycache__",
    ".git",
    "$RECYCLE.BIN",
}

# Directories that act as multi-app toolboxes (each tool or tool-suite becomes its own app entry)
MULTI_APP_DIRS = {"bin"}

# Known multi-binary suites inside MULTI_APP_DIRS so companion executables are grouped into one app
BIN_SUITES = {
    "imagemagick": {
        "primary": "magick.exe",
        "members": {"magick", "compare", "composite", "conjure", "identify", "mogrify", "montage", "stream"},
        "catalog_key": "imagemagick",
    },
    "ffmpeg": {
        "primary": "ffmpeg.exe",
        "fallback_primaries": ["ffprobe.exe", "ffplay.exe"],
        "members": {"ffmpeg", "ffplay", "ffprobe"},
        "catalog_key": "bin::ffmpeg",
    },
    "uv": {
        "primary": "uv.exe",
        "members": {"uv", "uvx", "uvw"},
        "catalog_key": "bin::uv",
    },
    "pandoc": {
        "primary": "pandoc.exe",
        "members": {"pandoc"},
        "catalog_key": "bin::pandoc",
    },
    "mpatch": {
        "primary": "mpatch.exe",
        "members": {"mpatch"},
        "catalog_key": "bin::mpatch",
    },
    "7zip": {
        "primary": "7z.exe",
        "fallback_primaries": ["7za.exe", "7zfm.exe"],
        "members": {"7z", "7za", "7zg", "7zfm"},
        "catalog_key": "7zip",
    },
}

CATEGORIES = [
    {"id": "all", "name": "全部应用", "icon": "grid", "color": "#00f0ff"},
    {"id": "creative", "name": "创意设计", "icon": "palette", "color": "#ff2e93"},
    {"id": "productivity", "name": "效率工具", "icon": "zap", "color": "#00f0ff"},
    {"id": "office", "name": "办公文档", "icon": "file-text", "color": "#38bdf8"},
    {"id": "media", "name": "音视频媒体", "icon": "music", "color": "#a855f7"},
    {"id": "gaming", "name": "游戏与串流", "icon": "gamepad", "color": "#f59e0b"},
    {"id": "dev", "name": "开发与脚本", "icon": "terminal", "color": "#10b981"},
    {"id": "system", "name": "系统维护", "icon": "shield", "color": "#f97316"},
    {"id": "network", "name": "网络与远程", "icon": "globe", "color": "#06b6d4"},
]

CATALOG = {
    "autohotkey2": {
        "name": "AutoHotkey v2",
        "subtitle": "Windows 终极自动化脚本与热键引擎",
        "category": "dev",
        "tags": ["自动化", "热键", "脚本语言", "开源"],
        "homepage": "https://www.autohotkey.com/",
        "repo_url": "https://github.com/AutoHotkey/AutoHotkey",
        "github_repo": "AutoHotkey/AutoHotkey",
        "update_source": "github_release",
        "exe": "AutoHotkey64.exe",
        "license": "GPL-2.0",
        "tech_stack": "C++ / Win32 API",
        "accent": "#10b981",
        "summary": "Windows 平台最强大的免费开源桌面自动化脚本语言，v2 版本采用更现代严谨的语法设计，支持全局热键、文本扩展、窗口操控与底层 Win32 API 调用。",
        "description": (
            "AutoHotkey v2 是 Windows 自动化领域的标杆工具。相比经典的 v1 版本，v2 对语法进行了彻底现代化重构，消除了传统命令式语法的歧义，全面转向表达式与面向对象风格。\n\n"
            "通过编写轻量级的 `.ahk` 脚本，你可以将复杂的重复键鼠操作浓缩为一个快捷键、定制跨应用的文本自动替换（热字串）、自由控制窗口尺寸与透明度、屏蔽或重映射键盘按键，甚至直接通过 `DllCall` 和 COM 接口操控 Windows 系统底层与 Office 应用。"
        ),
        "features": [
            "全局键盘/鼠标/手柄热键映射与上下文条件触发（按窗口区分生效）",
            "智能热字串（Hotstrings），快速展开常用代码片段、邮箱与签名",
            "内置 GUI 构建器，几行脚本即可打造原生 Windows 桌面小工具",
            "原生支持 COM 自动化与 Win32 DLL 调用，扩展能力几乎无上限",
            "支持将脚本编译为独立 `.exe` 程序，零依赖分发运行"
        ],
        "use_cases": "全局快捷键定制、办公重复流程自动化、改键与窗口管理脚本开发。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/AutoHotkey/AutoHotkey"
        ],
    },
    "Autoruns": {
        "name": "Sysinternals Autoruns",
        "subtitle": "微软官方系统自启动项深度审计利器",
        "category": "system",
        "tags": ["微软官方", "启动项", "安全审计", "Sysinternals"],
        "homepage": "https://learn.microsoft.com/en-us/sysinternals/downloads/autoruns",
        "repo_url": "https://learn.microsoft.com/en-us/sysinternals/downloads/autoruns",
        "update_source": "web_regex",
        "update_url": "https://learn.microsoft.com/en-us/sysinternals/downloads/autoruns",
        "update_regex": r"Autoruns\s+v(\d+\.\d+(?:\.\d+)?)",
        "exe": "Autoruns64.exe",
        "license": "Microsoft Sysinternals License (Freeware)",
        "tech_stack": "C++ / Native Win32",
        "accent": "#f97316",
        "summary": "微软 Sysinternals 套件中的王牌工具，能够全面扫描并展示 Windows 系统中所有隐藏与公开的开机自启项、计划任务、服务、驱动与 Shell 扩展。",
        "description": (
            "Autoruns 拥有比 Windows 任务管理器深入数十倍的自启动项探测能力。它不仅涵盖传统的启动文件夹和注册表 Run 键，还能透视登录脚本、浏览器 BHO 插件、资源管理器右键扩展、计划任务、Windows 服务、内核驱动程序、编解码器、WMI 持久化项以及 Winsock 提供程序。\n\n"
            "配合内置的微软数字签名验证与 VirusTotal 在线哈希查杀功能，Autoruns 是排查流氓软件驻留、分析恶意持久化木马以及极致精简开机速度的首选专业工具。"
        ),
        "features": [
            "覆盖 20+ 类 Windows 启动与加载入口，无死角排查隐藏自启程序",
            "一键隐藏受信任的微软与 Windows 官方条目，快速聚焦第三方程序",
            "深度集成 VirusTotal 云端多引擎扫描与可执行文件数字签名校验",
            "支持保存启动快照并进行前后差异比对（Compare），精准定位新增项",
            "支持离线分析其他磁盘分区的 Windows 系统镜像"
        ],
        "use_cases": "开机提速优化、清理残留流氓服务、系统安全应急响应与木马排查。",
        "screenshots": [
            "https://learn.microsoft.com/en-us/sysinternals/downloads/media/autoruns/autoruns.png"
        ],
    },
    "bin::uv": {
        "name": "uv (Astral Python 包管理器)",
        "subtitle": "Rust 编写的下一代超高速 Python 包与项目管理神器",
        "category": "dev",
        "tags": ["Python", "包管理", "Rust", "CLI", "开源"],
        "homepage": "https://docs.astral.sh/uv/",
        "repo_url": "https://github.com/astral-sh/uv",
        "github_repo": "astral-sh/uv",
        "update_source": "github_release",
        "exe": "uv.exe",
        "version_cmd": ["uv.exe", "--version"],
        "version_regex": r"uv\s+([\d.]+)",
        "license": "Apache-2.0 / MIT",
        "tech_stack": "Rust",
        "accent": "#10b981",
        "summary": "Astral 团队使用 Rust 打造的极速 Python 包与项目管理器（含 uv / uvx / uvw），依赖解析与安装速度比 pip 快 10-100 倍，一站替代 pip、venv、pipx 与 pyenv。",
        "description": (
            "uv 彻底重塑了 Python 开发环境管理体验。凭借 Rust 的极致并发性能与全局硬链接缓存，创建虚拟环境仅需毫秒级，安装大型科学计算依赖包从数分钟缩短至数秒。\n\n"
            "本套件位于 `bin/` 目录，包含 `uv.exe`（项目/依赖/Python版本管理）、`uvx.exe`（零安装临时运行 CLI 工具，替代 pipx）与 `uvw.exe`（无控制台窗口启动器）。"
        ),
        "features": [
            "10-100 倍于传统 pip 的依赖解析、并行下载与全局缓存复用速度",
            "统一整合 pip、pip-tools、virtualenv、pipx (uvx)、poetry 与 pyenv 工作流",
            "自动下载和管理多版本独立 Python 解释器，支持跨平台 `uv.lock` 锁文件",
            "单文件零依赖 Rust 二进制，完美适配便携开发环境"
        ],
        "use_cases": "高速搭建 Python 虚拟环境、用 uvx 一键运行 Python CLI 工具、管理多版本 Python。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/astral-sh/uv"
        ],
    },
    "bin::pandoc": {
        "name": "Pandoc",
        "subtitle": "学术与工程界最强的全能通用文档格式转换瑞士军刀",
        "category": "office",
        "tags": ["文档转换", "Markdown", "LaTeX", "DOCX", "CLI"],
        "homepage": "https://pandoc.org/",
        "repo_url": "https://github.com/jgm/pandoc",
        "github_repo": "jgm/pandoc",
        "update_source": "github_release",
        "exe": "pandoc.exe",
        "version_cmd": ["pandoc.exe", "--version"],
        "version_regex": r"pandoc(?:\.exe)?\s+([\d.]+)",
        "license": "GPL-2.0+",
        "tech_stack": "Haskell / Lua",
        "accent": "#38bdf8",
        "summary": "Haskell 编写的通用标记语言与办公文档转换引擎，支持 Markdown、Word (.docx)、PDF、LaTeX、HTML、EPUB、PowerPoint、reStructuredText 等数十种格式高质量互转。",
        "description": (
            "Pandoc 是技术写作、科研出版与自动化文档流水线的核心基石。通过内部的抽象文档语法树（AST），它能在几乎所有常见标记语言与办公文档格式之间实现精准转换。\n\n"
            "支持丰富的扩展能力：内置 Lua 过滤器可编程改写文档结构、原生支持 BibTeX / CSL 学术参考文献自动排版、LaTeX 数学公式渲染、自定义 `.docx` / `.pptx` 参考样式模板，以及作为 Quarto 等出版系统的底层引擎运行。"
        ),
        "features": [
            "支持 40+ 种输入格式与 60+ 种输出格式自由互转（Markdown / DOCX / PDF / HTML / EPUB / LaTeX）",
            "内置 Lua 脚本过滤器与 JSON AST 接口，可高度定制文档排版变换",
            "专业学术出版能力：交叉引用、脚注、BibTeX 参考文献与数千种 CSL 引用样式",
            "支持自定义 Word/PPT 参考模板（--reference-doc），批量生成企业/论文规范文档"
        ],
        "use_cases": "Markdown 一键转 Word/PDF/PPT、论文格式转换、自动化技术手册构建流水线。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/jgm/pandoc"
        ],
    },
    "bin::ffmpeg": {
        "name": "FFmpeg 音视频套件",
        "subtitle": "全球多媒体世界的基石：音视频编解码、分析与轻量回放套件",
        "category": "media",
        "tags": ["音视频处理", "FFprobe", "FFplay", "转码", "CLI"],
        "homepage": "https://ffmpeg.org/",
        "repo_url": "https://github.com/GyanD/codexffmpeg",
        "github_repo": "GyanD/codexffmpeg",
        "update_source": "github_release",
        "exe": "ffprobe.exe",
        "version_cmd": ["ffprobe.exe", "-version"],
        "version_regex": r"version\s+(?:N-\d+-g[0-9a-f]+-(\d{8})|(\d+\.\d+(?:\.\d+)?))",
        "license": "LGPL-2.1+ / GPL-2.0+",
        "tech_stack": "C / Assembly / libavcodec / libavformat",
        "accent": "#a855f7",
        "summary": "业界无可替代的开源多媒体处理框架（位于 bin/，包含 ffplay、ffprobe 及 avcodec/avformat 等核心动态库），几乎通吃人类历史上所有音视频封装与编码格式。",
        "description": (
            "FFmpeg 是 VLC、OBS、Chrome、Blender 等无数软件背后的音视频心脏。本目录 `bin/` 中集成其动态库与工具组件（`ffprobe.exe` 媒体流深度探测器、`ffplay.exe` 极简 SDL2 播放器，以及 `avcodec` / `avformat` / `avfilter` / `swscale` 共享库）。\n\n"
            "可用于毫秒级分析视频编码参数（码率、帧率、色彩空间、HDR 元数据、音轨字幕流），也可直接配合脚本进行音视频剪辑、无损封装转换、抽帧与实时流调试。"
        ),
        "features": [
            "ffprobe：一键以文本/JSON 精确探测任意音视频文件的编解码、HDR、帧率与流元数据",
            "ffplay：极简轻量级命令行多媒体播放器，支持硬件加速与实时滤镜预览",
            "完整配套共享动态库（avcodec-62 / avformat-62 / avfilter-11），可供多工具共享调用",
            "全面覆盖 H.264、HEVC、AV1、VP9、ProRes、FLAC、Opus、MKV、MP4、HLS 等全格式"
        ],
        "use_cases": "媒体文件编码参数分析、视频流/RTSP 快速预览调试、音视频批处理脚本底层引擎。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/FFmpeg/FFmpeg"
        ],
    },
    "bin::mpatch": {
        "name": "mpatch",
        "subtitle": "专为 AI/LLM 生成代码打造的高容错上下文智能补丁工具",
        "category": "dev",
        "tags": ["代码补丁", "AI辅助", "Diff", "CLI", "Rust"],
        "homepage": "https://github.com/mikeldking/mpatch",
        "repo_url": "https://github.com/mikeldking/mpatch",
        "github_repo": "mikeldking/mpatch",
        "update_source": "none",
        "exe": "mpatch.exe",
        "version_cmd": ["mpatch.exe", "--version"],
        "version_regex": r"mpatch\s+([\d.]+)",
        "license": "Open Source",
        "tech_stack": "Rust / CLI",
        "accent": "#10b981",
        "summary": "针对大模型输出代码修改而设计的高鲁棒性命令行补丁工具，基于模糊上下文语义匹配而非脆弱的行号，自动兼容 Unified Diff、Markdown 代码块、Aider 搜索替换块与冲突标记。",
        "description": (
            "传统 `patch` / `git apply` 在面对 AI 大模型生成的代码补丁时，常因行号轻微偏移或缩进差异而直接报错失败。`mpatch` 正是为此痛点而生。\n\n"
            "它通过搜索代码上下文片段精准定位修改点，自动识别标准 Unified Diff、Markdown 代码围栏、Aider Search/Replace 块以及 Git Conflict Markers，支持从文件或标准输入管道读取补丁并安全落地到目标源码文件。"
        ),
        "features": [
            "基于上下文模糊匹配定位代码变更，彻底摆脱传统 patch 对精确行号的脆弱依赖",
            "自动识别 Unified Diff、Markdown 补丁块、Aider SEARCH/REPLACE 块与冲突标记",
            "支持从文件、标准输入（stdin）管道直接应用修改，轻松融入 AI 编码工作流",
            "单文件极速绿色二进制，零依赖随时调用"
        ],
        "use_cases": "将 ChatGPT/Claude/Gemini 生成的 Diff 或代码块一键安全合入本地源码项目。",
        "screenshots": [],
    },
    "cadcraft": {
        "name": "CADCraft",
        "subtitle": "纯 Rust 打造的现代开源 2D/3D CAD 制图软件",
        "category": "creative",
        "tags": ["CAD", "ArtCraft", "Rust", "DXF", "AI-MCP"],
        "homepage": "https://getartcraft.com/",
        "repo_url": "https://github.com/storytold/cadcraft",
        "github_repo": "storytold/cadcraft",
        "update_source": "github_release",
        "exe": "cadcraft.exe",
        "license": "Open Source (ArtCraft)",
        "tech_stack": "Rust / GPU Native / WebAssembly / MCP",
        "accent": "#3b82f6",
        "summary": "ArtCraft 开源套件成员，使用纯 Rust 从零编写的高性能现代 CAD 绘图软件，兼容经典命令行工作流与 DXF 图纸标准，并原生支持 AI Agent 通过 MCP 驱动绘图。",
        "description": (
            "CADCraft 致力于为工程师、建筑师与创客提供一个免订阅、零臃肿、完全本地运行的 AutoCAD 现代开源替代品。整个引擎采用纯 Rust 构建，直接调用 GPU 渲染，彻底摆脱 Electron 的高内存开销。\n\n"
            "它保留了 CAD 用户最熟悉的专业交互习惯：交互式命令行、精准对象捕捉（Object Snaps）、图层管理、尺寸标注、图案填充（Hatch）、图块（Block）以及完整的 DXF 图纸读写，同时附带 `cadcraft-cli` 与 MCP 接口，支持脚本自动化与 AI 辅助制图。"
        ),
        "features": [
            "纯 Rust 原生 GPU 渲染引擎，毫秒级冷启动与流畅的大图纸缩放平移",
            "熟悉的专业 CAD 命令行交互、正交/极轴追踪与多类型对象捕捉",
            "完整支持图层体系、图块复用、填充图案、标注样式与标准 DXF 读写",
            "内置 CLI 与 MCP（Model Context Protocol）协议，支持 AI Agent 编程式绘图",
            "跨平台运行（Windows / macOS / Linux / FreeBSD）且可编译为 WebAssembly"
        ],
        "use_cases": "机械零件 2D 工程制图、建筑平面布局设计、激光切割 DXF 图纸编辑与 AI 辅助制图。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/storytold/cadcraft"
        ],
    },
    "carla": {
        "name": "Carla Audio Plugin Host",
        "subtitle": "全能跨格式专业音频插件宿主与跳线机架",
        "category": "media",
        "tags": ["音频宿主", "VST3", "LV2", "MIDI", "开源"],
        "homepage": "https://kx.studio/Applications:Carla",
        "repo_url": "https://github.com/falkTX/Carla",
        "github_repo": "falkTX/Carla",
        "update_source": "github_release",
        "exe": "Carla\\Carla.exe",
        "license": "GPL-2.0+",
        "tech_stack": "C++ / Qt / Python",
        "accent": "#a855f7",
        "summary": "KXStudio 出品的专业开源音频插件宿主软件，支持 VST2/VST3/LV2/LADSPA/DSSI 插件格式与 SF2/SFZ 音源加载，具备可视化跳线盘（Patchbay）与机架模式。",
        "description": (
            "Carla 是一款极其强大的独立音频插件宿主（Audio Plugin Host），同时也提供了将自身作为插件嵌入其他 DAW 的能力。它打破了不同音频插件标准之间的壁垒，支持在同一工程中自由串联 VST2、VST3、LV2、LADSPA、DSSI 插件以及 SoundFont（SF2/SF3/SFZ）采样音源。\n\n"
            "无论是搭建现场演出的实时效果器链、使用直观的 Patchbay 节点连线构建复杂音频路由，还是通过 MIDI CC 与 OSC 远程自动化控制参数，Carla 都能以低延迟稳定胜任。"
        ),
        "features": [
            "全面兼容 VST2、VST3、LV2、LADSPA、DSSI 插件与 SF2/SF3/SFZ 音色库",
            "支持经典 Rack（机架）视图与自由拓扑连线的 Patchbay（跳线盘）模式",
            "内置音频与 MIDI 文件播放器，支持插件参数 MIDI CC 映射与 OSC 远程控制",
            "原生支持多种音频驱动（ASIO / DirectSound / WASAPI / JACK）",
            "支持跨架构插件桥接（32位/64位插件混用），独立进程隔离防崩溃"
        ],
        "use_cases": "实时人声/吉他效果器机架、独立演奏虚拟合成器、直播音频降噪与复杂音频路由。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/falkTX/Carla"
        ],
    },
    "clink": {
        "name": "Clink",
        "subtitle": "为 Windows CMD 注入 Bash 级自动补全与历史搜索魔力",
        "category": "dev",
        "tags": ["命令行", "CMD增强", "Readline", "Lua脚本"],
        "homepage": "https://chrisant996.github.io/clink/",
        "repo_url": "https://github.com/chrisant996/clink",
        "github_repo": "chrisant996/clink",
        "update_source": "github_release",
        "exe": "clink_x64.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / GNU Readline / Lua",
        "accent": "#10b981",
        "summary": "无缝增强 Windows 原生 `cmd.exe` 的神器，集成 GNU Readline 强大的行编辑、实时语法高亮、模糊历史搜索、自动建议与 Lua 可编程提示符主题。",
        "description": (
            "Clink 将 Linux/Unix 终端的优雅体验直接注入 Windows 原生的命令提示符（cmd.exe）中，无需替换现有脚本环境即可瞬间获得现代 Shell 的全部便利。\n\n"
            "它内置 GNU Readline 引擎，支持 `Ctrl+R` 增量历史命令回溯、跨会话持久化命令历史、灰色行内自动预测建议（Autosuggestions）、Tab 路径/Git 分支智能补全以及完全可定制的 Lua 提示符主题（支持 Starship / Oh My Posh 风格）。"
        ),
        "features": [
            "类 Fish/Zsh 风格的实时灰色行内命令自动建议（按右方向键一键补全）",
            "支持 `Ctrl+R` 模糊历史搜索与 `Ctrl+V` 智能粘贴，告别 CMD 简陋编辑体验",
            "丰富的 Tab 补全框架，支持目录、环境变量、Git 子命令及自定义 Lua 补全器",
            "实时命令行语法着色，区分有效命令、参数、路径与拼写错误",
            "原生支持多架构（x64 / x86 / ARM64）与便携式免安装注入"
        ],
        "use_cases": "高频使用 Windows CMD/批处理脚本、搭配 Windows Terminal 打造极致轻量开发环境。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/chrisant996/clink"
        ],
    },
    "commander": {
        "name": "NTLinks WDX (文件管理器扩展插件)",
        "subtitle": "硬链接/符号链接/挂载点深度信息探测插件",
        "category": "system",
        "tags": ["WDX插件", "NTFS", "符号链接", "DoubleCmd"],
        "homepage": "https://totalcmd.net/plugring/NTLinks.html",
        "repo_url": "https://totalcmd.net/plugring/NTLinks.html",
        "update_source": "none",
        "exe": "",
        "license": "Freeware",
        "tech_stack": "C++ / WDX64 Plugin",
        "accent": "#64748b",
        "summary": "专为 Total Commander / Double Commander 打造的内容插件（WDX），可在文件列表列视图中直接显示 NTFS 符号链接、硬链接计数与真实目标路径。",
        "description": (
            "NTLinks 是一款经典的 WDX 内容插件，补齐了双栏文件管理器对 Windows NTFS 高级文件系统特性的可视化支持。\n\n"
            "在 Double Commander 中挂载后，你可以直接在自定义列、搜索条件或着色规则中调用它，一眼识别哪些文件是符号链接（Symlink）、目录联接（Junction）、挂载点或拥有多个硬链接（Hardlink）的共享文件，并直接透视其真实指向目标。"
        ),
        "features": [
            "实时显示 NTFS 文件硬链接数量（HLnkCount）与链接类型标识",
            "直接解析并展示 Symlink / Junction 的真实目标路径（RP_Target）",
            "支持在 Double Commander / Total Commander 自定义列与文件搜索中调用",
            "原生提供 32 位 (`NTLinks.wdx`) 与 64 位 (`NTLinks.wdx64`) 双版本"
        ],
        "use_cases": "配合 Double Commander 管理 NTFS 符号链接、排查磁盘重复硬链接与目录映射。",
        "screenshots": [],
    },
    "cudatext": {
        "name": "CudaText",
        "subtitle": "极速跨平台开源代码编辑器，支持 Python 插件生态",
        "category": "dev",
        "tags": ["代码编辑器", "轻量极速", "Python插件", "多光标"],
        "homepage": "https://cudatext.github.io/",
        "repo_url": "https://github.com/Alexey-T/CudaText",
        "github_repo": "Alexey-T/CudaText",
        "update_source": "github_release",
        "exe": "cudatext.exe",
        "license": "MPL-2.0",
        "tech_stack": "Free Pascal (Lazarus) / Python 3",
        "accent": "#10b981",
        "summary": "使用 Free Pascal 原生编译的超轻量高速代码编辑器，冷启动仅需 0.2 秒，拥有 200+ 种语言语法高亮、多光标编辑、代码树、迷你地图与强大的 Python 插件系统。",
        "description": (
            "CudaText 是追求极致启动速度与丰富扩展性平衡的典范。相比基于 Electron 的重型编辑器，它采用原生编译技术，内存占用极低却保留了现代 IDE 级别的核心体验。\n\n"
            "内置完整的正则查找替换、分屏对比、代码折叠、二进制/十六进制查看器与侧边代码结构树；更妙的是它内嵌了 Python 引擎，通过内置插件管理器即可一键安装 LSP 语言服务器、代码格式化、Git 状态、Markdown 预览等数百款插件。"
        ),
        "features": [
            "原生二进制极速启动，轻松秒开几十 MB 的超大日志与文本文件",
            "支持超过 200 种编程语言词法分析器（Lexers）与深度代码折叠",
            "完整的多光标（Multi-carets）、列块选择、正则替换与小地图（Minimap）",
            "高度可扩展的 Python 插件架构，支持 LSP 自动补全与终端集成",
            "自带纯文本/十六进制查看模式、JSON/HTML 树形大纲与多主题配色"
        ],
        "use_cases": "极速查看编辑配置文件与大型日志、轻量日常代码编写、替代系统记事本与 Notepad++。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/Alexey-T/CudaText"
        ],
    },
    "Ditto": {
        "name": "Ditto Clipboard Manager",
        "subtitle": "久经考验的开源剪贴板历史神器",
        "category": "productivity",
        "tags": ["剪贴板", "效率神器", "局域网同步", "开源"],
        "homepage": "https://ditto-cp.sourceforge.io/",
        "repo_url": "https://github.com/sabrogden/Ditto",
        "github_repo": "sabrogden/Ditto",
        "update_source": "github_release",
        "exe": "Ditto.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / MFC / SQLite",
        "accent": "#00f0ff",
        "summary": "Windows 平台口碑封神的开源剪贴板增强工具，自动记录所有复制过的文本、图片、HTML 与文件路径，支持毫秒级全文检索、多选合并粘贴与局域网加密同步。",
        "description": (
            "Ditto 是每个重度电脑用户的必备效率倍增器。它在后台以极低内存静默运行，将你每一次 `Ctrl+C` 复制的纯文本、富文本、截图图像乃至文件列表持久化存入本地 SQLite 数据库。\n\n"
            "随时按下全局快捷键（默认 `Ctrl+~`）即可在光标处呼出悬浮列表，输入关键词瞬间过滤数千条历史记录；支持纯文本去格式粘贴、常用片段置顶分组、正则表达式搜索以及多台局域网电脑间的剪贴板加密同步。"
        ),
        "features": [
            "支持文本、图片缩略图、HTML、RTF 与文件路径的全类型剪贴板历史存储",
            "毫秒级实时关键词/正则过滤，支持拼音首字母与模糊匹配",
            "一键纯文本粘贴（自动剥离网页字体格式）、多条记录连续批量粘贴",
            "支持自定义分组、常用内容置顶收藏（Sticky Clips）与独立快捷键绑定",
            "内置局域网多机加密同步与剪贴板差异对比插件（ClipCompare）"
        ],
        "use_cases": "日常文字办公、代码片段快速复用、多窗口数据搬运与截图历史回溯。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/sabrogden/Ditto"
        ],
    },
    "doublecmd": {
        "name": "Double Commander",
        "subtitle": "开源免费的双栏全能文件管理器",
        "category": "productivity",
        "tags": ["双栏文件管理", "多标签", "批量重命名", "开源"],
        "homepage": "https://doublecmd.sourceforge.io/",
        "repo_url": "https://github.com/doublecmd/doublecmd",
        "github_repo": "doublecmd/doublecmd",
        "update_source": "github_release",
        "exe": "doublecmd.exe",
        "license": "GPL-2.0",
        "tech_stack": "Free Pascal (Lazarus)",
        "accent": "#00f0ff",
        "summary": "灵感源自 Total Commander 的顶级开源双面板文件管理器，完全兼容 TC 的 WCX/WDX/WFX/WLX 插件生态，内置多标签、批量正则重命名、目录同步与压缩包透视。",
        "description": (
            "Double Commander 为追求键盘流与高效率的文件管理而设计。经典的左右双窗格布局配合无限多标签页，让跨目录文件拷贝、移动、比对变得行云流水。\n\n"
            "它不仅把 ZIP/7Z/RAR/TAR 等压缩包视作普通文件夹直接浏览编辑，还内置了功能强大的支持正则与元数据的批量重命名工具、后台队列文件传输、文件差异比对器、内置十六进制/文本查看器以及终端模拟器，且完全兼容 Total Commander 海量插件。"
        ),
        "features": [
            "经典左右双栏 + 多标签页界面，全程纯键盘快捷键高效操控",
            "支持将各类归档压缩包直接作为虚拟子目录进行浏览与增删改",
            "内置强大的批量重命名工具（支持正则、计数器、插件元数据与预览）",
            "支持后台异步拷贝/移动队列、目录双向同步与哈希校验（MD5/SHA256）",
            "完美兼容 Total Commander 生态的 WCX/WDX/WFX/WLX 四大插件接口"
        ],
        "use_cases": "海量文件整理归档、跨盘高效传输同步、批量重命名与替代 Windows 资源管理器。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/doublecmd/doublecmd"
        ],
    },
    "emsdk": {
        "name": "Emscripten SDK (emsdk)",
        "subtitle": "将 C/C++ 编译为 WebAssembly 的官方工具链管理器",
        "category": "dev",
        "tags": ["WebAssembly", "C/C++", "LLVM", "编译器"],
        "homepage": "https://emscripten.org/",
        "repo_url": "https://github.com/emscripten-core/emsdk",
        "github_repo": "emscripten-core/emsdk",
        "update_source": "github_release",
        "exe": "emcmdprompt.bat",
        "license": "MIT / NCSA",
        "tech_stack": "Python / LLVM / Clang / Binaryen",
        "accent": "#10b981",
        "summary": "Emscripten 官方环境管理工具，一站式获取并切换 LLVM/Clang、Binaryen 与 Node.js 工具链，将 C/C++ 及 Rust 项目编译为高性能 WebAssembly（Wasm）模块。",
        "description": (
            "Emscripten 是连接原生高性能系统代码与现代 Web 浏览器的桥梁。借助基于 LLVM 的编译管线，它能将现有的 C/C++ 图形引擎、音视频编解码器、物理仿真库甚至完整游戏直接编译为接近原生速度的 WebAssembly 字节码。\n\n"
            "emsdk 负责管理不同版本的 Emscripten 编译器、Binaryen 优化器及配套工具，并提供 `emcmdprompt.bat` 一键激活隔离的编译环境变量，支持自动将 OpenGL ES 转换为 WebGL、SDL2 映射到 Canvas/WebAudio。"
        ),
        "features": [
            "一键安装、激活与切换任意历史或最新版本的 Emscripten 工具链",
            "基于现代 LLVM 后端与 Binaryen 优化器，输出极致紧凑高效的 `.wasm` 二进制",
            "内置 SDL2、OpenGL→WebGL、POSIX 文件系统虚拟化与 Embind JS 互操作层",
            "支持多线程（SharedArrayBuffer + Pthreads）与 SIMD 向量指令加速",
            "完全便携自包含目录，包含独立 Node.js 与 Python 运行时"
        ],
        "use_cases": "将 C/C++ 算法库移植到浏览器端运行、开发 WebAssembly 游戏/音视频/CAD 工具。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/emscripten-core/emsdk"
        ],
    },
    "ES-DE": {
        "name": "ES-DE (EmulationStation Desktop Edition)",
        "subtitle": "颜值天花板级跨平台复古游戏库前端启动器",
        "category": "gaming",
        "tags": ["复古游戏", "前端启动器", "手柄操控", "客厅模式"],
        "homepage": "https://es-de.org/",
        "repo_url": "https://gitlab.com/es-de/emulationstation-de",
        "update_source": "web_regex",
        "update_url": "https://es-de.org/",
        "update_regex": r"ES-DE[_ ](\d+\.\d+(?:\.\d+)?)",
        "exe": "ES-DE.exe",
        "license": "MIT",
        "tech_stack": "C++ / SDL2 / OpenGL",
        "accent": "#f59e0b",
        "summary": "专为复古游戏收藏家打造的跨平台全屏前端，预配置超过 150 种经典主机与街机系统，支持一键刮削封面/宣传视频、主题切换及无缝联动 RetroArch 与 PCSX2。",
        "description": (
            "ES-DE（EmulationStation Desktop Edition）将你硬盘中散落的各世代主机 ROM 与独立模拟器统一整合成极具仪式感的家用机级游戏厅界面。\n\n"
            "它全程支持手柄完美操控，内置 ScreenScraper 与 TheGamesDB 媒体刮削器，可自动为每款游戏下载高清盒装封面、游戏截图、Logo 艺术字与实机演示视频；还自带在线主题下载器，可随时切换数十款精美的现代/复古 UI 皮肤。"
        ),
        "features": [
            "开箱即支持 150+ 种经典主机、掌机、街机与复古电脑系统配置",
            "无缝桥接 RetroArch、PCSX2、Dolphin、RPCS3 等主流独立模拟器",
            "内置游戏元数据与高清封面/实机预览视频自动刮削系统",
            "丰富的在线主题商店，支持动态背景、4K 分辨率与自定义游戏合集",
            "支持便携化部署、家长控制模式与游戏 PDF 说明书内置查阅"
        ],
        "use_cases": "构建一站式复古游戏博物馆、客厅大屏手柄即玩体验、统一管理多平台模拟器。",
        "screenshots": [
            "https://es-de.org/images/screenshots/es-de_screenshot_01.jpg"
        ],
    },
    "fences": {
        "name": "Desktop Fences+",
        "subtitle": "免费开源的桌面图标分区栅栏整理工具",
        "category": "productivity",
        "tags": ["桌面整理", "图标分组", "开源替代", "轻量"],
        "homepage": "https://github.com/limbo666/DesktopFramesPlus",
        "repo_url": "https://github.com/limbo666/DesktopFramesPlus",
        "github_repo": "limbo666/DesktopFramesPlus",
        "update_source": "github_release",
        "exe": "Desktop Fences.exe",
        "license": "MIT",
        "tech_stack": "C# / WPF (.NET)",
        "accent": "#00f0ff",
        "summary": "Stardock Fences 的免费开源便携替代品，在 Windows 桌面上创建半透明悬浮分组框（栅栏），支持自动折叠收纳、文件夹映射、透明美学定制与多显示器适配。",
        "description": (
            "Desktop Fences+ 让杂乱无章的 Windows 桌面重归秩序与美感。你可以在桌面上自由划分出「工作」「常用工具」「娱乐」「临时文件」等半透明玻璃质感分组容器，并将快捷方式与文件拖拽归类其中。\n\n"
            "相比收费闭源的商业桌面整理软件，它完全开源、无广告、纯绿色免安装，支持自定义标题栏配色、毛玻璃透明度、双指/双击卷起隐藏、文件夹实时门户映射以及配置文件备份恢复。"
        ),
        "features": [
            "自由创建任意数量的桌面半透明分组框（Fences），拖拽排序与缩放",
            "支持文件夹门户映射（Folder Portal），直接将任意目录内容呈现在桌面框内",
            "支持自定义背景色、透明度、圆角与标题样式，完美融于壁纸氛围",
            "支持卷起折叠（Roll-up）与多显示器独立位置记忆",
            "纯绿色免安装，所有配置保存在本地目录，换机直接打包带走"
        ],
        "use_cases": "保持高颜值极简桌面、分类收纳大量软件快捷方式与高频工作文件夹。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/limbo666/DesktopFramesPlus"
        ],
    },
    "FlowLauncher": {
        "name": "Flow Launcher",
        "subtitle": "Windows 极速全局搜索与效率启动器",
        "category": "productivity",
        "tags": ["快速启动", "全局搜索", "插件生态", "开源"],
        "homepage": "https://www.flowlauncher.com/",
        "repo_url": "https://github.com/Flow-Launcher/Flow.Launcher",
        "github_repo": "Flow-Launcher/Flow.Launcher",
        "update_source": "github_release",
        "exe": "Flow.Launcher.exe",
        "license": "MIT",
        "tech_stack": "C# / WPF / .NET",
        "accent": "#00f0ff",
        "summary": "Windows 平台媲美 macOS Alfred / Raycast 的开源效率启动器，按下 `Alt+Space` 即可毫秒级启动程序、联动 Everything 全盘搜文件、计算公式、查词典与运行终端命令。",
        "description": (
            "Flow Launcher 重新定义了 Windows 上的键盘流交互体验。无论你在哪个窗口工作，只需轻按呼出热键，即可在一个极简优雅的悬浮搜索栏内完成几乎所有高频操作。\n\n"
            "它原生集成 Everything 极速文件索引，支持拼音模糊搜索中文程序和文档；更拥有繁荣的内置插件商店（支持 C#、Python、Node.js 插件），可轻松扩展翻译、剪贴板、网页书签、进程管理、颜色拾取、Steam 游戏启动与 AI 问答等上百种能力。"
        ),
        "features": [
            "毫秒级程序启动与 Everything 深度集成的全盘文件极速检索",
            "支持中文拼音/首字母模糊匹配，智能学习用户高频使用习惯自动置顶",
            "内置快捷计算器、网页聚合搜索、系统电源命令、注册表与环境变量查询",
            "内置繁荣的插件商店，一键安装上百款社区插件（Python / JS / .NET）",
            "高度可定制的现代化磨砂/亚克力主题与快捷键工作流"
        ],
        "use_cases": "告别桌面找图标、秒搜任意硬盘文件、极速执行系统命令与一站式效率中枢。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/Flow-Launcher/Flow.Launcher"
        ],
    },
    "foobar2000": {
        "name": "foobar2000",
        "subtitle": "发烧友挚爱的模块化无损音频播放器",
        "category": "media",
        "tags": ["Hi-Fi无损", "音频播放", "模块化", "DSP"],
        "homepage": "https://www.foobar2000.org/",
        "repo_url": "https://www.foobar2000.org/",
        "update_source": "web_regex",
        "update_url": "https://www.foobar2000.org/windows",
        "update_regex": r"foobar2000(?:-x64)?[_\s]+v(\d+\.\d+(?:\.\d+)?)",
        "exe": "foobar2000.exe",
        "license": "Freeware",
        "tech_stack": "C++ / Native Win32",
        "accent": "#a855f7",
        "summary": "音频发烧圈的传奇标杆播放器，以极低资源占用、极致音质还原、全格式无损解码与无限自由的界面/插件定制能力闻名于世。",
        "description": (
            "foobar2000 由 Winamp 前核心开发者 Peter Pawlowski 打造，二十余年来一直是 Windows 平台专业音频播放与音乐库管理的黄金标准。\n\n"
            "它原生支持 FLAC、ALAC、APE、WavPack、DSD、MP3、AAC、Opus 等几乎所有音频格式，支持无缝播放（Gapless）、ReplayGain 响度均衡、WASAPI/ASIO 独占源码输出与高精度位深度转换；搭配丰富的组件（Components）与主题系统，既可保持极致轻简，也能打造成华丽的桌面音乐中心。"
        ),
        "features": [
            "原生支持全系列无损与有损音频格式，支持 CUE 分轨与压缩包内直接播放",
            "支持 WASAPI 独占模式、ASIO 输出与高级 DSP 音效链（均衡器、重采样）",
            "强大的批量音频格式转码器、音频标签（ID3/Vorbis）批量管理与 ABX 盲测工具",
            "开放的组件插件架构，海量社区插件支持歌词、频谱可视化与 DSD 解码",
            "极低内存与 CPU 占用，轻松流畅管理数十万首超大型本地音乐库"
        ],
        "use_cases": "Hi-Fi 无损音乐聆听、大型本地曲库整理、音频批量转码与专业音质测评。",
        "screenshots": [
            "https://www.foobar2000.org/images/screenshots/default-ui.png"
        ],
    },
    "FreeCAD": {
        "name": "FreeCAD",
        "subtitle": "全球最强大的开源参数化 3D CAD 工程建模与 BIM 仿真平台",
        "category": "creative",
        "tags": ["3D CAD", "参数化建模", "BIM", "FEM仿真", "CAM", "开源"],
        "homepage": "https://www.freecad.org/",
        "repo_url": "https://github.com/FreeCAD/FreeCAD",
        "github_repo": "FreeCAD/FreeCAD",
        "update_source": "github_release",
        "exe": "bin\\FreeCAD.exe",
        "license": "LGPL-2.0+",
        "tech_stack": "C++ / Python / OpenCASCADE / Qt / Coin3D",
        "accent": "#ff2e93",
        "summary": "工业级免费开源参数化 3D 实体建模软件，基于 OpenCASCADE 几何内核与模块化工作台架构，覆盖机械设计、2D 工程制图、装配体、FEM 有限元分析、CNC CAM 刀路与建筑 BIM。",
        "description": (
            "FreeCAD 是开源工程设计领域的绝对旗舰。它完全支持基于历史特征树的参数化建模——你可以随时回溯修改任何草图尺寸或约束条件，整个 3D 实体模型、装配关系和 2D 工程图纸都会自动联动重建。\n\n"
            "其高度模块化的工作台（Workbenches）覆盖从产品结构设计（Part Design / Sketcher / Assembly）、建筑信息模型（BIM / IFC，内置 IfcOpenShell）、有限元力学与热学仿真（FEM / CalculiX）、CNC 数控加工路径（CAM）到 2D 工程出图（TechDraw）的全链路；并深度内嵌 Python 脚本引擎与丰富的插件管理器（Addon Manager）。"
        ),
        "features": [
            "基于 OpenCASCADE 专业 B-Rep 实体几何内核，精准支持参数化特征建模与装配约束",
            "全功能模块化工作台：Sketcher、Part Design、Assembly、TechDraw、FEM、CAM 与 BIM",
            "完整工业格式互通：STEP、IGES、OBJ、STL、DXF、SVG、DAE、IFC 等无缝导入导出",
            "内置 Python 控制台与宏录制系统，几乎所有几何操作都可编程自动化定制",
            "繁荣的 Addon Manager 插件生态（SheetMetal 钣金、Fasteners 标准件、KiCad 电子协同等）"
        ],
        "use_cases": "精密机械零件 3D 设计、3D 打印与 CNC 加工制造、有限元结构仿真与建筑 BIM 建模。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/FreeCAD/FreeCAD"
        ],
    },
    "ft2-clone-win64": {
        "name": "Fasttracker II Clone (ft2-clone)",
        "subtitle": "经典 90 年代 DOS 芯片/模块音乐音序器精准复刻版",
        "category": "media",
        "tags": ["Tracker", "Chiptune", "XM/MOD音乐", "音乐创作"],
        "homepage": "https://16-bits.org/ft2.php",
        "repo_url": "https://github.com/8bitbubsy/ft2-clone",
        "github_repo": "8bitbubsy/ft2-clone",
        "update_source": "github_release",
        "exe": "ft2-clone-win64.exe",
        "license": "BSD-3-Clause",
        "tech_stack": "C / SDL2",
        "accent": "#a855f7",
        "summary": "对 1990 年代传奇 DOS 音序器 Fasttracker II 的像素级与音频级高保真开源复刻，支持创作与回放 `.XM`、`.MOD` 等经典 Tracker 模块音乐。",
        "description": (
            "Fasttracker II Clone（ft2-clone）以惊人的精确度将 1994 年诞生的经典 DOS 音乐工作站带回现代 Windows/macOS/Linux 系统。它不仅 1:1 复刻了标志性的复古像素界面、示波器、采样编辑器与 Nibbles 彩蛋小游戏，连音频混音算法、插值特性和包络行为都严格还原了原版。\n\n"
            "本目录中还贴心附带了多首经典 `.XM` / `.MOD` 模块曲目（如 `HONGHU.XM`、`TITANIC.XM`、`FORYOU.XM` 等），打开即可直接聆听与学习经典音轨编排！"
        ),
        "features": [
            "高度精准还原经典 Fasttracker II 的音频混音引擎与全部效果指令",
            "支持加载与编辑 `.XM`、`.MOD`、`.S3M`、`.FT`、`.WAV`、`.XI` 等模块与采样格式",
            "内置波形采样绘制/切片编辑器、实时通道示波器与 MIDI 输入支持",
            "支持高清整数倍缩放、WASAPI 低延迟音频输出与直接导出高质量 WAV",
            "零依赖单文件便携运行，附带多首经典 XM/MOD 示例乐曲"
        ],
        "use_cases": "复古游戏配乐（Chiptune/Demoscene）创作、经典 XM/MOD 音乐欣赏与怀旧音序学习。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/8bitbubsy/ft2-clone"
        ],
    },
    "gridcraft": {
        "name": "GridCraft",
        "subtitle": "纯 Rust 编写的超高速开源现代电子表格软件",
        "category": "office",
        "tags": ["电子表格", "ArtCraft", "Rust", "Excel替代", "AI-MCP"],
        "homepage": "https://getartcraft.com/",
        "repo_url": "https://github.com/storytold/gridcraft",
        "github_repo": "storytold/gridcraft",
        "update_source": "github_release",
        "exe": "gridcraft.exe",
        "license": "Open Source (ArtCraft)",
        "tech_stack": "Rust / GPU Native / WebAssembly / MCP",
        "accent": "#38bdf8",
        "summary": "ArtCraft 开源套件的高性能电子表格成员，采用纯 Rust 净室重构，提供媲美现代 Excel 的公式计算引擎、图表分析与极速渲染，支持 CLI 与 AI MCP 驱动。",
        "description": (
            "GridCraft 旨在提供一款完全本地化、免订阅、启动如飞的现代电子表格工作站。它抛弃了传统办公软件沉重的历史包袱，用纯 Rust 打造核心网格渲染与多核公式计算引擎。\n\n"
            "支持丰富的电子表格函数、单元格样式格式化、数据筛选排序、条件格式与标准表格格式互通，并配备 `gridcraft-cli` 命令行工具和 MCP 接口，让数据管道与 AI 助手能直接读写、分析和自动化生成报表。"
        ),
        "features": [
            "纯 Rust 高性能公式引擎与 GPU 加速虚拟网格滚动，大数据量依然丝滑",
            "熟悉的现代电子表格快捷键、公式栏、多工作表与单元格样式系统",
            "支持常见办公表格格式（XLSX / CSV 等）导入导出与数据透视分析",
            "内置 CLI 与 MCP 协议接口，支持脚本与 AI Agent 自动化处理表格",
            "完全开源、离线隐私安全、免安装跨平台运行"
        ],
        "use_cases": "日常财务与数据整理、大体积 CSV/XLSX 极速预览分析、AI 驱动自动化报表生成。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/storytold/gridcraft"
        ],
    },
    "harmonoid": {
        "name": "Harmonoid",
        "subtitle": "Material You 极美视觉体验的现代本地音乐播放器",
        "category": "media",
        "tags": ["高颜值播放器", "歌词同步", "Material设计", "跨平台"],
        "homepage": "https://harmonoid.com/",
        "repo_url": "https://github.com/harmonoid/harmonoid",
        "github_repo": "harmonoid/harmonoid",
        "update_source": "github_release",
        "exe": "harmonoid.exe",
        "license": "Open Source / Freeware",
        "tech_stack": "Flutter / Dart / libmpv",
        "accent": "#a855f7",
        "summary": "集颜值与实力于一身的现代本地音乐播放器，基于 libmpv 音频内核与 Material Design 动态取色界面，支持毫秒级曲库索引、动态封面氛围光与时间轴歌词同步。",
        "description": (
            "Harmonoid 将流媒体时代的精致设计美学带回本地音乐收藏。它能以极快的速度扫描并按专辑、艺术家、流派、年份与文件夹组织本地曲库，并根据当前播放歌曲的专辑封面实时生成动态渐变主题色。\n\n"
            "底层依托强大的 libmpv 引擎提供出色的音质与格式兼容性，配合平滑的 60/120fps 动画、内嵌与在线同步歌词、Windows 任务栏媒体控制与 Discord 状态联动，让本地听歌成为一种视觉与听觉的双重享受。"
        ),
        "features": [
            "精致的 Material Design 界面与随专辑封面实时演变的动态主题配色",
            "内置高效元数据索引引擎，秒级扫描与检索海量本地音乐标签",
            "基于 libmpv 的高品质音频播放，支持无损 FLAC/WAV/ALAC 及多格式解码",
            "支持内嵌歌词与 LRC 时间轴同步滚动歌词展示",
            "支持系统级媒体键控制、播放列表管理、音调/倍速调节与迷你模式"
        ],
        "use_cases": "追求极高视觉美感的本地音乐欣赏、精致专辑收藏墙浏览与沉浸式歌词播放。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/harmonoid/harmonoid"
        ],
    },
    "iamhex": {
        "name": "ImHex",
        "subtitle": "专为逆向工程师打造的新一代瑞士军刀级十六进制编辑器",
        "category": "dev",
        "tags": ["逆向工程", "十六进制", "反汇编", "二进制分析"],
        "homepage": "https://imhex.werwolv.net/",
        "repo_url": "https://github.com/WerWolv/ImHex",
        "github_repo": "WerWolv/ImHex",
        "update_source": "github_release",
        "exe": "imhex-gui.exe",
        "version_file": "config\\settings.json",
        "version_regex": r'"version"\s*:\s*"([\d.]+)"',
        "license": "GPL-2.0",
        "tech_stack": "C++23 / Dear ImGui / OpenGL",
        "accent": "#10b981",
        "summary": "面向逆向工程、安全研究与底层开发者的现代开源十六进制编辑器，独创类 C 结构的二进制模式解析语言（Pattern Language）、节点式数据处理器与多架构反汇编器。",
        "description": (
            "ImHex 是近年来二进制分析领域最受瞩目的明星工具。它远不止是一个十六进制字节查看器，更是一个完整的交互式二进制逆向分析工作台。\n\n"
            "其标志性的 **Pattern Language** 允许你像写 C 结构体一样定义复杂文件格式（如 ELF、PE、PNG、固件镜像），即时高亮标注每一个字段含义；同时集成 Capstone 多架构反汇编、YARA 规则扫描、文件熵值/字节分布可视化图表、节点式加解密数据流管线以及差异比对工具。"
        ),
        "features": [
            "独创 Pattern Language 二进制结构定义语言，可视化高亮解析任意文件格式",
            "内置多架构反汇编引擎（x86/x64/ARM/ARM64/MIPS/RISC-V 等）",
            "可视化节点数据处理器（Node Data Processor），支持实时解密/解压字节流",
            "支持文件熵值曲线、字节分布直方图、字符串提取、哈希校验与 YARA 规则匹配",
            "基于 Dear ImGui 的极速 GPU 界面，支持超大文件流式加载与插件扩展"
        ],
        "use_cases": "可执行文件与固件逆向分析、自定义二进制协议调试、CTF 夺旗赛与文件损坏修复。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/WerWolv/ImHex"
        ],
    },
    "imagemagick": {
        "name": "ImageMagick",
        "subtitle": "业界最权威的开源命令行图像处理与格式转换套件",
        "category": "creative",
        "tags": ["图像处理", "批量转换", "CLI", "开源"],
        "homepage": "https://imagemagick.org/",
        "repo_url": "https://github.com/ImageMagick/ImageMagick",
        "github_repo": "ImageMagick/ImageMagick",
        "update_source": "github_release",
        "exe": "magick.exe",
        "license": "ImageMagick License (Apache-2.0 compatible)",
        "tech_stack": "C / OpenMP",
        "accent": "#ff2e93",
        "summary": "跨越数十年的开源图像处理基石，支持读写与转换超过 200 种光栅与矢量图像格式，涵盖缩放、裁剪、色彩空间转换、蒙太奇拼图、GIF 合成与科学级图像对比。",
        "description": (
            "ImageMagick 几乎是全球自动化图像流水线的事实标准。通过 `magick`、`mogrify`、`montage`、`compare`、`identify` 等一系列命令行工具，你可以一条指令完成对成千上万张图片的精准批处理。\n\n"
            "它完整支持 PNG、JPEG、WebP、AVIF、HEIC、TIFF、PSD、SVG、PDF、ICO 等两百余种格式，提供丰富的色彩管理（ICC Profile）、卷积滤镜、透视畸变、文字水印排版与图像结构差异检测。"
        ),
        "features": [
            "支持 200+ 种图像格式互转，包括 WebP / AVIF / HEIC / PSD / PDF / SVG / ICO",
            "专业级批量处理：无损裁剪、智能缩放、色彩空间转换、锐化降噪与水印叠加",
            "支持 `montage` 自动拼图、`compare` 像素级差异对比与 `identify` 深度元数据查看",
            "支持 HDRI 高动态范围像素管线与 OpenMP 多核并行加速",
            "零安装便携目录，完美嵌入 Python/PowerShell/Batch 自动化构建脚本"
        ],
        "use_cases": "网站图片批量压缩转 WebP/AVIF、生成多分辨率图标、自动化排版拼图与科研图像处理。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/ImageMagick/ImageMagick"
        ],
    },
    "jwno": {
        "name": "Jwno Tiling Window Manager",
        "subtitle": "基于 Janet Lisp 脚本的高度可定制 Windows 平铺窗口管理器",
        "category": "productivity",
        "tags": ["平铺窗口", "键盘流", "Janet脚本", "开源"],
        "homepage": "https://agent-kilo.github.io/jwno/",
        "repo_url": "https://github.com/agent-kilo/jwno",
        "github_repo": "agent-kilo/jwno",
        "update_source": "github_release",
        "exe": "jwno.exe",
        "license": "MIT",
        "tech_stack": "Janet (Lisp) / C / Win32 API",
        "accent": "#00f0ff",
        "summary": "受 i3wm、Emacs 与 Herbstluftwm 启发的 Windows 10/11 键盘驱动平铺窗口管理器，采用小巧优雅的 Janet Lisp 语言进行全量配置与热重载脚本编程。",
        "description": (
            "Jwno 为习惯 Linux 平铺窗口管理器（如 i3、bspwm、Hyprland）的极客带来了纯正且极具可编程性的 Windows 体验。它能自动将打开的窗口无重叠、无浪费地切割排列在屏幕网格中，让你全程双手不离键盘即可切换焦点、分割容器、调整比例与跨屏搬运窗口。\n\n"
            "与仅提供静态 JSON/YAML 配置的窗口管理器不同，Jwno 内嵌了完整的 Janet 函数式脚本引擎，支持 REPL 实时交互调试、自定义快捷键钩子、动态布局算法以及与 Windows 原生虚拟桌面的无缝协作。"
        ),
        "features": [
            "树状帧（Frame Tree）平铺布局，自由水平/垂直分割与窗口嵌套",
            "内嵌 Janet Lisp 脚本引擎，几乎所有窗口行为与布局规则均可编程扩展",
            "原生兼容 Windows 10/11 虚拟桌面与多显示器独立平铺管理",
            "支持自动忽略弹窗/悬浮规则、一键切换浮动模式与配置热重载",
            "极致轻巧单文件绿色运行，几乎零系统资源开销"
        ],
        "use_cases": "宽屏/多屏高效编程与科研、纯键盘流窗口管理、替代低效的鼠标拖拽排窗。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/agent-kilo/jwno"
        ],
    },
    "L3DiskExplorer": {
        "name": "L3 Disk Explorer",
        "subtitle": "经典复古电脑软盘镜像文件系统浏览器与提取工具",
        "category": "system",
        "tags": ["复古计算", "软盘镜像", "D88/D77", "开源"],
        "homepage": "https://github.com/bml3mk5/L3DiskEx",
        "repo_url": "https://github.com/bml3mk5/L3DiskEx",
        "github_repo": "bml3mk5/L3DiskEx",
        "update_source": "github_release",
        "exe": "l3diskex.exe",
        "license": "GPL-2.0",
        "tech_stack": "C++ / wxWidgets",
        "accent": "#f97316",
        "summary": "由日本开发者 Sasaji 打造的复古计算机软盘镜像专业解析工具，支持直接浏览、导入、导出与修复 PC-88/98、X68000、MSX、FM-7、日立 LEVEL-3 等经典机型软盘镜像。",
        "description": (
            "L3 Disk Explorer（L3DiskEx）是复古计算机保存与模拟器爱好者的珍贵工具。它能够直接打开 `.d88`、`.d77`、`.fdi`、`.hdm`、`.xdf`、`.dsk` 等几十种老式软盘镜像格式，无需启动模拟器即可像资源管理器一样查看镜像内部的文件目录、扇区分配与原始数据。\n\n"
            "全面兼容日立 LEVEL-3/S1 DISK BASIC、富士通 F-BASIC、NEC N88/N66-BASIC、MSX-DOS、MS-DOS、Human68k、OS-9、CP/M、Apple DOS 等大量历史文件系统，还支持扇区级十六进制查看与 BASIC 源码自动反编译转换。"
        ),
        "features": [
            "支持数十种复古软盘镜像格式（D88 / D77 / FDI / HDM / DSK / 2D 等）直接读写",
            "覆盖 20+ 种历史操作系统文件系统（N88-BASIC / MSX-DOS / Human68k / CP/M / Apple DOS 等）",
            "支持拖拽导入导出文件、批量转储、镜像格式互转与新盘格式化",
            "内置原始磁道/扇区级二进制检查器与磁道分布可视化",
            "支持日文字符编码自动转换与加密/压缩 BASIC 程序可读化导出"
        ],
        "use_cases": "复古电脑软件归档整理、PC-98/MSX/X68000 模拟器磁盘制作与历史数据抢救。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/bml3mk5/L3DiskEx"
        ],
    },
    "lightcraft": {
        "name": "LightCraft",
        "subtitle": "纯 Rust 打造的开源无损 RAW 摄影后期与数字暗房",
        "category": "creative",
        "tags": ["RAW摄影", "数字暗房", "ArtCraft", "Rust", "AI-MCP"],
        "homepage": "https://getartcraft.com/",
        "repo_url": "https://github.com/storytold/lightcraft",
        "github_repo": "storytold/lightcraft",
        "update_source": "github_release",
        "exe": "lightcraft.exe",
        "license": "Open Source (ArtCraft)",
        "tech_stack": "Rust / GPU Pipeline / WebAssembly / MCP",
        "accent": "#f59e0b",
        "summary": "ArtCraft 开源创意套件中的无损摄影后期工具（Lightroom 开源替代），纯 Rust 编写，提供 GPU 加速 RAW 解码、图库管理、调色曲线与 AI Agent MCP 控制。",
        "description": (
            "LightCraft 秉承「Your photos. Your pixels. Your machine.」的理念，为摄影师打造完全离线、免云端绑定、零订阅费的现代 RAW 照片管理与无损调色暗房。\n\n"
            "基于纯 Rust 与现代 GPU 着色管线构建，能够丝滑处理高像素 RAW 原始文件，提供曝光、高光阴影、色调曲线、HSL 分区调色、局部蒙版、胶片预设、镜头校正与批量导出；更内置 `lightcraft-cli` 与 MCP 服务，支持通过自然语言让 AI 辅助批量修图与筛选样片。"
        ),
        "features": [
            "非破坏性无损 RAW 显影引擎，全部调色参数实时 GPU 渲染预览",
            "一体化本地摄影图库管理：星级评分、色标筛选、EXIF 元数据与对比视图",
            "专业调色工具组：白平衡、曲线、色彩分级、HSL 混色器、去雾与降噪锐化",
            "原生支持 CLI 批处理与 MCP 协议，可由 AI Agent 端到端驱动修图流程",
            "跨平台原生运行，数据 100% 留在本地硬盘，彻底告别云端订阅焦虑"
        ],
        "use_cases": "相机 RAW 原片后期显影、批量旅拍图库整理筛选、胶片风格调色与 AI 辅助后期。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/storytold/lightcraft"
        ],
    },
    "LKY_OfficeTools.exe": {
        "name": "LKY Office Tools",
        "subtitle": "一键自动化部署与配置正版 Microsoft Office 的开源利器",
        "category": "office",
        "tags": ["Office部署", "一键安装", "开源", "单文件"],
        "homepage": "https://github.com/OdysseusYuan/LKY_OfficeTools",
        "repo_url": "https://github.com/OdysseusYuan/LKY_OfficeTools",
        "github_repo": "OdysseusYuan/LKY_OfficeTools",
        "update_source": "github_release",
        "exe": "LKY_OfficeTools.exe",
        "is_single_file": True,
        "license": "MIT",
        "tech_stack": "C# / .NET",
        "accent": "#38bdf8",
        "summary": "GitHub 高星开源的微软 Office 自动化部署工具，单文件绿色运行，自动从微软官方 CDN 下载并静默配置最新版本 Office 套件，同时自动清理冲突旧版本。",
        "description": (
            "LKY Office Tools 彻底简化了 Windows 平台上安装与维护 Microsoft Office 的繁琐步骤。它直接对接微软官方 ODT（Office Deployment Tool）官方分发渠道，无需到处寻找来路不明的第三方安装包。\n\n"
            "运行后即可全自动检测系统架构、智能卸载冲突残留版本、按需下载官方纯净版 Word/Excel/PowerPoint 等组件并完成优化配置，全程日志清晰透明，代码完全开源可审计。"
        ),
        "features": [
            "全自动对接微软官方服务器下载原版纯净 Office 安装包，安全无捆绑",
            "智能识别系统环境并自动清理历史冲突旧版与残留注册表项",
            "支持命令行静默无人值守模式，适合批量装机与快速重建办公环境",
            "单文件绿色可执行程序，支持自更新与完整的离线数据缓存复用"
        ],
        "use_cases": "新装机快速部署纯净版 Microsoft Office、修复损坏的 Office 安装环境。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/OdysseusYuan/LKY_OfficeTools"
        ],
    },
    "mediaplayer": {
        "name": "MPC-HC (clsid2 增强版)",
        "subtitle": "经典极速轻量的全能硬件解码视频播放器",
        "category": "media",
        "tags": ["视频播放", "硬解", "HDR/4K", "LAV滤镜", "开源"],
        "homepage": "https://github.com/clsid2/mpc-hc",
        "repo_url": "https://github.com/clsid2/mpc-hc",
        "github_repo": "clsid2/mpc-hc",
        "update_source": "github_release",
        "exe": "mpc-hc64.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / DirectShow / LAV Filters / MPC Video Renderer",
        "accent": "#a855f7",
        "summary": "由社区核心开发者 clsid2 持续活跃维护的 Media Player Classic - Home Cinema 现代增强版，内置最新 LAV 解码器与 MPC Video Renderer，轻松通吃 4K HDR、AV1 与杜比视界。",
        "description": (
            "MPC-HC 是 Windows 视频播放器历史上最经典的轻量传奇，而 clsid2 维护的现代分支让它焕发全新生命力。本目录已完整集成 LAVFilters64 解码套件、MPCVR 现代渲染器与着色器（Shaders），开箱即享顶级画质。\n\n"
            "它拥有极致的冷启动速度、现代深色暗黑主题、预览缩略图进度条、在线字幕一键检索、yt-dlp 网络视频流直播以及极低占用的 GPU 硬件加速（DXVA2 / D3D11VA），是 Windows 看片体验最纯粹流畅的选择之一。"
        ),
        "features": [
            "原生内置 LAV Filters 与 MPC Video Renderer，完美硬解 H.265/HEVC、AV1、VP9 与 4K HDR",
            "支持进度条悬停实时画面缩略图预览与自定义着色器（Shaders）画质增强",
            "优雅的现代深色 UI、AB 区间循环、逐帧步进、画面微调与外挂双字幕支持",
            "内置在线字幕自动搜索下载，配合 yt-dlp 可直接流畅播放网络视频链接",
            "零广告、零遥测、毫秒级秒开超大蓝光原盘 MKV/M2TS 文件"
        ],
        "use_cases": "日常本地高清/4K HDR 电影观赏、蓝光原盘流畅播放、视频逐帧审片。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/clsid2/mpc-hc"
        ],
    },
    "Mocreak_Portable": {
        "name": "Mocreak",
        "subtitle": "现代化的 Windows 与 Office 一站式官方部署管理中心",
        "category": "system",
        "tags": ["系统部署", "Office管理", "现代UI", "开源"],
        "homepage": "https://github.com/OdysseusYuan/Mocreak",
        "repo_url": "https://github.com/OdysseusYuan/Mocreak",
        "github_repo": "OdysseusYuan/Mocreak",
        "update_source": "github_release",
        "exe": "Mocreak.exe",
        "license": "Open Source",
        "tech_stack": "C# / .NET / Modern Fluent UI",
        "accent": "#f97316",
        "summary": "由 LKY_OfficeTools 同作者打造的全新一代图形化 Windows & Microsoft Office 官方部署、体验优化与管理套件，采用优雅的现代 Fluent 界面。",
        "description": (
            "Mocreak 是面向普通用户与系统管理员的现代化系统增强与办公套件部署工具。相比命令行风格的前作，Mocreak 提供了直观精美的图形界面与模块化服务架构（Deploy / Experience / Service / Update）。\n\n"
            "它支持可视化自定义勾选需要安装的 Office 版本（2016 / 2019 / 2021 / 2024 / 365）与具体组件（如仅安装 Word/Excel/PPT），并支持自动获取官方原版安装镜像、系统环境体检与精细化维护。"
        ),
        "features": [
            "现代化 Fluent 视觉界面，可视化定制 Microsoft Office 版本、语言与组件",
            "直连微软官方通道下载原版部署文件，杜绝第三方魔改与广告风险",
            "集成模块化部署引擎（MocreakDeploy）与系统体验优化模块（MocreakExperience）",
            "支持绿色便携运行，内置独立运行时环境与版本在线检查"
        ],
        "use_cases": "可视化按需定制安装 Office、系统装机后一站式环境配置与维护。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/OdysseusYuan/Mocreak"
        ],
    },
    "moonlight": {
        "name": "Moonlight PC",
        "subtitle": "超低延迟 4K 120fps 开源游戏与远程桌面串流客户端",
        "category": "gaming",
        "tags": ["游戏串流", "超低延迟", "4K HDR", "开源"],
        "homepage": "https://moonlight-stream.org/",
        "repo_url": "https://github.com/moonlight-stream/moonlight-qt",
        "github_repo": "moonlight-stream/moonlight-qt",
        "update_source": "github_release",
        "exe": "Moonlight.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / Qt / FFmpeg / SDL2",
        "accent": "#f59e0b",
        "summary": "业界公认画质最好、延迟最低的开源串流客户端，与本目录中的 Sunshine 服务端天生一对，支持将高性能主机的 4K 120Hz HDR 游戏与桌面毫秒级串流至任意设备。",
        "description": (
            "Moonlight 实现了 NVIDIA GameStream 开源协议，配合开源主机端 **Sunshine**，可以把你的高性能主力台式机变成随时随地可连的私人云游戏与高帧率远程工作站。\n\n"
            "借助 GPU 硬件编解码（HEVC / AV1 / H.264），在局域网内可实现低至 1-3ms 的惊人延迟、最高 4K 120fps HDR 与 7.1 环绕声画质，几乎与直连显示器无异；同时完美支持多手柄震动透传、键鼠原生捕获与远程唤醒（Wake-on-LAN）。"
        ),
        "features": [
            "支持最高 4K 120fps、10-bit HDR 与 AV1/HEVC 硬件低延迟解码",
            "完美搭配 Sunshine 服务端，兼容 NVIDIA / AMD / Intel 全系显卡主机",
            "原生支持多达 4 只游戏手柄接入、震动反馈、陀螺仪与键鼠无缝控制",
            "支持高达 150Mbps 码率自定义、7.1 声道音频与 Wake-on-LAN 一键远程开机",
            "跨平台生态完善（Windows / macOS / Linux / iOS / Android / Steam Deck）"
        ],
        "use_cases": "卧室笔记本/掌机躺玩主力机 3A 大作、高帧率远程办公与异地低延迟控屏。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/moonlight-stream/moonlight-qt"
        ],
    },
    "musicplayer2": {
        "name": "MusicPlayer2",
        "subtitle": "国人打造的极简高颜值本地音乐播放器，支持任务栏歌词",
        "category": "media",
        "tags": ["本地音乐", "任务栏歌词", "频谱", "开源"],
        "homepage": "https://github.com/zhongyang219/MusicPlayer2",
        "repo_url": "https://github.com/zhongyang219/MusicPlayer2",
        "github_repo": "zhongyang219/MusicPlayer2",
        "update_source": "github_release",
        "exe": "MusicPlayer2.exe",
        "pe_compact_minor": True,
        "license": "GPL-3.0",
        "tech_stack": "C++ / MFC / BASS Audio Library",
        "accent": "#a855f7",
        "summary": "广受好评的国产开源全能本地音乐播放器，集极简美学、全格式无损解码、桌面与任务栏悬浮歌词、自动匹配封面歌词、音频格式转换与精美频谱可视化于一身。",
        "description": (
            "MusicPlayer2 精准切中了中文用户对本地音乐播放器的所有痛点：轻巧纯净、零广告、原生中文体验极佳。\n\n"
            "它基于 BASS 音频引擎，几乎通吃所有常见及无损音频格式；最受赞誉的特色在于**自动联网匹配专辑封面与双语歌词**、高度自定义的**桌面悬浮歌词与 Windows 任务栏内嵌歌词**、动态高斯模糊封面背景、十段均衡器以及内置的音频批量转码与标签编辑功能。"
        ),
        "features": [
            "原生支持桌面悬浮歌词、卡拉OK逐字滚动与任务栏内嵌歌词显示",
            "自动从网易云等源智能匹配高精度封面图片与时间轴歌词（含翻译）",
            "华丽的专辑封面高斯模糊背景、多风格动态音频频谱与迷你悬浮窗模式",
            "内置音频格式转换器（集成 FLAC / LAME / OggEnc 编码器）与标签编辑器",
            "支持 CUE 分轨、文件夹播放模式、媒体库统计与极低内存占用"
        ],
        "use_cases": "日常桌面办公伴奏听歌、带歌词的本地无损曲库管理与音频标签整理。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/zhongyang219/MusicPlayer2"
        ],
    },
    "pcsx2": {
        "name": "PCSX2",
        "subtitle": "全球最强开源 PlayStation 2 模拟器（现代 Qt 架构版）",
        "category": "gaming",
        "tags": ["PS2模拟器", "4K高清重制", "成就系统", "开源"],
        "homepage": "https://pcsx2.net/",
        "repo_url": "https://github.com/PCSX2/pcsx2",
        "github_repo": "PCSX2/pcsx2",
        "update_source": "github_release",
        "exe": "pcsx2-qt.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / Qt6 / Vulkan / Direct3D 12",
        "accent": "#f59e0b",
        "summary": "历经二十余年演进的开源 PlayStation 2 模拟器，已全面升级至现代 Qt 界面与 Vulkan/D3D12 渲染后端，支持 99%+ PS2 游戏以 4K/8K 超分画质、宽屏补丁与高帧率重生。",
        "description": (
            "PCSX2 是游戏保存史上的奇迹之作。新版 `pcsx2-qt` 带来了彻底焕然一新的现代化游戏封面墙界面、全屏大画幅手柄 UI（Big Picture Mode）以及自动按游戏应用最佳兼容补丁的内置数据库。\n\n"
            "通过 Vulkan / Direct3D 12 硬件渲染器，你可以将二十年前的经典 PS2 作品提升至 4K 乃至 8K 内部分辨率、开启各向异性过滤、加载社区高清纹理替换包（Texture Replacement）、开启宽屏与 60fps 补丁，并接入 RetroAchievements 解锁经典游戏奖杯成就！"
        ),
        "features": [
            "惊人的 99%+ PS2 游戏库兼容性，内置数千款游戏专属修复与宽屏补丁",
            "支持 Vulkan / Direct3D 12 / OpenGL 硬件超分渲染（最高 8K）与高清纹理替换",
            "现代化的封面网格管理界面与手柄友好的全屏大画幅模式（Big Picture）",
            "支持即时存档/读档（Save States）、金手指、快进慢放与 RetroAchievements 成就系统",
            "内置自动更新器（updater.exe）与按游戏独立配置保存功能"
        ],
        "use_cases": "以现代 4K 超清画质重温经典 PS2 时代神作、配合 ES-DE 打造终极游戏库。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/PCSX2/pcsx2"
        ],
    },
    "photocraft": {
        "name": "PhotoCraft",
        "subtitle": "纯 Rust 净室重构的开源 Photoshop 级专业图像编辑器",
        "category": "creative",
        "tags": ["图像编辑", "PSD支持", "ArtCraft", "Rust", "AI-MCP"],
        "homepage": "https://getartcraft.com/",
        "repo_url": "https://github.com/storytold/photocraft",
        "github_repo": "storytold/photocraft",
        "update_source": "github_release",
        "exe": "photocraft.exe",
        "license": "Open Source (ArtCraft)",
        "tech_stack": "Rust / GPU Rendering / WebAssembly / MCP",
        "accent": "#ff2e93",
        "summary": "ArtCraft 开源生态的旗舰级光栅图像编辑软件，用纯 Rust 完整重构现代专业修图工作流，支持图层、蒙版、调整图层、混合模式、画笔与真实 PSD 文件无损读写。",
        "description": (
            "PhotoCraft 致力于成为真正能替代 Adobe Photoshop 日常核心工作流的免费开源原生软件。它没有任何云端强制登录、没有后台常驻全家桶，也没有按月扣费的订阅墙。\n\n"
            "采用纯 Rust + GPU 硬件加速管线打造，原生支持完整的多图层合成、图层蒙版、剪贴蒙版、非破坏性调整图层（色阶/曲线/色相饱和度）、图层样式（投影/描边/发光）、矢量形状与文字排版，并可直接打开和导出标准 `.psd` 文件。附带 `photocraft-cli` 与 MCP 接口，完美契合 AI 代理协作。"
        ),
        "features": [
            "完整的专业图层体系：混合模式、不透明度、图层蒙版、调整图层与图层样式",
            "支持真实 Adobe `.psd` 文件读取与导出，无缝衔接现有设计资产",
            "高性能 GPU 画布渲染与响应迅捷的画笔、选区、液化、修补与文字排版工具",
            "内置命令行批处理工具（photocraft-cli）与 AI Agent 可驱动的 MCP 服务器",
            "纯原生轻量便携，完全离线运行，隐私与创作完全归属用户"
        ],
        "use_cases": "平面视觉合成、UI 素材精修、PSD 稿件快速查看编辑与自动化图像加工。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/storytold/photocraft"
        ],
    },
    "putty": {
        "name": "PuTTY",
        "subtitle": "经久不衰的轻量级 SSH / Telnet / 串口终端客户端",
        "category": "network",
        "tags": ["SSH", "串口调试", "远程终端", "单文件"],
        "homepage": "https://www.chiark.greenend.org.uk/~sgtatham/putty/",
        "repo_url": "https://git.tartarus.org/?p=simon/putty.git",
        "update_source": "web_regex",
        "update_url": "https://www.chiark.greenend.org.uk/~sgtatham/putty/latest.html",
        "update_regex": r"latest release\s*\((\d+\.\d+(?:\.\d+)?)\)",
        "exe": "putty.exe",
        "license": "MIT",
        "tech_stack": "C / Win32 API",
        "accent": "#06b6d4",
        "summary": "全球运维工程师与嵌入式开发者最信赖的轻量单文件远程连接神器，原生支持 SSH2、Telnet、Rlogin 以及硬件开发必备的 COM 串口（Serial）终端调试。",
        "description": (
            "PuTTY 是自 1999 年以来最负盛名的自由开源远程终端客户端。尽管现代 Windows 已自带 OpenSSH，PuTTY 凭借其单文件零依赖、极致的稳定性、强大的 SSH 端口转发（动态 SOCKS5/本地/远程隧道）以及无与伦比的 COM 串口调试能力，依然是每一位工程师工具箱中的常青树。\n\n"
            "仅需一个不足 2MB 的独立 `.exe`，即可连接 Linux 服务器、网络交换机路由器（Console 口）与单片机/树莓派调试串口，并支持会话保存、公钥认证与 X11 转发。"
        ),
        "features": [
            "支持 SSH-2、Telnet、Rlogin、Raw Socket 及硬件 COM 串口（Serial）直连",
            "强大的 SSH 隧道与动态端口转发配置，轻松打通内网安全访问通道",
            "单文件极致便携，内嵌完整帮助文档，零外部依赖随拷随用",
            "支持现代加密算法（Ed25519 / ChaCha20 / Post-quantum key exchange）、X11 转发与代理跳转"
        ],
        "use_cases": "Linux 服务器远程运维、嵌入式单片机/路由器串口调试、搭建加密 SSH 端口隧道。",
        "screenshots": [
            "https://www.chiark.greenend.org.uk/~sgtatham/putty/putty-icon.png"
        ],
    },
    "quarto": {
        "name": "Quarto CLI",
        "subtitle": "新一代开源科学计算与技术出版系统（RMarkdown 进化版）",
        "category": "office",
        "tags": ["科学出版", "Markdown", "Jupyter", "论文/幻灯片"],
        "homepage": "https://quarto.org/",
        "repo_url": "https://github.com/quarto-dev/quarto-cli",
        "github_repo": "quarto-dev/quarto-cli",
        "update_source": "github_release",
        "exe": "bin\\quarto.exe",
        "version_cmd": ["bin\\quarto.exe", "--version"],
        "version_regex": r"([\d.]+)",
        "license": "GPL-2.0",
        "tech_stack": "TypeScript (Deno) / Pandoc / Lua",
        "accent": "#38bdf8",
        "summary": "Posit (RStudio) 打造的下一代开源科技文档出版引擎，将动态代码执行（Python / R / Julia / Observable）与 Markdown 无缝融合，一键发布论文 PDF、HTML 网站、技术书籍与 Reveal.js 幻灯片。",
        "description": (
            "Quarto 彻底革新了科研工作者、数据科学家与技术作者的写作与发布方式。你可以在纯文本 `.qmd` 文件或 `.ipynb` Jupyter Notebook 中同时编写叙述文字、LaTeX 公式、Mermaid 图表以及可执行的 Python/R/Julia 代码块。\n\n"
            "运行一条 `quarto render` 命令，它会自动执行代码生成最新数据图表，并基于强大的 Pandoc 引擎精准输出排版精美的学术论文（LaTeX/PDF）、Word 文档、交互式仪表板（Dashboards）、技术博客网站、电子书或动画炫酷的 RevealJS 演示文稿。"
        ),
        "features": [
            "原生支持在文档中动态执行 Python (Jupyter)、R (Knitr)、Julia 与 Observable JS 代码",
            "一份源码多端出版：HTML、PDF (LaTeX/Typst)、Word (.docx)、PPTX、RevealJS 幻灯片、电子书与静态网站",
            "一流的学术排版支持：交叉引用、BibTeX 文献引用、定理环境、数学公式与图表网格",
            "内置交互式数据仪表板（Quarto Dashboards）与实时预览热重载服务器",
            "独立便携打包，内置 Deno 运行时与定制版 Pandoc，不污染系统环境"
        ],
        "use_cases": "可复现科研论文与实验报告撰写、个人技术博客/电子书搭建、数据驱动的精美演示幻灯片。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/quarto-dev/quarto-cli"
        ],
    },
    "RetroArch": {
        "name": "RetroArch",
        "subtitle": "大一统跨平台开源复古游戏模拟器核心前端（Libretro）",
        "category": "gaming",
        "tags": ["全能模拟器", "Libretro", "CRT着色器", "联机对战"],
        "homepage": "https://www.retroarch.com/",
        "repo_url": "https://github.com/libretro/RetroArch",
        "github_repo": "libretro/RetroArch",
        "update_source": "github_release",
        "exe": "retroarch.exe",
        "license": "GPL-3.0",
        "tech_stack": "C / Libretro / Vulkan / Direct3D / OpenGL",
        "accent": "#f59e0b",
        "summary": "全球最著名的开源多功能游戏模拟引擎前端，通过模块化「核心（Cores）」机制在一个统一界面内畅玩 FC/SFC/GBA/NDS/PS1/PSP/N64/街机等数十种经典主机游戏。",
        "description": (
            "RetroArch 是 Libretro API 的官方旗舰实现。它将模拟器的界面、手柄映射、音频同步、着色器滤镜与底层游戏机模拟逻辑彻底解耦——只需按需下载对应的 Core 核心，即可用同一套优雅的手柄 UI 统管几乎所有世代的经典游戏。\n\n"
            "它最令硬核玩家沉迷的杀手锏包括：业界顶级的 **CRT 阴极射线管扫描线着色器（Slang Shaders）**、彻底消除输入延迟的 **Run-Ahead 预测帧技术**、即时倒带（Rewind）、回滚网络联机（Netplay）、实时 AI 画面翻译以及 RetroAchievements 复古成就系统。"
        ),
        "features": [
            "海量可下载 Libretro 模拟核心，一站覆盖任天堂/索尼/世嘉/NEC/街机等 50+ 平台",
            "极其惊艳的多层着色器系统（CRT Royale / Mega Bezel），完美复刻老式彩监质感",
            "独创 Run-Ahead 提前帧运算技术，实现甚至超越真实硬件的极致低输入延迟",
            "支持游戏时光倒流（Rewind）、即时存档、金手指、联机对战与 RetroAchievements 成就",
            "支持手柄即插即用自动配置（Autoconfig），完美作为 ES-DE 后端核心运行"
        ],
        "use_cases": "畅玩全世代经典掌机/主机/街机游戏、体验原汁原味 CRT 复古画面与好友联机。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/libretro/RetroArch"
        ],
    },
    "rufus": {
        "name": "Rufus",
        "subtitle": "全球速度最快、最可靠的开源启动 U 盘制作神器",
        "category": "system",
        "tags": ["启动盘制作", "装机必备", "绕过TPM", "开源"],
        "homepage": "https://rufus.ie/",
        "repo_url": "https://github.com/pbatard/rufus",
        "github_repo": "pbatard/rufus",
        "update_source": "github_release",
        "exe": "rufus-4.9p.exe",
        "license": "GPL-3.0",
        "tech_stack": "C / Native Win32",
        "accent": "#f97316",
        "summary": "装机与系统维护的绝对标配！极致轻量免安装的开源启动盘写入工具，轻松将 Windows/Linux ISO 刻录为 UEFI/BIOS 启动 U 盘，并内置 Windows 11 安装体验定制选项。",
        "description": (
            "Rufus 以其惊人的写入速度（通常比同类工具快 2 倍以上）与极高的引导成功率成为全球装机玩家的首选工具。单文件不足 2MB，启动即用。\n\n"
            "针对 Windows 11 装机痛点，Rufus 贴心提供了官方级定制面板：可一键绕过 TPM 2.0/安全启动/4GB 内存硬件限制、跳过强制联网登录微软账户、自动创建本地离线账户以及禁用数据遥测与 BitLocker 自动加密；同时内置 Fido 脚本可直接下载原版 Windows 镜像。"
        ),
        "features": [
            "极速将 Windows / Ubuntu / Fedora / Arch 等 ISO 写入为可引导 U 盘（GPT/UEFI & MBR/BIOS）",
            "内置 Windows 11 扩展定制：一键去除 TPM/内存检测、跳过微软账号强制联网与隐私收集",
            "支持创建 Windows To Go 移动操作系统与带持久化分区的 Linux Live USB",
            "内置官方镜像下载器（Fido）与 U 盘坏块检测、ISO 哈希校验（MD5/SHA256）",
            "纯绿色单文件，零捆绑零广告，开源安全可信赖"
        ],
        "use_cases": "制作 Windows 10/11 与 Linux 系统安装盘、老旧电脑免限制升级 Win11、制作救援 PE 盘。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/pbatard/rufus"
        ],
    },
    "ScreenToGif.2.43.1.Light.Portable.x64": {
        "name": "ScreenToGif",
        "subtitle": "集屏幕录制与逐帧精剪于一体的开源 GIF/动图制作神器",
        "category": "creative",
        "tags": ["录屏", "GIF制作", "逐帧编辑", "开源"],
        "homepage": "https://www.screentogif.com/",
        "repo_url": "https://github.com/NickeManarin/ScreenToGif",
        "github_repo": "NickeManarin/ScreenToGif",
        "update_source": "github_release",
        "exe": "ScreenToGif.exe",
        "license": "MS-PL",
        "tech_stack": "C# / WPF (.NET)",
        "accent": "#ff2e93",
        "summary": "Windows 平台最好用的免费开源录屏转 GIF 工具！不仅支持区域录屏、摄像头与画板录制，更内置功能堪比专业剪辑软件的逐帧编辑器，支持删帧、加标注、去重压缩与多格式导出。",
        "description": (
            "ScreenToGif 凭借小巧体量与惊人完整的编辑能力，成为程序员写教程、设计师展示交互动效、产品经理提 Bug 演示的不二之选。\n\n"
            "录制完成后直接进入直观的底部时间轴逐帧编辑器：你可以精准删去多余卡顿帧、调整单帧停留毫秒数、添加按键提示/鼠标点击高亮、绘制箭头文字标注、打马赛克遮挡隐私、裁剪画面尺寸，并利用内置编码器或 FFmpeg 导出高画质小体积的 GIF、APNG、WebP 或 MP4 视频。"
        ),
        "features": [
            "提供屏幕区域录制、摄像头录制与手绘白板录制三大采集模式",
            "强大的逐帧时间轴编辑器：删帧、变速、倒放、平滑过渡、裁剪、缩放与旋转",
            "丰富的叠加特效：实时显示按键与鼠标点击波纹、文字标题、箭头图形、水印与马赛克",
            "智能自动移除重复静止帧，大幅压缩 GIF 体积同时保持丝滑流畅",
            "支持导出 GIF、APNG、WebP、MP4、MKV、PSD 及序列帧图片"
        ],
        "use_cases": "技术博客/GitHub README 演示动图制作、软件 Bug 复现录屏、UI 动效分享与教学教程。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/NickeManarin/ScreenToGif"
        ],
    },
    "scripts": {
        "name": "Pixi / Micromamba & 自动化脚本套件",
        "subtitle": "现代环境包管理器、Copyparty 局域网快传与个人 AHK 脚本集合",
        "category": "dev",
        "tags": ["Pixi", "Micromamba", "Copyparty", "AHK脚本"],
        "homepage": "https://pixi.sh/",
        "repo_url": "https://github.com/prefix-dev/pixi",
        "github_repo": "prefix-dev/pixi",
        "update_source": "github_release",
        "exe": "pixi.exe",
        "version_cmd": ["pixi.exe", "--version"],
        "version_regex": r"pixi\s+([\d.]+)",
        "license": "BSD-3-Clause / MIT",
        "tech_stack": "Rust / C++ / Python / AutoHotkey",
        "accent": "#10b981",
        "summary": "集中存放本机核心开发工具链与自研效率脚本，包含 Rust 编写的下一代 Conda/PyPI 包管理器 Pixi、极速 Micromamba、单文件全能文件服务器 Copyparty 以及系列桌面画笔/热键 AHK 脚本。",
        "description": (
            "`scripts` 目录是本机高度个性化的核心自动化枢纽，汇聚了多个重量级便携工具与自定义实用脚本：\n\n"
            "- **Pixi (prefix.dev)**：Rust 驱动的跨平台包与项目环境管理器，统一整合 Conda-forge 与 PyPI 生态，锁定可复现环境（本管理器运行的 Python 环境正由 Pixi 管理！）。\n"
            "- **Micromamba**：极速、零依赖的单文件 C++ Conda 替代品。\n"
            "- **Copyparty (`copyparty-sfx.py`)**：功能炸裂的便携式 WebDAV/HTTP 文件共享与断点续传服务器，支持相册预览、全文搜索与局域网互传。\n"
            "- **自定义 AHK & BAT 脚本集**：包含屏幕画笔 (`deskpen.ahk`)、键位展示 (`drawkeyboard.ahk`)、任务栏隐显控制 (`hide_taskbar.ahk`)、DoubleCmd 路径联动等实用小工具。"
        ),
        "features": [
            "Pixi：极速依赖求解与跨平台锁文件管理，一站搞定 Python/C++/科学计算环境",
            "Micromamba：纯 C++ 单文件 Conda 运行时，毫秒级环境创建与激活",
            "Copyparty：单文件启动全功能局域网网盘，支持拖拽上传、在线影音播放与分享链接",
            "个人定制 AHK 自动化脚本群：屏幕批注画笔、快捷热键、一键 HTTP/Vite 预览服务"
        ],
        "use_cases": "Python/科研多环境隔离管理、局域网跨设备高速文件互传、日常个性化系统自动化。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/prefix-dev/pixi"
        ],
    },
    "solidcraft": {
        "name": "SolidCraft",
        "subtitle": "纯 Rust 构建的新一代开源参数化 3D CAD 实体建模软件",
        "category": "creative",
        "tags": ["3D CAD", "参数化建模", "Rust", "3D打印", "AI-MCP"],
        "homepage": "https://github.com/tangency-labs/solidcraft",
        "repo_url": "https://github.com/tangency-labs/solidcraft",
        "github_repo": "tangency-labs/solidcraft",
        "update_source": "github_release",
        "exe": "solidcraft.exe",
        "license": "Open Source (Tangency Labs)",
        "tech_stack": "Rust / SolidCore B-Rep / WebAssembly / MCP",
        "accent": "#ff2e93",
        "summary": "由 Tangency Labs 使用纯 Rust 打造的现代开源参数化 3D 实体建模软件，拥有草图约束、参数化特征历史时间轴，修改尺寸即可自动重建模型，并内置 AI MCP 接口。",
        "description": (
            "SolidCraft 将 SolidWorks / Fusion 360 级别的参数化特征建模体验带入了自由、高速、纯原生的 Rust 开源世界。底层依托自研几何内核 SolidCore，彻底摆脱传统开源 CAD 晦涩陈旧的交互界面。\n\n"
            "你可以在直观的 2D 约束草图上通过拉伸、旋转、扫掠、倒角、圆角与布尔运算构建精确机械实体，并在底部参数化特征时间轴中随时回溯修改任何尺寸，整个 3D 模型会瞬间联动重建；更支持导出 STEP/STL 用于 3D 打印与 CNC 加工，且支持 AI Agent 通过 MCP 自动建模。"
        ),
        "features": [
            "真正的参数化特征历史时间轴，回溯调整任意参数自动驱动实体拓扑重建",
            "交互式 2D 几何约束草图绘制与拉伸、旋转、倒角、布尔运算等 3D 实体建模工具",
            "纯 Rust 高性能几何内核与流畅 3D 视口渲染，支持桌面原生与浏览器 WebAssembly",
            "内置 `solidcraft-cli` 与 MCP 服务器，支持 AI 代理直接生成和修改 3D CAD 模型",
            "支持工业标准 CAD 格式导入导出，完美衔接 3D 打印切片与机械制造"
        ],
        "use_cases": "3D 打印结构件设计、机械零件参数化建模、工程原型验证与 AI 辅助 3D CAD 生成。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/tangency-labs/solidcraft"
        ],
    },
    "solvespace": {
        "name": "SolveSpace",
        "subtitle": "极致精悍的单文件开源参数化 2D/3D CAD 与机构运动求解器",
        "category": "creative",
        "tags": ["参数化CAD", "机构仿真", "单文件", "开源"],
        "homepage": "https://solvespace.com/",
        "repo_url": "https://github.com/solvespace/solvespace",
        "github_repo": "solvespace/solvespace",
        "update_source": "github_release",
        "exe": "solvespace.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / OpenGL / Numerical Constraint Solver",
        "accent": "#ff2e93",
        "summary": "令人惊叹的轻量级开源参数化 2D/3D CAD 软件，单个文件不到 10MB 却内置强大的数学约束求解器，擅长精密零件建模、多零件装配以及平面/空间连杆机构动态运动学仿真。",
        "description": (
            "SolveSpace 是工程软件中「小而美」的终极典范。没有动辄数 GB 的庞大安装包，仅凭一个独立的 `solvespace.exe`，它就提供了严谨的 NURBS 实体建模、数学级几何约束求解器与装配体运动模拟。\n\n"
            "无论是设计 3D 打印外壳、用激光切割机加工的 2D 零件，还是在电脑上拖拽验证四连杆/齿轮/机械臂的真实运动轨迹与死点位置，SolveSpace 都能以极快的速度和数学级的严谨度给出结果。"
        ),
        "features": [
            "极其强大的数值几何约束求解器，支持距离、角度、相切、对称、等长与平行约束",
            "支持 3D 实体拉伸、旋转、螺旋扫描与精确 NURBS 布尔运算",
            "支持多零件装配（Assembly）与交互式拖拽机构运动学仿真分析",
            "可直接导出 3D 打印 STL/OBJ、工业 STEP、激光切割 DXF/SVG 及 PDF 工程图",
            "超轻量单文件绿色运行，学习曲线平缓，启动几乎零等待"
        ],
        "use_cases": "机械连杆机构运动学仿真、快速 3D 打印结构建模、激光切割 2D 精密图纸绘制。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/solvespace/solvespace"
        ],
    },
    "speedcrunch": {
        "name": "SpeedCrunch",
        "subtitle": "键盘流科学家与工程师挚爱的高精度开源科学计算器",
        "category": "productivity",
        "tags": ["科学计算器", "50位精度", "单位换算", "键盘流"],
        "homepage": "https://heldercorreia.bitbucket.io/speedcrunch/",
        "repo_url": "https://bitbucket.org/heldercorreia/speedcrunch",
        "update_source": "none",
        "exe": "speedcrunch.exe",
        "license": "GPL-2.0",
        "tech_stack": "C++ / Qt",
        "accent": "#00f0ff",
        "summary": "专为键盘高效输入打造的开源高精度桌面科学计算器，支持高达 50 位十进制精度、实时随输随算、自定义变量与函数、复数运算、进制转换及完整物理化学公式库。",
        "description": (
            "如果你受够了 Windows 自带计算器需要频繁用鼠标点按按钮的低效体验，SpeedCrunch 会让你一试难忘。它采用类似终端/REPL 的表达式输入界面，输入公式的同时即时显示结果，完整记录可回溯的计算历史。\n\n"
            "内置超过 80 个数学与统计函数、150+ 个科学常量（物理/天文/化学）、完备的单位自动换算系统（如直接输入 `100 km/h in m/s`）、自定义函数定义以及二进制/十六进制位运算，堪称工程师与程序员的桌面数学利器。"
        ),
        "features": [
            "高达 50 位有效数字的超高精度浮点运算，支持复数、矩阵向量与三角/微积分函数",
            "实时表达式随输随算、语法高亮、括号自动匹配与智能函数名自动补全",
            "支持定义任意变量与自定义多参数函数，计算历史自动持久化保存",
            "内置完整的物理常数表、公式速查手册与自然语言风格物理单位换算",
            "无缝切换二/八/十/十六进制显示与按位逻辑运算，深受程序员喜爱"
        ],
        "use_cases": "日常快速数学计算、工程物理单位换算、编程进制/位运算调试与财务公式核算。",
        "screenshots": [
            "https://heldercorreia.bitbucket.io/speedcrunch/assets/images/screenshot-linux-1.png"
        ],
    },
    "sunshine": {
        "name": "Sunshine",
        "subtitle": "开源自托管超低延迟游戏与桌面串流主机服务端",
        "category": "gaming",
        "tags": ["串流服务端", "云游戏", "NVENC/AMF", "Web控制台"],
        "homepage": "https://app.lizardbyte.dev/Sunshine/",
        "repo_url": "https://github.com/LizardByte/Sunshine",
        "github_repo": "LizardByte/Sunshine",
        "update_source": "github_release",
        "exe": "sunshine.exe",
        "license": "GPL-3.0",
        "tech_stack": "C++ / NVENC / AMF / QuickSync / Web UI",
        "accent": "#f59e0b",
        "summary": "LizardByte 出品的开源串流主机服务端（NVIDIA GameStream 的完美现代继任者），支持全系 NVIDIA/AMD/Intel 显卡硬件编码，提供优雅的 Web 管理后台，与 Moonlight 客户端珠联璧合。",
        "description": (
            "Sunshine 将本机瞬间变成一台私人超低延迟云游戏与高性能远程图形工作站服务器。它彻底打破了过去仅限 NVIDIA 显卡的限制，完美支持 NVENC、AMD AMF、Intel QuickSync 以及软件编码。\n\n"
            "运行后通过本地 Web 控制台即可便捷完成设备配对、应用快捷启动配置、自动切换虚拟分辨率/刷新率、虚拟手柄驱动（ViGEmBus）管理与 HDR 色彩管线微调，搭配任意终端上的 Moonlight 即可随时随地丝滑畅玩。"
        ),
        "features": [
            "全面支持 NVIDIA NVENC、AMD AMF、Intel QSV 硬件加速编码（H.264 / HEVC / AV1）",
            "内置现代化 Web 管理界面，一站式配置配对 PIN 码、应用列表与编码参数",
            "支持 4K 120fps HDR 高动态范围串流、虚拟手柄模拟（ViGEmBus）与多显示器选择",
            "支持自定义串流前后自动化钩子命令（如自动切换分辨率与静音主机）",
            "完全开源免费、跨平台支持、无账号绑定与云端中转限速"
        ],
        "use_cases": "将主力台式机串流到手机/平板/掌机/笔记本玩 3A 游戏、搭建高帧率私人远程桌面。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/LizardByte/Sunshine"
        ],
    },
    "tldraw": {
        "name": "tldraw office",
        "subtitle": "极简流畅的本地无限画布白板与架构草图工具",
        "category": "creative",
        "tags": ["无限画布", "白板草图", "本地文件", "架构图"],
        "homepage": "https://www.tldraw.com/",
        "repo_url": "https://github.com/tldraw/tldraw-office-nightly",
        "github_repo": "tldraw/tldraw-office-nightly",
        "update_source": "github_release",
        "exe": "tldraw office.exe",
        "license": "tldraw License",
        "tech_stack": "TypeScript / React / Electron",
        "accent": "#ff2e93",
        "summary": "风靡开发者与设计师圈的 tldraw 官方桌面本地版，提供丝滑流畅的无限缩放画布、手绘质感几何图形、智能连线箭头、本地 `.tldr` 文件存储与多画板协作体验。",
        "description": (
            "tldraw office 将备受喜爱的在线白板 tldraw 封装为原生桌面应用，核心亮点是**完全支持直接打开、编辑与保存本地 `.tldr` 文件**，无需联网上传云端即可畅享世界顶级的白板绘图手感。\n\n"
            "它拥有近乎直觉的极简工具栏：随手一画即可生成美观的手绘或规整几何图形、磁吸智能流程图箭头、便签卡片、代码框与图片嵌入，特别适合头脑风暴、软件系统架构图绘制、教学讲解演示与视觉化笔记。"
        ),
        "features": [
            "无边界平滑缩放与平移的无限画布，大画板依旧保持极致流畅",
            "直接读写本地 `.tldr` 白板文件，离线隐私可控、方便 Git 版本管理",
            "智能磁吸连线箭头、丰富手绘/矢量风格切换、便签、框架与自由涂鸦笔",
            "支持拖入图片/SVG、一键导出高清透明 PNG/SVG 与多页面画板管理",
            "支持深色/浅色模式与丰富的键盘快捷键，思考与绘图形影不离"
        ],
        "use_cases": "快速绘制系统架构图/流程图、技术方案头脑风暴、屏幕讲解白板与视觉笔记。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/tldraw/tldraw-office-nightly"
        ],
    },
    "VCamSample": {
        "name": "VCamSample (Win11 虚拟摄像头)",
        "subtitle": "基于 Windows 11 原生 Media Foundation API 的轻量虚拟摄像头示例",
        "category": "dev",
        "tags": ["虚拟摄像头", "Win11 API", "MediaFoundation", "C++开源"],
        "homepage": "https://github.com/smourier/VCamSample",
        "repo_url": "https://github.com/smourier/VCamSample",
        "github_repo": "smourier/VCamSample",
        "update_source": "github_release",
        "exe": "VCamSample.exe",
        "license": "MIT",
        "tech_stack": "C++ / Win32 / Media Foundation / Direct2D",
        "accent": "#10b981",
        "summary": "由资深微软 MVP Simon Mourier 开发的 Windows 11 原生虚拟摄像头实现，利用 `MFCreateVirtualCamera` API 免内核驱动创建用户态虚拟摄像头设备。",
        "description": (
            "在 Windows 11 中，微软引入了全新的用户态虚拟摄像头 API（`MFCreateVirtualCamera`），开发者不再需要编写高风险且昂贵签名的内核驱动程序即可注册系统级摄像头。\n\n"
            "VCamSample 是这一新技术的标杆级开源参考实现。它利用 Direct2D / Direct3D11 生成实时渲染画面（含时间戳等动态图形）并推送至 Media Foundation 管线，可在 Zoom、Teams、OBS、浏览器 WebRTC 等任意应用中作为真实摄像头调用，非常适合视频采集开发测试与虚拟摄像头二次开发。"
        ),
        "features": [
            "纯用户态实现（User-mode），基于 Windows 11 原生 `MFCreateVirtualCamera` API",
            "无需安装内核驱动即可在系统设备管理器与各类视频会议软件中识别为标准摄像头",
            "使用 Direct2D / Media Foundation 实时生成流畅测试视频流，低 CPU 占用",
            "极佳的开源工程范例，适合视频算法测试、无物理摄像头调试与二次开发"
        ],
        "use_cases": "音视频软件无摄像头环境测试、WebRTC/会议软件调试、学习 Win11 虚拟摄像头开发。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/smourier/VCamSample"
        ],
    },
    "vectorcraft": {
        "name": "VectorCraft",
        "subtitle": "纯 Rust 打造的现代开源专业矢量插画与图形设计软件",
        "category": "creative",
        "tags": ["矢量绘图", "SVG", "ArtCraft", "Rust", "AI-MCP"],
        "homepage": "https://getartcraft.com/",
        "repo_url": "https://github.com/storytold/vectorcraft",
        "github_repo": "storytold/vectorcraft",
        "update_source": "github_release",
        "exe": "vectorcraft.exe",
        "license": "Open Source (ArtCraft)",
        "tech_stack": "Rust / GPU Vector Engine / WebAssembly / MCP",
        "accent": "#ff2e93",
        "summary": "ArtCraft 开源套件的矢量图形主力（Adobe Illustrator 开源替代），纯 Rust 原生构建，提供贝塞尔钢笔路径、布尔运算、渐变网格、精美排版与 SVG 深度兼容，支持 AI MCP 协作。",
        "description": (
            "VectorCraft 专为图标设计师、品牌视觉创作者与插画师打造，用纯 Rust 和现代 GPU 矢量光栅化引擎带来如丝般顺滑的无损缩放与复杂路径编辑体验。\n\n"
            "支持专业级钢笔贝塞尔曲线编辑、路径查找器（并集/差集/交集/排除）、多重描边与渐变填充、画板（Artboards）、符号组件与标准 SVG/PDF 导出；同时配备 `vectorcraft-cli` 与 MCP 服务器，让 AI 助手能够直接创建和精细调整矢量图形节点。"
        ),
        "features": [
            "纯 Rust + GPU 高速矢量渲染，无限放大依然锐利清晰、零卡顿",
            "完整的贝塞尔钢笔工具、节点手柄控制、路径布尔运算与形状生成器",
            "支持多画板（Artboards）、线性/径向渐变、矢量文字转曲与精准对齐参考线",
            "深度兼容标准 SVG 读写与高清多倍图导出，内置 CLI 与 AI MCP 接口",
            "免费开源、完全本地离线运行、跨平台零订阅"
        ],
        "use_cases": "Logo 与品牌 VI 设计、应用图标/UI 矢量素材绘制、技术插图排版与 SVG 编辑。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/storytold/vectorcraft"
        ],
    },
    "vlc": {
        "name": "VLC Media Player",
        "subtitle": "全球下载超 50 亿次的开源全格式多媒体播放之王",
        "category": "media",
        "tags": ["全能播放", "流媒体", "转码推流", "开源传奇"],
        "homepage": "https://www.videolan.org/vlc/",
        "repo_url": "https://code.videolan.org/videolan/vlc",
        "update_source": "web_regex",
        "update_url": "https://www.videolan.org/vlc/",
        "update_regex": r"vlc-(\d+\.\d+\.\d+(?:\.\d+)?)-win64\.exe",
        "exe": "vlc.exe",
        "license": "GPL-2.0+",
        "tech_stack": "C / C++ / Qt / libVLC",
        "accent": "#a855f7",
        "summary": "VideoLAN 开源基金会的传奇作品，内置几乎全宇宙所有音视频解码器，无论是损坏残缺的本地视频、DVD/蓝光光盘、RTSP 监控流还是 IPTV 直播源都能稳如泰山地直接播放。",
        "description": (
            "VLC 是数字时代最值得信赖的多媒体瑞士军刀，以标志性的交通锥图标享誉全球。它完全不依赖系统外置解码包，开箱即可流畅播放 MPEG、DivX、H.264/H.265、AV1、VP9、WebM、WMV、FLAC、MKV 以及各种冷门历史格式。\n\n"
            "除了本地影音播放，VLC 还是强大的网络流媒体工具：支持 RTSP/RTMP/HLS/HTTP/UDP 串流拉流与推流、视频格式转换、屏幕录制、字幕时间轴微调、均衡器音效调节以及损坏 AVI/MP4 文件的即时索引修复。"
        ),
        "features": [
            "自包含全套音视频解码器，真正做到「扔进去什么都能播」",
            "支持网络串流（RTSP / HLS / IPTV / SMB 局域网共享）、播客与光盘直读",
            "内置多媒体转码器、桌面录屏、流媒体推流与视频滤镜/色彩/旋转调节",
            "支持播放残缺未下载完的视频文件，并具备强大的字幕同步微调能力",
            "100% 开源非营利，彻底无广告、无间谍软件、无用户追踪"
        ],
        "use_cases": "疑难/冷门音视频文件应急播放、RTSP/IPTV 网络流调试、快速视频转码与局域网串流。",
        "screenshots": [
            "https://images.videolan.org/vlc/screenshots/3.0.0/vlc-3.0-windows-10.jpg"
        ],
    },
    "Win11Debloat-2026.10.30": {
        "name": "Win11Debloat",
        "subtitle": "GitHub 爆火的开源 Windows 10/11 深度精简与隐私净化脚本",
        "category": "system",
        "tags": ["系统精简", "隐私保护", "去广告", "PowerShell"],
        "homepage": "https://github.com/Raphire/Win11Debloat",
        "repo_url": "https://github.com/Raphire/Win11Debloat",
        "github_repo": "Raphire/Win11Debloat",
        "update_source": "github_release",
        "exe": "Run.bat",
        "license": "MIT",
        "tech_stack": "PowerShell / Registry",
        "accent": "#f97316",
        "summary": "透明安全、广受好评的开源 PowerShell 工具，一键卸载 Windows 10/11 预装臃肿软件（Bloatware）、彻底关闭系统遥测广告与 Copilot/Recall 干扰，并还原高效交互细节。",
        "description": (
            "Win11Debloat 是装完新系统后最省心的「开荒净化神器」。所有操作均由清晰可读的 PowerShell 脚本与标准注册表文件（Regfiles）透明执行，绝不破坏系统核心更新与稳定性，且附带完整的撤销恢复能力。\n\n"
            "它提供交互式菜单与一键默认推荐模式：可批量清除系统自带广告应用、禁用开始菜单推荐/锁屏提示/Bing 搜索联网、关闭遥测诊断与广告 ID、恢复经典右键完整菜单、显示文件扩展名与隐藏文件，让 Windows 回归纯净流畅的本质。"
        ),
        "features": [
            "安全精准卸载系统预装的数十款臃肿 UWP 应用（支持自定义精细勾选）",
            "全面禁用 Windows 遥测追踪、活动历史、开始菜单广告推荐与锁屏提示",
            "支持一键禁用或隐藏 Copilot、Recall、小组件、任务栏搜索框与聊天图标",
            "实用系统体验增强：恢复经典 Win10 右键菜单、对齐任务栏、显示文件后缀名",
            "纯开源透明脚本，提供对应的逆向恢复注册表（Revert），安全无后顾之忧"
        ],
        "use_cases": "新装 Windows 11/10 后一键去广告精简、企业/个人电脑隐私加固与界面效率调优。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/Raphire/Win11Debloat"
        ],
    },
    "WinBin2Iso_Portable": {
        "name": "WinBin2Iso",
        "subtitle": "小巧极速的 BIN/CUE 光盘镜像转标准 ISO 工具",
        "category": "system",
        "tags": ["镜像转换", "BIN转ISO", "超轻量", "单文件"],
        "homepage": "https://www.softwareok.com/?seite=Freeware/WinBin2Iso",
        "repo_url": "https://www.softwareok.com/?seite=Freeware/WinBin2Iso",
        "update_source": "web_regex",
        "update_url": "https://www.softwareok.com/?seite=Freeware/WinBin2Iso",
        "update_regex": r"WinBin2Iso\s+(\d+\.\d+(?:\.\d+)?)",
        "exe": "WinBin2Iso_p.exe",
        "license": "Freeware (SoftwareOK)",
        "tech_stack": "C++ / Native Win32",
        "accent": "#f97316",
        "summary": "由德国老牌轻量软件工作室 SoftwareOK 打造的超迷你工具（仅约 100KB），专注于将老旧光盘备份或复古游戏常用的 `.BIN` 镜像无损极速转换为通用标准 `.ISO` 格式。",
        "description": (
            "在处理早期软件安装包、PS1/PS2 复古游戏光盘镜像或历史资料光盘时，经常会遇到 Windows 无法直接双击挂载的 `.BIN` 格式镜像。WinBin2Iso 正是为此而生的极致专注工具。\n\n"
            "它体积不到几百 KB、秒开即用、完整支持超过 2GB 的超大镜像文件转换，同时支持命令行参数批处理与多国语言（含简体中文），转换完成后即可直接由 Windows 资源管理器或虚拟机原生态挂载。"
        ),
        "features": [
            "极致小巧绿色单文件，零依赖瞬间启动",
            "无损高速将 `.BIN` 光盘镜像转换为通用标准 `.ISO` 格式",
            "完美突破早期 2GB 限制，稳定支持超大型 DVD/游戏镜像转换",
            "界面简洁直观，支持简体中文，同时支持命令行批处理自动化调用"
        ],
        "use_cases": "转换老式软件/复古游戏 BIN 镜像为 ISO、方便 Windows 原生挂载与虚拟机加载。",
        "screenshots": [
            "https://www.softwareok.com/img/WinBin2Iso.png"
        ],
    },
    "WinMerge": {
        "name": "WinMerge",
        "subtitle": "Windows 平台最经典的开源文件、文件夹与图像差异比对合并利器",
        "category": "dev",
        "tags": ["代码比对", "三方合并", "目录同步", "开源"],
        "homepage": "https://winmerge.org/",
        "repo_url": "https://github.com/WinMerge/winmerge",
        "github_repo": "WinMerge/winmerge",
        "update_source": "github_release",
        "exe": "WinMergeU.exe",
        "license": "GPL-2.0",
        "tech_stack": "C++ / MFC / Win32",
        "accent": "#10b981",
        "summary": "久负盛名的 Windows 开源可视差异对比与合并工具，不仅支持两方与三方源码文本比对、整目录树递归同步，还内置图像像素对比、表格（CSV/Excel）对比与二进制十六进制对比。",
        "description": (
            "WinMerge 是程序员、文档编辑与系统管理员不可或缺的比对神器。它用清晰直观的色彩高亮展示任意两个或三个文件之间的增删改差异，支持行内字符级精准定位、一键左右合并与生成标准 Patch 补丁文件。\n\n"
            "新版 WinMerge 早已超越纯文本范畴：支持递归对比海量文件夹并高亮差异、支持直接比对两张图片的像素变化、对比 CSV/TSV 数据表、对比二进制文件（集成 Frhed），并可与 Git、SVN 及 Double Commander 无缝集成为默认 diff/merge 工具。"
        ),
        "features": [
            "支持双文件及三方（3-way）可视化文本/代码差异对比与交互式合并",
            "强大的目录树递归比对功能，支持按内容/大小/修改时间过滤并一键同步",
            "全能多模态对比：内置图片像素差异对比、表格数据对比、压缩包对比与二进制对比",
            "支持语法高亮、正则行忽略过滤器、生成 HTML 对比报告与标准 Diff 补丁",
            "可一键注册右键菜单并与 Git / Double Commander 深度联动"
        ],
        "use_cases": "Git 代码冲突合并、配置文件版本差异审计、备份文件夹增量同步与图片改动核验。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/WinMerge/winmerge"
        ],
    },
    "wordcraft": {
        "name": "WordCraft",
        "subtitle": "纯 Rust 构建的开源现代文档排版与文字处理器",
        "category": "office",
        "tags": ["文字处理", "DOCX", "ArtCraft", "Rust", "AI-MCP"],
        "homepage": "https://getartcraft.com/",
        "repo_url": "https://github.com/storytold/wordcraft",
        "github_repo": "storytold/wordcraft",
        "update_source": "github_release",
        "exe": "wordcraft.exe",
        "license": "Open Source (ArtCraft)",
        "tech_stack": "Rust / GPU Layout Engine / WebAssembly / MCP",
        "accent": "#38bdf8",
        "summary": "ArtCraft 开源套件的文字处理成员（Microsoft Word 开源替代），纯 Rust 编写，提供熟悉的 Ribbon 工具栏、样式排版、表格、修订批注、目录引用及 `.docx` 原生读写，支持 AI MCP 协作。",
        "description": (
            "WordCraft 用现代系统级工程重塑了日常文字写作与文档排版工具。它抛弃了传统办公软件动辄数 GB 的体积与漫长启动等待，使用纯 Rust 编写高速文字排版引擎，带来即时响应的流畅写作手感。\n\n"
            "支持直观的 Ribbon 功能区、段落与标题样式体系、复杂表格编辑、修订追踪（Track Changes）、参考文献引用、邮件合并以及真实 `.docx` 文件格式读写；更附带 `wordcraft-cli` 与 MCP 服务器，让 AI 助手能够直接起草、润色和排版结构化文档。"
        ),
        "features": [
            "纯 Rust 高性能排版渲染引擎，超长图文混排文档翻页编辑依旧丝滑",
            "熟悉直觉的现代文字处理界面：Ribbon 工具栏、样式集、页眉页脚与表格排版",
            "支持修订追踪（Track Changes）、批注审阅、目录自动生成与邮件合并",
            "原生兼容标准 `.docx` 文档读写，并内置 CLI 与 AI Agent MCP 协作通道",
            "完全开源、本地离线运行、零云端强制同步与零订阅费用"
        ],
        "use_cases": "日常报告与长文写作、`.docx` 文档轻量极速审阅、AI 辅助文档撰写与排版。",
        "screenshots": [
            "https://opengraph.githubassets.com/1/storytold/wordcraft"
        ],
    },
}
