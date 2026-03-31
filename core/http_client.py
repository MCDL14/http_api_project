"""
HTTP 客户端封装 - 基于 requests.Session，集成鉴权、Allure 附件
"""
import json
import time
import allure
import requests
from .config import config


class HttpClient:
    """封装后的 HTTP 客户端，自动注入 X-HTTP-KEY，记录请求/响应到 Allure。"""

    def __init__(self):
        self.session = requests.Session()
        self.base_url: str = config.base_url
        self.timeout: int = config.timeout
        if config.x_http_key:
            self.session.headers["X-HTTP-KEY"] = config.x_http_key

    # ── 公共请求方法 ──────────────────────────────────────────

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

    # ── 内部核心逻辑 ──────────────────────────────────────────

    def _request(self, method: str, path: str, **kwargs) -> requests.Response:
        # 如果 path 是完整 URL（用于成员 API），直接使用
        if path.startswith("http://") or path.startswith("https://"):
            url = path
        else:
            url = self.base_url.rstrip("/") + "/" + path.lstrip("/")

        kwargs.setdefault("timeout", self.timeout)

        with allure.step(f"{method} {path}"):
            self._attach_request(method, url, kwargs)
            # 遇到限流 (code=400010) 自动重试，最多 3 次，间隔 2s
            for attempt in range(3):
                resp = self.session.request(method, url, **kwargs)
                try:
                    if resp.json().get("code") == 400010 and attempt < 2:
                        time.sleep(2)
                        continue
                except Exception:
                    pass
                break
            self._attach_response(resp)

        return resp

    # ── Allure 附件 ───────────────────────────────────────────

    @staticmethod
    def _attach_request(method, url, kwargs):
        content = json.dumps(
            {
                "method": method,
                "url": url,
                "params": kwargs.get("params"),
                "body": kwargs.get("json") or kwargs.get("data"),
            },
            ensure_ascii=False, indent=2,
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
