/* 课程中心：课程列表、搜索与选课 */
(function () {
  "use strict";

  const tbody = document.getElementById("course-tbody");
  if (!tbody) return;

  let enrolled = new Set();
  let currentRole = null;

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  async function loadEnrolled() {
    enrolled = new Set();
    if (!window.currentUser || window.currentUser.role !== "student") return;
    const result = await window.api("/api/enrollments/mine");
    if (result.status === 200) {
      result.body.data.forEach((row) => enrolled.add(row.course_id));
    }
  }

  function render(courses) {
    if (!courses.length) {
      tbody.innerHTML = '<tr><td colspan="8" class="empty">没有匹配的课程</td></tr>';
      return;
    }
    tbody.innerHTML = courses.map(function (c) {
      const isEnrolled = enrolled.has(c.course_id);
      let action = '<span class="muted">—</span>';
      if (currentRole === "student") {
        action = isEnrolled
          ? '<span class="badge success">已选</span>'
          : '<button class="btn enroll-btn" data-course-id="' + escapeHtml(c.course_id) + '">选课</button>';
      }
      return "<tr data-course-id=\"" + escapeHtml(c.course_id) + "\">" +
        "<td>" + escapeHtml(c.course_id) + "</td>" +
        "<td>" + escapeHtml(c.course_name) + "</td>" +
        "<td>" + escapeHtml(c.credit) + "</td>" +
        "<td>" + escapeHtml(c.hours) + "</td>" +
        "<td>" + escapeHtml(c.course_type) + "</td>" +
        "<td>" + escapeHtml(c.teacher_name || "—") + "</td>" +
        "<td><span class=\"badge\">开放</span></td>" +
        "<td>" + action + "</td>" +
        "</tr>";
    }).join("");

    tbody.querySelectorAll(".enroll-btn").forEach(function (btn) {
      btn.addEventListener("click", enroll);
    });
  }

  async function loadCourses(keyword) {
    currentRole = window.currentUser ? window.currentUser.role : null;
    window.setMsg("course-msg", "");
    tbody.innerHTML = '<tr><td colspan="8" class="empty">正在加载课程...</td></tr>';
    await loadEnrolled();
    let path = "/api/courses?status=1";
    if (keyword) path += "&keyword=" + encodeURIComponent(keyword);
    const result = await window.api(path);
    if (result.status === 200) {
      render(result.body.data);
    } else {
      tbody.innerHTML = '<tr><td colspan="8" class="empty">课程加载失败</td></tr>';
      window.setMsg("course-msg", result.body.message || "课程加载失败");
    }
  }

  async function enroll(event) {
    const btn = event.currentTarget;
    const courseId = btn.dataset.courseId;
    btn.disabled = true;
    btn.textContent = "提交中...";
    const result = await window.api("/api/enrollments", {
      method: "POST",
      body: { course_id: courseId }
    });
    if (result.status === 201) {
      await loadCourses(document.getElementById("search-input").value.trim());
      window.showToast("选课成功");
      window.setMsg("course-msg", "选课成功：" + courseId, true);
    } else {
      window.setMsg("course-msg", result.body.message || "选课失败");
      btn.disabled = false;
      btn.textContent = "选课";
    }
  }

  document.getElementById("search-btn").addEventListener("click", function () {
    loadCourses(document.getElementById("search-input").value.trim());
  });

  document.getElementById("search-input").addEventListener("keydown", function (event) {
    if (event.key === "Enter") {
      loadCourses(event.currentTarget.value.trim());
    }
  });

  document.addEventListener("DOMContentLoaded", async function () {
    if (window.authReady) await window.authReady;
    loadCourses("");
  });
})();
