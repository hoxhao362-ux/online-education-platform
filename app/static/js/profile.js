/* 个人中心：按角色展示并修改资料 */
(function () {
  "use strict";

  const form = document.getElementById("profile-form");
  if (!form) return;

  let role = "student";

  function fill(user) {
    document.getElementById("profile-name").value = user.name || "";
    document.getElementById("profile-email").value = user.email || "";
    if (role === "student") {
      document.getElementById("profile-major").value = user.major || "";
      document.getElementById("profile-class").value = user.class_name || "";
    } else {
      document.getElementById("profile-title").value = user.title || "";
      document.getElementById("profile-dept").value = user.department || "";
    }
    const summary = document.getElementById("profile-summary");
    const account = role === "student" ? user.student_id : user.teacher_id;
    const sub = role === "student"
      ? (user.major || "未填写专业") + " · " + (user.class_name || "未填写班级")
      : (user.title || "教师") + " · " + (user.department || "未填写院系");
    summary.innerHTML =
      '<div class="avatar">' + (user.name || "?").slice(0, 1) + "</div>" +
      '<div><div class="name">' + user.name + "</div>" +
      '<div class="sub">' + account + " · " + sub + "</div></div>";

    document.getElementById("student-fields").classList.toggle("hidden", role !== "student");
    document.getElementById("student-class-field").classList.toggle("hidden", role !== "student");
    document.getElementById("teacher-title-field").classList.toggle("hidden", role !== "teacher");
    document.getElementById("teacher-dept-field").classList.toggle("hidden", role !== "teacher");
  }

  async function load() {
    const result = await window.api("/api/auth/me");
    if (result.status !== 200) {
      window.location.href = "/login";
      return;
    }
    role = result.body.data.role;
    fill(result.body.data.user);
  }

  form.addEventListener("submit", async function (event) {
    event.preventDefault();
    const payload = {
      name: document.getElementById("profile-name").value.trim(),
      email: document.getElementById("profile-email").value.trim()
    };
    if (role === "student") {
      payload.major = document.getElementById("profile-major").value.trim();
      payload.class_name = document.getElementById("profile-class").value.trim();
    } else {
      payload.title = document.getElementById("profile-title").value.trim();
      payload.department = document.getElementById("profile-dept").value.trim();
    }

    const btn = document.getElementById("save-profile");
    btn.disabled = true;
    const result = await window.api("/api/auth/profile", { method: "PUT", body: payload });
    btn.disabled = false;
    if (result.status === 200) {
      window.showToast("资料修改成功");
      window.setMsg("profile-msg", "资料修改成功", true);
      fill(result.body.data.user);
    } else {
      window.setMsg("profile-msg", result.body.message || "修改失败");
    }
  });

  document.addEventListener("DOMContentLoaded", load);
})();
