"""
测试报告生成器 V2
读取 reports/allure-results 下的 JSON 数据，生成独立 HTML 测试报告。
支持：筛选/折叠、深色模式切换、失败用例高亮、请求/响应详情展开。

用法：python generate_report_v2.py
输出：reports/test_report_v2.html
"""
import json
import glob
import os
import math
import platform
from collections import defaultdict
from datetime import datetime, timezone, timedelta

# ── 配置 ──────────────────────────────────────────────────────
RESULTS_DIR = os.path.join(os.path.dirname(__file__), "reports", "allure-results")
OUTPUT_FILE = os.path.join(os.path.dirname(__file__), "reports", "test_report_v2.html")
TZ = timezone(timedelta(hours=8))

PROJECT_NAME = "DICloak HTTP API 接口测试报告"
PROJECT_VERSION = "2.8.15"


# ── 数据读取 ──────────────────────────────────────────────────
def load_results():
    results = []
    for path in glob.glob(os.path.join(RESULTS_DIR, "*-result.json")):
        with open(path, encoding="utf-8") as f:
            results.append(json.load(f))
    return results


def load_containers():
    containers = []
    for path in glob.glob(os.path.join(RESULTS_DIR, "*-container.json")):
        with open(path, encoding="utf-8") as f:
            containers.append(json.load(f))
    return containers


def load_attachment(source):
    """尝试读取附件 JSON 内容"""
    path = os.path.join(RESULTS_DIR, source)
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                raw = f.read()
            try:
                return json.dumps(json.loads(raw), indent=2, ensure_ascii=False)
            except Exception:
                return raw
        except Exception:
            pass
    return None


def collect_steps_with_attachments(raw_steps, prefix=""):
    steps_info = []

    def walk(steps, current_prefix=""):
        for step in steps or []:
            step_name = step.get("name", "")
            display_name = step_name
            if current_prefix and step_name:
                display_name = f"{current_prefix} > {step_name}"
            elif current_prefix:
                display_name = current_prefix

            attachments = []
            for att in step.get("attachments", []):
                att_content = load_attachment(att.get("source", ""))
                if att_content is not None:
                    attachments.append({
                        "name": att.get("name", ""),
                        "content": att_content,
                    })

            start = step.get("start", 0)
            stop = step.get("stop", 0)
            if attachments:
                steps_info.append({
                    "name": display_name,
                    "status": step.get("status", ""),
                    "duration_ms": stop - start if stop and start else 0,
                    "attachments": attachments,
                })

            walk(step.get("steps", []), display_name)

    walk(raw_steps, prefix)
    return steps_info


def build_fixture_steps_map(containers):
    fixture_steps = defaultdict(lambda: {"before": [], "after": []})

    for container in containers:
        before_steps = []
        after_steps = []

        for record in container.get("befores", []):
            before_steps.extend(collect_steps_with_attachments([record], prefix="Before"))

        for record in container.get("afters", []):
            after_steps.extend(collect_steps_with_attachments([record], prefix="After"))

        for child_uuid in container.get("children", []):
            fixture_steps[child_uuid]["before"].extend(before_steps)
            fixture_steps[child_uuid]["after"].extend(after_steps)

    return fixture_steps


def get_label(result, label_name, default="未分类"):
    for lab in result.get("labels", []):
        if lab.get("name") == label_name:
            return lab.get("value", default)
    return default


def parse_results(results, fixture_steps_map=None):
    """按 epic > feature 分组，附带步骤和附件信息"""
    fixture_steps_map = fixture_steps_map or {}
    groups = {}
    for r in results:
        epic = get_label(r, "epic")
        feature = get_label(r, "feature")
        story = get_label(r, "story", "")
        status = r.get("status", "unknown")
        start = r.get("start", 0)
        stop = r.get("stop", 0)
        duration_ms = stop - start if stop and start else 0
        name = r.get("name", "")
        msg = ""
        trace = ""
        sd = r.get("statusDetails")
        if sd:
            msg = sd.get("message", "") or ""
            trace = sd.get("trace", "") or ""

        # 提取步骤中的请求/响应附件
        fixture_steps = fixture_steps_map.get(r.get("uuid", ""), {})
        steps_info = []
        steps_info.extend(fixture_steps.get("before", []))
        steps_info.extend(collect_steps_with_attachments(r.get("steps", [])))
        steps_info.extend(fixture_steps.get("after", []))

        severity = "normal"
        for lab in r.get("labels", []):
            if lab.get("name") == "severity":
                severity = lab.get("value", "normal")

        item = {
            "name": name,
            "story": story,
            "status": status,
            "duration_ms": duration_ms,
            "message": msg,
            "trace": trace,
            "steps": steps_info,
            "severity": severity,
            "fullName": r.get("fullName", ""),
        }
        groups.setdefault(epic, {}).setdefault(feature, []).append(item)

    for epic in groups:
        for feature in groups[epic]:
            groups[epic][feature].sort(key=lambda x: x["story"])
    return groups


def compute_stats(results):
    total = len(results)
    passed = sum(1 for r in results if r.get("status") == "passed")
    failed = sum(1 for r in results if r.get("status") == "failed")
    broken = sum(1 for r in results if r.get("status") == "broken")
    skipped = sum(1 for r in results if r.get("status") == "skipped")
    xfailed = sum(1 for r in results if r.get("status") in ("xfailed", "xfail"))
    unknown = total - passed - failed - broken - skipped - xfailed

    starts = [r["start"] for r in results if r.get("start")]
    stops = [r["stop"] for r in results if r.get("stop")]
    if starts and stops:
        total_ms = max(stops) - min(starts)
        total_s = total_ms / 1000
        if total_s < 60:
            run_time = f"{total_s:.1f}s"
        else:
            m = int(total_s // 60)
            s = total_s % 60
            run_time = f"{m}分{s:.0f}秒"
        start_time = datetime.fromtimestamp(min(starts) / 1000, tz=TZ).strftime("%Y-%m-%d %H:%M:%S")
        end_time = datetime.fromtimestamp(max(stops) / 1000, tz=TZ).strftime("%Y-%m-%d %H:%M:%S")
    else:
        run_time = "-"
        start_time = "-"
        end_time = "-"

    pass_rate = f"{passed / total * 100:.1f}" if total else "0"
    return {
        "total": total, "passed": passed, "failed": failed, "broken": broken,
        "skipped": skipped, "xfailed": xfailed, "unknown": unknown,
        "pass_rate": pass_rate, "run_time": run_time,
        "start_time": start_time, "end_time": end_time,
    }


# ── 辅助函数 ──────────────────────────────────────────────────
def fmt_duration(ms):
    if ms < 1000:
        return f"{ms}ms"
    s = ms / 1000
    if s < 60:
        return f"{s:.1f}s"
    m = int(s // 60)
    s = s % 60
    return f"{m}m {s:.0f}s"


def escape_html(text):
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def escape_js(text):
    return text.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")


STATUS_ICON = {
    "passed": "&#10004;",
    "failed": "&#10008;",
    "broken": "&#9888;",
    "skipped": "&#8722;",
    "xfailed": "&#10004;",
    "xfail": "&#10004;",
}

STATUS_CN = {
    "passed": "通过",
    "failed": "失败",
    "broken": "异常",
    "skipped": "跳过",
    "xfailed": "预期失败",
    "xfail": "预期失败",
}


# ── SVG 环形图 ────────────────────────────────────────────────
def svg_donut(stats, size=200):
    slices = [
        ("passed", stats["passed"], "#22c55e"),
        ("failed", stats["failed"], "#ef4444"),
        ("broken", stats["broken"], "#f97316"),
        ("skipped", stats["skipped"], "#3b82f6"),
        ("xfailed", stats["xfailed"], "#eab308"),
        ("unknown", stats["unknown"], "#9ca3af"),
    ]
    slices = [(n, c, col) for n, c, col in slices if c > 0]
    total = stats["total"]
    if total == 0:
        return ""

    r_outer = size / 2
    r_inner = r_outer * 0.6
    cx, cy = r_outer, r_outer
    paths = []
    start_angle = -90

    for name, count, color in slices:
        angle = count / total * 360
        end_angle = start_angle + angle
        large = 1 if angle > 180 else 0

        if angle >= 359.99:
            paths.append(
                f'<circle cx="{cx}" cy="{cy}" r="{r_outer}" fill="{color}"/>'
                f'<circle cx="{cx}" cy="{cy}" r="{r_inner}" fill="var(--bg-card)"/>'
            )
        else:
            cos_s = math.cos(math.radians(start_angle))
            sin_s = math.sin(math.radians(start_angle))
            cos_e = math.cos(math.radians(end_angle))
            sin_e = math.sin(math.radians(end_angle))

            ox1 = cx + r_outer * cos_s
            oy1 = cy + r_outer * sin_s
            ox2 = cx + r_outer * cos_e
            oy2 = cy + r_outer * sin_e
            ix1 = cx + r_inner * cos_e
            iy1 = cy + r_inner * sin_e
            ix2 = cx + r_inner * cos_s
            iy2 = cy + r_inner * sin_s

            d = (
                f"M {ox1:.2f},{oy1:.2f} "
                f"A {r_outer},{r_outer} 0 {large} 1 {ox2:.2f},{oy2:.2f} "
                f"L {ix1:.2f},{iy1:.2f} "
                f"A {r_inner},{r_inner} 0 {large} 0 {ix2:.2f},{iy2:.2f} Z"
            )
            paths.append(f'<path d="{d}" fill="{color}"/>')
        start_angle = end_angle

    svg = f'<svg width="{size}" height="{size}" viewBox="0 0 {size} {size}" xmlns="http://www.w3.org/2000/svg">'
    svg += "".join(paths)
    # 中心文字
    svg += f'<text x="{cx}" y="{cy - 8}" text-anchor="middle" font-size="28" font-weight="700" fill="var(--text-primary)">{stats["pass_rate"]}%</text>'
    svg += f'<text x="{cx}" y="{cy + 16}" text-anchor="middle" font-size="12" fill="var(--text-secondary)">通过率</text>'
    svg += "</svg>"
    return svg


# ── HTML 生成 ─────────────────────────────────────────────────
def generate_html(stats, groups):
    os_info = platform.platform()
    py_ver = platform.python_version()
    now = datetime.now(tz=TZ).strftime("%Y-%m-%d %H:%M:%S")

    # 模块统计行
    module_rows = ""
    for epic in sorted(groups.keys()):
        features = groups[epic]
        m_total = sum(len(items) for items in features.values())
        m_passed = sum(1 for items in features.values() for i in items if i["status"] == "passed")
        m_failed = sum(1 for items in features.values() for i in items if i["status"] in ("failed", "broken"))
        m_skip = sum(1 for items in features.values() for i in items if i["status"] in ("skipped", "xfailed", "xfail"))
        m_rate = f"{m_passed / m_total * 100:.1f}" if m_total else "0"
        bar_w = f"{m_passed / m_total * 100:.0f}" if m_total else "0"
        module_rows += f"""<tr>
            <td class="font-medium">{epic}</td><td>{m_total}</td>
            <td class="c-green">{m_passed}</td><td class="c-red">{m_failed}</td><td class="c-blue">{m_skip}</td>
            <td><div class="rate-bar"><div class="rate-fill" style="width:{bar_w}%"></div></div><span class="rate-text">{m_rate}%</span></td>
        </tr>"""

    # 用例详情
    detail_id = 0
    detail_sections = ""
    for epic in sorted(groups.keys()):
        features = groups[epic]
        epic_total = sum(len(items) for items in features.values())
        epic_passed = sum(1 for items in features.values() for i in items if i["status"] == "passed")

        detail_sections += f"""
        <div class="epic-block">
            <div class="epic-header" onclick="toggleEpic(this)">
                <span class="arrow">&#9660;</span>
                <span class="epic-name">{epic}</span>
                <span class="epic-stats">{epic_passed}/{epic_total} 通过</span>
            </div>
            <div class="epic-body">
        """

        for feature in sorted(features.keys()):
            items = features[feature]
            detail_sections += f'<div class="feature-label">{feature}</div>'
            detail_sections += '<table class="detail-table"><thead><tr><th style="width:36px">#</th><th>用例名称</th><th style="width:80px">级别</th><th style="width:80px">状态</th><th style="width:80px">耗时</th><th style="width:40px"></th></tr></thead><tbody>'

            for idx, item in enumerate(items, 1):
                detail_id += 1
                row_cls = " row-fail" if item["status"] in ("failed", "broken") else ""
                status_cls = item["status"] if item["status"] in ("passed", "failed", "broken", "skipped") else "xfailed" if item["status"] in ("xfailed", "xfail") else "unknown"
                status_cn = STATUS_CN.get(item["status"], item["status"])
                status_icon = STATUS_ICON.get(item["status"], "?")
                display_name = item["story"] if item["story"] else item["name"]
                sev_label = {"blocker": "阻塞", "critical": "严重", "normal": "普通", "minor": "次要", "trivial": "轻微"}.get(item["severity"], item["severity"])

                has_detail = bool(item["message"] or item["steps"])
                toggle_btn = f'<button class="btn-expand" onclick="toggleDetail(\'d{detail_id}\')">&#9776;</button>' if has_detail else ""

                detail_sections += f'<tr class="{row_cls}"><td class="c-muted">{idx}</td><td>{escape_html(display_name)}</td><td><span class="sev sev-{item["severity"]}">{sev_label}</span></td><td><span class="st st-{status_cls}">{status_icon} {status_cn}</span></td><td class="c-muted">{fmt_duration(item["duration_ms"])}</td><td>{toggle_btn}</td></tr>'

                if has_detail:
                    detail_sections += f'<tr class="detail-row" id="d{detail_id}" style="display:none"><td></td><td colspan="5"><div class="detail-content">'
                    if item["message"]:
                        first_line = escape_html(item["message"].split("\n")[0][:500])
                        detail_sections += f'<div class="err-msg">{first_line}</div>'
                    for step in item["steps"]:
                        for att in step["attachments"]:
                            att_block_class = "att-block att-response" if att["name"] == "Response" else "att-block"
                            detail_sections += (
                                f'<div class="{att_block_class}"><div class="att-label">'
                                f'{escape_html(step["name"])} ({fmt_duration(step["duration_ms"])}) - {escape_html(att["name"])}'
                                f'</div><pre class="att-pre">{escape_html(att["content"])}</pre></div>'
                            )
                    detail_sections += '</div></td></tr>'

            detail_sections += '</tbody></table>'
        detail_sections += '</div></div>'

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{PROJECT_NAME}</title>
<style>
:root {{
    --bg-page: #f0f2f5;
    --bg-card: #ffffff;
    --bg-header: #1e293b;
    --bg-hover: #f8fafc;
    --bg-code: #f1f5f9;
    --text-primary: #1e293b;
    --text-secondary: #64748b;
    --text-muted: #94a3b8;
    --border: #e2e8f0;
    --green: #22c55e;
    --red: #ef4444;
    --orange: #f97316;
    --blue: #3b82f6;
    --yellow: #eab308;
    --shadow: 0 1px 3px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
}}
[data-theme="dark"] {{
    --bg-page: #0f172a;
    --bg-card: #1e293b;
    --bg-header: #0f172a;
    --bg-hover: #334155;
    --bg-code: #334155;
    --text-primary: #f1f5f9;
    --text-secondary: #94a3b8;
    --text-muted: #64748b;
    --border: #334155;
    --shadow: 0 1px 3px rgba(0,0,0,0.3);
}}
* {{ margin:0; padding:0; box-sizing:border-box; }}
body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Noto Sans SC", sans-serif; background:var(--bg-page); color:var(--text-primary); line-height:1.6; transition: background .3s, color .3s; }}
.wrap {{ max-width:1140px; margin:0 auto; padding:20px; }}

/* 顶栏 */
.topbar {{ background:var(--bg-header); color:#fff; padding:28px 32px; border-radius:12px; margin-bottom:24px; display:flex; justify-content:space-between; align-items:flex-start; }}
.topbar h1 {{ font-size:24px; font-weight:700; margin-bottom:6px; }}
.topbar-meta {{ font-size:13px; color:rgba(255,255,255,.65); display:flex; gap:24px; flex-wrap:wrap; }}
.topbar-right {{ display:flex; gap:8px; align-items:flex-start; }}
.btn-theme {{ background:rgba(255,255,255,.15); border:none; color:#fff; padding:6px 14px; border-radius:6px; cursor:pointer; font-size:13px; }}
.btn-theme:hover {{ background:rgba(255,255,255,.25); }}
.btn-theme.is-active {{ background:rgba(255,255,255,.3); }}

/* 筛选栏 */
.filter-bar {{ display:flex; gap:8px; margin-bottom:20px; flex-wrap:wrap; }}
.filter-btn {{ padding:6px 16px; border-radius:20px; border:1px solid var(--border); background:var(--bg-card); color:var(--text-secondary); cursor:pointer; font-size:13px; transition:.2s; }}
.filter-btn:hover, .filter-btn.active {{ background:var(--bg-header); color:#fff; border-color:var(--bg-header); }}
[data-theme="dark"] .filter-btn:hover, [data-theme="dark"] .filter-btn.active {{ background:#3b82f6; border-color:#3b82f6; }}

/* 卡片 */
.card {{ background:var(--bg-card); border-radius:10px; box-shadow:var(--shadow); margin-bottom:20px; overflow:hidden; }}
.card-title {{ padding:14px 20px; font-size:15px; font-weight:600; border-bottom:1px solid var(--border); display:flex; align-items:center; gap:8px; }}
.card-title::before {{ content:''; width:4px; height:16px; background:var(--blue); border-radius:2px; display:inline-block; }}
.card-body {{ padding:16px 20px; }}

/* 概览网格 */
.overview {{ display:grid; grid-template-columns: 200px 1fr; gap:24px; align-items:center; }}
.stat-grid {{ display:grid; grid-template-columns:repeat(3,1fr); gap:12px; }}
.stat-item {{ background:var(--bg-page); border-radius:8px; padding:16px; text-align:center; }}
.stat-item .num {{ font-size:32px; font-weight:700; }}
.stat-item .lbl {{ font-size:12px; color:var(--text-muted); margin-top:2px; }}
.c-green {{ color:var(--green); }}
.c-red {{ color:var(--red); }}
.c-blue {{ color:var(--blue); }}
.c-orange {{ color:var(--orange); }}
.c-muted {{ color:var(--text-muted); }}

/* 图例 */
.legend {{ display:flex; gap:14px; justify-content:center; margin-top:10px; flex-wrap:wrap; }}
.legend span {{ font-size:12px; color:var(--text-secondary); display:flex; align-items:center; gap:4px; }}
.ldot {{ width:10px; height:10px; border-radius:50%; display:inline-block; }}

/* 模块汇总表 */
.mod-table {{ width:100%; border-collapse:collapse; }}
.mod-table th {{ text-align:left; padding:10px 16px; font-size:12px; color:var(--text-muted); font-weight:600; border-bottom:2px solid var(--border); text-transform:uppercase; }}
.mod-table td {{ padding:10px 16px; border-bottom:1px solid var(--border); font-size:14px; }}
.font-medium {{ font-weight:500; }}
.rate-bar {{ display:inline-block; width:80px; height:8px; background:var(--bg-page); border-radius:4px; overflow:hidden; vertical-align:middle; }}
.rate-fill {{ height:100%; background:var(--green); border-radius:4px; transition:width .6s ease; }}
.rate-text {{ margin-left:8px; font-size:13px; font-weight:600; }}

/* 章节正文 */
.section-body p {{ margin-bottom:8px; font-size:14px; }}
.section-body ul {{ margin:4px 0 8px 20px; font-size:14px; }}
.section-body li {{ margin-bottom:4px; }}

/* 环境信息 */
.env-grid {{ display:grid; grid-template-columns:100px 1fr; gap:4px 16px; font-size:14px; }}
.env-grid .lk {{ color:var(--text-muted); }}

/* Epic 块 */
.epic-block {{ margin-bottom:16px; }}
.epic-header {{ display:flex; align-items:center; gap:8px; padding:12px 20px; background:var(--bg-card); border-radius:10px; box-shadow:var(--shadow); cursor:pointer; user-select:none; }}
.epic-header:hover {{ background:var(--bg-hover); }}
.epic-header .arrow {{ font-size:12px; color:var(--text-muted); transition:transform .2s; }}
.epic-header.collapsed .arrow {{ transform:rotate(-90deg); }}
.epic-name {{ font-size:16px; font-weight:600; flex:1; }}
.epic-stats {{ font-size:13px; color:var(--text-muted); }}
.epic-body {{ padding:8px 0 0 0; }}
.feature-label {{ padding:8px 20px; font-size:13px; font-weight:500; color:var(--text-secondary); background:var(--bg-card); border-radius:8px 8px 0 0; margin-top:8px; border-bottom:1px solid var(--border); }}

/* 用例明细表 */
.detail-table {{ width:100%; border-collapse:collapse; background:var(--bg-card); }}
.detail-table th {{ text-align:left; padding:8px 16px; font-size:11px; color:var(--text-muted); font-weight:500; text-transform:uppercase; border-bottom:1px solid var(--border); }}
.detail-table td {{ padding:10px 16px; border-bottom:1px solid var(--border); font-size:14px; }}
.detail-table tbody tr:hover {{ background:var(--bg-hover); }}
.row-fail {{ background: rgba(239,68,68,0.05) !important; }}
[data-theme="dark"] .row-fail {{ background: rgba(239,68,68,0.1) !important; }}

/* 状态标签 */
.st {{ font-size:12px; font-weight:500; white-space:nowrap; }}
.st-passed {{ color:var(--green); }}
.st-failed {{ color:var(--red); }}
.st-broken {{ color:var(--orange); }}
.st-skipped {{ color:var(--blue); }}
.st-xfailed {{ color:var(--yellow); }}

/* 严重级别 */
.sev {{ font-size:11px; padding:2px 8px; border-radius:4px; }}
.sev-blocker {{ background:rgba(239,68,68,.1); color:var(--red); }}
.sev-critical {{ background:rgba(249,115,22,.1); color:var(--orange); }}
.sev-normal {{ background:rgba(59,130,246,.1); color:var(--blue); }}
.sev-minor {{ background:rgba(148,163,184,.1); color:var(--text-muted); }}
.sev-trivial {{ background:rgba(148,163,184,.1); color:var(--text-muted); }}

/* 展开按钮 */
.btn-expand {{ border:none; background:none; cursor:pointer; color:var(--text-muted); font-size:14px; padding:2px 6px; border-radius:4px; }}
.btn-expand:hover {{ background:var(--bg-page); color:var(--text-primary); }}

/* 详情行 */
.detail-content {{ padding:8px 0; }}
.err-msg {{ background:rgba(239,68,68,.06); color:var(--red); padding:8px 12px; border-radius:6px; font-size:13px; font-family:monospace; margin-bottom:8px; word-break:break-all; }}
.att-block {{ margin-bottom:8px; }}
.att-response {{ display:none; }}
body.show-response .att-response {{ display:block; }}
.att-label {{ font-size:12px; color:var(--text-muted); margin-bottom:4px; }}
.att-pre {{ background:var(--bg-code); padding:10px 12px; border-radius:6px; font-size:12px; overflow-x:auto; max-height:300px; overflow-y:auto; white-space:pre-wrap; word-break:break-all; }}

/* 页脚 */
.footer {{ text-align:center; color:var(--text-muted); font-size:12px; padding:24px 0 12px; }}

@media (max-width:768px) {{
    .overview {{ grid-template-columns:1fr; }}
    .stat-grid {{ grid-template-columns:repeat(2,1fr); }}
    .topbar {{ flex-direction:column; gap:12px; }}
    .topbar-right {{ align-self:flex-end; }}
}}
</style>
</head>
<body>
<div class="wrap">

    <!-- 顶栏 -->
    <div class="topbar">
        <div>
            <h1>{PROJECT_NAME}</h1>
            <div class="topbar-meta">
                <span>v{PROJECT_VERSION}</span>
                <span>{stats['start_time']} ~ {stats['end_time']}</span>
                <span>耗时 {stats['run_time']}</span>
            </div>
        </div>
        <div class="topbar-right">
            <button class="btn-theme" id="btn-response" onclick="toggleResponseVisibility()">显示响应</button>
            <button class="btn-theme" id="btn-theme-toggle" onclick="toggleTheme()">&#9790; 深色模式</button>
        </div>
    </div>

    <!-- 一、测试概述 -->
    <div class="card">
        <div class="card-title">一、测试概述</div>
        <div class="card-body section-body">
            <p><strong>1. 项目背景</strong></p>
            <p>DICloak 是一款多账号防关联浏览器，提供 HTTP API 接口用于环境管理、代理配置、成员管理、环境分组等远程操作。
            本次测试针对 HTTP API 的全部开放接口进行自动化验证，覆盖 4 大功能模块共 {stats['total']} 个测试用例。</p>
            <br>
            <p><strong>2. 测试目的</strong></p>
            <ul>
                <li>验证 HTTP API 各接口功能是否符合接口文档要求</li>
                <li>验证接口参数校验、异常处理、业务逻辑的正确性</li>
                <li>验证接口响应数据结构和字段值的准确性</li>
            </ul>
            <br>
            <p><strong>3. 测试范围</strong></p>
            <ul>
                <li>功能模块：代理管理、环境分组管理、环境管理、成员管理</li>
                <li>测试类型：HTTP 接口测试（远程 API）</li>
            </ul>
        </div>
    </div>

    <!-- 二、测试环境 -->
    <div class="card">
        <div class="card-title">二、测试环境</div>
        <div class="card-body">
            <div class="env-grid">
                <span class="lk">操作系统</span><span>{os_info}</span>
                <span class="lk">Python</span><span>{py_ver}</span>
                <span class="lk">测试框架</span><span>pytest + requests + allure-pytest</span>
                <span class="lk">被测地址</span><span>https://app.dicloak.com</span>
                <span class="lk">认证方式</span><span>X-HTTP-KEY（成员 API 使用 URL 参数 token + id）</span>
                <span class="lk">报告生成</span><span>{now}</span>
            </div>
        </div>
    </div>

    <!-- 三、测试依据 -->
    <div class="card">
        <div class="card-title">三、测试依据</div>
        <div class="card-body section-body">
            <ul>
                <li>DICloak HTTP API 接口文档（代理管理、环境管理、成员管理、环境分组）</li>
                <li>测试用例设计文档（等价类划分 + 边界值 + 场景法）</li>
            </ul>
        </div>
    </div>

    <!-- 四、测试方法与策略 -->
    <div class="card">
        <div class="card-title">四、测试方法与策略</div>
        <div class="card-body section-body">
            <ul>
                <li><strong>接口测试</strong>：基于 HTTP 协议，对每个 API 端点进行请求/响应验证</li>
                <li><strong>等价类划分</strong>：对输入参数按有效/无效等价类设计用例</li>
                <li><strong>边界值分析</strong>：对分页参数、端口范围等边界条件进行验证</li>
                <li><strong>场景法</strong>：设计 E2E 全生命周期用例（创建→查询→修改→删除）</li>
                <li><strong>回归测试</strong>：全量自动化用例回归，确保修复不引入新问题</li>
            </ul>
        </div>
    </div>

    <!-- 五、筛选栏 -->
    <div class="filter-bar">
        <button class="filter-btn active" onclick="filterStatus('all',this)">全部 ({stats['total']})</button>
        <button class="filter-btn" onclick="filterStatus('passed',this)">通过 ({stats['passed']})</button>
        <button class="filter-btn" onclick="filterStatus('failed',this)">失败 ({stats['failed']})</button>
        <button class="filter-btn" onclick="filterStatus('broken',this)">异常 ({stats['broken']})</button>
        <button class="filter-btn" onclick="filterStatus('skipped',this)">跳过 ({stats['skipped']})</button>
        <button class="filter-btn" onclick="filterStatus('xfailed',this)">预期失败 ({stats['xfailed']})</button>
    </div>

    <!-- 五、测试结果总览 -->
    <div class="card">
        <div class="card-title">五、测试结果总览</div>
        <div class="card-body">
            <div class="overview">
                <div style="text-align:center">
                    {svg_donut(stats, 180)}
                    <div class="legend">
                        <span><span class="ldot" style="background:#22c55e"></span>通过</span>
                        <span><span class="ldot" style="background:#ef4444"></span>失败</span>
                        <span><span class="ldot" style="background:#f97316"></span>异常</span>
                        <span><span class="ldot" style="background:#3b82f6"></span>跳过</span>
                        <span><span class="ldot" style="background:#eab308"></span>预期失败</span>
                    </div>
                </div>
                <div class="stat-grid">
                    <div class="stat-item"><div class="num">{stats['total']}</div><div class="lbl">总用例</div></div>
                    <div class="stat-item"><div class="num c-green">{stats['passed']}</div><div class="lbl">通过</div></div>
                    <div class="stat-item"><div class="num c-green">{stats['pass_rate']}%</div><div class="lbl">通过率</div></div>
                    <div class="stat-item"><div class="num c-red">{stats['failed']}</div><div class="lbl">失败</div></div>
                    <div class="stat-item"><div class="num c-orange">{stats['broken']}</div><div class="lbl">异常</div></div>
                    <div class="stat-item"><div class="num c-blue">{stats['skipped']}</div><div class="lbl">跳过</div></div>
                </div>
            </div>
        </div>
    </div>

    <!-- 六、各模块测试统计 -->
    <div class="card">
        <div class="card-title">六、各模块测试统计</div>
        <div class="card-body" style="padding:0;">
            <table class="mod-table">
                <thead><tr><th>功能模块</th><th>总数</th><th>通过</th><th>失败</th><th>跳过</th><th>通过率</th></tr></thead>
                <tbody>{module_rows}</tbody>
            </table>
        </div>
    </div>

    <!-- 七、用例执行明细 -->
    <div class="card" style="background:transparent;box-shadow:none;padding:0;">
        <div class="card-title" style="background:var(--bg-card);border-radius:10px;">七、用例执行明细</div>
    </div>
    {detail_sections}

    <div class="footer">DICloak HTTP API 自动化测试报告 &mdash; generate_report_v2.py 生成</div>
</div>

<script>
// 深色模式
function toggleTheme() {{
    const html = document.documentElement;
    const btn = document.getElementById('btn-theme-toggle');
    if (html.getAttribute('data-theme') === 'dark') {{
        html.removeAttribute('data-theme');
        btn.innerHTML = '&#9790; 深色模式';
    }} else {{
        html.setAttribute('data-theme', 'dark');
        btn.innerHTML = '&#9788; 浅色模式';
    }}
}}

function toggleResponseVisibility() {{
    const body = document.body;
    const btn = document.getElementById('btn-response');
    const isVisible = body.classList.toggle('show-response');
    btn.textContent = isVisible ? '隐藏响应' : '显示响应';
    btn.classList.toggle('is-active', isVisible);
}}

// 折叠 epic
function toggleEpic(el) {{
    el.classList.toggle('collapsed');
    const body = el.nextElementSibling;
    body.style.display = body.style.display === 'none' ? '' : 'none';
}}

// 展开详情
function toggleDetail(id) {{
    const row = document.getElementById(id);
    row.style.display = row.style.display === 'none' ? '' : 'none';
}}

// 筛选状态
function filterStatus(status, btn) {{
    document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');

    document.querySelectorAll('.detail-table tbody tr').forEach(tr => {{
        if (tr.classList.contains('detail-row')) return;
        if (status === 'all') {{
            tr.style.display = '';
        }} else {{
            const st = tr.querySelector('.st');
            if (!st) return;
            const cls = Array.from(st.classList);
            const match = cls.some(c => c === 'st-' + status);
            tr.style.display = match ? '' : 'none';
            // 隐藏对应详情行
            const next = tr.nextElementSibling;
            if (next && next.classList.contains('detail-row')) {{
                next.style.display = 'none';
            }}
        }}
    }});
}}
</script>
</body>
</html>"""
    return html


# ── 主流程 ────────────────────────────────────────────────────
def main():
    results = load_results()
    if not results:
        print(f"未找到测试结果文件，请确认目录：{RESULTS_DIR}")
        return

    containers = load_containers()
    fixture_steps_map = build_fixture_steps_map(containers)
    stats = compute_stats(results)
    groups = parse_results(results, fixture_steps_map)
    html = generate_html(stats, groups)

    os.makedirs(os.path.dirname(OUTPUT_FILE), exist_ok=True)
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)

    print(f"报告已生成：{OUTPUT_FILE}")
    print(f"总计 {stats['total']} 条 | 通过 {stats['passed']} | 失败 {stats['failed']} | 异常 {stats['broken']} | 跳过 {stats['skipped']} | 预期失败 {stats['xfailed']} | 通过率 {stats['pass_rate']}%")


if __name__ == "__main__":
    main()
