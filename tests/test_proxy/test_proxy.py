"""
代理管理接口测试
接口文档：HTTP API – Proxy Interface

接口清单：
  GET    /v1/api/request/proxy        获取代理列表
  GET    /v1/api/request/proxy/{id}   获取代理详情
  POST   /v1/api/request/proxy        创建代理
  PUT    /v1/api/request/proxy/{id}   修改代理
  DELETE /v1/api/request/proxy/{id}   删除代理

覆盖用例：
  PROXY-LIST-01~10、PROXY-LIST-N01~N02
  PROXY-DETAIL-01~02、PROXY-DETAIL-N01
  PROXY-CREATE-01~07、PROXY-CREATE-N01~N05
  PROXY-UPDATE-01~06、PROXY-UPDATE-N01~N02
  PROXY-DEL-01~02、PROXY-DEL-N01
  PROXY-E2E-01

设计原则：
  1. 所有操作对象均为本用例自动创建，不使用已有数据
  2. 每个 proxy_id 明确记录，teardown / finally 只删本次创建的 ID
  3. 代理 host/port 使用不影响生产的测试值
"""
import allure
import pytest
from core import HttpClient
from utils.helpers import assert_success, assert_error
from utils.test_ids import reserve_unique_port, unique_name


# ── 工具函数 ──────────────────────────────────────────────────

def _unique_port() -> int:
    return reserve_unique_port()


def _create_proxy(client: HttpClient, **kwargs) -> str:
    payload = {
        "type": "HTTP",
        "host": "127.0.0.1",
        "port": _unique_port(),
        "ip_type": "IP2LOCATION",
        **kwargs,
    }
    body = assert_success(client.post("/gin/v1/api/request/proxy", json=payload))
    proxy_id = body["data"]["id"]

    # 回查校验：确认代理确实创建成功
    with allure.step(f"回查校验代理 {proxy_id} 已创建"):
        detail = _get_detail(client, proxy_id)
        assert detail["id"] == proxy_id
        assert detail["type"] == payload["type"]
        assert detail["host"] == payload["host"]

    return proxy_id


def _get_detail(client: HttpClient, proxy_id: str) -> dict:
    return assert_success(client.get(f"/gin/v1/api/request/proxy/{proxy_id}"))["data"]


def _find_in_list(client: HttpClient, proxy_id: str) -> dict | None:
    page = 1
    while True:
        body = assert_success(
            client.get("/gin/v1/api/request/proxy", params={"page_no": page, "page_size": 50})
        )
        for item in body["data"]["list"]:
            if item["id"] == proxy_id:
                return item
        if len(body["data"]["list"]) < 50:
            return None
        page += 1


def _delete_proxy(client: HttpClient, proxy_id: str):
    resp = client.delete(f"/gin/v1/api/request/proxy/{proxy_id}")
    assert_success(resp)

    # 回查校验：确认代理已删除
    with allure.step(f"回查校验代理 {proxy_id} 已删除"):
        assert _find_in_list(client, proxy_id) is None, f"代理 {proxy_id} 删除后仍在列表中"


# ═══════════════════════════════════════════════════════════════
# 获取代理列表
# ═══════════════════════════════════════════════════════════════

@allure.epic("代理管理")
@allure.feature("获取代理列表 GET /v1/api/request/proxy")
class TestProxyList:

    @allure.story("PROXY-LIST-01 默认分页查询")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_list_default(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/proxy", params={"page_no": 1, "page_size": 10})
        body = assert_success(resp)
        assert isinstance(body["data"]["list"], list)
        assert isinstance(body["data"]["total"], int)
        assert len(body["data"]["list"]) <= 10

    @allure.story("PROXY-LIST-02 获取全量数据（all=true）")
    def test_list_all(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/proxy", params={"all": "true"})
        body = assert_success(resp)
        assert len(body["data"]["list"]) == body["data"]["total"]

    @allure.story("PROXY-LIST-03/04 按代理类型筛选")
    @pytest.mark.parametrize("proxy_type", ["HTTP", "SOCKS5"])
    def test_list_filter_by_type(self, client: HttpClient, proxy_type: str):
        proxy_id = _create_proxy(client, type=proxy_type)
        try:
            resp = client.get("/gin/v1/api/request/proxy",
                              params={"page_no": 1, "page_size": 50, "type": proxy_type})
            body = assert_success(resp)
            for item in body["data"]["list"]:
                assert item["type"] == proxy_type
            assert any(item["id"] == proxy_id for item in body["data"]["list"]), \
                f"按类型筛选未找到刚创建的代理 {proxy_id}"
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-LIST-05 按 host 筛选")
    def test_list_filter_by_host(self, client: HttpClient):
        proxy_id = _create_proxy(client, host="127.0.0.2")
        try:
            resp = client.get("/gin/v1/api/request/proxy",
                              params={"page_no": 1, "page_size": 50, "host": "127.0.0.2"})
            body = assert_success(resp)
            for item in body["data"]["list"]:
                assert item["host"] == "127.0.0.2"
            assert any(item["id"] == proxy_id for item in body["data"]["list"]), \
                f"按 host 筛选未找到刚创建的代理 {proxy_id}"
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-LIST-06 按备注筛选")
    def test_list_filter_by_remark(self, client: HttpClient):
        keyword = unique_name("auto_rmk")
        proxy_id = _create_proxy(client, remark=keyword)
        try:
            resp = client.get("/gin/v1/api/request/proxy",
                              params={"page_no": 1, "page_size": 50, "remark": keyword})
            body = assert_success(resp)
            found = any(x["id"] == proxy_id for x in body["data"]["list"])
            assert found, "按备注筛选未找到刚创建的代理"
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-LIST-07 按序号筛选")
    def test_list_filter_by_serial_num(self, client: HttpClient):
        proxy_id = _create_proxy(client)
        try:
            detail = _get_detail(client, proxy_id)
            resp = client.get("/gin/v1/api/request/proxy",
                              params={"page_no": 1, "page_size": 50, "serial_num": detail["serial_num"]})
            body = assert_success(resp)
            assert isinstance(body["data"]["list"], list)
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-LIST-08 请求详情数据（detail=true）")
    def test_list_with_detail(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/proxy",
                          params={"page_no": 1, "page_size": 10, "detail": "true"})
        body = assert_success(resp)
        for item in body["data"]["list"]:
            assert "proxy_ip_info" in item

    @allure.story("PROXY-LIST-09 分页翻页")
    def test_list_pagination(self, client: HttpClient):
        r1 = assert_success(client.get("/gin/v1/api/request/proxy", params={"page_no": 1, "page_size": 5}))
        r2 = assert_success(client.get("/gin/v1/api/request/proxy", params={"page_no": 2, "page_size": 5}))
        ids1 = {x["id"] for x in r1["data"]["list"]}
        ids2 = {x["id"] for x in r2["data"]["list"]}
        if ids2:
            assert ids1.isdisjoint(ids2), "第1页与第2页数据有重叠"

    @allure.story("PROXY-LIST-10 按 id 精确查询")
    def test_list_filter_by_id(self, client: HttpClient):
        proxy_id = _create_proxy(client)
        try:
            resp = client.get("/gin/v1/api/request/proxy",
                              params={"page_no": 1, "page_size": 10, "id": proxy_id})
            body = assert_success(resp)
            assert any(x["id"] == proxy_id for x in body["data"]["list"])
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-LIST-N01 page_size=0")
    def test_list_edge_page_size(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/proxy", params={"page_no": 1, "page_size": 0})
        assert resp.status_code in (200, 400)

    @allure.story("PROXY-LIST-N02 传入不存在的 env 筛选")
    def test_list_nonexistent_env(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/proxy",
                          params={"page_no": 1, "page_size": 10, "env": "nonexistent_000"})
        body = assert_success(resp)
        assert body["data"]["list"] == [] or body["data"]["total"] == 0


# ═══════════════════════════════════════════════════════════════
# 获取代理详情
# ═══════════════════════════════════════════════════════════════

@allure.epic("代理管理")
@allure.feature("获取代理详情 GET /v1/api/request/proxy/{id}")
class TestProxyDetail:

    @allure.story("PROXY-DETAIL-01 获取存在的代理详情")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_detail_exists(self, client: HttpClient):
        proxy_id = _create_proxy(client, remark="detail_test")
        try:
            detail = _get_detail(client, proxy_id)
            assert detail["id"] == proxy_id
            assert "type" in detail
            assert "host" in detail
            assert "port" in detail
            assert "status" in detail
            assert "proxy_ip_info" in detail
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-DETAIL-02 详情字段完整性")
    def test_detail_field_completeness(self, client: HttpClient):
        proxy_id = _create_proxy(client, user_name="testuser", passwd="testpass", remark="field_check")
        try:
            detail = _get_detail(client, proxy_id)
            for field in ["id", "create_time", "update_time", "serial_num",
                          "type", "host", "port", "ip_type", "status", "remark"]:
                assert field in detail, f"缺少字段: {field}"
        finally:
            _delete_proxy(client, proxy_id)

    @allure.story("PROXY-DETAIL-N01 获取不存在的代理详情")
    def test_detail_nonexistent(self, client: HttpClient):
        assert_error(client.get("/gin/v1/api/request/proxy/nonexistent_proxy_id_000"))


# ═══════════════════════════════════════════════════════════════
# 创建代理
# ═══════════════════════════════════════════════════════════════

@allure.epic("代理管理")
@allure.feature("创建代理 POST /v1/api/request/proxy")
class TestProxyCreate:

    @allure.story("PROXY-CREATE-01 创建 HTTP 代理")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_create_http(self, client: HttpClient):
        proxy_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "HTTP", "host": "127.0.0.1", "port": _unique_port(), "ip_type": "IP2LOCATION",
            }))
            proxy_id = body["data"]["id"]
            assert proxy_id
            assert body["data"]["type"] == "HTTP"
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-02 创建 SOCKS5 代理")
    def test_create_socks5(self, client: HttpClient):
        proxy_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "SOCKS5", "host": "127.0.0.1", "port": _unique_port(), "ip_type": "IP2LOCATION",
            }))
            proxy_id = body["data"]["id"]
            assert body["data"]["type"] == "SOCKS5"
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-03 创建 HTTPS 代理")
    def test_create_https(self, client: HttpClient):
        proxy_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "HTTPS", "host": "127.0.0.1", "port": _unique_port(), "ip_type": "IP2LOCATION",
            }))
            proxy_id = body["data"]["id"]
            assert body["data"]["type"] == "HTTPS"
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-04 带用户名密码")
    def test_create_with_auth(self, client: HttpClient):
        proxy_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "HTTP", "host": "127.0.0.1", "port": _unique_port(),
                "ip_type": "IP2LOCATION", "user_name": "proxyuser", "passwd": "proxypass123",
            }))
            proxy_id = body["data"]["id"]
            assert body["data"]["user_name"] == "proxyuser"
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-05 带备注")
    def test_create_with_remark(self, client: HttpClient):
        proxy_id = None
        remark = unique_name("auto_remark")
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "HTTP", "host": "127.0.0.1", "port": _unique_port(),
                "ip_type": "IP2LOCATION", "remark": remark,
            }))
            proxy_id = body["data"]["id"]
            assert body["data"]["remark"] == remark
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-06 使用 IPAPI 渠道")
    def test_create_ipapi(self, client: HttpClient):
        proxy_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "HTTP", "host": "127.0.0.1", "port": _unique_port(), "ip_type": "IPAPI",
            }))
            proxy_id = body["data"]["id"]
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-07 创建后列表可见")
    def test_create_visible_in_list(self, client: HttpClient):
        proxy_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                "type": "HTTP", "host": "127.0.0.1", "port": _unique_port(), "ip_type": "IP2LOCATION",
            }))
            proxy_id = body["data"]["id"]
            assert _find_in_list(client, proxy_id) is not None
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)

    @allure.story("PROXY-CREATE-N01 缺少 type")
    def test_create_missing_type(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/proxy", json={
            "host": "127.0.0.1", "port": 8080, "ip_type": "IP2LOCATION",
        }))

    @allure.story("PROXY-CREATE-N02 缺少 host")
    def test_create_missing_host(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/proxy", json={
            "type": "HTTP", "port": 8080, "ip_type": "IP2LOCATION",
        }))

    @allure.story("PROXY-CREATE-N03 缺少 port")
    def test_create_missing_port(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/proxy", json={
            "type": "HTTP", "host": "127.0.0.1", "ip_type": "IP2LOCATION",
        }))

    @allure.story("PROXY-CREATE-N04 无效代理类型")
    def test_create_invalid_type(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/proxy", json={
            "type": "INVALID_TYPE", "host": "127.0.0.1", "port": 8080, "ip_type": "IP2LOCATION",
        }))

    @allure.story("PROXY-CREATE-N05 端口号超范围")
    def test_create_port_out_of_range(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/proxy", json={
            "type": "HTTP", "host": "127.0.0.1", "port": 99999, "ip_type": "IP2LOCATION",
        }))


# ═══════════════════════════════════════════════════════════════
# 修改代理
# ═══════════════════════════════════════════════════════════════

@allure.epic("代理管理")
@allure.feature("修改代理 PUT /v1/api/request/proxy/{id}")
class TestProxyUpdate:

    @pytest.fixture
    def proxy(self, client: HttpClient):
        proxy_id = _create_proxy(client, remark="待修改")
        yield proxy_id
        _delete_proxy(client, proxy_id)

    def _update(self, client, proxy_id, **overrides):
        """获取当前代理详情，合并覆盖字段后 PUT（API 要求完整必填字段）"""
        detail = _get_detail(client, proxy_id)
        payload = {
            "type": detail["type"],
            "host": detail["host"],
            "port": detail["port"],
            "ip_type": detail.get("ip_type", "IP2LOCATION"),
            **overrides,
        }
        return client.put(f"/gin/v1/api/request/proxy/{proxy_id}", json=payload)

    @allure.story("PROXY-UPDATE-01 修改 host")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_update_host(self, client: HttpClient, proxy: str):
        assert_success(self._update(client, proxy, host="127.0.0.3"))
        assert _get_detail(client, proxy)["host"] == "127.0.0.3"

    @allure.story("PROXY-UPDATE-02 修改 port")
    def test_update_port(self, client: HttpClient, proxy: str):
        new_port = _unique_port()
        assert_success(self._update(client, proxy, port=new_port))
        assert _get_detail(client, proxy)["port"] == new_port

    @allure.story("PROXY-UPDATE-03 修改备注")
    def test_update_remark(self, client: HttpClient, proxy: str):
        assert_success(self._update(client, proxy, remark="已修改备注"))
        assert _get_detail(client, proxy)["remark"] == "已修改备注"

    @allure.story("PROXY-UPDATE-04 修改用户名密码")
    def test_update_auth(self, client: HttpClient, proxy: str):
        assert_success(self._update(client, proxy, user_name="newuser", passwd="newpass456"))
        assert _get_detail(client, proxy)["user_name"] == "newuser"

    @allure.story("PROXY-UPDATE-05 修改代理类型")
    def test_update_type(self, client: HttpClient, proxy: str):
        assert_success(self._update(client, proxy, type="SOCKS5"))
        assert _get_detail(client, proxy)["type"] == "SOCKS5"

    @allure.story("PROXY-UPDATE-06 修改出口 IP")
    def test_update_out_ip(self, client: HttpClient, proxy: str):
        assert_success(self._update(client, proxy, out_ip="1.2.3.4"))

    @allure.story("PROXY-UPDATE-N01 修改不存在的代理")
    def test_update_nonexistent(self, client: HttpClient):
        assert_error(client.put("/gin/v1/api/request/proxy/nonexistent_id_000", json={
            "type": "HTTP", "host": "127.0.0.1", "port": 8080, "ip_type": "IP2LOCATION", "remark": "ghost",
        }))

    @allure.story("PROXY-UPDATE-N02 无效端口")
    def test_update_invalid_port(self, client: HttpClient, proxy: str):
        assert_error(self._update(client, proxy, port=-1))


# ═══════════════════════════════════════════════════════════════
# 删除代理
# ═══════════════════════════════════════════════════════════════

@allure.epic("代理管理")
@allure.feature("删除代理 DELETE /v1/api/request/proxy/{id}")
class TestProxyDelete:

    @allure.story("PROXY-DEL-01 删除后列表不可见")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_delete_exists(self, client: HttpClient):
        proxy_id = _create_proxy(client, remark="待删除")
        assert _find_in_list(client, proxy_id) is not None
        assert_success(client.delete(f"/gin/v1/api/request/proxy/{proxy_id}"))
        assert _find_in_list(client, proxy_id) is None

    @allure.story("PROXY-DEL-02 删除后详情返回错误")
    def test_delete_then_detail_error(self, client: HttpClient):
        proxy_id = _create_proxy(client)
        assert_success(client.delete(f"/gin/v1/api/request/proxy/{proxy_id}"))
        assert_error(client.get(f"/gin/v1/api/request/proxy/{proxy_id}"))

    @allure.story("PROXY-DEL-N01 删除不存在的代理")
    def test_delete_nonexistent(self, client: HttpClient):
        assert_error(client.delete("/gin/v1/api/request/proxy/nonexistent_id_000"))


# ═══════════════════════════════════════════════════════════════
# E2E 全链路
# ═══════════════════════════════════════════════════════════════

@allure.epic("代理管理")
@allure.feature("完整生命周期 E2E")
class TestProxyE2E:

    @allure.story("PROXY-E2E-01 创建→详情→修改→删除")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_full_lifecycle(self, client: HttpClient):
        proxy_id = None
        try:
            with allure.step("1. 创建"):
                body = assert_success(client.post("/gin/v1/api/request/proxy", json={
                    "type": "HTTP", "host": "127.0.0.1", "port": _unique_port(),
                    "ip_type": "IP2LOCATION", "remark": "E2E测试",
                }))
                proxy_id = body["data"]["id"]

            with allure.step("2. 详情验证"):
                detail = _get_detail(client, proxy_id)
                assert detail["remark"] == "E2E测试"

            with allure.step("3. 修改"):
                assert_success(client.put(f"/gin/v1/api/request/proxy/{proxy_id}", json={
                    "type": detail["type"], "host": detail["host"],
                    "port": detail["port"], "ip_type": detail.get("ip_type", "IP2LOCATION"),
                    "remark": "E2E已修改",
                }))
                assert _get_detail(client, proxy_id)["remark"] == "E2E已修改"

            with allure.step("4. 删除"):
                deleted_id = proxy_id
                assert_success(client.delete(f"/gin/v1/api/request/proxy/{proxy_id}"))
                proxy_id = None

            with allure.step("5. 验证已删除"):
                assert _find_in_list(client, deleted_id) is None
        finally:
            if proxy_id:
                _delete_proxy(client, proxy_id)
