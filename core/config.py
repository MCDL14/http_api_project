"""
配置管理 - 从 config/config.yaml 加载项目配置
"""
import os
import yaml

_CONFIG_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config", "config.yaml")


class Config:
    def __init__(self):
        self._data = {}

    def load(self, path: str = None):
        path = path or _CONFIG_PATH
        with open(path, encoding="utf-8") as f:
            self._data = yaml.safe_load(f) or {}

    def get(self, key: str, default=None):
        return self._data.get(key, default)

    @property
    def base_url(self) -> str:
        return self._data.get("base_url", "")

    @property
    def timeout(self) -> int:
        return self._data.get("timeout", 30)

    @property
    def x_http_key(self) -> str:
        return self._data.get("x_http_key", "")

    @property
    def member_api_token(self) -> str:
        return self._data.get("member_api_token", "")

    @property
    def member_api_id(self) -> str:
        return self._data.get("member_api_id", "")

    @property
    def local_api_base(self) -> str:
        return self._data.get("local_api_base", "")

    @property
    def local_api_key(self) -> str:
        return self._data.get("local_api_key", "")


config = Config()
