"""
选课 Service 单元测试

覆盖正常选课、默认学期/考试类型、课程不存在、课程下架、重复选课与参数校验。
DAO 用 mock 替换，不依赖数据库。

运行（项目根目录）：
    python -m unittest tests.unit.test_enrollment_service -v
"""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from app.dao.course_dao import CourseDao  # noqa: E402
from app.dao.score_dao import ScoreDao  # noqa: E402
from app.models.course import Course  # noqa: E402
from app.models.score import Score  # noqa: E402
from app.service.enrollment_service import EnrollmentService  # noqa: E402
from app.utils.exceptions import (  # noqa: E402
    BusinessException, DuplicateException, NotFoundException
)

STUDENT_ID = "202301010002"
COURSE_ID = "C003"


def make_course(status=1):
    return Course(
        course_id=COURSE_ID, course_name="数据结构", credit=4.0, hours=64,
        course_type="必修", dept="计算机学院", teacher_id="T2001", status=status
    )


def make_selection(score=None):
    return Score(
        student_id=STUDENT_ID, course_id=COURSE_ID, term="2025-2026-1",
        exam_type="期末", score=score
    )


class EnrollmentServiceTest(unittest.TestCase):
    """选课 Service 单元测试"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.ctx = self.app.test_request_context()
        self.ctx.push()
        patcher = mock.patch("app.service.enrollment_service.commit")
        self.commit = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.ctx.pop)

    def test_01_enroll_success_default_term(self):
        """TC-U-E01 正常选课：学期与考试类型取配置默认值"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "find_by_course_term", return_value=None), \
                mock.patch.object(ScoreDao, "create_selection", return_value=1) as create:
            result = EnrollmentService.enroll(STUDENT_ID, {"course_id": COURSE_ID})

        self.assertEqual(result["course_id"], COURSE_ID)
        self.assertEqual(result["term"], "2025-2026-1")
        self.assertEqual(result["exam_type"], "期末")
        self.assertIsNone(result["score"])
        create.assert_called_once_with(STUDENT_ID, COURSE_ID, "2025-2026-1", "期末")
        self.commit.assert_called_once()

    def test_02_enroll_explicit_term_and_exam(self):
        """TC-U-E02 显式指定学期与考试类型：按传入值写入"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "find_by_course_term", return_value=None), \
                mock.patch.object(ScoreDao, "create_selection", return_value=1) as create:
            result = EnrollmentService.enroll(STUDENT_ID, {
                "course_id": COURSE_ID.lower(),
                "term": "2026-2027-1",
                "exam_type": "期中"
            })
        self.assertEqual(result["course_id"], COURSE_ID)
        self.assertEqual(result["term"], "2026-2027-1")
        self.assertEqual(result["exam_type"], "期中")
        create.assert_called_once_with(STUDENT_ID, COURSE_ID, "2026-2027-1", "期中")

    def test_03_enroll_course_not_found(self):
        """TC-U-E03 选课课程不存在：返回 404"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=None):
            with self.assertRaises(NotFoundException) as ctx:
                EnrollmentService.enroll(STUDENT_ID, {"course_id": "C404"})
        self.assertEqual(ctx.exception.code, 404)

    def test_04_enroll_closed_course(self):
        """TC-U-E04 选课已下架课程：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course(status=0)):
            with self.assertRaises(BusinessException) as ctx:
                EnrollmentService.enroll(STUDENT_ID, {"course_id": COURSE_ID})
        self.assertIn("已下架", ctx.exception.message)

    def test_05_enroll_duplicate(self):
        """TC-U-E05 同一学期重复选课：返回 409"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "find_by_course_term",
                                  return_value=make_selection()):
            with self.assertRaises(DuplicateException) as ctx:
                EnrollmentService.enroll(STUDENT_ID, {"course_id": COURSE_ID})
        self.assertEqual(ctx.exception.code, 409)
        self.assertIn("重复选课", ctx.exception.message)

    def test_06_enroll_invalid_course_id(self):
        """TC-U-E06 课程号格式非法：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            EnrollmentService.enroll(STUDENT_ID, {"course_id": "!"})
        self.assertIn("课程号", ctx.exception.message)

    def test_07_enroll_missing_course_id(self):
        """TC-U-E07 缺少课程号：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            EnrollmentService.enroll(STUDENT_ID, {})
        self.assertEqual(ctx.exception.message, "课程号不能为空")

    def test_08_enroll_invalid_term(self):
        """TC-U-E08 学期格式非法：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            EnrollmentService.enroll(STUDENT_ID, {
                "course_id": COURSE_ID, "term": "2025-2026-3"
            })
        self.assertIn("学期格式", ctx.exception.message)

    def test_09_enroll_invalid_exam_type(self):
        """TC-U-E09 考试类型非法：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            EnrollmentService.enroll(STUDENT_ID, {
                "course_id": COURSE_ID, "exam_type": "月考"
            })
        self.assertIn("考试类型", ctx.exception.message)

    def test_10_list_my_courses(self):
        """TC-U-E10 查询本人已选课程：直接返回 DAO 结果"""
        rows = [{"course_id": COURSE_ID, "score": None}]
        with mock.patch.object(ScoreDao, "list_courses_by_student",
                               return_value=rows) as dao:
            result = EnrollmentService.list_my_courses(STUDENT_ID)
        self.assertEqual(result, rows)
        dao.assert_called_once_with(STUDENT_ID)


if __name__ == "__main__":
    unittest.main(verbosity=2)
