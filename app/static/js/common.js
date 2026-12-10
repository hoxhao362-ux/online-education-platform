/* 公共脚本：接口请求封装、页面提示、导航栏登录状态 */
(function () {
  "use strict";

  window.api = async function (path, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    if (opts.body && typeof opts.body !== "string") {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(opts.body);
    }
    const resp = await fetch(path, opts);
    let data = null;
    try {
      data = await resp.json();
    } catch (e) {
      data = { code: resp.status, message: "响应格式异常", data: null };
    }
    return { status: resp.status, body: data };
  };

  window.showToast = function (message) {
    const toast = document.getElementById("toast");
    if (!toast) return;
    toast.textContent = message;
    toast.classList.add("show");
    clearTimeout(window.__toastTimer);
    window.__toastTimer = setTimeout(() => toast.classList.remove("show"), 2200);
  };

  window.setMsg = function (id, message, success) {
    const el = document.getElementById(id);
    if (!el) return;
    el.textContent = message || "";
    el.classList.toggle("success", Boolean(success));
  };

  window.currentUser = null;

  async function loadNav() {
    const result = await window.api("/api/auth/me");
    const navUser = document.getElementById("nav-user");
    const navMy = document.getElementById("nav-my-courses");
    const logout = document.getElementById("logout-btn");

    if (result.status === 200) {
      const user = result.body.data.user;
      const role = result.body.data.role;
      window.currentUser = { user, role };
      if (navUser) navUser.textContent = user.name + "（" + (role === "student" ? "学生" : "教师") + "）";
      if (navMy) navMy.style.display = role === "student" ? "" : "none";
      if (logout) logout.style.display = "";
    } else {
      window.currentUser = null;
      if (navUser) navUser.textContent = "未登录";
      if (navMy) navMy.style.display = "none";
      if (logout) logout.style.display = "none";
    }
    return window.currentUser;
  }

  window.authReady = null;

  document.addEventListener("DOMContentLoaded", function () {
    window.authReady = loadNav();

    const logout = document.getElementById("logout-btn");
    if (logout) {
      logout.addEventListener("click", async function () {
        await window.api("/api/auth/logout", { method: "POST" });
        window.location.href = "/login";
      });
    }

    const protectedPages = ["/courses", "/my-courses", "/profile"];
    window.authReady.then(function () {
      if (protectedPages.includes(window.location.pathname) && !window.currentUser) {
        window.location.href = "/login";
      }
    });
  });
})();
