"""
Configuration manager for the HTTP API project.
"""
import copy
from pathlib import Path

import yaml


def _deep_merge(target: dict, updates: dict) -> dict:
    for key, value in updates.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_merge(target[key], value)
        else:
            target[key] = value
    return target


class Config:
    def __init__(self):
        self._data = {}
        self._path: Path | None = None

    @staticmethod
    def default_path() -> Path:
        return Path(__file__).resolve().parent.parent / "config" / "config.yaml"

    @staticmethod
    def _make_overrides(**kwargs) -> dict:
        updates: dict = {}
        mapping = {
            "request_timeout_seconds": ("api", "request_timeout_seconds"),
            "retry_times": ("api", "retry_times"),
            "retry_interval_seconds": ("api", "retry_interval_seconds"),
            "workers": ("execution", "workers"),
            "dist_mode": ("execution", "dist_mode"),
            "serial_marker": ("execution", "serial_marker"),
            "default_kernel_version": ("env_defaults", "create_kernel_version"),
        }

        for option_name, path in mapping.items():
            value = kwargs.get(option_name)
            if value is None:
                continue
            cursor = updates
            for key in path[:-1]:
                cursor = cursor.setdefault(key, {})
            cursor[path[-1]] = value
        return updates

    def load(self, path: str | None = None, overrides: dict | None = None):
        config_path = Path(path).resolve() if path else self.default_path()
        with open(config_path, encoding="utf-8") as f:
            self._data = yaml.safe_load(f) or {}
        if overrides:
            _deep_merge(self._data, copy.deepcopy(overrides))
        self._path = config_path

    def get(self, *keys, default=None):
        value = self._data
        for key in keys:
            if not isinstance(value, dict):
                return default
            value = value.get(key, default)
        return value

    @property
    def path(self) -> Path:
        if self._path is None:
            self.load()
        return self._path

    @property
    def base_url(self) -> str:
        return self.get("api", "base_url", default="")

    @property
    def timeout(self) -> int:
        return self.get("api", "request_timeout_seconds", default=30)

    @property
    def retry_times(self) -> int:
        return self.get("api", "retry_times", default=5)

    @property
    def retry_interval_seconds(self) -> int:
        return self.get("api", "retry_interval_seconds", default=2)

    @property
    def rate_limit_code(self) -> int:
        return self.get("api", "rate_limit_code", default=400010)

    @property
    def x_http_key(self) -> str:
        return self.get("api", "x_http_key", default="")

    @property
    def member_api_token(self) -> str:
        return self.get("member_api", "token", default="")

    @property
    def member_api_id(self) -> str:
        return self.get("member_api", "id", default="")

    @property
    def local_api_base(self) -> str:
        return self.get("local_api", "base_url", default="")

    @property
    def local_api_key(self) -> str:
        return self.get("local_api", "api_key", default="")


config = Config()
