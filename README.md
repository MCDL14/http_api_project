# DICloak HTTP API 接口自动化测试

## 项目简介

针对 [DICloak](https://app.dicloak.com) 反指纹浏览器的 HTTP API 进行自动化接口测试，覆盖代理管理、环境分组管理、环境管理、成员管理四大核心模块，共计 15 个接口、约 110 条用例。

## 技术栈

| 组件 | 说明 |
|------|------|
| Python 3.10+ | 运行环境 |
| pytest | 测试框架 |
| requests | HTTP 请求库 |
| allure-pytest | 测试报告 |
| PyYAML | 配置文件解析 |

## 项目结构

```
http_api_project/
├── config/
│   └── config.yaml              # 项目配置（地址、密钥等）
├── core/
│   ├── __init__.py
│   ├── config.py                # 配置管理类
│   └── http_client.py           # HTTP 客户端封装
├── utils/
│   ├── __init__.py
│   ├── helpers.py               # 公共断言函数
│   └── env_payload.py           # 环境创建 payload 模板
├── tests/
│   ├── test_proxy/              # 代理管理模块
│   ├── test_env_group/          # 环境分组管理模块
│   ├── test_env/                # 环境管理模块
│   └── test_member/             # 成员管理模块
├── reports/
│   └── allure-results/          # Allure 报告输出目录
├── conftest.py                  # 全局 pytest fixtures
├── pytest.ini                   # pytest 配置
├── requirements.txt             # Python 依赖
├── run.bat                      # Windows 一键运行脚本
└── README.md                    # 本文档
```

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置

编辑 `config/config.yaml`，填入实际的密钥和地址：

```yaml
base_url: "https://app.dicloak.com"
timeout: 30
x_http_key: "你的 HTTP API 密钥"
member_api_token: "成员 API Token"
member_api_id: "成员 API ID"
local_api_base: "http://127.0.0.1:52140/openapi"
local_api_key: "你的本地 API 密钥"
```

| 配置项 | 来源 | 用途 |
|--------|------|------|
| `x_http_key` | DICloak 软件 → Open Api → Http API | HTTP API 全局鉴权 |
| `member_api_token` / `member_api_id` | DICloak 软件 → 成员 → API创建 | 成员接口鉴权 |
| `local_api_base` / `local_api_key` | DICloak 本地服务 | 数据清理（删除成员、删除分组等） |

### 3. 运行测试

```bash
# 运行全部测试
python -m pytest -v

# 运行指定模块
python -m pytest tests/test_proxy -v
python -m pytest tests/test_env_group -v
python -m pytest tests/test_env -v
python -m pytest tests/test_member -v

# 生成 Allure 报告
allure serve reports/allure-results
```

---

## 模块说明

### 一、代理管理（test_proxy）

测试文件：`tests/test_proxy/test_proxy.py`

#### 接口清单

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/gin/v1/api/request/proxy` | 获取代理列表 |
| GET | `/gin/v1/api/request/proxy/{id}` | 获取代理详情 |
| POST | `/gin/v1/api/request/proxy` | 创建代理 |
| PUT | `/gin/v1/api/request/proxy/{id}` | 修改代理 |
| DELETE | `/gin/v1/api/request/proxy/{id}` | 删除代理 |

#### 用例覆盖（共 35 条）

| 类别 | 用例编号 | 说明 |
|------|----------|------|
| 列表查询 | PROXY-LIST-01~10 | 默认分页、全量获取、按类型/host/备注/序号/ID筛选、detail 模式、分页翻页 |
| 列表异常 | PROXY-LIST-N01~N02 | page_size=0、不存在的 env 筛选 |
| 详情查询 | PROXY-DETAIL-01~02 | 详情字段验证、字段完整性 |
| 详情异常 | PROXY-DETAIL-N01 | 查询不存在的代理 |
| 创建 | PROXY-CREATE-01~07 | HTTP/SOCKS5/HTTPS 类型、带用户名密码、带备注、IPAPI 渠道、创建后列表可见 |
| 创建异常 | PROXY-CREATE-N01~N05 | 缺少 type/host/port、无效类型、端口超范围 |
| 修改 | PROXY-UPDATE-01~06 | 修改 host/port/备注/用户名密码/类型/出口IP |
| 修改异常 | PROXY-UPDATE-N01~N02 | 修改不存在的代理、无效端口 |
| 删除 | PROXY-DEL-01~02 | 删除后列表不可见、删除后详情返回错误 |
| 删除异常 | PROXY-DEL-N01 | 删除不存在的代理 |
| E2E | PROXY-E2E-01 | 创建 → 详情 → 修改 → 删除 完整生命周期 |

#### 数据清理

通过 HTTP API 的 `DELETE /gin/v1/api/request/proxy/{id}` 接口直接删除，在 `finally` 或 fixture teardown 中执行。

---

### 二、环境分组管理（test_env_group）

测试文件：`tests/test_env_group/test_env_group.py`

#### 接口清单

| 方法 | 路径 | 说明 | API 类型 |
|------|------|------|----------|
| GET | `/gin/v1/api/request/env/group` | 获取分组列表 | HTTP API |
| GET | `/gin/v1/api/request/env/group/{id}` | 获取分组详情 | HTTP API |
| POST | `/gin/v1/api/request/env/group` | 创建分组 | HTTP API |
| DELETE | `/v1/env/group/{id}` | 删除分组（清理用） | 本地 API |
| GET | `/v1/env/group/{id}` | 查询分组（验证删除） | 本地 API |

#### 用例覆盖（共 20 条）

| 类别 | 用例编号 | 说明 |
|------|----------|------|
| 列表查询 | GRP-LIST-01~08 | 默认分页、全量获取、按名称/成员ID/备注筛选、detail 模式、分页翻页 |
| 列表异常 | GRP-LIST-N01 | 不存在的 env_id 筛选 |
| 详情查询 | GRP-DETAIL-01~02 | 详情字段验证、默认分组详情 |
| 详情异常 | GRP-DETAIL-N01 | 查询不存在的分组 |
| 创建 | GRP-CREATE-01~05 | 仅名称、带备注、带授权成员、中文名称、创建后列表可见 |
| 创建异常 | GRP-CREATE-N01~N02 | 空 body、不存在的成员ID |
| E2E | GRP-E2E-01 | 创建 → 详情验证 → 列表可见 |

#### 数据清理

HTTP API 未提供分组删除接口，因此通过**本地 API** 执行清理：
1. 调用 `DELETE /v1/env/group/{id}`（`X-API-KEY` 鉴权，`del_env: false` 不连带删除环境）
2. 调用 `GET /v1/env/group/{id}` 验证分组已不存在

---

### 三、环境管理（test_env）

测试文件：`tests/test_env/test_env.py`

#### 接口清单

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/gin/v1/api/request/env` | 获取环境列表 |
| POST | `/gin/v1/api/request/env` | 创建环境 |
| PUT | `/gin/v1/api/request/env/{env_id}` | 修改环境 |
| DELETE | `/gin/v1/api/request/env/{env_id}` | 删除环境（移至回收站） |
| DELETE | `/gin/v1/api/request/env/{env_id}/thorough` | 彻底删除环境 |

#### 用例覆盖（共 30 条）

| 类别 | 用例编号 | 说明 |
|------|----------|------|
| 列表查询 | ENV-LIST-01~08 | 默认分页、按名称/分组/状态/备注/序号筛选、分页翻页 |
| 列表异常 | ENV-LIST-N01~N02 | page_no 超范围、不存在的 proxy_host |
| 创建 | ENV-CREATE-01~07 | Windows/Mac 环境、指定名称/代理/备注/URL列表、返回值验证 |
| 创建异常 | ENV-CREATE-N01~N05 | 缺少 group_id/browser/ua、无效 group_id、空 body |
| 修改 | ENV-UPDATE-01~05 | 修改名称/备注/代理/UA、部分更新 |
| 修改异常 | ENV-UPDATE-N01 | 修改不存在的环境 |
| 软删除 | ENV-DEL-01~02 | 删除后列表不可见、重复软删除幂等 |
| 软删除异常 | ENV-DEL-N01~N02 | 删除不存在的环境、空 env_id |
| 彻底删除 | ENV-THOROUGH-01 | 先软删再彻底删除 |
| 彻底删除异常 | ENV-THOROUGH-N01 | 彻底删除不存在的环境 |
| E2E | ENV-E2E-01~02 | 创建→查询→修改→软删→彻底删；创建→软删→彻底删 |

#### 数据清理

采用两步删除策略：
1. `DELETE /gin/v1/api/request/env/{env_id}` — 软删除（移至回收站）
2. `DELETE /gin/v1/api/request/env/{env_id}/thorough` — 彻底删除

#### 特殊说明

- 创建环境需要较多必填字段，基础 payload 模板定义在 `utils/env_payload.py` 的 `ENV_BASE` 中
- `group_id` 通过 module 级 fixture 动态获取系统中第一个可用分组

---

### 四、成员管理（test_member）

测试文件：`tests/test_member/test_member.py`

#### 接口清单

| 方法 | 路径 | 说明 | 鉴权方式 |
|------|------|------|----------|
| GET | `https://app.dicloak.com/gin/v1/api/member/open` | 创建成员 | URL 参数 `token` + `id` |
| GET | `https://app.dicloak.com/gin/v1/api/member/open/edit` | 编辑成员 | URL 参数 `token` + `member_id` |

#### 用例覆盖（共 25 条）

| 类别 | 用例编号 | 说明 |
|------|----------|------|
| 创建 | MBR-CREATE-01~08 | 自动生成、指定 name/account/password、备注、days、expiry_mode（INSTANT/LOGIN_START）、时区、不传 days |
| 创建异常 | MBR-CREATE-N01~N07 | token/id 错误、account 含特殊字符/长度不足、password 不含字母/不含数字、非法 expiry_mode |
| 编辑 | MBR-EDIT-01~06 | 禁用/启用、设置过期/关闭过期、修改密码、修改时区 |
| 编辑异常 | MBR-EDIT-N01~N04 | member_id 不存在、token 无效、错误的 disuse_time 格式、非法 status |
| E2E | MBR-E2E-01~02 | 创建→启用→禁用；创建→改密码 |

#### 数据清理

通过本地 API `DELETE /v1/member/{member_id}`（`X-API-KEY` 鉴权）删除成员，释放团队配额。

#### 特殊说明

- 成员 API 使用 **GET 请求 + URL 参数**鉴权，与其他模块的 `X-HTTP-KEY` header 鉴权不同
- 编辑用例共享一个 class 级 fixture 创建的测试成员，避免反复创建导致配额耗尽
- 当团队配额已满（`code=300133`）时自动 skip

---

## 核心组件

### HttpClient（core/http_client.py）

封装 `requests.Session`，提供以下能力：
- 自动注入 `X-HTTP-KEY` 请求头
- 支持完整 URL 和相对路径两种调用方式
- 遇到限流（`code=400010`）自动重试 3 次，间隔 2 秒
- 每个请求/响应自动记录为 Allure 附件

### 断言工具（utils/helpers.py）

| 函数 | 说明 |
|------|------|
| `assert_success(resp)` | 断言 HTTP 200 且 `code=0`，返回 response body |
| `assert_error(resp)` | 断言业务失败（HTTP 4xx 或 `code!=0`） |

### 配置管理（core/config.py）

从 `config/config.yaml` 加载配置，提供 `base_url`、`timeout`、`x_http_key`、`member_api_token`、`member_api_id`、`local_api_base`、`local_api_key` 等属性。

## 设计原则

1. **自创自清** — 所有测试数据由用例自动创建，`finally` / fixture teardown 确保清理，不依赖已有数据
2. **编号规范** — 正向用例 `XXX-01`、反向用例 `XXX-N01`、全链路 `XXX-E2E-01`
3. **Allure 分层** — `@allure.epic` (模块) → `@allure.feature` (接口) → `@allure.story` (用例)
4. **唯一性保障** — 名称、备注等使用时间戳后缀，避免数据冲突
