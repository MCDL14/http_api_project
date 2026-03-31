"""
全局 pytest fixtures
"""
import pytest
from core import HttpClient, config


def pytest_addoption(parser):
    parser.addoption("--config", action="store", default=None, help="配置文件路径")


@pytest.fixture(scope="session", autouse=True)
def load_config(request):
    cfg_path = request.config.getoption("--config")
    config.load(cfg_path)
    yield


@pytest.fixture(scope="function")
def client(load_config) -> HttpClient:
    return HttpClient()
