"""
BUG-07-03 缺陷复现与回归：业务异常未记录日志

缺陷现象：统一异常处理器只把业务异常翻译成 JSON 返回给前端，
服务端日志中没有任何记录。登录失败、参数校验失败、越权访问等问题
发生后无法通过日志追溯，只能靠用户描述复现。

预期行为：业务异常（含登录失败的 401）至少记录一条 WARNING 日志，
包含请求方法、请求路径、业务码与提示文案；不得记录密码等敏感参数。

运行（项目根目录）：
    python -m unittest tests.unit.test_exp7_exception_log -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from app.dao.student_dao import StudentDao  # noqa: E402
from app.models.student import Student  # noqa: E402
from app.utils.security import hash_password  # noqa: E402

STUDENT_ID = "202301010001"
PASSWORD = "123456"


def make_student() -> Student:
    return Student(
        student_id=STUDENT_ID, name="王小明", gender="男",
        email="wxm@stu.wit.edu.cn", enroll_year=2023, major="软件工程",
        class_name="软工2301", status=1, password_hash=hash_password(PASSWORD)
    )


class BusinessExceptionLoggingTest(unittest.TestCase):
    """BUG-07-03：业务异常必须落日志"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()
        cls.client = cls.app.test_client()

    def test_validation_error_is_logged(self):
        """参数校验 400：应记录 WARNING 日志且包含请求路径"""
        with self.assertLogs(self.app.logger, level="WARNING") as logs:
            resp = self.client.post(
                "/api/auth/login", json={"account": "", "password": "x"}
            )
        self.assertEqual(resp.status_code, 400)
        joined = "\n".join(logs.output)
        self.assertIn("业务异常", joined)
        self.assertIn("/api/auth/login", joined)
        self.assertIn("400", joined)

    def test_login_failure_is_logged(self):
        """登录失败 401：应记录日志，便于异常登录排查"""
        with mock.patch.object(StudentDao, "find_by_id", return_value=make_student()):
            with self.assertLogs(self.app.logger, level="WARNING") as logs:
                resp = self.client.post(
                    "/api/auth/login",
                    json={"account": STUDENT_ID, "password": "wrong123"}
                )
        self.assertEqual(resp.status_code, 401)
        joined = "\n".join(logs.output)
        self.assertIn("401", joined)
        self.assertNotIn("wrong123", joined)  # 日志不得泄露密码

    def test_unknown_exception_still_logged(self):
        """回归：未知异常仍由 500 处理器记录堆栈并返回通用提示"""
        with mock.patch(
            "app.service.auth_service.StudentDao.find_by_id",
            side_effect=RuntimeError("db down")
        ):
            with self.assertLogs(self.app.logger, level="ERROR") as logs:
                resp = self.client.post(
                    "/api/auth/login",
                    json={"account": STUDENT_ID, "password": PASSWORD}
                )
        self.assertEqual(resp.status_code, 500)
        self.assertIn("未处理异常", "\n".join(logs.output))


if __name__ == "__main__":
    unittest.main(verbosity=2)
