"""
缺陷复现与回归验证脚本

对同一组请求在缺陷修复前后各执行一次，用于留存“修复前失败、修复后通过”的证据。
运行前需先启动 tests/api/stub_server.py。

用法：
    python tests/api/check_defects.py tests/reports/experiment6_defect_before.json
    python tests/api/check_defects.py tests/reports/experiment6_defect_after.json
"""
import json
import sys

import requests

BASE_URL = "http://127.0.0.1:5000"


def login(session, account, password="123456"):
    return session.post(
        f"{BASE_URL}/api/auth/login",
        json={"account": account, "password": password},
        timeout=5
    )


def run():
    results = {}

    # DEF-06-02：停用学籍学生登录
    session = requests.Session()
    resp = login(session, "202301019999")
    results["DEF-06-02 停用学生登录"] = {
        "request": "POST /api/auth/login {account: 202301019999}",
        "status": resp.status_code,
        "message": resp.json().get("message")
    }

    # DEF-06-01：修改资料为他人邮箱
    session = requests.Session()
    login(session, "202301010001")
    resp = session.put(
        f"{BASE_URL}/api/auth/profile",
        json={"email": "zhaomin@stu.wit.edu.cn"},
        timeout=5
    )
    results["DEF-06-01 资料修改重复邮箱"] = {
        "request": "PUT /api/auth/profile {email: zhaomin@stu.wit.edu.cn}",
        "status": resp.status_code,
        "message": resp.json().get("message")
    }

    # DEF-06-03：不支持的请求方法提示
    resp = session.patch(f"{BASE_URL}/api/courses", timeout=5)
    results["DEF-06-03 405 提示文案"] = {
        "request": "PATCH /api/courses",
        "status": resp.status_code,
        "message": resp.json().get("message")
    }

    # DEF-06-04：不存在的路由提示
    resp = session.get(f"{BASE_URL}/api/not-exists", timeout=5)
    results["DEF-06-04 404 提示文案"] = {
        "request": "GET /api/not-exists",
        "status": resp.status_code,
        "message": resp.json().get("message")
    }
    return results


if __name__ == "__main__":
    output = sys.argv[1] if len(sys.argv) > 1 else "defect_result.json"
    data = run()
    with open(output, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    for name, item in data.items():
        print(f"{name}: HTTP {item['status']} - {item['message']}")
