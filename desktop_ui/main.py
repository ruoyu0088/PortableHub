"""PortableHub Native Desktop Edition Entry Point (imgui-bundle + imgui-kit).

Usage:
    python desktop_ui/main.py
    python desktop_ui/main.py --theme cyber_obsidian --lang zh
    python desktop_ui/main.py --theme light --lang en
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

# Ensure PortableHub root is on sys.path regardless of CWD
_ROOT = str(Path(__file__).resolve().parent.parent)
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from desktop_ui import run_desktop_app


def main() -> None:
    parser = argparse.ArgumentParser(description="PortableHub Native Desktop Edition (imgui-bundle + imgui-kit)")
    parser.add_argument("--theme", default=None, help="Initial theme name (e.g. cyber_obsidian, dark, light, nord)")
    parser.add_argument("--lang", default=None, choices=["zh", "en", "ja"], help="Initial UI language (zh / en / ja)")
    args = parser.parse_args()
    run_desktop_app(theme=args.theme, lang=args.lang)


if __name__ == "__main__":
    main()
