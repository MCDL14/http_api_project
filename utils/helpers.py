"""
公共辅助函数
"""


def assert_success(resp) -> dict:
    """断言业务成功：HTTP 200 且 code=0"""
    assert resp.status_code == 200, f"HTTP 状态码异常: {resp.status_code}, body={resp.text[:500]}"
    body = resp.json()
    assert body.get("code") == 0, f"code≠0: {body.get('code')}, msg={body.get('msg')}"
    return body


def assert_error(resp) -> dict:
    """断言业务失败：HTTP 200 且 code≠0，或 HTTP 4xx"""
    if resp.status_code != 200:
        assert 400 <= resp.status_code < 500, f"意外状态码: {resp.status_code}"
        return resp.json() if resp.text else {}
    body = resp.json()
    assert body.get("code") != 0, f"期望错误码，但 code=0，msg={body.get('msg')}"
    return body
