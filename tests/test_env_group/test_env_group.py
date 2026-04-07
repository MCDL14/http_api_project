"""
环境分组管理接口测试
接口文档：HTTP API – Profile Group Interface

接口清单（HTTP API）：
  GET  /v1/api/request/env/group        获取分组列表
  GET  /v1/api/request/env/group/{id}   获取分组详情
  POST /v1/api/request/env/group        创建分组

清理方式：通过本地 API（Local API）执行删除并验证
  DELETE /v1/env/group/{id}             删除分组
  GET    /v1/env/group/{id}             查询分组（验证删除）

覆盖用例：
  GRP-LIST-01~08、GRP-LIST-N01
  GRP-DETAIL-01~02、GRP-DETAIL-N01
  GRP-CREATE-01~05、GRP-CREATE-N01~N02
  GRP-E2E-01

设计原则：
  1. 所有操作对象均为本用例自动创建，不使用已有数据
  2. 分组名称带时间戳，避免"名称已占用"错误
  3. 清理通过本地 API 的 DELETE 接口执行，并调用本地 API 查询验证删除
"""
import time
import allure
import pytest
import requests as _req
from core import HttpClient, config
from utils.helpers import assert_success, assert_error
from utils.test_ids import unique_name


# ── 工具函数 ──────────────────────────────────────────────────

def _unique(prefix: str) -> str:
    return unique_name(prefix)


def _create_group(client: HttpClient, name: str, **kwargs) -> str:
    body = assert_success(client.post("/gin/v1/api/request/env/group", json={"name": name, **kwargs}))
    group_id = body["data"]["id"]

    # 回查校验：确认分组确实创建成功
    with allure.step(f"回查校验分组 {group_id} 已创建"):
        detail = _get_detail(client, group_id)
        assert detail["id"] == group_id
        assert detail["name"] == name

    return group_id


def _get_detail(client: HttpClient, group_id: str) -> dict:
    return assert_success(client.get(f"/gin/v1/api/request/env/group/{group_id}"))["data"]


def _find_in_list(client: HttpClient, group_id: str) -> dict | None:
    page = 1
    while True:
        body = assert_success(
            client.get("/gin/v1/api/request/env/group", params={"page_no": page, "page_size": 50})
        )
        for item in body["data"]["list"]:
            if item["id"] == group_id:
                return item
        if len(body["data"]["list"]) < 50:
            return None
        page += 1


def _delete_group_via_local_api(group_id: str):
    """通过本地 API 删除分组，并验证删除成功"""
    base = config.local_api_base
    key = config.local_api_key
    if not base or not key:
        pytest.fail("local_api_base 或 local_api_key 未配置，无法清理分组数据")
    headers = {"X-API-KEY": key}

    # 1. 调用本地 API 删除分组（不删除环境）
    resp = _req.delete(
        f"{base}/v1/env/group/{group_id}",
        headers=headers,
        json={"del_env": False},
        timeout=10,
    )
    assert resp.status_code == 200, f"本地 API 删除分组失败: HTTP {resp.status_code}, {resp.text}"
    body = resp.json()
    assert body.get("code") == 0, f"本地 API 删除分组失败: code={body.get('code')}, msg={body.get('msg')}"

    # 2. 调用本地 API 查询，验证分组已不存在
    verify_resp = _req.get(
        f"{base}/v1/env/group/{group_id}",
        headers=headers,
        timeout=10,
    )
    if verify_resp.status_code == 200:
        verify_body = verify_resp.json()
        assert verify_body.get("code") != 0, \
            f"分组 {group_id} 删除后仍可通过本地 API 查询到: {verify_body}"


# ═══════════════════════════════════════════════════════════════
# 获取分组列表
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境分组管理")
@allure.feature("获取分组列表 GET /v1/api/request/env/group")
class TestEnvGroupList:

    @allure.story("GRP-LIST-01 默认分页查询")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_list_default(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/env/group", params={"page_no": 1, "page_size": 10})
        body = assert_success(resp)
        assert isinstance(body["data"]["list"], list)
        assert isinstance(body["data"]["total"], int)
        assert len(body["data"]["list"]) <= 10

    @allure.story("GRP-LIST-02 获取全量数据（all=true）")
    def test_list_all(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/env/group", params={"all": "true"})
        body = assert_success(resp)
        assert len(body["data"]["list"]) == body["data"]["total"]

    @allure.story("GRP-LIST-03 按名称搜索")
    def test_list_filter_by_name(self, client: HttpClient):
        keyword = "auto_srch_grp"
        name = _unique(keyword)
        group_id = _create_group(client, name)
        try:
            resp = client.get("/gin/v1/api/request/env/group",
                              params={"page_no": 1, "page_size": 50, "name": keyword})
            body = assert_success(resp)
            assert any(x["id"] == group_id for x in body["data"]["list"]), \
                f"搜索 '{keyword}' 未找到刚创建的分组 {group_id}"
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-LIST-04 按成员ID筛选")
    def test_list_filter_by_member_id(self, client: HttpClient):
        # 需要先获取一个成员 ID
        resp = client.get("/gin/v1/api/request/env/group",
                          params={"page_no": 1, "page_size": 10, "member_id": "nonexistent_000"})
        body = assert_success(resp)
        assert isinstance(body["data"]["list"], list)

    @allure.story("GRP-LIST-05 请求详情数据（detail=true）")
    def test_list_with_detail(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/env/group",
                          params={"page_no": 1, "page_size": 10, "detail": "true"})
        body = assert_success(resp)
        for item in body["data"]["list"]:
            assert "member_list" in item, "detail=true 时应返回 member_list"
            assert "env_list" in item, "detail=true 时应返回 env_list"

    @allure.story("GRP-LIST-06 不请求详情数据（detail=false）")
    def test_list_without_detail(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/env/group",
                          params={"page_no": 1, "page_size": 10, "detail": "false"})
        body = assert_success(resp)
        assert isinstance(body["data"]["list"], list)

    @allure.story("GRP-LIST-07 按备注搜索")
    def test_list_filter_by_remark(self, client: HttpClient):
        keyword = unique_name("auto_rmk_search")
        name = _unique("auto_rmk_grp")
        group_id = _create_group(client, name, remark=keyword)
        try:
            resp = client.get("/gin/v1/api/request/env/group",
                              params={"page_no": 1, "page_size": 50, "remark": keyword})
            body = assert_success(resp)
            assert any(x["id"] == group_id for x in body["data"]["list"]), \
                f"按备注 '{keyword}' 搜索未找到"
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-LIST-08 分页翻页")
    def test_list_pagination(self, client: HttpClient):
        r1 = assert_success(client.get("/gin/v1/api/request/env/group", params={"page_no": 1, "page_size": 5}))
        r2 = assert_success(client.get("/gin/v1/api/request/env/group", params={"page_no": 2, "page_size": 5}))
        ids1 = {x["id"] for x in r1["data"]["list"]}
        ids2 = {x["id"] for x in r2["data"]["list"]}
        if ids2:
            assert ids1.isdisjoint(ids2), "第1页与第2页数据有重叠"

    @allure.story("GRP-LIST-N01 传入不存在的 env_id")
    def test_list_nonexistent_env_id(self, client: HttpClient):
        resp = client.get("/gin/v1/api/request/env/group",
                          params={"page_no": 1, "page_size": 10, "env_id": "nonexistent_000"})
        body = assert_success(resp)
        assert body["data"]["list"] == [] or body["data"]["total"] == 0


# ═══════════════════════════════════════════════════════════════
# 获取分组详情
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境分组管理")
@allure.feature("获取分组详情 GET /v1/api/request/env/group/{id}")
class TestEnvGroupDetail:

    @allure.story("GRP-DETAIL-01 获取存在的分组详情")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_detail_exists(self, client: HttpClient):
        name = _unique("auto_dtl_grp")
        group_id = _create_group(client, name, remark="详情测试")
        try:
            detail = _get_detail(client, group_id)
            assert detail["id"] == group_id
            assert detail["name"] == name
            assert "member_list" in detail
            assert "env_list" in detail
            assert "is_default" in detail
            assert "create_time" in detail
            assert "org_id" in detail
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-DETAIL-02 默认分组详情")
    def test_detail_default_group(self, client: HttpClient):
        groups = assert_success(
            client.get("/gin/v1/api/request/env/group", params={"all": "true"})
        )["data"]["list"]
        default_group = next((g for g in groups if g.get("is_default") is True), None)
        if default_group is None:
            # 尝试详情逐个查
            for g in groups:
                detail = _get_detail(client, g["id"])
                if detail.get("is_default") is True:
                    default_group = detail
                    break
        if default_group is None:
            pytest.skip("系统中无默认分组")
        detail = _get_detail(client, default_group["id"])
        assert detail.get("is_default") is True

    @allure.story("GRP-DETAIL-N01 获取不存在的分组详情")
    def test_detail_nonexistent(self, client: HttpClient):
        assert_error(client.get("/gin/v1/api/request/env/group/nonexistent_id_000"))


# ═══════════════════════════════════════════════════════════════
# 创建分组
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境分组管理")
@allure.feature("创建分组 POST /v1/api/request/env/group")
class TestEnvGroupCreate:

    @allure.story("GRP-CREATE-01 仅指定名称创建")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_create_name_only(self, client: HttpClient):
        name = _unique("auto_crt_grp")
        body = assert_success(client.post("/gin/v1/api/request/env/group", json={"name": name}))
        group_id = body["data"]["id"]
        try:
            assert group_id
            assert _get_detail(client, group_id)["name"] == name
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-CREATE-02 带备注")
    def test_create_with_remark(self, client: HttpClient):
        name = _unique("auto_grp_rmk")
        body = assert_success(client.post("/gin/v1/api/request/env/group",
                                          json={"name": name, "remark": "自动化测试分组"}))
        group_id = body["data"]["id"]
        try:
            assert _get_detail(client, group_id).get("remark") == "自动化测试分组"
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-CREATE-03 带授权成员")
    def test_create_with_member(self, client: HttpClient):
        # member_ids 传入一个有效成员 ID（先查询是否有成员数据）
        groups = assert_success(
            client.get("/gin/v1/api/request/env/group", params={"page_no": 1, "page_size": 1, "detail": "true"})
        )["data"]["list"]
        # 从已有分组的 member_list 中取一个成员
        member_id = None
        for g in groups:
            for m in (g.get("member_list") or []):
                member_id = m.get("member_id")
                if member_id:
                    break
            if member_id:
                break
        if not member_id:
            pytest.skip("系统中无成员数据")
        body = assert_success(client.post("/gin/v1/api/request/env/group", json={
            "name": _unique("auto_mbr_grp"),
            "member_ids": [member_id],
        }))
        group_id = body["data"]["id"]
        try:
            detail = _get_detail(client, group_id)
            member_ids_in_list = [m.get("member_id") for m in (detail.get("member_list") or [])]
            assert member_id in member_ids_in_list
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-CREATE-04 中文名称")
    def test_create_chinese_name(self, client: HttpClient):
        group_id = None
        try:
            body = assert_success(client.post("/gin/v1/api/request/env/group",
                                              json={"name": _unique("测试分组")}))
            group_id = body["data"]["id"]
        finally:
            if group_id:
                _delete_group_via_local_api(group_id)

    @allure.story("GRP-CREATE-05 创建后列表可见")
    def test_create_visible_in_list(self, client: HttpClient):
        body = assert_success(client.post("/gin/v1/api/request/env/group",
                                          json={"name": _unique("auto_vis_grp")}))
        group_id = body["data"]["id"]
        try:
            assert _find_in_list(client, group_id) is not None
        finally:
            _delete_group_via_local_api(group_id)

    @allure.story("GRP-CREATE-N01 不传任何参数")
    def test_create_empty_body(self, client: HttpClient):
        resp = client.post("/gin/v1/api/request/env/group", json={})
        assert resp.status_code in (400, 200)
        if resp.status_code == 200:
            assert resp.json().get("code") != 0

    @allure.story("GRP-CREATE-N02 member_ids 传不存在的成员ID")
    def test_create_invalid_member(self, client: HttpClient):
        assert_error(client.post("/gin/v1/api/request/env/group", json={
            "name": _unique("bad_mbr"),
            "member_ids": ["nonexistent_member_id"],
        }))


# ═══════════════════════════════════════════════════════════════
# E2E 全链路
# ═══════════════════════════════════════════════════════════════

@allure.epic("环境分组管理")
@allure.feature("完整生命周期 E2E")
class TestEnvGroupE2E:

    @allure.story("GRP-E2E-01 创建→详情验证→列表可见")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_create_and_verify(self, client: HttpClient):
        name = _unique("auto_e2e_grp")
        group_id = None
        try:
            with allure.step("1. 创建分组"):
                body = assert_success(client.post("/gin/v1/api/request/env/group",
                                                  json={"name": name, "remark": "E2E测试"}))
                group_id = body["data"]["id"]

            with allure.step("2. 详情验证"):
                detail = _get_detail(client, group_id)
                assert detail["name"] == name
                assert detail.get("remark") == "E2E测试"

            with allure.step("3. 列表可见"):
                assert _find_in_list(client, group_id) is not None

        finally:
            if group_id:
                _delete_group_via_local_api(group_id)
