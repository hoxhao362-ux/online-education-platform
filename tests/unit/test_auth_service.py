"""
登录模块单元测试（Service 层 + 校验/密码工具）

说明：本平台后端为 Python Flask，单元测试采用与 JUnit 同属 xUnit 家族的
unittest 框架，测试思想、断言方式与 JUnit 完全一致（一组用例对应一个 test 方法）。
DAO 使用 unittest.mock 打桩，因此本文件不依赖数据库，可离线重复执行。

运行（项目根目录）：
    python -m unittest tests.unit.test_auth_service -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from flask import session  # noqa: E402

from app import create_app  # noqa: E402
from app.dao.student_dao import StudentDao  # noqa: E402
from app.dao.teacher_dao import TeacherDao  # noqa: E402
from app.models.student import Student  # noqa: E402
from app.models.teacher import Teacher  # noqa: E402
from app.service.auth_service import AuthService  # noqa: E402
from app.utils.exceptions import BusinessException, UnauthorizedException  # noqa: E402
from app.utils.security import hash_password, verify_password  # noqa: E402
from app.utils import validators  # noqa: E402

STUDENT_ID = "202301010002"
TEACHER_ID = "T2001"
PASSWORD = "123456"


def make_student(password: str = PASSWORD) -> Student:
    """构造带真实 bcrypt 哈希的学生对象（等价于数据库中的一行）"""
    return Student(
        student_id=STUDENT_ID, name="赵敏", gender="女", email="zhaomin@wit.edu.cn",
        enroll_year=2023, major="软件工程", class_name="软工2302",
        status=1, password_hash=hash_password(password)
    )


def make_teacher(password: str = PASSWORD) -> Teacher:
    """构造带真实 bcrypt 哈希的教师对象"""
    return Teacher(
        teacher_id=TEACHER_ID, name="张伟", gender="男", title="教授",
        department="计算机学院", email="zhangwei@wit.edu.cn",
        password_hash=hash_password(password)
    )


class AuthServiceLoginTest(unittest.TestCase):
    """登录业务规则单元测试：正常流程 + 等价类 + 边界值 + 异常分支"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        # 每个用例独立的应用上下文，保证 Session 互不影响
        self.ctx = self.app.test_request_context()
        self.ctx.push()

    def tearDown(self):
        self.ctx.pop()

    # ---------- 正常等价类 ----------
    def test_01_student_login_success(self):
        """TC-U-01 学生正常登录：返回 student 角色并写入 Session"""
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student()) as dao:
            result = AuthService.login({"account": STUDENT_ID, "password": PASSWORD})

        self.assertEqual(result["role"], "student")
        self.assertEqual(result["user"]["name"], "赵敏")
        self.assertNotIn("password_hash", result["user"])
        self.assertEqual(session["user_id"], STUDENT_ID)
        self.assertEqual(session["role"], "student")
        dao.assert_called_once_with(STUDENT_ID)

    def test_02_teacher_login_success(self):
        """TC-U-02 教师正常登录：工号小写自动归一化为大写"""
        with mock.patch.object(TeacherDao, "find_by_id",
                               return_value=make_teacher()) as dao:
            result = AuthService.login({"account": "t2001", "password": PASSWORD})

        self.assertEqual(result["role"], "teacher")
        self.assertEqual(result["user"]["teacher_id"], TEACHER_ID)
        dao.assert_called_once_with(TEACHER_ID)
        self.assertEqual(session["user_id"], TEACHER_ID)

    def test_03_login_with_explicit_role(self):
        """TC-U-03 显式指定角色：role=student 时按学生校验"""
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student()):
            result = AuthService.login(
                {"account": STUDENT_ID, "password": PASSWORD, "role": "student"}
            )
        self.assertEqual(result["role"], "student")

    def test_04_account_with_spaces_trimmed(self):
        """TC-U-04 账号首尾空格自动去除后可正常登录"""
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student()):
            result = AuthService.login(
                {"account": f"  {STUDENT_ID}  ", "password": PASSWORD}
            )
        self.assertEqual(result["role"], "student")

    # ---------- 空值与异常等价类 ----------
    def test_05_empty_account(self):
        """TC-U-05 账号为空：提示“账号不能为空”，不写 Session"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"account": "", "password": PASSWORD})
        self.assertEqual(ctx.exception.message, "账号不能为空")
        self.assertNotIn("user_id", session)

    def test_06_blank_account(self):
        """TC-U-06 账号全为空格：与空账号等价，视为非法"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"account": "    ", "password": PASSWORD})
        self.assertEqual(ctx.exception.message, "账号不能为空")

    def test_07_empty_password(self):
        """TC-U-07 密码为空：提示“密码不能为空”"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"account": STUDENT_ID, "password": ""})
        self.assertEqual(ctx.exception.message, "密码不能为空")

    def test_08_missing_account_key(self):
        """TC-U-08 请求缺少账号字段：按空值处理"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"password": PASSWORD})
        self.assertEqual(ctx.exception.message, "账号不能为空")

    def test_09_account_not_exists(self):
        """TC-U-09 账号不存在：401 且提示不暴露账号是否存在"""
        with mock.patch.object(StudentDao, "find_by_id", return_value=None):
            with self.assertRaises(UnauthorizedException) as ctx:
                AuthService.login({"account": STUDENT_ID, "password": PASSWORD})
        self.assertEqual(ctx.exception.code, 401)
        self.assertEqual(ctx.exception.message, "账号或密码错误")

    def test_10_wrong_password(self):
        """TC-U-10 密码错误：与账号不存在返回完全相同的提示"""
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student()):
            with self.assertRaises(UnauthorizedException) as ctx:
                AuthService.login({"account": STUDENT_ID, "password": "wrong123"})
        self.assertEqual(ctx.exception.code, 401)
        self.assertEqual(ctx.exception.message, "账号或密码错误")
        self.assertNotIn("user_id", session)

    def test_11_invalid_role(self):
        """TC-U-11 角色非法：只能为 student / teacher"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login(
                {"account": STUDENT_ID, "password": PASSWORD, "role": "admin"}
            )
        self.assertEqual(ctx.exception.message, "角色只能为 student 或 teacher")

    def test_12_corrupted_password_hash(self):
        """TC-U-12 数据库哈希损坏：校验失败返回 401，不抛底层异常"""
        broken = make_student()
        broken.password_hash = "not-a-bcrypt-hash"
        with mock.patch.object(StudentDao, "find_by_id", return_value=broken):
            with self.assertRaises(UnauthorizedException):
                AuthService.login({"account": STUDENT_ID, "password": PASSWORD})

    # ---------- 边界值 ----------
    def test_13_account_too_long(self):
        """TC-U-13 账号 13 位（上边界外）：长度校验拦截"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"account": "2023010100020", "password": PASSWORD})
        self.assertIn("1~12", ctx.exception.message)

    def test_14_account_max_length(self):
        """TC-U-14 账号 12 位（上边界）：长度合法，进入业务校验"""
        account = "202301010002"
        self.assertEqual(len(account), 12)
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student()):
            result = AuthService.login({"account": account, "password": PASSWORD})
        self.assertEqual(result["role"], "student")

    def test_15_password_min_boundary(self):
        """TC-U-15 密码 1 位（接口层下边界）：长度合法"""
        password = "a"
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student(password)):
            result = AuthService.login({"account": STUDENT_ID, "password": password})
        self.assertEqual(result["role"], "student")

    def test_16_password_max_boundary(self):
        """TC-U-16 密码 32 位（上边界）：合法"""
        password = "a1" + "x" * 30
        self.assertEqual(len(password), 32)
        with mock.patch.object(StudentDao, "find_by_id",
                               return_value=make_student(password)):
            result = AuthService.login({"account": STUDENT_ID, "password": password})
        self.assertEqual(result["role"], "student")

    def test_17_password_too_long(self):
        """TC-U-17 密码 33 位（上边界外）：长度校验拦截"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"account": STUDENT_ID, "password": "a1" + "x" * 31})
        self.assertIn("1~32", ctx.exception.message)

    # ---------- 安全性 ----------
    def test_18_sql_injection_account(self):
        """TC-U-18 SQL 注入账号：按工号处理且查询落空，返回 401"""
        with mock.patch.object(TeacherDao, "find_by_id",
                               return_value=None) as teacher_dao:
            with self.assertRaises(UnauthorizedException):
                AuthService.login({"account": "' OR 1=1--", "password": "x"})
        teacher_dao.assert_called_once()

    def test_19_non_string_account(self):
        """TC-U-19 账号为数字类型：参数类型错误返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.login({"account": 202301010002, "password": PASSWORD})
        self.assertEqual(ctx.exception.message, "账号必须为字符串")


class SecurityUtilsTest(unittest.TestCase):
    """密码哈希与参数校验工具单元测试"""

    def test_verify_password_roundtrip(self):
        """TC-U-20 bcrypt 哈希可正确校验，且哈希不含明文"""
        hashed = hash_password(PASSWORD)
        self.assertTrue(hashed.startswith("$2b$"))
        self.assertNotIn(PASSWORD, hashed)
        self.assertTrue(verify_password(PASSWORD, hashed))
        self.assertFalse(verify_password("wrong123", hashed))

    def test_verify_password_invalid_input(self):
        """TC-U-21 空密码 / 非法哈希：安全返回 False"""
        self.assertFalse(verify_password("", "$2b$fake"))
        self.assertFalse(verify_password(PASSWORD, ""))
        self.assertFalse(verify_password(PASSWORD, "broken"))

    def test_get_string_boundaries(self):
        """TC-U-22 字符串长度边界：1 位合法、超长拦截"""
        self.assertEqual(validators.get_string({"k": "a"}, "k", "字段", max_len=1), "a")
        with self.assertRaises(BusinessException) as ctx:
            validators.get_string({"k": "ab"}, "k", "字段", max_len=1)
        self.assertIn("1~1", ctx.exception.message)

    def test_get_string_optional_missing(self):
        """TC-U-23 可选字段缺省：返回 None 而不是抛异常"""
        self.assertIsNone(
            validators.get_string({}, "k", "字段", required=False, max_len=10)
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)

