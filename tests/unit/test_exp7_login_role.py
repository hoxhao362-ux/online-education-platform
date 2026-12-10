"""
BUG-07-01 缺陷复现与回归：登录身份参数未归一化

缺陷现象：登录页“登录身份”下拉框选择“自动识别”时，选项值为空字符串。
一旦客户端把整个表单原样提交（或第三方调用方显式传 role="" / " Teacher "），
接口会进入“已提供角色”分支并判定角色非法，返回 400，合法账号无法登录。

预期行为：role 缺省、空串、纯空白都应视为“未指定”，按账号格式自动识别；
角色值应忽略首尾空白与大小写。

运行（项目根目录）：
    python -m unittest tests.unit.test_exp7_login_role -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from app.dao.student_dao import StudentDao  # noqa: E402
from app.dao.teacher_dao import TeacherDao  # noqa: E402
from app.models.student import Student  # noqa: E402
from app.models.teacher import Teacher  # noqa: E402
from app.service.auth_service import AuthService  # noqa: E402
from app.utils.exceptions import BusinessException  # noqa: E402
from app.utils.security import hash_password  # noqa: E402

STUDENT_ID = "202301010001"
TEACHER_ID = "T2001"
PASSWORD = "123456"


def make_student() -> Student:
    return Student(
        student_id=STUDENT_ID, name="王小明", gender="男",
        email="wxm@stu.wit.edu.cn", enroll_year=2023, major="软件工程",
        class_name="软工2301", status=1, password_hash=hash_password(PASSWORD)
    )


def make_teacher() -> Teacher:
    return Teacher(
        teacher_id=TEACHER_ID, name="张伟", gender="男", title="教授",
        department="计算机学院", email="zhangwei@wit.edu.cn",
        password_hash=hash_password(PASSWORD)
    )


class LoginRoleNormalizationTest(unittest.TestCase):
    """BUG-07-01：登录身份参数空值与大小写兼容"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.ctx = self.app.test_request_context()
        self.ctx.push()

    def tearDown(self):
        self.ctx.pop()

    def test_blank_role_falls_back_to_auto_detect(self):
        """role=""（自动识别）时应按账号自动识别为学生并登录成功"""
        with mock.patch.object(StudentDao, "find_by_id", return_value=make_student()):
            result = AuthService.login(
                {"account": STUDENT_ID, "password": PASSWORD, "role": ""}
            )
        self.assertEqual(result["role"], "student")
        self.assertEqual(result["user"]["student_id"], STUDENT_ID)

    def test_whitespace_role_falls_back_to_auto_detect(self):
        """role 为纯空白时应视为未指定，而不是非法角色"""
        with mock.patch.object(StudentDao, "find_by_id", return_value=make_student()):
            result = AuthService.login(
                {"account": STUDENT_ID, "password": PASSWORD, "role": "   "}
            )
        self.assertEqual(result["role"], "student")

    def test_role_ignores_case_and_spaces(self):
        """role=" Teacher " 应归一化为 teacher 后正常登录"""
        with mock.patch.object(TeacherDao, "find_by_id", return_value=make_teacher()):
            result = AuthService.login(
                {"account": "t2001", "password": PASSWORD, "role": " Teacher "}
            )
        self.assertEqual(result["role"], "teacher")
        self.assertEqual(result["user"]["teacher_id"], TEACHER_ID)

    def test_invalid_role_still_rejected(self):
        """非法角色仍需拦截（修复不能放宽为任意值）"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login(
                {"account": STUDENT_ID, "password": PASSWORD, "role": "admin"}
            )
        self.assertEqual(ctx.exception.message, "角色只能为 student 或 teacher")


if __name__ == "__main__":
    unittest.main(verbosity=2)
