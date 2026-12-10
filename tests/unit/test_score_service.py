"""
成绩管理 Service 单元测试

覆盖成绩录入、修改、学生成绩单、教师课程统计以及权限、选课前置、分数边界。
DAO 用 mock 替换，不依赖数据库。

运行（项目根目录）：
    python -m unittest tests.unit.test_score_service -v
"""
import os
import sys
import unittest
from decimal import Decimal
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from app.dao.course_dao import CourseDao  # noqa: E402
from app.dao.score_dao import ScoreDao  # noqa: E402
from app.dao.student_dao import StudentDao  # noqa: E402
from app.models.course import Course  # noqa: E402
from app.models.score import Score  # noqa: E402
from app.models.student import Student  # noqa: E402
from app.service.score_service import ScoreService  # noqa: E402
from app.utils.exceptions import (  # noqa: E402
    BusinessException, DuplicateException, ForbiddenException, NotFoundException
)

TEACHER_ID = "T2001"
OTHER_TEACHER_ID = "T2002"
STUDENT_ID = "202301010002"
COURSE_ID = "C003"
TERM = "2025-2026-1"


def make_course(teacher_id=TEACHER_ID):
    return Course(
        course_id=COURSE_ID, course_name="数据结构", credit=4.0, hours=64,
        course_type="必修", dept="计算机学院", teacher_id=teacher_id, status=1
    )


def make_record(score=None):
    return Score(
        student_id=STUDENT_ID, course_id=COURSE_ID, term=TERM,
        exam_type="期末",
        score=None if score is None else Decimal(str(score)),
        recorder_id=None if score is None else TEACHER_ID
    )


def make_student():
    return Student(
        student_id=STUDENT_ID, name="赵敏", gender="女", email="zhaomin@wit.edu.cn",
        enroll_year=2023, major="软件工程", class_name="软工2301", status=1
    )


def payload(**overrides):
    data = {
        "student_id": STUDENT_ID, "course_id": COURSE_ID, "term": TERM,
        "exam_type": "期末", "score": 90, "comment": "第一次录入"
    }
    data.update(overrides)
    return data


class ScoreServiceTest(unittest.TestCase):
    """成绩 Service 单元测试"""

    @classmethod
    def setUpClass(cls):
        cls.app = create_app()

    def setUp(self):
        self.ctx = self.app.test_request_context()
        self.ctx.push()
        patcher = mock.patch("app.service.score_service.commit")
        self.commit = patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(self.ctx.pop)

    # ---------- 录入 ----------
    def test_01_record_score_success(self):
        """TC-U-S01 正常录入：更新记录并返回最新成绩"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(StudentDao, "find_by_id", return_value=make_student()), \
                mock.patch.object(ScoreDao, "find",
                                  side_effect=[make_record(), make_record(90)]) as find, \
                mock.patch.object(ScoreDao, "update_score", return_value=1) as update:
            result = ScoreService.record_score(TEACHER_ID, payload())

        self.assertEqual(result["score"], 90.0)
        update.assert_called_once()
        self.assertEqual(find.call_count, 2)
        self.commit.assert_called_once()

    def test_02_record_score_course_not_found(self):
        """TC-U-S02 课程不存在：返回 404"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=None):
            with self.assertRaises(NotFoundException):
                ScoreService.record_score(TEACHER_ID, payload())

    def test_03_record_score_not_owner(self):
        """TC-U-S03 非本人课程录入：返回 403"""
        with mock.patch.object(CourseDao, "find_by_id",
                               return_value=make_course(OTHER_TEACHER_ID)):
            with self.assertRaises(ForbiddenException) as ctx:
                ScoreService.record_score(TEACHER_ID, payload())
        self.assertEqual(ctx.exception.code, 403)

    def test_04_record_score_student_not_found(self):
        """TC-U-S04 学生不存在：返回 404"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(StudentDao, "find_by_id", return_value=None):
            with self.assertRaises(NotFoundException) as ctx:
                ScoreService.record_score(TEACHER_ID, payload())
        self.assertEqual(ctx.exception.code, 404)

    def test_05_record_score_not_selected(self):
        """TC-U-S05 学生未选课：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(StudentDao, "find_by_id", return_value=make_student()), \
                mock.patch.object(ScoreDao, "find", return_value=None):
            with self.assertRaises(BusinessException) as ctx:
                ScoreService.record_score(TEACHER_ID, payload())
        self.assertIn("未选修", ctx.exception.message)

    def test_06_record_score_already_scored(self):
        """TC-U-S06 成绩已录入：返回 409"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(StudentDao, "find_by_id", return_value=make_student()), \
                mock.patch.object(ScoreDao, "find", return_value=make_record(80)):
            with self.assertRaises(DuplicateException) as ctx:
                ScoreService.record_score(TEACHER_ID, payload())
        self.assertEqual(ctx.exception.code, 409)

    def test_07_record_score_below_zero(self):
        """TC-U-S07 分数 -1（下边界外）：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            ScoreService.record_score(TEACHER_ID, payload(score=-1))
        self.assertIn("分数", ctx.exception.message)

    def test_08_record_score_above_hundred(self):
        """TC-U-S08 分数 101（上边界外）：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            ScoreService.record_score(TEACHER_ID, payload(score=101))
        self.assertIn("分数", ctx.exception.message)

    def test_09_record_score_boundary_values(self):
        """TC-U-S09 分数 0 与 100（边界）：合法"""
        for value in (0, 100):
            with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                    mock.patch.object(StudentDao, "find_by_id", return_value=make_student()), \
                    mock.patch.object(ScoreDao, "find",
                                      side_effect=[make_record(), make_record(value)]), \
                    mock.patch.object(ScoreDao, "update_score", return_value=1):
                result = ScoreService.record_score(TEACHER_ID, payload(score=value))
            self.assertEqual(result["score"], float(value))

    def test_10_record_score_invalid_term(self):
        """TC-U-S10 学期格式非法：返回 400"""
        with self.assertRaises(BusinessException) as ctx:
            ScoreService.record_score(TEACHER_ID, payload(term="2025-2026-9"))
        self.assertIn("学期格式", ctx.exception.message)

    # ---------- 修改 ----------
    def test_11_update_score_success(self):
        """TC-U-S11 修改成绩：记录存在且已录入时成功"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "find",
                                  side_effect=[make_record(80), make_record(95)]) as find, \
                mock.patch.object(ScoreDao, "update_score", return_value=1):
            result = ScoreService.update_score(TEACHER_ID, payload(score=95))
        self.assertEqual(result["score"], 95.0)
        self.assertEqual(find.call_count, 2)

    def test_12_update_score_record_not_found(self):
        """TC-U-S12 修改不存在的记录：返回 404"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "find", return_value=None):
            with self.assertRaises(NotFoundException):
                ScoreService.update_score(TEACHER_ID, payload(score=95))

    def test_13_update_score_not_scored_yet(self):
        """TC-U-S13 修改尚未录入成绩的记录：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "find", return_value=make_record()):
            with self.assertRaises(BusinessException) as ctx:
                ScoreService.update_score(TEACHER_ID, payload(score=95))
        self.assertIn("尚未录入", ctx.exception.message)

    def test_14_update_score_not_owner(self):
        """TC-U-S14 修改非本人课程成绩：返回 403"""
        with mock.patch.object(CourseDao, "find_by_id",
                               return_value=make_course(OTHER_TEACHER_ID)):
            with self.assertRaises(ForbiddenException):
                ScoreService.update_score(TEACHER_ID, payload(score=95))

    # ---------- 查询 ----------
    def test_15_list_my_scores(self):
        """TC-U-S15 学生成绩单：返回本人记录"""
        rows = [{"course_id": COURSE_ID, "score": 95.0}]
        with mock.patch.object(ScoreDao, "list_by_student", return_value=rows) as dao:
            self.assertEqual(ScoreService.list_my_scores(STUDENT_ID), rows)
        dao.assert_called_once_with(STUDENT_ID)

    def test_16_list_course_scores_success(self):
        """TC-U-S16 教师课程统计：平均/最高/最低分保留两位小数"""
        stats = {
            "total": 2, "scored": 1,
            "avg_score": Decimal("95.000000"),
            "max_score": Decimal("95.000000"),
            "min_score": Decimal("95.000000")
        }
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()), \
                mock.patch.object(ScoreDao, "course_stats", return_value=stats), \
                mock.patch.object(ScoreDao, "list_by_course", return_value=[]) as records:
            result = ScoreService.list_course_scores(TEACHER_ID, COURSE_ID, TERM)

        self.assertEqual(result["stats"]["avg_score"], 95.0)
        self.assertEqual(result["stats"]["total"], 2)
        self.assertEqual(result["course"]["course_id"], COURSE_ID)
        records.assert_called_once_with(COURSE_ID, TERM)

    def test_17_list_course_scores_not_owner(self):
        """TC-U-S17 查看非本人课程统计：返回 403"""
        with mock.patch.object(CourseDao, "find_by_id",
                               return_value=make_course(OTHER_TEACHER_ID)):
            with self.assertRaises(ForbiddenException):
                ScoreService.list_course_scores(TEACHER_ID, COURSE_ID)

    def test_18_list_course_scores_invalid_term(self):
        """TC-U-S18 课程统计学期非法：返回 400"""
        with mock.patch.object(CourseDao, "find_by_id", return_value=make_course()):
            with self.assertRaises(BusinessException):
                ScoreService.list_course_scores(TEACHER_ID, COURSE_ID, "2025-2026-9")


if __name__ == "__main__":
    unittest.main(verbosity=2)
