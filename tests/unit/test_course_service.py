"""
课程管理 Service 单元测试

覆盖课程列表、详情、新增、编辑、删除的正常流程与异常分支；
DAO 全部用 mock 替换，不依赖数据库，可离线重复执行。

运行（项目根目录）：
    python -m unittest tests.unit.test_course_service -v
"""
import os
import sys
import unittest
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from app.dao.course_dao import CourseDao  # noqa: E402
from app.models.course import Course  # noqa: E402
from app.service.course_service import CourseService  # noqa: E402
from app.utils.exceptions import (  # noqa: E402
    BusinessException, ConflictException, DuplicateException,
    ForbiddenException, NotFoundException
)

TEACHER_ID = "T2001"
OTHER_TEACHER_ID = "T2002"
COURSE_ID = "C900"


def make_course(teacher_id=TEACHER_ID, course_id=COURSE_ID, status=1):
    return Course(
        course_id=course_id, course_name="测试课程", credit=Decimal("2.5"),
        hours=32, course_type="选修", dept="计算机学院", prereq_id=None,
        teacher_id=teacher_id, status=status
    )


def course_detail(course_id=COURSE_ID, teacher_id=TEACHER_ID):
    return {
        "course_id": course_id, "course_name": "测试课程", "credit": 2.5,
        "hours": 32, "course_type": "选修", "dept": "计算机学院",
        "prereq_id": None, "teacher_id": teacher_id,
        "teacher_name": "张伟", "status": 1, "created_at": None
    }


def valid_payload(**overrides):
    data = {
        "course_id": COURSE_ID, "course_name": "测试课程", "credit": 2.5,
        "hours": 32, "course_type": "选修", "dept": "计算机学院"
    }
    data.update(overrides)
    return data


class CourseServiceTest(unittest.TestCase):
    """课程 Service 单元测试"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.ctx = self.app.test_request_context()
        self.ctx.push()
        patcher = mock.patch("app.service.course_service.commit")
        self.commit = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.ctx.pop)

    # ---------- 查询 ----------
    def test_01_list_courses_passes_filters(self):
        """TC-U-C01 课程列表：查询条件原样传给 DAO"""
        with mock.patch.object(CourseDao, "list", return_value=[{"course_id": "C001"}]) as dao:
            rows = CourseService.list_courses(keyword="数据", teacher_id=TEACHER_ID, status=1)
        self.assertEqual(len(rows), 1)
        dao.assert_called_once_with(keyword="数据", teacher_id=TEACHER_ID, status=1)

    def test_02_get_course_success(self):
        """TC-U-C02 课程详情：课程存在时返回详情"""
        with mock.patch.object(CourseDao, "find_detail", return_value=course_detail()):
            detail = CourseService.get_course(COURSE_ID.lower())
        self.assertEqual(detail["course_id"], COURSE_ID)

    def test_03_get_course_not_found(self):
        """TC-U-C03 课程详情：课程不存在返回 404"""
        with mock.patch.object(CourseDao, "find_detail", return_value=None):
            with self.assertRaises(NotFoundException) as ctx:
                CourseService.get_course("C404")
        self.assertEqual(ctx.exception.code, 404)

    def test_04_get_course_invalid_id(self):
        """TC-U-C04 课程详情：非法课程号被格式校验拦截"""
        with self.assertRaises(BusinessException) as ctx:
            CourseService.get_course("!")
        self.assertIn("课程号", ctx.exception.message)

    def test_05_list_teacher_courses(self):
        """TC-U-C05 教师本人课程：包含已下架课程"""
        with mock.patch.object(CourseDao, "list", return_value=[]) as dao:
            CourseService.list_teacher_courses(TEACHER_ID)
        dao.assert_called_once_with(teacher_id=TEACHER_ID)

    # ---------- 新增 ----------
    def test_06_create_course_success(self):
        """TC-U-C06 新增课程：教师身份写入、默认开课状态、提交事务"""
        with mock.patch.object(CourseDao, "exists", return_value=False), \
                mock.patch.object(CourseDao, "create", return_value=1) as create, \
                mock.patch.object(CourseDao, "find_detail", return_value=course_detail()):
            result = CourseService.create_course(TEACHER_ID, valid_payload())

        self.assertEqual(result["teacher_id"], TEACHER_ID)
        course = create.call_args.args[0]
        self.assertEqual(course.teacher_id, TEACHER_ID)
        self.assertEqual(course.status, 1)
        self.assertEqual(course.credit, Decimal("2.5"))
        self.commit.assert_called_once()

    def test_07_create_course_duplicate(self):
        """TC-U-C07 新增课程：课程号已存在返回 409"""
        with mock.patch.object(CourseDao, "exists", return_value=True):
            with self.assertRaises(DuplicateException) as ctx:
                CourseService.create_course(TEACHER_ID, valid_payload())
        self.assertEqual(ctx.exception.code, 409)

    def test_08_create_course_credit_min_boundary(self):
        """TC-U-C08 学分下边界 0.1：合法"""
        with mock.patch.object(CourseDao, "exists", return_value=False), \
                mock.patch.object(CourseDao, "create"), \
                mock.patch.object(CourseDao, "find_detail", return_value=course_detail()):
            CourseService.create_course(TEACHER_ID, valid_payload(credit=0.1))

    def test_09_create_course_credit_below_min(self):
        """TC-U-C09 学分 0（下边界外）：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            CourseService.create_course(TEACHER_ID, valid_payload(credit=0))
        self.assertIn("0.1", ctx.exception.message)

    def test_10_create_course_credit_above_max(self):
        """TC-U-C10 学分 10.1（上边界外）：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            CourseService.create_course(TEACHER_ID, valid_payload(credit=10.1))
        self.assertIn("10", ctx.exception.message)

    def test_11_create_course_hours_below_min(self):
        """TC-U-C11 学时 0（下边界外）：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            CourseService.create_course(TEACHER_ID, valid_payload(hours=0))
        self.assertIn("1", ctx.exception.message)

    def test_12_create_course_hours_above_max(self):
        """TC-U-C12 学时 1001（上边界外）：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            CourseService.create_course(TEACHER_ID, valid_payload(hours=1001))
        self.assertIn("1000", ctx.exception.message)

    def test_13_create_course_invalid_type(self):
        """TC-U-C13 课程类型非法：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            CourseService.create_course(TEACHER_ID, valid_payload(course_type="公选"))
        self.assertIn("必修/选修/实践", ctx.exception.message)

    def test_14_create_course_prereq_self(self):
        """TC-U-C14 先修课程为自身：返回 400"""
        with mock.patch.object(CourseDao, "exists", return_value=False):
            with self.assertRaises(BusinessException) as ctx:
                CourseService.create_course(
                    TEACHER_ID, valid_payload(prereq_id=COURSE_ID)
                )
        self.assertIn("不能是课程本身", ctx.exception.message)

    def test_15_create_course_prereq_missing(self):
        """TC-U-C15 先修课程不存在：返回 404"""
        def exists(course_id):
            return course_id == "C001"  # 新课程号不存在，先修课也不存在

        with mock.patch.object(CourseDao, "exists", side_effect=exists):
            with self.assertRaises(NotFoundException) as ctx:
                CourseService.create_course(
                    TEACHER_ID, valid_payload(prereq_id="C404")
                )
        self.assertEqual(ctx.exception.code, 404)

    def test_16_create_course_status_zero(self):
        """TC-U-C16 新增下架课程：status=0 合法"""
        with mock.patch.object(CourseDao, "exists", return_value=False), \
                mock.patch.object(CourseDao, "create") as create, \
                mock.patch.object(CourseDao, "find_detail", return_value=course_detail()):
            CourseService.create_course(TEACHER_ID, valid_payload(status=0))
        self.assertEqual(create.call_args.args[0].status, 0)

    # ---------- 编辑 ----------
    def test_17_update_course_success(self):
        """TC-U-C17 编辑本人课程：只更新提交的字段"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(CourseDao, "update", return_value=1) as update, \
                mock.patch.object(CourseDao, "find_detail", return_value=course_detail()):
            result = CourseService.update_course(
                TEACHER_ID, COURSE_ID, {"credit": 3.0, "course_type": "必修"}
            )
        self.assertEqual(result["course_id"], COURSE_ID)
        update.assert_called_once_with(
            COURSE_ID, {"credit": Decimal("3.0"), "course_type": "必修"}
        )
        self.commit.assert_called_once()

    def test_18_update_course_not_found(self):
        """TC-U-C18 编辑不存在课程：返回 404"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=None):
            with self.assertRaises(NotFoundException):
                CourseService.update_course(TEACHER_ID, COURSE_ID, {"credit": 3})

    def test_19_update_course_not_owner(self):
        """TC-U-C19 编辑他人课程：返回 403"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()):
            with self.assertRaises(ForbiddenException) as ctx:
                CourseService.update_course(OTHER_TEACHER_ID, COURSE_ID, {"credit": 3})
        self.assertEqual(ctx.exception.code, 403)

    def test_20_update_course_empty_fields(self):
        """TC-U-C20 编辑课程未提交任何字段：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()):
            with self.assertRaises(BusinessException) as ctx:
                CourseService.update_course(TEACHER_ID, COURSE_ID, {})
        self.assertIn("没有需要修改的字段", ctx.exception.message)

    def test_21_update_course_invalid_type(self):
        """TC-U-C21 编辑课程类型非法：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()):
            with self.assertRaises(BusinessException):
                CourseService.update_course(
                    TEACHER_ID, COURSE_ID, {"course_type": "公选"}
                )

    def test_22_update_course_prereq_self(self):
        """TC-U-C22 编辑时先修课设为自身：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()):
            with self.assertRaises(BusinessException) as ctx:
                CourseService.update_course(
                    TEACHER_ID, COURSE_ID, {"prereq_id": COURSE_ID}
                )
        self.assertIn("不能是课程本身", ctx.exception.message)

    # ---------- 删除 ----------
    def test_23_delete_course_success(self):
        """TC-U-C23 删除无选课记录的本人课程：成功"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(CourseDao, "count_scores", return_value=0), \
                mock.patch.object(CourseDao, "count_prereq_refs", return_value=0), \
                mock.patch.object(CourseDao, "delete", return_value=1) as delete:
            result = CourseService.delete_course(TEACHER_ID, COURSE_ID)
        self.assertEqual(result["course_id"], COURSE_ID)
        delete.assert_called_once_with(COURSE_ID)
        self.commit.assert_called_once()

    def test_24_delete_course_not_found(self):
        """TC-U-C24 删除不存在课程：返回 404"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=None):
            with self.assertRaises(NotFoundException):
                CourseService.delete_course(TEACHER_ID, COURSE_ID)

    def test_25_delete_course_not_owner(self):
        """TC-U-C25 删除他人课程：返回 403"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()):
            with self.assertRaises(ForbiddenException):
                CourseService.delete_course(OTHER_TEACHER_ID, COURSE_ID)

    def test_26_delete_course_with_scores(self):
        """TC-U-C26 删除已有选课/成绩的课程：返回 409"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(CourseDao, "count_scores", return_value=3):
            with self.assertRaises(ConflictException) as ctx:
                CourseService.delete_course(TEACHER_ID, COURSE_ID)
        self.assertEqual(ctx.exception.code, 409)
        self.assertIn("不能删除", ctx.exception.message)

    def test_27_delete_course_referenced_as_prereq(self):
        """TC-U-C27 删除已被设为先修课的课程：返回 409"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(CourseDao, "count_scores", return_value=0), \
                mock.patch.object(CourseDao, "count_prereq_refs", return_value=2):
            with self.assertRaises(ConflictException):
                CourseService.delete_course(TEACHER_ID, COURSE_ID)


if __name__ == "__main__":
    unittest.main(verbosity=2)
