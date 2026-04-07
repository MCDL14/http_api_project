"""
HTTP client wrapper for the HTTP API project.
"""
import json
import time

import allure
import requests

from .config import config


class HttpClient:
    """HTTP client with config-driven timeout and retry settings."""

    def __init__(self):
        self.session = requests.Session()
        self.base_url: str = config.base_url
        self.timeout: int = config.timeout
        self.retry_times: int = config.retry_times
        self.retry_interval_seconds: int = config.retry_interval_seconds
        self.rate_limit_code: int = config.rate_limit_code
        self.retryable_codes: set[int] = {self.rate_limit_code, 300130}
        if config.x_http_key:
            self.session.headers["X-HTTP-KEY"] = config.x_http_key

    def get(self, path: str, **kwargs) -> requests.Response:
        return self._request("GET", path, **kwargs)

    def post(self, path: str, **kwargs) -> requests.Response:
        return self._request("POST", path, **kwargs)

    def put(self, path: str, **kwargs) -> requests.Response:
        return self._request("PUT", path, **kwargs)

    def patch(self, path: str, **kwargs) -> requests.Response:
        return self._request("PATCH", path, **kwargs)

    def delete(self, path: str, **kwargs) -> requests.Response:
        return self._request("DELETE", path, **kwargs)

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        if path.startswith("http://") or path.startswith("https://"):
            url = path
        else:
            url = self.base_url.rstrip("/") + "/" + path.lstrip("/")

        kwargs.setdefault("timeout", self.timeout)

        with allure.step(f"{method} {path}"):
            self._attach_request(method, url, kwargs)
            resp = None
            last_error = None
            for attempt in range(max(self.retry_times, 1)):
                try:
                    resp = self.session.request(method, url, **kwargs)
                    last_error = None
                except requests.RequestException as exc:
                    last_error = exc
                    if attempt >= max(self.retry_times, 1) - 1:
                        self._attach_transport_error(exc)
                        raise
                    time.sleep(self.retry_interval_seconds * (attempt + 1))
                    continue
                if not self._should_retry(resp, attempt):
                    break
                time.sleep(self.retry_interval_seconds * (attempt + 1))
            if resp is not None:
                self._attach_response(resp)
            elif last_error is not None:
                self._attach_transport_error(last_error)
                raise last_error

        return resp

    def _should_retry(self, resp: requests.Response, attempt: int) -> bool:
        if attempt >= max(self.retry_times, 1) - 1:
            return False

        try:
            return resp.json().get("code") in self.retryable_codes
        except Exception:
            return False

    @staticmethod
    def _attach_request(method, url, kwargs):
        content = json.dumps(
            {
                "method": method,
                "url": url,
                "params": kwargs.get("params"),
                "body": kwargs.get("json") or kwargs.get("data"),
            },
            ensure_ascii=False,
            indent=2,
        )
        allure.attach(content, name="Request", attachment_type=allure.attachment_type.JSON)

    @staticmethod
    def _attach_response(resp: requests.Response):
        try:
            body = resp.json()
            text = json.dumps(body, ensure_ascii=False, indent=2)
            atype = allure.attachment_type.JSON
        except Exception:
            text = resp.text
            atype = allure.attachment_type.TEXT

        allure.attach(
            f"Status: {resp.status_code}\n\n{text}",
            name="Response",
            attachment_type=atype,
        )

    @staticmethod
    def _attach_transport_error(exc: Exception):
        allure.attach(
            f"{type(exc).__name__}: {exc}",
            name="TransportError",
            attachment_type=allure.attachment_type.TEXT,
        )
