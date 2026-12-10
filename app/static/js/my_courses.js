/* 我的课程：学生已选课程与成绩状态 */
(function () {
  "use strict";

  const tbody = document.getElementById("my-course-tbody");
  if (!tbody) return;

  function escapeHtml(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  async function load() {
    const result = await window.api("/api/enrollments/mine");
    if (result.status !== 200) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty">仅学生可查看已选课程</td></tr>';
      window.setMsg("my-course-msg", result.body.message || "查询失败");
      return;
    }
    const rows = result.body.data;
    if (!rows.length) {
      tbody.innerHTML = '<tr><td colspan="6" class="empty">还没有选课，去课程中心看看吧</td></tr>';
      return;
    }
    tbody.innerHTML = rows.map(function (row) {
      const scoreText = row.score == null
        ? '<span class="badge gray">未录入</span>'
        : '<strong>' + escapeHtml(row.score) + '</strong>';
      return "<tr data-course-id=\"" + escapeHtml(row.course_id) + "\">" +
        "<td>" + escapeHtml(row.course_id) + "</td>" +
        "<td>" + escapeHtml(row.course_name) + "</td>" +
        "<td>" + escapeHtml(row.credit) + "</td>" +
        "<td>" + escapeHtml(row.term) + "</td>" +
        "<td>" + escapeHtml(row.exam_type) + "</td>" +
        "<td>" + scoreText + "</td>" +
        "</tr>";
    }).join("");
  }

  document.addEventListener("DOMContentLoaded", load);
})();
