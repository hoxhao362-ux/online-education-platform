"""
Web UI 系统功能自动化测试（Selenium + Chrome Headless）

覆盖核心业务链路：登录失败/成功、课程浏览与搜索、提交选课、查看我的课程、
查看并修改个人资料、退出登录。运行前需先启动 tests/api/stub_server.py：

    python tests/api/stub_server.py
    python tests/ui/test_web_ui.py

截图保存在 tests/reports/experiment6_ui 目录。
"""
import os
import sys
import unittest

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000")
REPORT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "reports", "experiment6_ui"
)

STUDENT_ID = "202301010001"
PASSWORD = "123456"


class WebUiTest(unittest.TestCase):
    """按业务流程顺序执行的 Web UI 自动化用例"""

    @classmethod
    def setUpClass(cls):
        os.makedirs(REPORT_DIR, exist_ok=True)
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1366,900")
        options.add_argument("--lang=zh-CN")
        cls.driver = webdriver.Chrome(options=options)
        cls.wait = WebDriverWait(cls.driver, 12)

    @classmethod
    def tearDownClass(cls):
        cls.driver.quit()

    # ---------- 工具方法 ----------
    def shot(self, name):
        path = os.path.join(REPORT_DIR, name)
        self.driver.save_screenshot(path)
        return path

    def wait_url(self, suffix):
        self.wait.until(lambda d: d.current_url.endswith(suffix))

    def wait_text(self, element_id, text):
        self.wait.until(
            lambda d: text in d.find_element(By.ID, element_id).text
        )

    def wait_rows(self, tbody_id, count=None):
        def condition(d):
            rows = d.find_elements(By.CSS_SELECTOR, f"#{tbody_id} tr[data-course-id]")
            return len(rows) == count if count is not None else len(rows) > 0
        return self.wait.until(condition)

    # ---------- 用例 ----------
    def test_01_login_page_elements(self):
        """TC-W-01 登录页加载：标题、账号、密码、登录按钮正常显示"""
        self.driver.get(f"{BASE_URL}/login")
        self.wait.until(EC.visibility_of_element_located((By.ID, "login-btn")))
        self.assertEqual(
            self.driver.find_element(By.CSS_SELECTOR, ".login-card h2").text,
            "账号登录"
        )
        self.assertEqual(
            self.driver.find_element(By.ID, "account").get_attribute("placeholder"),
            "例如 202301010001 或 T2001"
        )
        self.shot("01_login.png")

    def test_02_login_validation_and_error(self):
        """TC-W-02 登录校验：空账号提示、错误密码提示"""
        self.driver.find_element(By.ID, "login-btn").click()
        self.wait_text("login-msg", "请输入账号")
        self.shot("02_login_error.png")

        self.driver.find_element(By.ID, "account").send_keys(STUDENT_ID)
        self.driver.find_element(By.ID, "password").send_keys("wrong123")
        self.driver.find_element(By.ID, "login-btn").click()
        self.wait_text("login-msg", "账号或密码错误")

    def test_03_student_login_success(self):
        """TC-W-03 学生正常登录：跳转课程中心并显示姓名与角色"""
        self.driver.get(f"{BASE_URL}/login")
        self.wait.until(EC.visibility_of_element_located((By.ID, "password")))
        account = self.driver.find_element(By.ID, "account")
        if not account.get_attribute("value"):
            account.send_keys(STUDENT_ID)
        password = self.driver.find_element(By.ID, "password")
        password.clear()
        password.send_keys(PASSWORD)
        self.driver.find_element(By.ID, "login-btn").click()
        self.wait_url("/courses")
        self.wait_text("nav-user", "王小明")
        self.assertIn("学生", self.driver.find_element(By.ID, "nav-user").text)
        self.wait_rows("course-tbody", 3)
        self.shot("03_courses.png")

    def test_04_course_search(self):
        """TC-W-04 课程搜索：按名称搜索只展示匹配课程，清空后恢复全部"""
        search = self.driver.find_element(By.ID, "search-input")
        search.clear()
        search.send_keys("数据结构")
        self.driver.find_element(By.ID, "search-btn").click()
        self.wait_rows("course-tbody", 1)
        row = self.driver.find_element(
            By.CSS_SELECTOR, "#course-tbody tr[data-course-id]"
        )
        self.assertEqual(row.get_attribute("data-course-id"), "C003")
        self.shot("04_search.png")

        search.clear()
        self.driver.find_element(By.ID, "search-btn").click()
        self.wait_rows("course-tbody", 3)

    def test_05_enroll_course(self):
        """TC-W-05 提交选课：提示选课成功，按钮变为已选"""
        row = self.driver.find_element(
            By.CSS_SELECTOR, '#course-tbody tr[data-course-id="C003"]'
        )
        if "已选" in row.text:
            # 重复执行时的幂等保护：该课程已选，直接验证状态
            self.assertIn("已选", row.text)
            self.shot("05_enroll_success.png")
            return

        button = self.wait.until(
            EC.element_to_be_clickable(
                (By.CSS_SELECTOR, '#course-tbody tr[data-course-id="C003"] .enroll-btn')
            )
        )
        button.click()
        self.wait_text("course-msg", "选课成功")
        self.wait.until(
            lambda d: "已选" in d.find_element(
                By.CSS_SELECTOR, '#course-tbody tr[data-course-id="C003"]'
            ).text
        )
        self.shot("05_enroll_success.png")

    def test_06_my_courses(self):
        """TC-W-06 我的课程：展示已选课程与成绩状态"""
        self.driver.find_element(By.ID, "nav-my-courses").click()
        self.wait_url("/my-courses")
        self.wait_rows("my-course-tbody")
        rows = self.driver.find_elements(
            By.CSS_SELECTOR, "#my-course-tbody tr[data-course-id]"
        )
        course_ids = [row.get_attribute("data-course-id") for row in rows]
        self.assertIn("C003", course_ids)
        c003 = self.driver.find_element(
            By.CSS_SELECTOR, '#my-course-tbody tr[data-course-id="C003"]'
        )
        self.assertIn("数据结构", c003.text)
        self.assertIn("未录入", c003.text)
        self.shot("06_my_courses.png")

    def test_07_profile_update(self):
        """TC-W-07 个人资料：读取当前资料，修改班级并持久化"""
        self.driver.find_element(By.ID, "nav-profile").click()
        self.wait_url("/profile")
        self.wait.until(
            lambda d: d.find_element(By.ID, "profile-name").get_attribute("value") == "王小明"
        )
        old_class = self.driver.find_element(By.ID, "profile-class").get_attribute("value")
        new_class = "软工2302" if old_class != "软工2302" else "软工2301"
        class_input = self.driver.find_element(By.ID, "profile-class")
        class_input.clear()
        class_input.send_keys(new_class)
        self.driver.find_element(By.ID, "save-profile").click()
        self.wait_text("profile-msg", "资料修改成功")
        self.shot("07_profile_saved.png")

        self.driver.refresh()
        self.wait.until(
            lambda d: d.find_element(By.ID, "profile-class").get_attribute("value") == new_class
        )
        self.assertEqual(
            self.driver.find_element(By.ID, "profile-class").get_attribute("value"),
            new_class
        )

    def test_08_logout(self):
        """TC-W-08 退出登录：回到登录页，受保护页面不可直接访问"""
        self.driver.find_element(By.ID, "logout-btn").click()
        self.wait_url("/login")
        self.shot("08_logout.png")

        self.driver.get(f"{BASE_URL}/profile")
        self.wait_url("/login")


if __name__ == "__main__":
    unittest.main(verbosity=2)
