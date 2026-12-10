"""
实验七 BUG 修复功能验证脚本（接口级）

复用 tests/api/stub_server.py 的内存 DAO 装配，通过 Flask 测试客户端
直接验证三个缺陷修复后的真实 HTTP 行为，并采集业务异常日志。

运行（项目根目录）：
    python tests/api/check_exp7_bugs.py
输出：
    tests/reports/experiment7_api_verification.json
    tests/reports/experiment7_api_verification.txt
"""
import json
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from tests.api.stub_server import build_app  # noqa: E402

REPORT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports"
)


class ListHandler(logging.Handler):
    """把日志记录收集到列表，便于写入证据文件"""

    def __init__(self, bucket):
        super().__init__()
        self.bucket = bucket

    def emit(self, record):
        self.bucket.append(self.format(record))


def run():
    app = build_app()
    log_lines = []
    handler = ListHandler(log_lines)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.WARNING)

    client = app.test_client()
    results = {}

    # ---------- BUG-07-01：登录身份参数归一化 ----------
    resp = client.post(
        "/api/auth/login",
        json={"account": "202301010001", "password": "123456", "role": ""},
    )
    results["BUG-07-01a role为空串自动识别"] = {
        "request": 'POST /api/auth/login role=""',
        "status": resp.status_code,
        "role": (resp.get_json().get("data") or {}).get("role"),
        "message": resp.get_json().get("message"),
    }

    resp = client.post(
        "/api/auth/login",
        json={"account": "t2001", "password": "123456", "role": " Teacher "},
    )
    results["BUG-07-01b 角色大小写与空白归一化"] = {
        "request": 'POST /api/auth/login account=t2001 role=" Teacher "',
        "status": resp.status_code,
        "role": (resp.get_json().get("data") or {}).get("role"),
        "message": resp.get_json().get("message"),
    }

    # ---------- BUG-07-02：个人资料可选字段清空 ----------
    client.post(
        "/api/auth/login",
        json={"account": "202301010001", "password": "123456"},
    )
    resp = client.put(
        "/api/auth/profile", json={"major": "", "class_name": "   "}
    )
    data = resp.get_json().get("data") or {}
    user = data.get("user") or {}
    results["BUG-07-02a 学生清空专业与班级"] = {
        "request": 'PUT /api/auth/profile {"major":"","class_name":"   "}',
        "status": resp.status_code,
        "major": user.get("major"),
        "class_name": user.get("class_name"),
        "message": resp.get_json().get("message"),
    }

    # 再次查询确认已持久化为 NULL（内存仓库）
    resp_me = client.get("/api/auth/me")
    me = (resp_me.get_json().get("data") or {}).get("user") or {}
    results["BUG-07-02b 重新查询确认清空结果"] = {
        "request": "GET /api/auth/me",
        "status": resp_me.status_code,
        "major": me.get("major"),
        "class_name": me.get("class_name"),
    }

    # 回归：清空邮箱不应触发唯一性查询，也不应报错
    resp = client.put("/api/auth/profile", json={"email": ""})
    results["BUG-07-02c 清空邮箱回归"] = {
        "request": 'PUT /api/auth/profile {"email":""}',
        "status": resp.status_code,
        "email": ((resp.get_json().get("data") or {}).get("user") or {}).get("email"),
        "message": resp.get_json().get("message"),
    }

    # 回归：重复邮箱仍应 409
    resp = client.put(
        "/api/auth/profile", json={"email": "zhaomin@stu.wit.edu.cn"}
    )
    results["回归 重复邮箱仍返回409"] = {
        "request": 'PUT /api/auth/profile email=zhaomin@stu.wit.edu.cn',
        "status": resp.status_code,
        "message": resp.get_json().get("message"),
    }

    # ---------- BUG-07-03：业务异常日志 ----------
    log_lines.clear()
    resp_400 = client.post(
        "/api/auth/login", json={"account": "", "password": "x"}
    )
    resp_401 = client.post(
        "/api/auth/login",
        json={"account": "202301010001", "password": "wrong123"},
    )
    results["BUG-07-03 业务异常日志"] = {
        "request": "POST /api/auth/login（空账号 / 错误密码）",
        "status_400": resp_400.status_code,
        "status_401": resp_401.status_code,
        "log_lines": list(log_lines),
        "password_leaked": any("wrong123" in line for line in log_lines),
    }

    # ---------- 精简回归：HTTP 异常中文提示 ----------
    resp_404 = client.get("/api/not-exists")
    resp_405 = client.patch("/api/courses")
    results["回归 HTTP异常中文提示"] = {
        "404": {"status": resp_404.status_code,
                "message": resp_404.get_json().get("message")},
        "405": {"status": resp_405.status_code,
                "message": resp_405.get_json().get("message")},
    }

    app.logger.removeHandler(handler)
    return results


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    data = run()

    json_path = os.path.join(REPORT_DIR, "experiment7_api_verification.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    lines = ["实验七 BUG 修复接口验证结果", "=" * 60]
    for name, item in data.items():
        lines.append(name)
        for key, value in item.items():
            if key == "log_lines":
                lines.append("  log_lines:")
                lines.extend(f"    {line}" for line in value)
            else:
                lines.append(f"  {key}: {value}")
        lines.append("")

    text_path = os.path.join(REPORT_DIR, "experiment7_api_verification.txt")
    with open(text_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("\n".join(lines))
    print(f"JSON 证据: {json_path}")


if __name__ == "__main__":
    main()
