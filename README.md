# DICloak HTTP API 自动化测试

## 项目定位

`http_api_project` 是面向 DICloak HTTP API 的自动化测试项目，覆盖以下四类核心业务：

- 环境
- 代理
- 分组
- 成员

本项目已完成执行层和配置层升级，支持：

- 从配置文件读取执行参数
- 通过命令行覆盖执行参数
- 普通用例并发执行
- 串行用例分阶段执行
- 自动化数据最终销毁
- 更稳定的超时、重试与清理策略

本项目与 `api_test_framework` 完全独立，不抽取跨项目公共模块。

## 目录说明

```text
http_api_project/
├─ config/
│  └─ config.yaml
├─ core/
│  ├─ config.py
│  └─ http_client.py
├─ utils/
│  ├─ env_payload.py
│  ├─ helpers.py
│  └─ test_ids.py
├─ tests/
│  ├─ test_env/
│  ├─ test_env_group/
│  ├─ test_member/
│  └─ test_proxy/
├─ conftest.py
├─ pytest.ini
├─ run_tests.py
├─ run.bat
├─ run.sh
├─ setup.sh
├─ serve_report.py
├─ notify_feishu.py
└─ requirements.txt
```

## 配置文件

配置文件路径默认是 [config/config.yaml](/c:/Users/Administrator/Desktop/api%20project/http_api_project/config/config.yaml)。

当前配置结构示例：

```yaml
api:
  base_url: "http://gin-server-test4.dicloak.com"
  request_timeout_seconds: 30
  retry_times: 5
  retry_interval_seconds: 2
  rate_limit_code: 400010
  x_http_key: "your-http-api-key"

member_api:
  token: "member-api-token"
  id: "member-api-id"

local_api:
  base_url: "http://127.0.0.1:52140/openapi"
  api_key: "your-local-api-key"

execution:
  workers: 1
  dist_mode: "loadscope"
  clean_report_dir: true
  run_serial_after_parallel: true
  serial_marker: "serial"

env_defaults:
  create_kernel_version: "134"

report:
  port: 9090
  html_file: "test_report_v2.html"
  results_dir: "reports/allure-results"

notification:
  webhook_url: ""
  at_open_id: ""
  at_name: ""
```

说明：

- 默认并发数是 `1`。
- 不兼容旧配置结构。
- `member_api` 用于成员创建/编辑接口。
- `env_defaults.create_kernel_version` 用于所有“成功创建环境”的业务用例默认显式传参；若用例本身要验证其他版本，应在用例里单独覆盖。
- `local_api` 只用于辅助回查和清理，不替代主业务 HTTP API。

## 命令行覆盖

关键执行参数支持命令行覆盖，覆盖优先级高于配置文件。

常用参数：

- `--config`
- `--workers`
- `--dist-mode`
- `--serial-marker`
- `--default-kernel-version`
- `--request-timeout-seconds`
- `--retry-times`
- `--retry-interval-seconds`

示例：

```bash
python run_tests.py --workers 4
python run_tests.py --workers 2 --retry-times 5
python run_tests.py --default-kernel-version 143
python run_tests.py --config config/config.yaml --request-timeout-seconds 40
```

## 执行方式

### 直接运行 pytest

```bash
pytest
pytest -m "serial"
pytest -m "not serial"
```

### 推荐运行入口

推荐使用 [run_tests.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/run_tests.py)：

```bash
python run_tests.py
python run_tests.py --workers 4
python run_tests.py --workers 2 --retry-times 5 --request-timeout-seconds 40
```

执行流程：

1. 读取配置和命令行覆盖参数
2. 执行并发阶段：`-m "not serial"`
3. 执行串行阶段：`-m "serial"`
4. 生成报告
5. 启动报告服务
6. 发送飞书通知

### Windows / Linux

```bash
bash setup.sh
run.bat --workers 3 --retry-times 5
bash run.sh --workers 3 --retry-times 5
```

说明：

- `setup.sh` 会自动检测 Python/venv/pip，安装 `requirements.txt` 中的依赖，并校验 `pytest-xdist` 等核心模块。
- `run.bat` 和 `run.sh` 都统一委托 [run_tests.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/run_tests.py)。
- 这两个一键运行脚本都支持透传命令行覆盖参数，例如并发数、重试次数、超时时间等。
- Linux 下 `run.sh` 会用 `nohup` 后台常驻启动报告服务，避免 SSH 会话退出或脚本结束后报告无法访问。
- 报告服务 PID 写入 `reports/report_server.pid`，日志写入 `reports/report_server.log`；如需停止服务，执行 `kill $(cat reports/report_server.pid)`。

## 串并行策略

### 普通用例

环境、代理、分组的大多数列表、详情、创建、修改、删除用例可以并发执行，但必须满足：

- 测试数据唯一
- 不共享被修改资源
- 创建后按自己的资源 ID 回查和清理

### 串行用例

当前明确串行的是成员模块：

- 文件：[tests/test_member/test_member.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/tests/test_member/test_member.py)

原因：

- 成员创建/编辑会消耗真实团队配额
- 模块内存在共享的编辑目标成员
- 删除和释放依赖 Local API

代码中已通过 `pytestmark = pytest.mark.serial` 和显式注释说明原因。

## 四类业务场景

本项目已覆盖四类组合业务场景：

- 环境场景：创建环境 -> 查询 -> 修改 -> 删除
- 代理场景：创建代理 -> 查询详情 -> 修改代理 -> 删除
- 分组场景：创建分组 -> 查询详情 -> 列表回查 -> 删除清理
- 成员场景：创建成员 -> 启用/禁用或改密码 -> 删除成员

这些场景都要求：

- 使用自动创建的数据
- 执行关键节点回查
- 用 `finally` 或 fixture teardown 保证最终清理

## 自动化数据销毁策略

为了保证自动化产生的数据最终会被销毁，项目采用以下规则：

- 每个用例只清理自己创建的资源
- 环境、代理优先走 HTTP API 删除
- 分组、成员在需要时通过 Local API 兜底清理
- 创建后回查，删除后再次回查
- 清理失败尽量暴露诊断信息，避免静默残留

已加固的点包括：

- worker 感知的唯一命名
- 代理可用端口保留
- 成员模块串行化
- 避免筛选类用例误命中其他 worker 数据

## 稳定性保障

当前稳定性策略包括：

- 配置化请求超时
- 配置化重试次数与重试间隔
- 并发和串行阶段拆分执行
- 对成员配额场景做显式串行保护
- 报告、通知、端口从配置读取

执行前建议确认：

- `X-HTTP-KEY` 有效
- `member_api.token` 和 `member_api.id` 已配置
- `local_api.base_url` 和 `local_api.api_key` 可用于清理
- 报告端口未被占用

## 常用文件

- 配置文件：[config/config.yaml](/c:/Users/Administrator/Desktop/api%20project/http_api_project/config/config.yaml)
- 全局 pytest 配置：[conftest.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/conftest.py)
- 执行入口：[run_tests.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/run_tests.py)
- 成员串行模块：[tests/test_member/test_member.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/tests/test_member/test_member.py)
- 唯一测试数据工具：[utils/test_ids.py](/c:/Users/Administrator/Desktop/api%20project/http_api_project/utils/test_ids.py)

## 已知限制

- 成员接口依赖真实团队配额，配额不足时部分创建用例会跳过。
- 分组和成员的部分清理依赖 Local API。
- 真实接口联调需要网络和业务侧可用环境，不能在纯离线环境完整验证。
