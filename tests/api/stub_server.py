"""
无数据库联调桩服务（用于接口测试与 Web UI 系统测试）

本机 SQL Server 实例未随系统启动且当前账号无权限启动服务。为让测试不受数据库
环境影响，本服务用 tests/api/fake_dao.py 的内存数据仓库替换四个 DAO 的数据库访问；
Controller、参数校验、Service 业务规则、Session 鉴权、统一异常处理、Web 页面
与静态资源全部走真实代码，因此接口行为与连接真实数据库时一致。

启动：
    python tests/api/stub_server.py
浏览器访问 http://127.0.0.1:5000/login 可打开 Web 页面；
Postman / Newman 使用 tests/postman 下的 Collection 执行接口测试。
"""
import os
import sys
from contextlib import ExitStack
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app  # noqa: E402
from tests.api.fake_dao import FakeDao, FakeStore  # noqa: E402


def noop_commit():
    """内存数据无需提交事务"""
    return None


def build_app():
    """装配内存 DAO 并创建 Flask 应用（测试脚本也可直接调用）"""
    stack = ExitStack()
    store = FakeStore()
    FakeDao(store).patch(stack)

    # Service 层直接 from ... import commit，需要分别替换
    for module in ("auth_service", "course_service", "enrollment_service", "score_service"):
        stack.enter_context(
            mock.patch(f"app.service.{module}.commit", new=noop_commit)
        )
    # 健康检查中的 SELECT 1 同样不访问数据库
    stack.enter_context(
        mock.patch("app.fetch_one", new=lambda *args, **kwargs: {"ok": 1})
    )
    app = create_app()
    app.config["FAKE_STORE"] = store
    app.config["_FAKE_STACK"] = stack
    return app


if __name__ == "__main__":
    application = build_app()
    application.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False, threaded=True)
