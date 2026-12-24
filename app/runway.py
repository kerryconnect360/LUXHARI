"""Built-in LUXHARI runway film cache.

The first visit starts a background download from Pexels' free-download endpoint.
Files are stored in the app upload directory and then served locally, so the hero
continues to work without asking the owner to download or upload a video manually.
"""
from __future__ import annotations

import os
import threading
from urllib.request import Request, urlopen

# Pexels marks both clips as free to use. Portrait clips suit the standing oval.
RUNWAY_CLIPS = (
    ("luxhari-runway-african-01.mp4", "https://www.pexels.com/download/video/9511837/"),
    ("luxhari-runway-african-02.mp4", "https://www.pexels.com/download/video/9511845/"),
)
MAX_VIDEO_BYTES = 85 * 1024 * 1024
_download_lock = threading.Lock()
_download_started = False


def _is_valid_mp4(path: str) -> bool:
    try:
        if os.path.getsize(path) < 500_000:
            return False
        with open(path, "rb") as stream:
            head = stream.read(32)
        return b"ftyp" in head[:16]
    except OSError:
        return False


def _download_one(folder: str, filename: str, source: str) -> None:
    destination = os.path.join(folder, filename)
    if _is_valid_mp4(destination):
        return
    temporary = destination + ".part"
    try:
        request = Request(source, headers={
            "User-Agent": "Mozilla/5.0 (compatible; LUXHARI-Runway/1.0)",
            "Referer": "https://www.pexels.com/",
            "Accept": "video/mp4,application/octet-stream,*/*",
        })
        total = 0
        with urlopen(request, timeout=35) as response, open(temporary, "wb") as output:
            content_type = (response.headers.get("Content-Type") or "").lower()
            first = response.read(32)
            if b"ftyp" not in first[:16] and not content_type.startswith("video/"):
                raise ValueError("The stock-video provider did not return an MP4 stream")
            output.write(first)
            total += len(first)
            while True:
                chunk = response.read(1024 * 512)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_VIDEO_BYTES:
                    raise ValueError("Runway video exceeded the cache size limit")
                output.write(chunk)
        if not _is_valid_mp4(temporary):
            raise ValueError("Downloaded runway file failed MP4 validation")
        os.replace(temporary, destination)
    except Exception:
        try:
            if os.path.exists(temporary):
                os.remove(temporary)
        except OSError:
            pass


def _download_all(folder: str) -> None:
    global _download_started
    os.makedirs(folder, exist_ok=True)
    try:
        for filename, source in RUNWAY_CLIPS:
            _download_one(folder, filename, source)
    finally:
        # If the provider was temporarily unavailable, allow a later page request
        # to retry rather than leaving the hero permanently dependent on the CDN.
        with _download_lock:
            _download_started = all(
                _is_valid_mp4(os.path.join(folder, filename))
                for filename, _ in RUNWAY_CLIPS
            )


def runway_urls(app) -> list[str]:
    """Return cached local clips when ready, otherwise provider URLs as fallback.

    Start the cache in the background so a slow third-party download never delays
    the storefront's first paint. On a later request the locally cached files win.
    """
    global _download_started
    if hasattr(app, "_get_current_object"):
        app = app._get_current_object()
    folder = app.config["UPLOAD_FOLDER"]
    os.makedirs(folder, exist_ok=True)
    local_urls = []
    fallback_urls = []
    for filename, source in RUNWAY_CLIPS:
        path = os.path.join(folder, filename)
        if _is_valid_mp4(path):
            local_urls.append("/media/" + filename)
        else:
            fallback_urls.append(source)
    if fallback_urls:
        with _download_lock:
            if not _download_started:
                _download_started = True
                threading.Thread(target=_download_all, args=(folder,), daemon=True, name="luxhari-runway-cache").start()
    return local_urls + fallback_urls
