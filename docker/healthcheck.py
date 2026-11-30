"""Docker healthcheck for both roles of the image (see docker/entrypoint.sh).

web:     GET /api/health/ with a Host header Django accepts. The request
         always goes straight to the local server: proxy settings from the
         environment (HTTP_PROXY and friends, common on university and
         corporate servers) would otherwise send it to the proxy and mark a
         healthy app unhealthy.
cleanup: no web server and no network; healthy while the cleanup loop keeps
         finishing runs, which it records by touching a heartbeat file.
"""

import os
import sys
import time
import urllib.request
from pathlib import Path

RUN_DIR = Path(os.environ.get("PDFNUM_RUN_DIR", "/run/pdfnum"))
# A run may take a while (many expired files); allow this much beyond the interval.
CLEANUP_GRACE_SECONDS = 600


def role() -> str:
    try:
        return (RUN_DIR / "role").read_text().strip()
    except OSError:
        return "web"


def cleanup_healthy() -> bool:
    interval = int(os.environ.get("PDFNUM_CLEANUP_INTERVAL", "300"))
    try:
        age = time.time() - (RUN_DIR / "cleanup-heartbeat").stat().st_mtime
    except OSError:
        return False
    return age <= interval + CLEANUP_GRACE_SECONDS


def web_healthy() -> bool:
    host = os.environ.get("PDFNUM_ALLOWED_HOSTS", "localhost").split(",")[0].strip()
    request = urllib.request.Request(
        "http://127.0.0.1:8000/api/health/", headers={"Host": host or "localhost"}
    )
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with direct.open(request, timeout=4) as response:
            return response.status == 200
    except OSError:
        return False


if __name__ == "__main__":
    healthy = cleanup_healthy() if role() == "cleanup" else web_healthy()
    sys.exit(0 if healthy else 1)
