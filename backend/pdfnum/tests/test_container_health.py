"""The Docker healthcheck (docker/healthcheck.py) for both container roles.

The web container is healthy when /api/health/ answers. The cleanup container
has no web server (and no network); it is healthy while its loop keeps
finishing cleanup runs, which the entrypoint records in a heartbeat file.
"""

import os
import runpy
import time
from pathlib import Path

import pytest

HEALTHCHECK = Path(__file__).resolve().parents[3] / "docker" / "healthcheck.py"


@pytest.fixture
def run_healthcheck(monkeypatch):
    """Runs the script as Docker does and returns its exit code."""

    def run(run_dir: Path, interval: int = 60) -> int:
        monkeypatch.setenv("PDFNUM_RUN_DIR", str(run_dir))
        monkeypatch.setenv("PDFNUM_CLEANUP_INTERVAL", str(interval))
        with pytest.raises(SystemExit) as exited:
            runpy.run_path(str(HEALTHCHECK), run_name="__main__")
        return exited.value.code

    return run


def cleanup_container(tmp_path: Path, heartbeat_age: float | None) -> Path:
    (tmp_path / "role").write_text("cleanup\n")
    if heartbeat_age is not None:
        heartbeat = tmp_path / "cleanup-heartbeat"
        heartbeat.touch()
        then = time.time() - heartbeat_age
        os.utime(heartbeat, (then, then))
    return tmp_path


def test_cleanup_container_with_a_recent_run_is_healthy(tmp_path, run_healthcheck):
    run_dir = cleanup_container(tmp_path, heartbeat_age=30)

    assert run_healthcheck(run_dir, interval=60) == 0


def test_cleanup_container_whose_runs_stopped_succeeding_is_unhealthy(tmp_path, run_healthcheck):
    # One interval plus 10 minutes of grace for a long run.
    run_dir = cleanup_container(tmp_path, heartbeat_age=60 + 600 + 30)

    assert run_healthcheck(run_dir, interval=60) == 1


def test_cleanup_container_that_never_ran_is_unhealthy(tmp_path, run_healthcheck):
    run_dir = cleanup_container(tmp_path, heartbeat_age=None)

    assert run_healthcheck(run_dir) == 1


def test_grace_follows_the_configured_interval(tmp_path, run_healthcheck):
    run_dir = cleanup_container(tmp_path, heartbeat_age=3600)

    assert run_healthcheck(run_dir, interval=3600) == 0
