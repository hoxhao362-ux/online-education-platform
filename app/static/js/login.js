/* 登录页交互 */
(function () {
  "use strict";

  const form = document.getElementById("login-form");
  if (!form) return;

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    const account = document.getElementById("account").value.trim();
    const password = document.getElementById("password").value;
    const role = document.getElementById("role").value;
    const btn = document.getElementById("login-btn");

    window.setMsg("login-msg", "");
    if (!account) {
      window.setMsg("login-msg", "请输入账号");
      return;
    }
    if (!password) {
      window.setMsg("login-msg", "请输入密码");
      return;
    }

    btn.disabled = true;
    btn.textContent = "登录中...";
    try {
      const payload = { account: account, password: password };
      if (role) payload.role = role;
      const result = await window.api("/api/auth/login", { method: "POST", body: payload });
      if (result.status === 200) {
        window.setMsg("login-msg", "登录成功，正在进入课程中心...", true);
        window.location.href = "/courses";
      } else {
        window.setMsg("login-msg", result.body.message || "登录失败");
      }
    } catch (e) {
      window.setMsg("login-msg", "网络异常，请确认后端服务已启动");
    } finally {
      btn.disabled = false;
      btn.textContent = "登 录";
    }
  });
})();
