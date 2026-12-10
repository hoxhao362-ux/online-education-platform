"""
缺陷回归测试

对应实验六缺陷单中的 DEF-06-01 / 02 / 03 / 04，用于证明修复有效且未引入连带问题。
运行（项目根目录）：
    python -m unittest tests.unit.test_regression_defects -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from flask import session  # noqa: E402

from app import create_app  # noqa: E402
from app.dao.student_dao import StudentDao  # noqa: E402
from app.models.student import Student  # noqa: E402
from app.service.auth_service import AuthService  # noqa: E402
from app.utils.exceptions import DuplicateException, UnauthorizedException  # noqa: E402
from app.utils.security import hash_password  # noqa: E402

STUDENT_ID = "202301010001"
OTHER_STUDENT_ID = "202301010002"
PASSWORD = "123456"


class ProfileEmailRegressionTest(unittest.TestCase):
    """DEF-06-01：个人资料修改邮箱唯一性"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.ctx = self.app.test_request_context()
        self.ctx.push()
        session["user_id"] = STUDENT_ID
        session["role"] = "student"
        session["username"] = STUDENT_ID
        session["name"] = "王小明"
        patcher = mock.patch("app.service.auth_service.commit")
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.ctx.pop)

    def test_duplicate_email_returns_409(self):
        """修改为他人邮箱：返回 409，且不执行更新"""
        other = Student(
            student_id=OTHER_STUDENT_ID, name="赵敏", gender="女",
            email="zhaomin@stu.wit.edu.cn", enroll_year=2023,
            major="软件工程", class_name="软工2301", status=1
        )
        with mock.patch.object(StudentDao, "find_by_email", return_value=other), \
                mock.patch.object(StudentDao, "update_profile") as update:
            with self.assertRaises(DuplicateException) as ctx:
                AuthService.update_profile({"email": "zhaomin@stu.wit.edu.cn"})
        self.assertEqual(ctx.exception.code, 409)
        self.assertEqual(ctx.exception.message, "该邮箱已被使用")
        update.assert_not_called()

    def test_same_email_allowed(self):
        """修改为本人当前邮箱：允许保存"""
        me = Student(
            student_id=STUDENT_ID, name="王小明", gender="男",
            email="wxm@stu.wit.edu.cn", enroll_year=2023,
            major="软件工程", class_name="软工2301", status=1
        )
        with mock.patch.object(StudentDao, "find_by_email", return_value=me), \
                mock.patch.object(StudentDao, "update_profile", return_value=1), \
                mock.patch.object(StudentDao, "find_by_id", return_value=me):
            result = AuthService.update_profile({"email": "wxm@stu.wit.edu.cn"})
        self.assertEqual(result["role"], "student")
        self.assertEqual(result["user"]["student_id"], STUDENT_ID)


class LoginStatusRegressionTest(unittest.TestCase):
    """DEF-06-02：停用学籍学生不允许登录"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.ctx = self.app.test_request_context()
        self.ctx.push()
        self.addCleanup(self.ctx.pop)

    def test_disabled_student_cannot_login(self):
        """学籍状态为 2 的学生登录：返回 401"""
        disabled = Student(
            student_id="202301019999", name="停用学生", gender="男",
            email="disabled@stu.wit.edu.cn", enroll_year=2023,
            major="软件工程", class_name="软工2302", status=2,
            password_hash=hash_password(PASSWORD)
        )
        with mock.patch.object(StudentDao, "find_by_id", return_value=disabled):
            with self.assertRaises(UnauthorizedException) as ctx:
                AuthService.login({"account": "202301019999", "password": PASSWORD})
        self.assertEqual(ctx.exception.code, 401)
        self.assertIn("停用", ctx.exception.message)
        self.assertNotIn("user_id", session)


class HttpMessageRegressionTest(unittest.TestCase):
    """DEF-06-03/04：HTTP 异常提示中文化"""

    @classmethod
    def setUpClass(cls):
        cls.client = create_app().test_client()

    def test_method_not_allowed_chinese(self):
        """不支持的请求方法：405 中文提示"""
        resp = self.client.patch("/api/courses")
        self.assertEqual(resp.status_code, 405)
        self.assertEqual(resp.get_json()["message"], "请求方法不允许")

    def test_unknown_route_chinese(self):
        """不存在的路由：404 中文提示"""
        resp = self.client.get("/api/not-exists")
        self.assertEqual(resp.status_code, 404)
        self.assertEqual(resp.get_json()["message"], "请求的资源不存在")


if __name__ == "__main__":
    unittest.main(verbosity=2)
