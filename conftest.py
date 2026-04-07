"""
Global pytest fixtures and CLI options.
"""
import _pytest.tmpdir as pytest_tmpdir
import pytest

from core import HttpClient, config


_ORIGINAL_CLEANUP_DEAD_SYMLINKS = pytest_tmpdir.cleanup_dead_symlinks


def _safe_cleanup_dead_symlinks(root):
    try:
        _ORIGINAL_CLEANUP_DEAD_SYMLINKS(root)
    except PermissionError:
        # Windows + xdist may leave basetemp in a non-enumerable state at session finish.
        return


pytest_tmpdir.cleanup_dead_symlinks = _safe_cleanup_dead_symlinks


def pytest_addoption(parser):
    parser.addoption("--config", action="store", default=None, help="Configuration file path")
    parser.addoption("--workers", action="store", type=int, default=None, help="Parallel worker count")
    parser.addoption("--dist-mode", action="store", default=None, help="xdist distribution mode")
    parser.addoption("--serial-marker", action="store", default=None, help="Marker used for serial tests")
    parser.addoption("--default-kernel-version", action="store", default=None, help="Default kernel version used for successful env creation cases")
    parser.addoption("--request-timeout-seconds", action="store", type=int, default=None, help="HTTP request timeout")
    parser.addoption("--retry-times", action="store", type=int, default=None, help="Retry count for rate limiting")
    parser.addoption("--retry-interval-seconds", action="store", type=int, default=None, help="Retry interval in seconds")


@pytest.fixture(scope="session", autouse=True)
def load_config(request):
    overrides = config._make_overrides(
        request_timeout_seconds=request.config.getoption("--request-timeout-seconds"),
        retry_times=request.config.getoption("--retry-times"),
        retry_interval_seconds=request.config.getoption("--retry-interval-seconds"),
        workers=request.config.getoption("--workers"),
        dist_mode=request.config.getoption("--dist-mode"),
        serial_marker=request.config.getoption("--serial-marker"),
        default_kernel_version=request.config.getoption("--default-kernel-version"),
    )
    config.load(request.config.getoption("--config"), overrides=overrides)
    yield


@pytest.fixture(scope="function")
def client(load_config) -> HttpClient:
    return HttpClient()
