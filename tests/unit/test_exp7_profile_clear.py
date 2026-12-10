"""
BUG-07-02 缺陷复现与回归：个人资料可选字段无法清空

缺陷现象：个人中心把“专业、班级、邮箱、职称、院系”等可选字段清空后保存，
页面提交的是空字符串，但 get_string(required=False) 会把空串当作“未提交”
直接返回 None，Service 随后认为没有任何修改字段并返回 400，或静默保留原值，
用户无法清空已有内容。

预期行为：字段未出现 = 不修改；字段显式提交空串 = 清空（写 NULL）；
姓名为必填字段，提交空串应明确提示“姓名不能为空”。

运行（项目根目录）：
    python -m unittest tests.unit.test_exp7_profile_clear -v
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
from app.utils.exceptions import BusinessException, DuplicateException  # noqa: E402

STUDENT_ID = "202301010001"
OTHER_STUDENT_ID = "202301010002"
TEACHER_ID = "T2001"


def make_student(student_id=STUDENT_ID, email="wxm@stu.wit.edu.cn") -> Student:
    return Student(
        student_id=student_id, name="王小明", gender="男", email=email,
        enroll_year=2023, major="软件工程", class_name="软工2301", status=1
    )


def make_teacher() -> Teacher:
    return Teacher(
        teacher_id=TEACHER_ID, name="张伟", gender="男", title="教授",
        department="计算机学院", email="zhangwei@wit.edu.cn"
    )


class ProfileOptionalFieldClearTest(unittest.TestCase):
    """BUG-07-02：可选字段显式置空应写 NULL"""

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

    def test_student_clears_major_and_class(self):
        """学生清空专业与班级：应向 DAO 传递 None，而不是忽略字段"""
        with mock.patch.object(StudentDao, "find_by_id", return_value=make_student()), \
                mock.patch.object(StudentDao, "update_profile") as update:
            AuthService.update_profile({"major": "", "class_name": "   "})
        update.assert_called_once_with(
            STUDENT_ID, {"major": None, "class_name": None}
        )

    def test_student_clears_email_without_unique_check(self):
        """学生清空邮箱：跳过唯一性查询，直接写 NULL"""
        with mock.patch.object(StudentDao, "find_by_id", return_value=make_student(email=None)), \
                mock.patch.object(StudentDao, "find_by_email") as find_email, \
                mock.patch.object(StudentDao, "update_profile") as update:
            AuthService.update_profile({"email": ""})
        find_email.assert_not_called()
        update.assert_called_once_with(STUDENT_ID, {"email": None})

    def test_teacher_clears_title_and_department(self):
        """教师清空职称与院系：同样应写入 NULL"""
        session["user_id"] = TEACHER_ID
        session["role"] = "teacher"
        with mock.patch.object(TeacherDao, "find_by_id", return_value=make_teacher()), \
                mock.patch.object(TeacherDao, "update_profile") as update:
            AuthService.update_profile({"title": "", "department": ""})
        update.assert_called_once_with(
            TEACHER_ID, {"title": None, "department": None}
        )

    def test_blank_name_rejected(self):
        """姓名是必填字段，显式清空应提示不能为空"""
        with self.assertRaises(BusinessException) as ctx:
            AuthService.update_profile({"name": ""})
        self.assertEqual(ctx.exception.message, "姓名不能为空")

    def test_duplicate_email_still_rejected(self):
        """回归：填写他人邮箱仍返回 409，且不执行更新"""
        other = make_student(student_id=OTHER_STUDENT_ID, email="zhaomin@stu.wit.edu.cn")
        with mock.patch.object(StudentDao, "find_by_email", return_value=other), \
                mock.patch.object(StudentDao, "update_profile") as update:
            with self.assertRaises(DuplicateException) as ctx:
                AuthService.update_profile({"email": "zhaomin@stu.wit.edu.cn"})
        self.assertEqual(ctx.exception.code, 409)
        update.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
