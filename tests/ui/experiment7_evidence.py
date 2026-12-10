"""
实验七 UI 证据采集：验证个人资料可选字段清空（BUG-07-02）

前置条件：已启动 tests/api/stub_server.py
运行（项目根目录）：
    python tests/ui/experiment7_evidence.py
输出：
    tests/reports/experiment7_ui/01_profile_cleared.png
    tests/reports/experiment7_ui/02_profile_reloaded.png
"""
import os
import sys

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

BASE_URL = os.getenv("BASE_URL", "http://127.0.0.1:5000")
REPORT_DIR = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "reports", "experiment7_ui"
)
STUDENT_ID = "202301010001"
PASSWORD = "123456"


def main():
    os.makedirs(REPORT_DIR, exist_ok=True)
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1366,900")
    options.add_argument("--lang=zh-CN")
    driver = webdriver.Chrome(options=options)
    wait = WebDriverWait(driver, 12)

    try:
        driver.get(f"{BASE_URL}/login")
        wait.until(EC.visibility_of_element_located((By.ID, "account"))).send_keys(STUDENT_ID)
        driver.find_element(By.ID, "password").send_keys(PASSWORD)
        driver.find_element(By.ID, "login-btn").click()
        wait.until(lambda d: d.current_url.endswith("/courses"))

        driver.get(f"{BASE_URL}/profile")
        major = wait.until(EC.visibility_of_element_located((By.ID, "profile-major")))
        class_input = driver.find_element(By.ID, "profile-class")
        wait.until(lambda d: major.get_attribute("value") != "")

        before = {"major": major.get_attribute("value"),
                  "class_name": class_input.get_attribute("value")}
        major.clear()
        class_input.clear()
        driver.find_element(By.ID, "save-profile").click()
        wait.until(lambda d: "资料修改成功" in d.find_element(By.ID, "profile-msg").text)
        driver.save_screenshot(os.path.join(REPORT_DIR, "01_profile_cleared.png"))

        driver.refresh()
        major = wait.until(EC.visibility_of_element_located((By.ID, "profile-major")))
        class_input = driver.find_element(By.ID, "profile-class")
        wait.until(lambda d: major.get_attribute("value") == "")
        after = {"major": major.get_attribute("value"),
                 "class_name": class_input.get_attribute("value")}
        driver.save_screenshot(os.path.join(REPORT_DIR, "02_profile_reloaded.png"))

        print("BUG-07-02 清空前:", before)
        print("BUG-07-02 清空后（刷新页面）:", after)
        print("截图目录:", REPORT_DIR)
        assert after["major"] == "" and after["class_name"] == ""
    finally:
        driver.quit()


if __name__ == "__main__":
    main()
