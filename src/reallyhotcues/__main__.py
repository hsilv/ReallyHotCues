"""Entry point: `uv run reallyhotcues` opens the window."""

import logging
import sys
from pathlib import Path

import webview

from reallyhotcues.ui.bridge import Bridge

WEB = Path(__file__).parent / "ui" / "web"


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    webview.create_window(
        "ReallyHotCues",
        str(WEB / "index.html"),
        js_api=Bridge(),
        width=1280,
        height=860,
        min_size=(900, 600),
        background_color="#0B0E1A",
    )
    # Linux: Qt WebEngine ships as a wheel; GTK would need system packages
    webview.start(gui="qt" if sys.platform.startswith("linux") else None)


if __name__ == "__main__":
    main()
