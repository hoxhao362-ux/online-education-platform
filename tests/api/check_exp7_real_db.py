"""
实验七 BUG 修复验证（真实 SQL Server）

前置条件：本机 SQL Server 实例已启动，.env 指向 edu_platform。
使用真实 DAO + Flask 测试客户端验证三个缺陷修复，并直接查询数据库确认持久化；
验证完成后把演示学生资料恢复原值。

运行（项目根目录）：
    python tests/api/check_exp7_real_db.py
输出：
    tests/reports/experiment7_real_db_verification.json
    tests/reports/experiment7_real_db_verification.txt
"""
import json
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from app.utils.db import get_db  # noqa: E402

REPORT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "reports"
)
STUDENT_ID = "202301010001"
PASSWORD = "123456"


class ListHandler(logging.Handler):
    def __init__(self, bucket):
        super().__init__()
        self.bucket = bucket

    def emit(self, record):
        self.bucket.append(self.format(record))


def db_scalar(sql, params=()):
    cur = get_db().cursor()
    cur.execute(sql, params)
    row = cur.fetchone()
    return row[0] if row else None


def run():
    app = create_app()
    log_lines = []
    handler = ListHandler(log_lines)
    handler.setFormatter(logging.Formatter("%(levelname)s %(message)s"))
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.WARNING)

    client = app.test_client()
    results = {}

    with app.app_context():
        cur = get_db().cursor()
        cur.execute("SELECT @@VERSION, DB_NAME()")
        row = cur.fetchone()
        results["环境"] = {
            "sqlserver": row[0].splitlines()[0],
            "database": row[1],
            "student_rows": db_scalar("SELECT COUNT(*) FROM dbo.student"),
            "teacher_rows": db_scalar("SELECT COUNT(*) FROM dbo.teacher"),
            "course_rows": db_scalar("SELECT COUNT(*) FROM dbo.course"),
        }

        before_major = db_scalar(
            "SELECT major FROM dbo.student WHERE student_id = ?", (STUDENT_ID,))
        before_class = db_scalar(
            "SELECT class_name FROM dbo.student WHERE student_id = ?", (STUDENT_ID,))
        before_email = db_scalar(
            "SELECT email FROM dbo.student WHERE student_id = ?", (STUDENT_ID,))

    # ---------- BUG-07-01：登录角色归一化 ----------
    resp = client.post(
        "/api/auth/login",
        json={"account": STUDENT_ID, "password": PASSWORD, "role": ""},
    )
    body = resp.get_json() or {}
    results["BUG-07-01a role空串自动识别"] = {
        "request": 'POST /api/auth/login role=""',
        "status": resp.status_code,
        "role": (body.get("data") or {}).get("role"),
        "message": body.get("message"),
    }

    resp = client.post(
        "/api/auth/login",
        json={"account": "t2001", "password": PASSWORD, "role": " Teacher "},
    )
    body = resp.get_json() or {}
    results["BUG-07-01b 角色大小写与空白归一化"] = {
        "request": 'POST /api/auth/login account=t2001 role=" Teacher "',
        "status": resp.status_code,
        "role": (body.get("data") or {}).get("role"),
        "message": body.get("message"),
    }

    # ---------- BUG-07-02：真实数据库清空可选字段 ----------
    client.post("/api/auth/login",
                json={"account": STUDENT_ID, "password": PASSWORD})
    resp = client.put("/api/auth/profile",
                      json={"major": "", "class_name": "   ", "email": ""})
    body = resp.get_json() or {}
    user = (body.get("data") or {}).get("user") or {}
    results["BUG-07-02a 清空专业/班级/邮箱"] = {
        "request": 'PUT /api/auth/profile {"major":"","class_name":"   ","email":""}',
        "status": resp.status_code,
        "response_major": user.get("major"),
        "response_class": user.get("class_name"),
        "response_email": user.get("email"),
        "message": body.get("message"),
    }

    with app.app_context():
        results["BUG-07-02b 数据库持久化确认"] = {
            "db_major": db_scalar(
                "SELECT major FROM dbo.student WHERE student_id = ?", (STUDENT_ID,)),
            "db_class": db_scalar(
                "SELECT class_name FROM dbo.student WHERE student_id = ?", (STUDENT_ID,)),
            "db_email": db_scalar(
                "SELECT email FROM dbo.student WHERE student_id = ?", (STUDENT_ID,)),
        }

    # 恢复演示数据
    with app.app_context():
        get_db().cursor().execute(
            "UPDATE dbo.student SET major = ?, class_name = ?, email = ? "
            "WHERE student_id = ?",
            (before_major, before_class, before_email, STUDENT_ID),
        )
        get_db().commit()
        results["BUG-07-02c 演示数据已恢复"] = {
            "major": db_scalar(
                "SELECT major FROM dbo.student WHERE student_id = ?", (STUDENT_ID,)),
            "class_name": db_scalar(
                "SELECT class_name FROM dbo.student WHERE student_id = ?", (STUDENT_ID,)),
            "email": db_scalar(
                "SELECT email FROM dbo.student WHERE student_id = ?", (STUDENT_ID,)),
        }

    # ---------- BUG-07-03：业务异常日志 ----------
    log_lines.clear()
    resp_400 = client.post("/api/auth/login", json={"account": "", "password": "x"})
    resp_401 = client.post("/api/auth/login",
                           json={"account": STUDENT_ID, "password": "wrong123"})
    results["BUG-07-03 业务异常日志"] = {
        "status_400": resp_400.status_code,
        "status_401": resp_401.status_code,
        "log_lines": list(log_lines),
        "password_leaked": any("wrong123" in line for line in log_lines),
    }

    # ---------- 精简回归 ----------
    resp_dup = client.put("/api/auth/profile",
                          json={"email": "zhaomin@stu.wit.edu.cn"})
    resp_404 = client.get("/api/not-exists")
    resp_405 = client.patch("/api/courses")
    results["回归"] = {
        "duplicate_email_status": resp_dup.status_code,
        "duplicate_email_message": (resp_dup.get_json() or {}).get("message"),
        "404_message": (resp_404.get_json() or {}).get("message"),
        "405_message": (resp_405.get_json() or {}).get("message"),
    }

    app.logger.removeHandler(handler)
    return results


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    data = run()

    json_path = os.path.join(REPORT_DIR, "experiment7_real_db_verification.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

    lines = ["实验七 BUG 修复验证（真实 SQL Server）", "=" * 62]
    for name, item in data.items():
        lines.append(name)
        for key, value in item.items():
            if key == "log_lines":
                lines.append("  log_lines:")
                lines.extend(f"    {line}" for line in value)
            else:
                lines.append(f"  {key}: {value}")
        lines.append("")
    text_path = os.path.join(REPORT_DIR, "experiment7_real_db_verification.txt")
    with open(text_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print("\n".join(lines))
    print(f"JSON 证据: {json_path}")


if __name__ == "__main__":
    main()
