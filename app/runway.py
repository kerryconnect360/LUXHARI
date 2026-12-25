"""Bundled, responsive LUXHARI runway assets.

The default runway video ships with the application in two optimised sizes.
No external provider is contacted and no original 4K asset is requested by visitors.
"""
from __future__ import annotations

from flask import url_for


def runway_urls(_app=None) -> list[dict[str, str]]:
    """Return the built-in runway clip with device-specific video sources."""
    version = "20261225-2"
    return [{
        "mobile": url_for("static", filename="runway/luxhari-runway-mobile-v1.mp4", v=version),
        "desktop": url_for("static", filename="runway/luxhari-runway-desktop-v1.mp4", v=version),
        "poster": url_for("static", filename="runway/luxhari-runway-poster-v1.webp", v=version),
    }]
