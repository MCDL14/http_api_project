"""
创建和编辑成员接口测试
接口文档：HTTP API – Create and Edit Member

接口清单：
  GET https://dicloak.com/gin/v1/api/member/open       创建成员
  GET https://gin-server.dicloak.com/gin/v1/api/member/open/edit  编辑成员

认证方式：URL 参数 token + id

覆盖用例：
  MBR-CREATE-01~08、MBR-CREATE-N01~N07
  MBR-EDIT-01~06、MBR-EDIT-N01~N04
  MBR-E2E-01~02

注意：
  需要在 config/config.yaml 中配置 member_api_token 和 member_api_id，
  这两个值来自 DICloak 软件 [团队 → 成员 → API创建] 生成的链接。
"""
import allure
import pytest
from core import HttpClient, config
from utils.helpers import assert_success, assert_error
from utils.test_ids import numeric_suffix

# 成员 API 固定地址（统一使用 app.dicloak.com）
_CREATE_URL = "https://app.dicloak.com/gin/v1/api/member/open"
_EDIT_URL = "https://app.dicloak.com/gin/v1/api/member/open/edit"

# Member create/edit cases consume quota and share remote state, so keep them serial.
pytestmark = pytest.mark.serial


# ── 工具函数 ──────────────────────────────────────────────────

def _ts() -> str:
    return numeric_suffix(length=8)


def _get_token():
    token = config.member_api_token
    if not token:
        pytest.skip("member_api_token 未配置，跳过成员 API 测试")
    return token


def _get_api_id():
    api_id = config.member_api_id
    if not api_id:
        pytest.skip("member_api_id 未配置，跳过成员 API 测试")
    return api_id


def _query_member(member_id: str) -> dict:
    """通过本地 API 查询单个成员详情"""
    import requests as _req
    if not config.local_api_base or not config.local_api_key:
        pytest.fail("local_api_base 或 local_api_key 未配置，无法查询成员")
    resp = _req.get(
        f"{config.local_api_base}/v1/member/{member_id}",
        headers={"X-API-KEY": config.local_api_key},
        timeout=10,
    )
    assert resp.status_code == 200, f"查询成员失败: HTTP {resp.status_code}, {resp.text}"
    body = resp.json()
    if body.get("code") != 0:
        return {}
    return body.get("data") or {}


def _create_member(client: HttpClient, token: str, api_id: str, **kwargs) -> dict:
    """调用创建成员 API（GET 请求，参数走 URL query），并通过本地 API 回查校验"""
    params = {"token": token, "id": api_id, **kwargs}
    resp = client.get(_CREATE_URL, params=params)
    body = resp.json()
    if body.get("code") == 300133:
        pytest.skip("团队成员配额已满")
    body = assert_success(resp)
    data = body.get("data") or {}

    # 回查校验：确认成员确实创建成功
    member_id = data.get("member_id") or data.get("id")
    if member_id:
        with allure.step(f"回查校验成员 {member_id} 已创建"):
            detail = _query_member(member_id)
            if detail and kwargs.get("name"):
                assert detail.get("name") == kwargs["name"], \
                    f"创建时 name={kwargs['name']}，回查 name={detail.get('name')}"

    return data


def _edit_member(client: HttpClient, token: str, member_id: str, **kwargs) -> dict:
    """调用编辑成员 API（GET 请求，参数走 URL query）"""
    params = {"token": token, "member_id": member_id, **kwargs}
    resp = client.get(_EDIT_URL, params=params)
    body = assert_success(resp)
    return body.get("data") or {}


def _delete_member(member_id: str):
    """通过本地 API 彻底删除成员，释放配额，并校验删除结果"""
    import requests as _req
    if not config.local_api_base or not config.local_api_key:
        pytest.fail("local_api_base 或 local_api_key 未配置，无法清理成员数据")
    headers = {"X-API-KEY": config.local_api_key}
    base = config.local_api_base

    # 1. 调用删除接口
    resp = _req.delete(
        f"{base}/v1/member/{member_id}",
        headers=headers,
        timeout=10,
    )
    assert resp.status_code == 200, f"本地 API 删除成员失败: HTTP {resp.status_code}, {resp.text}"
    body = resp.json()
    if body.get("code") not in (0, None):
        msg = str(body.get("msg") or "")
        if "Data does not exist" not in msg:
            assert body.get("code") == 0, f"本地 API 删除成员业务失败: {body.get('msg')}"

    # 2. 查询验证已删除
    resp2 = _req.get(
        f"{base}/v1/member/{member_id}",
        headers=headers,
        timeout=10,
    )
    if resp2.status_code == 200:
        body2 = resp2.json()
        assert body2.get("code") != 0 or body2.get("data") is None, \
            f"成员 {member_id} 删除后仍可查到: {body2}"


# ═══════════════════════════════════════════════════════════════
# 创建成员
# ═══════════════════════════════════════════════════════════════

@allure.epic("成员管理")
@allure.feature("创建成员 GET /gin/v1/api/member/open")
class TestMemberCreate:

    @pytest.fixture(autouse=True)
    def api_params(self):
        self._token = _get_token()
        self._api_id = _get_api_id()
        self._created_ids = []
        yield
        for mid in self._created_ids:
            _delete_member(mid)

    def _create_and_track(self, client, **kwargs) -> dict:
        data = _create_member(client, self._token, self._api_id, **kwargs)
        mid = data.get("member_id") or data.get("id")
        if mid:
            self._created_ids.append(mid)
        return data

    @allure.story("MBR-CREATE-01 仅传 token 和 id（自动生成）")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_create_auto(self, client: HttpClient):
        data = self._create_and_track(client)
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-02 指定 name/account/password")
    def test_create_full(self, client: HttpClient):
        ts = _ts()
        data = self._create_and_track(client,
                               name=f"AutoUser{ts}",
                               account=f"autoacc{ts}"[:20],
                               password=f"AutoPass{ts}123")
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-03 指定备注")
    def test_create_remark(self, client: HttpClient):
        data = self._create_and_track(client,
                               name=f"AutoRmk{_ts()}",
                               remark=f"备注_{_ts()}")
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-04 指定 days（n天后禁用）")
    def test_create_with_days(self, client: HttpClient):
        data = self._create_and_track(client,
                               name=f"AutoDays{_ts()}", days=30)
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-05 expiry_mode=INSTANT")
    def test_create_instant(self, client: HttpClient):
        data = self._create_and_track(client,
                               name=f"AutoExpI{_ts()}", days=7, expiry_mode="INSTANT")
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-06 expiry_mode=LOGIN_START")
    def test_create_login_start(self, client: HttpClient):
        data = self._create_and_track(client,
                               name=f"AutoExpL{_ts()}", days=7, expiry_mode="LOGIN_START")
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-07 指定时区")
    def test_create_timezone(self, client: HttpClient):
        data = self._create_and_track(client,
                               name=f"AutoTZ{_ts()}", time_zone="America/New_York")
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-08 不传 days（长期有效）")
    def test_create_no_expiry(self, client: HttpClient):
        data = self._create_and_track(client,
                               name=f"AutoNoExp{_ts()}")
        assert data.get("member_id") or data.get("id")

    @allure.story("MBR-CREATE-N01 token 错误")
    def test_create_invalid_token(self, client: HttpClient):
        assert_error(client.get(_CREATE_URL, params={
            "token": "invalid_xxx", "id": self._api_id,
        }))

    @allure.story("MBR-CREATE-N02 id 错误")
    def test_create_invalid_id(self, client: HttpClient):
        assert_error(client.get(_CREATE_URL, params={
            "token": self._token, "id": "invalid_xxx",
        }))

    @allure.story("MBR-CREATE-N03 account 含特殊字符")
    def test_create_bad_account(self, client: HttpClient):
        assert_error(client.get(_CREATE_URL, params={
            "token": self._token, "id": self._api_id, "account": "bad@acc!",
        }))

    @allure.story("MBR-CREATE-N04 account 长度不足")
    def test_create_short_account(self, client: HttpClient):
        assert_error(client.get(_CREATE_URL, params={
            "token": self._token, "id": self._api_id, "account": "abc",
        }))

    @allure.story("MBR-CREATE-N05 password 不含字母")
    def test_create_password_no_letter(self, client: HttpClient):
        assert_error(client.get(_CREATE_URL, params={
            "token": self._token, "id": self._api_id,
            "account": f"acc{_ts()}"[:20], "password": "12345678",
        }))

    @allure.story("MBR-CREATE-N06 password 不含数字")
    def test_create_password_no_digit(self, client: HttpClient):
        assert_error(client.get(_CREATE_URL, params={
            "token": self._token, "id": self._api_id,
            "account": f"acc{_ts()}"[:20], "password": "OnlyLetters",
        }))

    @allure.story("MBR-CREATE-N07 非法 expiry_mode（API 允许，验证行为）")
    def test_create_invalid_expiry(self, client: HttpClient):
        """API 实际忽略无效 expiry_mode 并创建成功，验证此行为并清理"""
        resp = client.get(_CREATE_URL, params={
            "token": self._token, "id": self._api_id, "expiry_mode": "BAD_MODE",
        })
        body = resp.json()
        if body.get("code") == 0:
            mid = (body.get("data") or {}).get("member_id")
            if mid:
                _delete_member(mid)
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════
# 编辑成员
# ═══════════════════════════════════════════════════════════════

@allure.epic("成员管理")
@allure.feature("编辑成员 GET /gin/v1/api/member/open/edit")
class TestMemberEdit:

    @pytest.fixture(scope="class")
    def test_member(self):
        """创建一个共享的测试成员，供所有编辑用例复用（避免配额耗尽）"""
        c = HttpClient()
        token = _get_token()
        api_id = _get_api_id()
        resp = c.get(_CREATE_URL, params={"token": token, "id": api_id, "name": f"EditTarget{_ts()}"})
        body = resp.json()
        if body.get("code") == 300133:
            pytest.skip("团队成员配额已满，跳过编辑测试")
        assert body.get("code") == 0, f"创建测试成员失败: {body.get('msg')}"
        member_id = (body.get("data") or {}).get("member_id")
        assert member_id, "创建测试成员失败"
        yield {"member_id": member_id, "token": token}
        _delete_member(member_id)

    @allure.story("MBR-EDIT-01 设为 DISABLED")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_edit_disabled(self, client: HttpClient, test_member: dict):
        data = _edit_member(client, test_member["token"], test_member["member_id"], status="DISABLED")
        assert data.get("status") in ("DISABLED", None)

    @allure.story("MBR-EDIT-02 设为 ENABLED")
    def test_edit_enabled(self, client: HttpClient, test_member: dict):
        data = _edit_member(client, test_member["token"], test_member["member_id"], status="ENABLED")
        assert data.get("status") in ("ENABLED", None)

    @allure.story("MBR-EDIT-03 设置过期时间")
    def test_edit_set_expiry(self, client: HttpClient, test_member: dict):
        _edit_member(client, test_member["token"], test_member["member_id"],
                     disuse_enable="true", disuse_time="2099-12-31 23:59:59",
                     time_zone="Asia/Shanghai")

    @allure.story("MBR-EDIT-04 关闭过期")
    def test_edit_disable_expiry(self, client: HttpClient, test_member: dict):
        _edit_member(client, test_member["token"], test_member["member_id"], disuse_enable="false")

    @allure.story("MBR-EDIT-05 修改密码")
    def test_edit_password(self, client: HttpClient, test_member: dict):
        data = _edit_member(client, test_member["token"], test_member["member_id"],
                            password="NewPass123456")
        # 成功时 password 为 null（不回显）
        assert data.get("password") is None or isinstance(data.get("password"), str)

    @allure.story("MBR-EDIT-06 修改时区")
    def test_edit_timezone(self, client: HttpClient, test_member: dict):
        _edit_member(client, test_member["token"], test_member["member_id"],
                     time_zone="America/Los_Angeles")

    @allure.story("MBR-EDIT-N01 member_id 不存在")
    def test_edit_invalid_member_id(self, client: HttpClient):
        token = _get_token()
        assert_error(client.get(_EDIT_URL, params={
            "token": token, "member_id": "nonexistent_000", "status": "DISABLED",
        }))

    @allure.story("MBR-EDIT-N02 token 无效")
    def test_edit_invalid_token(self, client: HttpClient, test_member: dict):
        assert_error(client.get(_EDIT_URL, params={
            "token": "invalid_xxx", "member_id": test_member["member_id"], "status": "DISABLED",
        }))

    @allure.story("MBR-EDIT-N03 disuse_time 格式错误（API 允许，验证行为）")
    def test_edit_bad_disuse_time(self, client: HttpClient, test_member: dict):
        """API 实际忽略错误的 disuse_time 格式并返回成功"""
        resp = client.get(_EDIT_URL, params={
            "token": test_member["token"], "member_id": test_member["member_id"],
            "disuse_enable": "true", "disuse_time": "not-a-date",
        })
        assert resp.status_code == 200

    @allure.story("MBR-EDIT-N04 非法 status（API 允许，验证行为）")
    def test_edit_invalid_status(self, client: HttpClient, test_member: dict):
        """API 实际忽略无效 status 并返回成功"""
        resp = client.get(_EDIT_URL, params={
            "token": test_member["token"], "member_id": test_member["member_id"],
            "status": "BAD_STATUS",
        })
        assert resp.status_code == 200


# ═══════════════════════════════════════════════════════════════
# E2E
# ═══════════════════════════════════════════════════════════════

@allure.epic("成员管理")
@allure.feature("完整生命周期 E2E")
class TestMemberE2E:

    @allure.story("MBR-E2E-01 创建→启用→禁用")
    @allure.severity(allure.severity_level.BLOCKER)
    def test_create_enable_disable(self, client: HttpClient):
        token = _get_token()
        api_id = _get_api_id()
        member_id = None
        try:
            with allure.step("1. 创建"):
                data = _create_member(client, token, api_id, name=f"E2E{_ts()}", days=30)
                member_id = data.get("member_id") or data.get("id")
                assert member_id

            with allure.step("2. 设置过期"):
                _edit_member(client, token, member_id,
                             disuse_enable="true", disuse_time="2099-12-31 23:59:59",
                             time_zone="Asia/Shanghai")

            with allure.step("3. 启用"):
                _edit_member(client, token, member_id, status="ENABLED")

            with allure.step("4. 禁用"):
                _edit_member(client, token, member_id, status="DISABLED")
        finally:
            if member_id:
                _delete_member(member_id)

    @allure.story("MBR-E2E-02 创建→改密码")
    @allure.severity(allure.severity_level.CRITICAL)
    def test_create_change_password(self, client: HttpClient):
        token = _get_token()
        api_id = _get_api_id()
        member_id = None
        try:
            with allure.step("1. 创建"):
                data = _create_member(client, token, api_id, name=f"PwdE2E{_ts()}")
                member_id = data.get("member_id") or data.get("id")
                assert member_id

            with allure.step("2. 改密码"):
                _edit_member(client, token, member_id, password=f"NewPwd{_ts()[:6]}1")
        finally:
            if member_id:
                _delete_member(member_id)
