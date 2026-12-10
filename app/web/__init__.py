"""
Web 前端蓝图

实验四、实验五的后端以 REST API 交付，本实验为开展 Web UI 系统测试，
补充一组轻量页面（登录、课程中心、我的课程、个人中心）。页面只负责
展示与调用接口，业务规则仍全部由 Controller—Service—DAO 提供。
"""
from flask import Blueprint, redirect, render_template

web_bp = Blueprint("web", __name__)


@web_bp.get("/")
def index():
    """首页跳转到登录页"""
    return redirect("/login")


@web_bp.get("/login")
def login_page():
    return render_template("login.html")


@web_bp.get("/courses")
def courses_page():
    return render_template("courses.html")


@web_bp.get("/my-courses")
def my_courses_page():
    return render_template("my_courses.html")


@web_bp.get("/profile")
def profile_page():
    return render_template("profile.html")
