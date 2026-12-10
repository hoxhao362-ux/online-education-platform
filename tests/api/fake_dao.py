"""
内存 DAO 测试替身

本机 SQL Server 服务未随系统启动，且当前账号无权限启动服务。为保证接口测试与
Web UI 自动化测试可重复执行，本模块用内存数据结构实现四个 DAO 的全部方法：
Controller、Service、参数校验、Session 鉴权、统一异常处理均运行真实代码，只有
数据库访问被替换。正式验收时启动 SQL Server 后直接运行 run.py 即可切换到真实库。

数据与 scripts/init_db.py 的演示数据保持一致，并额外提供：
- 已下架课程 C004，用于选课校验；
- 学籍状态为 2 的停用学生，用于缺陷验证；
- 邮箱唯一约束，用于个人资料修改缺陷验证。
"""
from copy import deepcopy
from datetime import date
from decimal import Decimal

from app.dao.course_dao import CourseDao
from app.dao.score_dao import ScoreDao
from app.dao.student_dao import StudentDao
from app.dao.teacher_dao import TeacherDao
from app.models.course import Course
from app.models.score import Score
from app.models.student import Student
from app.models.teacher import Teacher
from app.utils.security import hash_password

DEMO_PASSWORD = "123456"
TERM = "2025-2026-1"


class FakeIntegrityError(Exception):
    """模拟数据库唯一约束冲突（真实环境为 pyodbc.IntegrityError）"""


def _student(student_id, name, gender, email, major, class_name, status=1):
    return Student(
        student_id=student_id, name=name, gender=gender, birth_date=None,
        id_card=None, phone=None, email=email, enroll_year=2023, major=major,
        class_name=class_name, status=status,
        password_hash=hash_password(DEMO_PASSWORD)
    )


def _teacher(teacher_id, name, gender, title, department, email):
    return Teacher(
        teacher_id=teacher_id, name=name, gender=gender, title=title,
        department=department, phone=None, email=email, id_card=None,
        hire_date=date(2014, 7, 15), password_hash=hash_password(DEMO_PASSWORD)
    )


def _course(course_id, name, credit, hours, course_type, dept, teacher_id,
            status=1, prereq_id=None):
    return Course(
        course_id=course_id, course_name=name, credit=Decimal(str(credit)),
        hours=hours, course_type=course_type, dept=dept, prereq_id=prereq_id,
        teacher_id=teacher_id, status=status, created_at=None, updated_at=None
    )


def _score(student_id, course_id, score=None, exam_type="期末",
           comment=None, recorder_id=None):
    return Score(
        student_id=student_id, course_id=course_id, term=TERM,
        exam_type=exam_type, score=None if score is None else Decimal(str(score)),
        exam_time=date(2026, 1, 10) if score is not None else None,
        comment=comment, recorder_id=recorder_id, created_at=None, updated_at=None
    )


class FakeStore:
    """内存数据仓库"""

    def __init__(self):
        self.reset()

    def reset(self):
        self.students = {s.student_id: s for s in (
            _student("202301010001", "王小明", "男", "wxm@stu.wit.edu.cn", "软件工程", "软工2301"),
            _student("202301010002", "赵敏", "女", "zhaomin@stu.wit.edu.cn", "软件工程", "软工2301"),
            _student("202301010003", "孙浩", "男", "sunhao@stu.wit.edu.cn", "计算机科学", "计科2302"),
            _student("202301019999", "停用学生", "男", "disabled@stu.wit.edu.cn", "软件工程", "软工2302", status=2),
        )}
        self.teachers = {t.teacher_id: t for t in (
            _teacher("T2001", "张伟", "男", "教授", "计算机学院", "zhangwei@wit.edu.cn"),
            _teacher("T2002", "李娜", "女", "副教授", "计算机学院", "lina@wit.edu.cn"),
        )}
        self.courses = {c.course_id: c for c in (
            _course("C001", "数据库原理与应用", "4.0", 64, "必修", "计算机学院", "T2001"),
            _course("C002", "软件设计与体系结构", "3.0", 48, "必修", "计算机学院", "T2002"),
            _course("C003", "数据结构", "4.0", 64, "必修", "计算机学院", "T2001"),
            _course("C004", "人工智能导论", "2.0", 32, "选修", "计算机学院", "T2002", status=0),
        )}
        self.scores = {}
        for score in (
            _score("202301010001", "C001", 92.5, comment="掌握扎实", recorder_id="T2001"),
            _score("202301010002", "C001", 85, comment="良好", recorder_id="T2001"),
            _score("202301010003", "C001", 78, comment="基本掌握", recorder_id="T2001"),
            _score("202301010001", "C002", 88, comment="设计思路清晰", recorder_id="T2002"),
            _score("202301010002", "C002"),
            _score("202301010003", "C003"),
        ):
            self.scores[(score.student_id, score.course_id, score.term, score.exam_type)] = score


class FakeDao:
    """把内存数据仓库适配为四个 DAO 的静态方法"""

    def __init__(self, store: FakeStore):
        self.store = store

    # ---------- StudentDao ----------
    def student_find_by_id(self, student_id):
        return deepcopy(self.store.students.get(student_id))

    def student_find_by_email(self, email):
        for student in self.store.students.values():
            if student.email and student.email.lower() == str(email).lower():
                return deepcopy(student)
        return None

    def student_exists(self, student_id):
        return student_id in self.store.students

    def student_create(self, student):
        if student.student_id in self.store.students:
            raise FakeIntegrityError("PRIMARY KEY violation: student.student_id")
        if student.email and self.student_find_by_email(student.email):
            raise FakeIntegrityError("UNIQUE constraint failed: student.email")
        self.store.students[student.student_id] = deepcopy(student)
        return 1

    def student_update_profile(self, student_id, fields):
        student = self.store.students.get(student_id)
        if student is None:
            return 0
        if "email" in fields and fields["email"]:
            owner = self.student_find_by_email(fields["email"])
            if owner is not None and owner.student_id != student_id:
                raise FakeIntegrityError("UNIQUE constraint failed: student.email")
        for key, value in fields.items():
            setattr(student, key, value)
        return 1

    def student_list_by_course(self, course_id):
        rows = []
        for (student_id, cid, _term, _exam), _score_obj in self.store.scores.items():
            if cid == course_id and student_id in self.store.students:
                student = self.store.students[student_id]
                rows.append({
                    "student_id": student_id, "name": student.name,
                    "gender": student.gender, "major": student.major,
                    "class_name": student.class_name
                })
        return sorted(rows, key=lambda r: (r["class_name"] or "", r["student_id"]))

    # ---------- TeacherDao ----------
    def teacher_find_by_id(self, teacher_id):
        return deepcopy(self.store.teachers.get(teacher_id))

    def teacher_find_by_email(self, email):
        for teacher in self.store.teachers.values():
            if teacher.email and teacher.email.lower() == str(email).lower():
                return deepcopy(teacher)
        return None

    def teacher_exists(self, teacher_id):
        return teacher_id in self.store.teachers

    def teacher_create(self, teacher):
        if teacher.teacher_id in self.store.teachers:
            raise FakeIntegrityError("PRIMARY KEY violation: teacher.teacher_id")
        if teacher.email and self.teacher_find_by_email(teacher.email):
            raise FakeIntegrityError("UNIQUE constraint failed: teacher.email")
        self.store.teachers[teacher.teacher_id] = deepcopy(teacher)
        return 1

    def teacher_update_profile(self, teacher_id, fields):
        teacher = self.store.teachers.get(teacher_id)
        if teacher is None:
            return 0
        if "email" in fields and fields["email"]:
            owner = self.teacher_find_by_email(fields["email"])
            if owner is not None and owner.teacher_id != teacher_id:
                raise FakeIntegrityError("UNIQUE constraint failed: teacher.email")
        for key, value in fields.items():
            setattr(teacher, key, value)
        return 1

    # ---------- CourseDao ----------
    def _course_detail(self, course):
        teacher = self.store.teachers.get(course.teacher_id)
        return {
            "course_id": course.course_id, "course_name": course.course_name,
            "credit": course.credit, "hours": course.hours,
            "course_type": course.course_type, "dept": course.dept,
            "prereq_id": course.prereq_id, "teacher_id": course.teacher_id,
            "teacher_name": teacher.name if teacher else None,
            "status": course.status, "created_at": course.created_at
        }

    def course_find_by_id(self, course_id):
        return deepcopy(self.store.courses.get(course_id))

    def course_exists(self, course_id):
        return course_id in self.store.courses

    def course_find_detail(self, course_id):
        course = self.store.courses.get(course_id)
        return self._course_detail(course) if course else None

    def course_list(self, keyword=None, teacher_id=None, status=None):
        rows = []
        for course in self.store.courses.values():
            if status is not None and course.status != status:
                continue
            if teacher_id and course.teacher_id != teacher_id:
                continue
            if keyword:
                key = str(keyword).lower()
                if key not in course.course_name.lower() and key not in course.course_id.lower():
                    continue
            rows.append(self._course_detail(course))
        return sorted(rows, key=lambda r: r["course_id"])

    def course_create(self, course):
        if course.course_id in self.store.courses:
            raise FakeIntegrityError("PRIMARY KEY violation: course.course_id")
        self.store.courses[course.course_id] = deepcopy(course)
        return 1

    def course_update(self, course_id, fields):
        course = self.store.courses.get(course_id)
        if course is None:
            return 0
        for key, value in fields.items():
            if hasattr(course, key):
                setattr(course, key, value)
        return 1

    def course_delete(self, course_id):
        self.store.courses.pop(course_id, None)
        return 1

    def course_count_scores(self, course_id):
        return sum(1 for (_sid, cid, _t, _e) in self.store.scores if cid == course_id)

    def course_count_prereq_refs(self, course_id):
        return sum(1 for c in self.store.courses.values() if c.prereq_id == course_id)

    # ---------- ScoreDao ----------
    def score_find(self, student_id, course_id, term, exam_type):
        return deepcopy(self.store.scores.get((student_id, course_id, term, exam_type)))

    def score_find_by_course_term(self, student_id, course_id, term):
        for (sid, cid, t, _exam), score in self.store.scores.items():
            if sid == student_id and cid == course_id and t == term:
                return deepcopy(score)
        return None

    def score_exists_by_course(self, student_id, course_id):
        return any(k[0] == student_id and k[1] == course_id for k in self.store.scores)

    def score_create_selection(self, student_id, course_id, term, exam_type):
        key = (student_id, course_id, term, exam_type)
        if key in self.store.scores:
            raise FakeIntegrityError("PRIMARY KEY violation: score")
        self.store.scores[key] = Score(
            student_id=student_id, course_id=course_id, term=term,
            exam_type=exam_type, score=None
        )
        return 1

    def score_update_score(self, student_id, course_id, term, exam_type,
                           score, exam_time, comment, recorder_id):
        key = (student_id, course_id, term, exam_type)
        record = self.store.scores.get(key)
        if record is None:
            return 0
        record.score = score
        record.exam_time = exam_time
        record.comment = comment
        record.recorder_id = recorder_id
        return 1

    def score_list_by_student(self, student_id):
        rows = []
        for score in self.store.scores.values():
            if score.student_id != student_id:
                continue
            student = self.store.students.get(score.student_id)
            course = self.store.courses.get(score.course_id)
            teacher = self.store.teachers.get(course.teacher_id) if course else None
            rows.append({
                "student_id": score.student_id,
                "student_name": student.name if student else None,
                "course_id": score.course_id,
                "course_name": course.course_name if course else None,
                "credit": course.credit if course else None,
                "course_type": course.course_type if course else None,
                "teacher_id": course.teacher_id if course else None,
                "teacher_name": teacher.name if teacher else None,
                "term": score.term, "exam_type": score.exam_type,
                "score": score.score,
                "exam_time": score.exam_time,
                "comment": score.comment, "recorder_id": score.recorder_id
            })
        return sorted(rows, key=lambda r: (r["term"], r["course_id"], r["exam_type"]))

    def score_list_by_course(self, course_id, term=None):
        rows = []
        for score in self.store.scores.values():
            if score.course_id != course_id:
                continue
            if term and score.term != term:
                continue
            student = self.store.students.get(score.student_id)
            rows.append({
                "student_id": score.student_id,
                "student_name": student.name if student else None,
                "class_name": student.class_name if student else None,
                "course_id": score.course_id, "term": score.term,
                "exam_type": score.exam_type, "score": score.score,
                "exam_time": score.exam_time, "comment": score.comment,
                "recorder_id": score.recorder_id
            })
        return sorted(rows, key=lambda r: (r["class_name"] or "", r["student_id"], r["exam_type"]))

    def score_course_stats(self, course_id, term=None):
        values = [s.score for s in self.store.scores.values()
                  if s.course_id == course_id and (not term or s.term == term)]
        scored = [v for v in values if v is not None]
        return {
            "total": len(values),
            "scored": len(scored),
            "avg_score": (sum(scored) / len(scored)) if scored else None,
            "max_score": max(scored) if scored else None,
            "min_score": min(scored) if scored else None,
        }

    def score_list_courses_by_student(self, student_id):
        rows = []
        for score in self.store.scores.values():
            if score.student_id != student_id:
                continue
            course = self.store.courses.get(score.course_id)
            teacher = self.store.teachers.get(course.teacher_id) if course else None
            rows.append({
                "course_id": score.course_id,
                "course_name": course.course_name if course else None,
                "credit": course.credit if course else None,
                "course_type": course.course_type if course else None,
                "dept": course.dept if course else None,
                "teacher_name": teacher.name if teacher else None,
                "term": score.term, "exam_type": score.exam_type,
                "score": score.score
            })
        return sorted(rows, key=lambda r: (r["term"], r["course_id"]))

    def score_list_teachers_by_course(self, course_id):
        course = self.store.courses.get(course_id)
        if course is None:
            return []
        teacher = self.store.teachers.get(course.teacher_id)
        return [{
            "course_id": course_id, "teacher_id": course.teacher_id,
            "teacher_name": teacher.name if teacher else None
        }]

    # ---------- 统一装配 ----------
    def patch(self, stack):
        """把全部假实现挂到 DAO 静态方法上"""
        mapping = {
            StudentDao: {
                "find_by_id": self.student_find_by_id,
                "find_by_email": self.student_find_by_email,
                "exists": self.student_exists,
                "create": self.student_create,
                "update_profile": self.student_update_profile,
                "list_by_course": self.student_list_by_course,
            },
            TeacherDao: {
                "find_by_id": self.teacher_find_by_id,
                "find_by_email": self.teacher_find_by_email,
                "exists": self.teacher_exists,
                "create": self.teacher_create,
                "update_profile": self.teacher_update_profile,
            },
            CourseDao: {
                "find_by_id": self.course_find_by_id,
                "exists": self.course_exists,
                "find_detail": self.course_find_detail,
                "list": self.course_list,
                "create": self.course_create,
                "update": self.course_update,
                "delete": self.course_delete,
                "count_scores": self.course_count_scores,
                "count_prereq_refs": self.course_count_prereq_refs,
            },
            ScoreDao: {
                "find": self.score_find,
                "find_by_course_term": self.score_find_by_course_term,
                "exists_by_course": self.score_exists_by_course,
                "create_selection": self.score_create_selection,
                "update_score": self.score_update_score,
                "list_by_student": self.score_list_by_student,
                "list_by_course": self.score_list_by_course,
                "course_stats": self.score_course_stats,
                "list_courses_by_student": self.score_list_courses_by_student,
                "list_teachers_by_course": self.score_list_teachers_by_course,
            },
        }
        from unittest import mock

        for dao, methods in mapping.items():
            for name, func in methods.items():
                stack.enter_context(mock.patch.object(dao, name, new=func))
