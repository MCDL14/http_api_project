"""
Send a Feishu notification for HTTP API test results.
"""
import glob
import json
import os
import socket

import requests

from core import config


def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def load_stats(results_dir: str):
    results = []
    for path in glob.glob(os.path.join(results_dir, "*-result.json")):
        with open(path, encoding="utf-8") as f:
            results.append(json.load(f))

    total = len(results)
    passed = sum(1 for r in results if r.get("status") == "passed")
    failed = sum(1 for r in results if r.get("status") == "failed")
    broken = sum(1 for r in results if r.get("status") == "broken")
    skipped = sum(1 for r in results if r.get("status") == "skipped")
    pass_rate = f"{passed / total * 100:.1f}%" if total else "0%"

    return {
        "total": total,
        "passed": passed,
        "failed": failed,
        "broken": broken,
        "skipped": skipped,
        "pass_rate": pass_rate,
    }


def send_notification():
    config.load()
    webhook_url = config.get("notification", "webhook_url", default="")
    if not webhook_url:
        print("Webhook URL is empty, skip notification")
        return 0

    results_dir = os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        config.get("report", "results_dir", default="reports/allure-results"),
    )
    stats = load_stats(results_dir)
    if stats["total"] == 0:
        print("No test results found, skip notification")
        return 0

    port = int(config.get("report", "port", default=9090))
    report_file = config.get("report", "html_file", default="test_report_v2.html")
    at_open_id = config.get("notification", "at_open_id", default="")
    at_name = config.get("notification", "at_name", default="")
    local_ip = get_local_ip()
    report_url = f"http://{local_ip}:{port}/{report_file}"

    mention = f'<at user_id="{at_open_id}">{at_name}</at>' if at_open_id and at_name else ""
    title = f"HTTP API自动化已完成{mention}"
    text = (
        f"{title}\n"
        f"总用例：{stats['total']}\n"
        f"通过率：{stats['pass_rate']}\n"
        f"通过：{stats['passed']}\n"
        f"失败：{stats['failed']}\n"
        f"异常：{stats['broken']}\n"
        f"跳过：{stats['skipped']}\n"
        f"测试报告链接：{report_url}"
    )

    payload = {"msg_type": "text", "content": {"text": text}}
    try:
        resp = requests.post(
            webhook_url,
            json=payload,
            headers={"Content-Type": "application/json; charset=utf-8"},
            timeout=10,
        )
    except requests.RequestException as exc:
        print(f"Feishu notification failed: {type(exc).__name__}: {exc}")
        return 1

    if resp.status_code == 200 and resp.json().get("code") == 0:
        print("Feishu notification sent")
        return 0
    elif resp.status_code == 200:
        body = resp.json()
        print(f"Feishu notification failed: code={body.get('code')}, msg={body.get('msg')}")
        return 1
    else:
        print(f"Feishu notification failed: HTTP {resp.status_code}")
        return 1


def main() -> int:
    return send_notification()


if __name__ == "__main__":
    raise SystemExit(main())
