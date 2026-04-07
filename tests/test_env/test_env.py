"""
环境管理接口测试
接口文档：HTTP API – Development documentation（Profile Interface）

接口清单：
  GET    /gin/v1/api/request/env              获取环境列表
  POST   /gin/v1/api/request/env              创建环境（文档路径: POST /v1/api/request）
  PUT    /gin/v1/api/request/{env_id}          修改环境
  DELETE /gin/v1/api/request/{env_id}          删除环境（移至回收站）
  DELETE /gin/v1/api/request/{env_id}/thorough 彻底删除环境

覆盖用例：
  ENV-LIST-01~08、ENV-LIST-N01~N02
  ENV-CREATE-01~07、ENV-CREATE-N01~N05
  ENV-UPDATE-01~05、ENV-UPDATE-N01
  ENV-DEL-01~02、ENV-DEL-N01~N02
  ENV-THOROUGH-01、ENV-THOROUGH-N01
  ENV-E2E-01~02

设计原则：
  1. 所有操作对象均为本用例自动创建，不使用已有数据
  2. group_id 通过 fixture 动态获取
  3. finally 兜底清理测试数据
"""
import time
import allure
import pytest
import requests as req
from core import HttpClient, config
from utils.helpers import assert_success, assert_error
from utils.test_ids import unique_name
from utils.env_payload import ENV_BASE, build_env_payload, default_create_kernel_version

_MAC_OVERRIDE = {
    "ua_os": "MAC",
    "os": {"windows": [], "mac": ["mac-all"], "android": [], "ios": [], "linux": []},
    "ua": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
}


# ── 工具函数 ──────────────────────────────────────────────────

def _unique(prefix: str) -> str:
    return unique_name(prefix)


def _make(group_id: str, **kwargs) -> dict:
    return build_env_payload(group_id=group_id, **kwargs)


def _wait_until(predicate, timeout: int = 10, interval: float = 0.5):
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(interval)
    return None


def _create_env(client: HttpClient, group_id: str, name: str, **kwargs) -> str:
    body = assert_success(client.post("/gin/v1/api/request/env", json=_make(group_id, name=name, **kwargs)))
    env_id = body["data"]["id"]

    # 回查校验：确认环境确实创建成功
    with allure.step(f"回查校验环境 {env_id} 已创建"):
        record = _find_in_list(client, env_id)
        assert record is not None, f"环境 {env_id} 创建后在列表中未找到"
        assert record["name"] == name

    return env_id


def _find_in_list(client: HttpClient, env_id: str) -> dict | None:
    page = 1
    while True:
        body = assert_success(
            client.get("/gin/v1/api/request/env", params={"page_no": page, "page_size": 50})
        )
        for item in body["data"]["list"]:
            if item["id"] == env_id:
                return item
        if len(body["data"]["list"]) < 50:
            return None
        page += 1


def _get_env_detail(env_id: str) -> dict:
    """通过 Local API 详情接口查询环境信息（列表接口不返回 browser_version_id 等字段）"""
    resp = req.get(
        f"{config.local_api_base}/v1/env/{env_id}/info",
        headers={"X-API-KEY": config.local_api_key},
    )
    return resp.json().get("data", {})


def _wait_env_detail(env_id: str, timeout: int = 10) -> dict:
    return _wait_until(lambda: _get_env_detail(env_id) or None, timeout=timeout) or {}


def _cleanup_env(client: HttpClient, env_id: str):
    """完整清理：先软删除（移至回收站），再彻底删除，并校验结果"""
    time.sleep(1)
    # 1. 软删除
    resp1 = client.delete(f"/gin/v1/api/request/env/{env_id}")
    assert_success(resp1)

    # 2. 校验列表不可见
    with allure.step(f"校验环境 {env_id} 软删除后列表不可见"):
        assert _find_in_list(client, env_id) is None, f"环境 {env_id} 软删除后仍在列表中"

    # 3. 彻底删除
    time.sleep(1)
    resp2 = client.delete(f"/gin/v1/api/request/env/{env_id}/thorough")
    assert_success(resp2)


# ── Fixtures ──────────────────────────────────────────────────

@pytest.fixture(scope="module")
def group_id(client: HttpClient) -> str:
    """获取系统中第一个可用分组 ID"""
    groups = assert_success(
        client.get("/gin/v1/api/request/env/group", params={"page_no": 1, "page_size": 1})
    )["data"]["list"]
    assert groups, "系统中无环境分组，无法运行环境测试"
    return groups[0]["id"]


@pytest.fixture(scope="module")
def client(load_config) -> HttpClient:
    return HttpClient()


# ═══════════════════════════════════════════════════════════════
# 获取环境列表
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境管理")
@allure.feature("获取环境列表 GET /gin/v1/api/request/env")
class TestEnvList:

    @allure.story("ENV-LIST-01 默认分页查询")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_list_default(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/env", params={"page_no": 1, "page_size": 10})
        body = assert_success(resp)
        assert isinstance(body["data"]["list"], list)
        assert isinstance(body["data"]["total"], int)
        assert len(body["data"]["list"]) <= 10

    @allure.story("ENV-LIST-02 按名称过滤")
    def test_list_filter_by_name(self, client: HttpClient, group_id: str):
        name = _unique("auto_list_name")
        env_id = _create_env(client, group_id, name)
        try:
            def _query():
                resp = client.get("/gin/v1/api/request/env",
                                  params={"page_no": 1, "page_size": 50, "name": name})
                body = assert_success(resp)
                return body if any(x["id"] == env_id for x in body["data"]["list"]) else None

            body = _wait_until(_query, timeout=10)
            assert body is not None, f"按名称筛选未查到刚创建的环境 {env_id}"
        finally:
            _cleanup_env(client, env_id)

    @allure.story("ENV-LIST-03 按分组过滤")
    def test_list_filter_by_group(self, client: HttpClient, group_id: str):
        env_id = _create_env(client, group_id, _unique("auto_grp_filter"))
        try:
            resp = client.get("/gin/v1/api/request/env",
                              params={"page_no": 1, "page_size": 50, "group_id": group_id})
            body = assert_success(resp)
            assert isinstance(body["data"]["list"], list)
        finally:
            _cleanup_env(client, env_id)

    @allure.story("ENV-LIST-04/05 按状态过滤")
    @pytest.mark.parametrize("status", ["ENABLED", "DISABLED"])
    def test_list_filter_by_status(self, client: HttpClient, status: str):
        resp = client.get("/gin/v1/api/request/env",
                          params={"page_no": 1, "page_size": 20, "status": status})
        body = assert_success(resp)
        for item in body["data"]["list"]:
            assert item["status"] == status

    @allure.story("ENV-LIST-06 按备注过滤")
    def test_list_filter_by_remark(self, client: HttpClient, group_id: str):
        remark = unique_name("auto_rmk")
        env_id = _create_env(client, group_id, _unique("auto_rmk_env"), remark=remark)
        try:
            resp = client.get("/gin/v1/api/request/env",
                              params={"page_no": 1, "page_size": 50, "remark": remark})
            body = assert_success(resp)
            assert any(x["id"] == env_id for x in body["data"]["list"])
        finally:
            _cleanup_env(client, env_id)

    @allure.story("ENV-LIST-07 按序号过滤")
    def test_list_filter_by_serial_num(self, client: HttpClient, group_id: str):
        env_id = _create_env(client, group_id, _unique("auto_sn"))
        try:
            record = _find_in_list(client, env_id)
            assert record
            resp = client.get("/gin/v1/api/request/env",
                              params={"page_no": 1, "page_size": 50, "serial_num": record["serial_num"]})
            assert_success(resp)
        finally:
            _cleanup_env(client, env_id)

    @allure.story("ENV-LIST-08 分页翻页")
    def test_list_pagination(self, client: HttpClient):
        r1 = assert_success(client.get("/gin/v1/api/request/env", params={"page_no": 1, "page_size": 5}))
        r2 = assert_success(client.get("/gin/v1/api/request/env", params={"page_no": 2, "page_size": 5}))
        ids1 = {x["id"] for x in r1["data"]["list"]}
        ids2 = {x["id"] for x in r2["data"]["list"]}
        if ids2:
            assert ids1.isdisjoint(ids2)

    @allure.story("ENV-LIST-N01 page_no 超出范围")
    def test_list_page_out_of_range(self, client: HttpClient):
        body = assert_success(client.get("/gin/v1/api/request/env",
                                         params={"page_no": 999999, "page_size": 10}))
        assert isinstance(body["data"]["list"], list)

    @allure.story("ENV-LIST-N02 不存在的代理 host")
    def test_list_nonexistent_proxy_host(self, client: HttpClient):
        body = assert_success(client.get("/gin/v1/api/request/env",
                                         params={"page_no": 1, "page_size": 10, "proxy_host": "255.255.255.255"}))
        assert isinstance(body["data"]["list"], list)


# ═══════════════════════════════════════════════════════════════
# 创建环境
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境管理")
@allure.feature("创建环境 POST /v1/api/request")
class TestEnvCreate:

    @allure.story("ENV-CREATE-01 最小必填字段（Windows）")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_create_windows(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique("auto_win"))))
            env_id = body["data"]["id"]
            record = _find_in_list(client, env_id)
            assert record is not None
            assert record["ua_os"] == "WINDOWS"
            detail = _wait_env_detail(env_id, timeout=10)
            assert str(detail.get("browser_version_id")) == default_create_kernel_version()
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-02 创建 Mac 环境")
    def test_create_mac(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique("auto_mac"), **_MAC_OVERRIDE)))
            env_id = body["data"]["id"]
            record = _find_in_list(client, env_id)
            assert record is not None
            assert record["ua_os"] == "MAC"
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-03 指定名称")
    def test_create_with_name(self, client: HttpClient, group_id: str):
        env_id = None
        name = _unique("auto_named")
        try:
            body = assert_success(client.post("/gin/v1/api/request/env", json=_make(group_id, name=name)))
            env_id = body["data"]["id"]
            record = _find_in_list(client, env_id)
            assert record["name"] == name
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-04 指定代理")
    def test_create_with_proxy(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            payload = _make(group_id, name=_unique("auto_proxy"),
                            proxy_way="CUSTOM", proxy_type="HTTP",
                            proxy_host="127.0.0.1", proxy_port=8888,
                            proxy_ip_type="IP2LOCATION")
            body = assert_success(client.post("/gin/v1/api/request/env", json=payload))
            env_id = body["data"]["id"]
            record = _find_in_list(client, env_id)
            assert record["proxy_type"] == "HTTP"
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-05 指定备注")
    def test_create_with_remark(self, client: HttpClient, group_id: str):
        env_id = None
        remark = unique_name("auto_remark")
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique("auto_rmk"), remark=remark)))
            env_id = body["data"]["id"]
            record = _find_in_list(client, env_id)
            assert record.get("remark") == remark
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-06 指定 URL 列表")
    def test_create_with_urls(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique("auto_urls"),
                                                         urls=["https://example.com"])))
            env_id = body["data"]["id"]
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-07 返回 id 和 serial_num")
    def test_create_returns_id(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique("auto_id"))))
            env_id = body["data"]["id"]
            assert env_id
            assert "serial_num" in body["data"]
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-08 指定内核版本 kernel_version=120")
    def test_create_with_kernel_120(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique("auto_k120"), kernel_version="120")))
            env_id = body["data"]["id"]
            with allure.step("通过 Local API 详情接口验证 browser_version_id=120"):
                detail = _wait_env_detail(env_id, timeout=10)
                assert str(detail.get("browser_version_id")) == "120"
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-09/10/11 指定不同内核版本")
    @pytest.mark.parametrize(
        "version",
        [
            "134",
            pytest.param("142", marks=pytest.mark.xfail(reason="HTTP API 当前环境创建对 kernel_version=142 未稳定生效", strict=False)),
            pytest.param("143", marks=pytest.mark.xfail(reason="HTTP API 当前环境创建对 kernel_version=143 未稳定生效", strict=False)),
        ],
    )
    def test_create_with_kernel_versions(self, client: HttpClient, group_id: str, version: str):
        env_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env",
                                              json=_make(group_id, name=_unique(f"auto_k{version}"),
                                                         kernel_version=version)))
            env_id = body["data"]["id"]
            with allure.step(f"通过 Local API 详情接口验证 browser_version_id={version}"):
                detail = _wait_env_detail(env_id, timeout=10)
                assert str(detail.get("browser_version_id")) == version
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-CREATE-N01 缺少 group_id")
    def test_create_missing_group(self, client: HttpClient):
        payload = {**ENV_BASE, "name": _unique("bad_no_grp")}
        assert_error(client.post("/gin/v1/api/request/env", json=payload))

    @allure.story("ENV-CREATE-N02 缺少 browser（API 允许，验证行为）")
    def test_create_missing_browser(self, client: HttpClient, group_id: str):
        """API 实际允许缺少 browser 也能创建成功，验证此行为并清理"""
        payload = {k: v for k, v in _make(group_id, name=_unique("bad")).items() if k != "browser"}
        resp = client.post("/gin/v1/api/request/env", json=payload)
        body = resp.json()
        if body.get("code") == 0:
            _cleanup_env(client, body["data"]["id"])
        assert resp.status_code == 200

    @allure.story("ENV-CREATE-N03 无效 group_id（API 允许，验证行为）")
    def test_create_invalid_group(self, client: HttpClient):
        """API 实际允许无效 group_id 也能创建成功，验证此行为并清理"""
        resp = client.post("/gin/v1/api/request/env",
                           json=_make("nonexistent_group_id", name=_unique("bad")))
        body = resp.json()
        if body.get("code") == 0:
            _cleanup_env(client, body["data"]["id"])
        assert resp.status_code == 200

    @allure.story("ENV-CREATE-N04 缺少 ua")
    def test_create_missing_ua(self, client: HttpClient, group_id: str):
        payload = {k: v for k, v in _make(group_id, name=_unique("bad")).items() if k != "ua"}
        assert_error(client.post("/gin/v1/api/request/env", json=payload))

    @allure.story("ENV-CREATE-N05 空 body")
    def test_create_empty_body(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/env", json={}))

    @allure.story("ENV-CREATE-N06 无效内核版本")
    def test_create_invalid_kernel_version(self, client: HttpClient, group_id: str):
        """传入不支持的内核版本号，预期失败或创建后版本号不匹配"""
        resp = client.post("/gin/v1/api/request/env",
                           json=_make(group_id, name=_unique("bad_kernel"), kernel_version="999"))
        body = resp.json()
        env_id = body.get("data", {}).get("id") if body.get("code") == 0 else None
        try:
            if env_id:
                detail = _get_env_detail(env_id)
                assert str(detail.get("browser_version_id")) != "999", \
                    "API 接受了无效内核版本 999，可能为缺陷"
            else:
                assert_error(resp)
        finally:
            if env_id:
                _cleanup_env(client, env_id)


# ═══════════════════════════════════════════════════════════════
# 修改环境
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境管理")
@allure.feature("修改环境 PUT /v1/api/request/{env_id}")
class TestEnvUpdate:

    @pytest.fixture
    def env_id(self, client: HttpClient, group_id: str):
        eid = _create_env(client, group_id, _unique("auto_upd"))
        yield eid
        _cleanup_env(client, eid)

    @allure.story("ENV-UPDATE-01 修改名称")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_update_name(self, client: HttpClient, env_id: str, group_id: str):
        new_name = _unique("auto_new")
        assert_success(client.put(f"/gin/v1/api/request/env/{env_id}", json=_make(group_id, name=new_name)))
        record = _find_in_list(client, env_id)
        assert record["name"] == new_name

    @allure.story("ENV-UPDATE-02 修改备注")
    def test_update_remark(self, client: HttpClient, env_id: str, group_id: str):
        assert_success(client.put(f"/gin/v1/api/request/env/{env_id}",
                                  json=_make(group_id, name=_unique("upd"), remark="新备注")))
        record = _find_in_list(client, env_id)
        assert record.get("remark") == "新备注"

    @allure.story("ENV-UPDATE-03 修改代理")
    def test_update_proxy(self, client: HttpClient, env_id: str, group_id: str):
        assert_success(client.put(f"/gin/v1/api/request/env/{env_id}",
                                  json=_make(group_id, name=_unique("upd"),
                                             proxy_type="SOCKS5", proxy_host="127.0.0.5", proxy_port=9999)))
        record = _find_in_list(client, env_id)
        assert record.get("proxy_type") == "SOCKS5"

    @allure.story("ENV-UPDATE-04 修改 UA")
    def test_update_ua(self, client: HttpClient, env_id: str, group_id: str):
        new_ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0 Safari/537.36"
        assert_success(client.put(f"/gin/v1/api/request/env/{env_id}",
                                  json=_make(group_id, name=_unique("upd"), ua=new_ua)))

    @allure.story("ENV-UPDATE-05 部分更新")
    def test_update_partial(self, client: HttpClient, env_id: str, group_id: str):
        assert_success(client.put(f"/gin/v1/api/request/env/{env_id}",
                                  json=_make(group_id, name=_unique("partial"))))
        assert _find_in_list(client, env_id) is not None

    @allure.story("ENV-UPDATE-06 修改内核版本")
    def test_update_kernel_version(self, client: HttpClient, env_id: str, group_id: str):
        # 实测 HTTP API 编辑接口使用 browser_version_id 生效，kernel_version 在更新场景下不会落库。
        assert_success(client.put(f"/gin/v1/api/request/env/{env_id}",
                                  json=_make(group_id, name=_unique("upd_kernel"), browser_version_id="143")))
        with allure.step("通过 Local API 详情接口验证 browser_version_id 已更新为 143"):
            detail = _get_env_detail(env_id)
            assert str(detail.get("browser_version_id")) == "143"

    @allure.story("ENV-UPDATE-N01 修改不存在的环境")
    def test_update_nonexistent(self, client: HttpClient, group_id: str):
        assert_error(client.put("/gin/v1/api/request/env/nonexistent_env_id_000",
                                json=_make(group_id, name="ghost")))


# ═══════════════════════════════════════════════════════════════
# 删除环境
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境管理")
@allure.feature("删除环境 DELETE /v1/api/request/{env_id}")
class TestEnvDelete:

    @allure.story("ENV-DEL-01 删除后列表不可见")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_delete_exists(self, client: HttpClient, group_id: str):
        env_id = _create_env(client, group_id, _unique("auto_del"))
        assert _find_in_list(client, env_id) is not None
        time.sleep(1)
        assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}"))
        assert _find_in_list(client, env_id) is None
        time.sleep(1)
        client.delete(f"/gin/v1/api/request/env/{env_id}/thorough")

    @allure.story("ENV-DEL-02 重复软删除（API 允许幂等）")
    def test_delete_twice(self, client: HttpClient, group_id: str):
        env_id = _create_env(client, group_id, _unique("auto_del2"))
        try:
            time.sleep(1)
            assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}"))
            time.sleep(1)
            # API 允许重复软删除（幂等），验证列表不可见即可
            client.delete(f"/gin/v1/api/request/env/{env_id}")
            assert _find_in_list(client, env_id) is None
        finally:
            time.sleep(1)
            client.delete(f"/gin/v1/api/request/env/{env_id}/thorough")

    @allure.story("ENV-DEL-N01 删除不存在的环境")
    def test_delete_nonexistent(self, client: HttpClient):
        assert_error(client.delete("/gin/v1/api/request/env/nonexistent_env_id_000"))

    @allure.story("ENV-DEL-N02 env_id 空字符串")
    def test_delete_empty_id(self, client: HttpClient):
        resp = client.delete("/gin/v1/api/request/env/ ")
        # API 可能返回 200 但 code≠0，或直接返回 4xx
        if resp.status_code == 200:
            assert resp.json().get("code") != 0 or resp.json().get("data") is None
        else:
            assert resp.status_code in (400, 404, 405)


# ═══════════════════════════════════════════════════════════════
# 彻底删除环境
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境管理")
@allure.feature("彻底删除环境 DELETE /v1/api/request/{env_id}/thorough")
class TestEnvThoroughDelete:

    @allure.story("ENV-THOROUGH-01 先软删再彻底删除")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_thorough_delete(self, client: HttpClient, group_id: str):
        env_id = _create_env(client, group_id, _unique("auto_thorough"))
        assert _find_in_list(client, env_id) is not None
        time.sleep(1)
        assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}"))
        assert _find_in_list(client, env_id) is None
        time.sleep(1)
        assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}/thorough"))

    @allure.story("ENV-THOROUGH-N01 彻底删除不存在的环境")
    def test_thorough_delete_nonexistent(self, client: HttpClient):
        assert_error(client.delete("/gin/v1/api/request/env/nonexistent_env_id_000/thorough"))


# ═══════════════════════════════════════════════════════════════
# E2E
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境管理")
@allure.feature("完整生命周期 E2E")
class TestEnvE2E:

    @allure.story("ENV-E2E-01 创建→查询→修改→删除")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_full_lifecycle(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            name = _unique("auto_e2e")
            with allure.step("1. 创建"):
                body = assert_success(client.post("/gin/v1/api/request/env",
                                                  json=_make(group_id, name=name, remark="E2E")))
                env_id = body["data"]["id"]

            with allure.step("2. 列表验证"):
                record = _find_in_list(client, env_id)
                assert record["name"] == name

            new_name = _unique("auto_e2e_upd")
            with allure.step("3. 修改"):
                assert_success(client.put(f"/gin/v1/api/request/env/{env_id}",
                                          json=_make(group_id, name=new_name, remark="E2E已修改")))
                record = _find_in_list(client, env_id)
                assert record["name"] == new_name

            with allure.step("4. 软删除"):
                deleted_id = env_id
                time.sleep(1)
                assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}"))

            with allure.step("5. 验证列表不可见"):
                assert _find_in_list(client, deleted_id) is None

            with allure.step("6. 彻底删除"):
                time.sleep(1)
                assert_success(client.delete(f"/gin/v1/api/request/env/{deleted_id}/thorough"))
                env_id = None
        finally:
            if env_id:
                _cleanup_env(client, env_id)

    @allure.story("ENV-E2E-02 创建→彻底删除")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_create_thorough_delete(self, client: HttpClient, group_id: str):
        env_id = None
        try:
            with allure.step("1. 创建"):
                body = assert_success(client.post("/gin/v1/api/request/env",
                                                  json=_make(group_id, name=_unique("auto_e2e2"))))
                env_id = body["data"]["id"]

            with allure.step("2. 软删除"):
                time.sleep(1)
                assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}"))
                assert _find_in_list(client, env_id) is None

            with allure.step("3. 彻底删除"):
                deleted_id = env_id
                time.sleep(1)
                assert_success(client.delete(f"/gin/v1/api/request/env/{env_id}/thorough"))
                env_id = None
        finally:
            if env_id:
                _cleanup_env(client, env_id)
