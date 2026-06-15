const GRADES = ["A+", "A", "A-", "B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F"];

const GRADE_POINTS = {
  "A+": 4.0, "A": 4.0, "A-": 3.7,
  "B+": 3.3, "B": 3.0, "B-": 2.7,
  "C+": 2.3, "C": 2.0, "C-": 1.7,
  "D+": 1.3, "D": 1.0, "F": 0.0
};

// ===== Grades حسب attempt =====
// attempt 1 → كل الدرجات
// attempt 2 → أقصى B+
// attempt 3+ → أقصى C+
function getAvailableGrades(attemptCount) {
  if (attemptCount <= 1) return GRADES;
  if (attemptCount === 2) return ["B+", "B", "B-", "C+", "C", "C-", "D+", "D", "F"];
  return ["C+", "C", "C-", "D+", "D", "F"];
}

function getAttemptLabel(attemptCount) {
  if (attemptCount === 1) return null;
  if (attemptCount === 2) return { text: `2nd attempt • Max: B+`, cls: "attempt-2" };
  return { text: `${attemptCount}${getOrdinal(attemptCount)} attempt • Max: C+`, cls: "attempt-3" };
}

function getOrdinal(n) {
  if (n === 3) return 'rd';
  if (n === 4) return 'th';
  return 'th';
}

// ===== حساب GPA محلي =====
function recalculateGPA() {
  const tiles = document.querySelectorAll(".course-tile.saved");
  let totalPoints = 0, totalCredits = 0;
  tiles.forEach(tile => {
    const gradeSelect = tile.querySelector('.grade-select');
    const badge = tile.querySelector('.course-badge');
    const grade = gradeSelect ? gradeSelect.value : null;
    const credits = badge ? parseInt(badge.textContent) || 3 : 3;
    if (grade && GRADE_POINTS[grade] !== undefined) {
      totalPoints += GRADE_POINTS[grade] * credits;
      totalCredits += credits;
    }
  });
  if (totalCredits === 0) return null;
  return parseFloat((totalPoints / totalCredits).toFixed(2));
}

// ===== CGPA + SGPA من السيرفر =====
async function updateGPAFromServer() {
  try {
    const res = await fetch('/gpa-summary');
    const data = await res.json();
    const cgpa = data.cgpa;
    const semesters = data.semesters || [];

    const gpaInput = document.getElementById("gpa-input");
    const gpaDisplay = document.getElementById("gpa-display");

    if (cgpa !== null && cgpa !== undefined) {
      if (gpaInput) {
        gpaInput.value = cgpa.toFixed(2);
        gpaInput.readOnly = true;
        gpaInput.style.backgroundColor = "#1a2530";
        gpaInput.style.color = "#38bdf8";
        gpaInput.style.fontWeight = "700";
      }
      if (gpaDisplay) gpaDisplay.textContent = `CGPA: ${cgpa.toFixed(2)}`;
      localStorage.setItem("userGPA", cgpa.toFixed(2));
    } else {
      if (gpaDisplay) gpaDisplay.textContent = "Add grades to calculate GPA";
    }

    semesters.forEach(sem => {
      const key = `L${sem.level}S${sem.semester}`;
      const el = document.getElementById(`sgpa-${key}`);
      if (el && sem.sgpa !== null) {
        el.textContent = `SGPA: ${sem.sgpa.toFixed(2)}`;
        el.style.display = 'inline-block';
        const isLow = sem.sgpa < 2.0;
        el.style.color = isLow ? '#ef4444' : '#38bdf8';
        el.style.borderColor = isLow ? 'rgba(239,68,68,0.3)' : 'rgba(56,189,248,0.3)';
        el.style.background = isLow ? 'rgba(239,68,68,0.1)' : 'rgba(56,189,248,0.1)';
      }
    });
  } catch (err) {
    console.error("Failed to fetch GPA summary:", err);
  }
}

// ===== Fetch Courses =====
let courseData = null;

async function fetchCourseData() {
  try {
    const res = await fetch('/courses');
    if (!res.ok) throw new Error("Failed");
    const flatCourses = await res.json();
    const data = {
      level1: { sem1: [], sem2: [] }, level2: { sem1: [], sem2: [] },
      AI: { level3: { sem1: [], sem2: [] }, level4: { sem1: [], sem2: [] } },
      CS: { level3: { sem1: [], sem2: [] }, level4: { sem1: [], sem2: [] } },
      BIO: { level3: { sem1: [], sem2: [] }, level4: { sem1: [], sem2: [] } }
    };
    flatCourses.forEach(course => {
      const { name, code, hours, level, semester, department } = course;
      const item = { name, code, num: hours, level, semester };
      if (level === 1) {
        if (semester === 1) data.level1.sem1.push(item);
        else if (semester === 2) data.level1.sem2.push(item);
      } else if (level === 2) {
        if (semester === 1) data.level2.sem1.push(item);
        else if (semester === 2) data.level2.sem2.push(item);
      }
      const specs = department.filter(d => ['AI', 'CS', 'BIO'].includes(d));
      specs.forEach(spec => {
        if (level === 3) {
          if (semester === 1) data[spec].level3.sem1.push(item);
          else if (semester === 2) data[spec].level3.sem2.push(item);
        } else if (level === 4) {
          if (semester === 1) data[spec].level4.sem1.push(item);
          else if (semester === 2) data[spec].level4.sem2.push(item);
        }
      });
    });
    Object.values(data).forEach(levelOrSpec => {
      if (Array.isArray(levelOrSpec)) return;
      Object.values(levelOrSpec).forEach(semList => {
        if (Array.isArray(semList)) semList.sort((a, b) => a.code.localeCompare(b.code));
      });
    });
    courseData = data;
    return data;
  } catch (err) {
    console.error("Failed:", err);
    alert("⚠️ Could not load course catalog.");
    return null;
  }
}

// ===== Retake =====
async function retakeCourse(courseName, tileEl) {
  if (!confirm(`Register "${courseName}" as a retake?\nThis will limit your maximum grade.`)) return;

  try {
    const res = await fetch('/retake-course', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ course_name: courseName })
    });
    const data = await res.json();

    if (res.ok) {
      const newCount = data.attempt_count;

      // حدّث الـ attempt counter
      let counterEl = tileEl.querySelector('.attempt-counter');
      if (!counterEl) {
        counterEl = document.createElement('div');
        counterEl.className = 'attempt-counter';
        tileEl.querySelector('.course-name').insertAdjacentElement('afterend', counterEl);
      }
      counterEl.textContent = `× ${newCount}`;
      counterEl.style.cssText = `
        font-size: 0.75rem; font-weight: 800; color: white;
        background: ${newCount === 2 ? '#f97316' : '#ef4444'};
        border-radius: 50%; width: 22px; height: 22px;
        display: inline-flex; align-items: center; justify-content: center;
        margin-top: 4px;
      `;

      // حدّث الـ attempt badge
      const label = getAttemptLabel(newCount);
      let badge = tileEl.querySelector('.attempt-badge');
      if (label) {
        if (!badge) {
          badge = document.createElement('div');
          badge.className = `attempt-badge ${label.cls}`;
          counterEl.insertAdjacentElement('afterend', badge);
        } else {
          badge.className = `attempt-badge ${label.cls}`;
        }
        badge.textContent = label.text;
      }

      // حدّث الـ grades
      const gradeSelect = tileEl.querySelector('.grade-select');
      if (gradeSelect) {
        const availableGrades = getAvailableGrades(newCount);
        const currentVal = gradeSelect.value;
        gradeSelect.innerHTML = '<option value="">-- Grade --</option>' +
          availableGrades.map(g => `<option value="${g}" ${currentVal === g ? 'selected' : ''}>${g}</option>`).join('');
      }

      // خبّي الـ retake button لو وصل 3+
      // (مازال يظهر للطالب يقدر يزود أكتر بدون حد)

    } else {
      alert(data.error || "Failed to update retake.");
    }
  } catch (err) {
    alert("Network error.");
  }
}

// ===== Render Grid =====
function renderGrid(containerId, courses, savedState = {}) {
  const container = document.getElementById(containerId);
  if (!container) return;
  container.innerHTML = "";

  courses.forEach(course => {
    const div = document.createElement("div");
    div.classList.add("course-tile");
    div.dataset.code = course.code;
    div.dataset.name = course.name;
    div.dataset.level = course.level || 0;
    div.dataset.semester = course.semester || 0;

    const savedCourse = savedState[course.code];
    const status = savedCourse ? savedCourse.status : null;
    const savedGrade = savedCourse ? savedCourse.grade : null;
    const attemptCount = savedCourse ? (savedCourse.attempt_count || 1) : 1;

    if (status === "selected") div.classList.add("selected");
    if (status === "saved") div.classList.add("saved");

    const availableGrades = getAvailableGrades(attemptCount);
    const attemptLabel = getAttemptLabel(attemptCount);

    // عداد المرات (دايرة صغيرة)
    const counterHTML = attemptCount > 1
      ? `<div class="attempt-counter" style="font-size:0.75rem; font-weight:800; color:white; background:${attemptCount === 2 ? '#f97316' : '#ef4444'}; border-radius:50%; width:22px; height:22px; display:inline-flex; align-items:center; justify-content:center; margin-top:4px;">×${attemptCount}</div>`
      : '';

    // badge النص
    const badgeHTML = attemptLabel
      ? `<div class="attempt-badge ${attemptLabel.cls}">${attemptLabel.text}</div>`
      : '';

    // زرار Retake - يظهر بس لو saved
    const retakeBtnHTML = status === 'saved'
      ? `<button class="retake-btn" title="Register as retake">🔄 Retake</button>`
      : '';

    const gradeHTML = `
      <div class="grade-dropdown" style="display: ${status === 'saved' ? 'block' : 'none'}; margin-top: 6px;">
        <select class="grade-select" style="width:100%; padding:3px 5px; border-radius:5px; border:1px solid #38bdf8; background:#0d1b2a; color:#fff; font-size:0.8rem;">
          <option value="">-- Grade --</option>
          ${availableGrades.map(g => `<option value="${g}" ${savedGrade === g ? 'selected' : ''}>${g}</option>`).join('')}
        </select>
      </div>
    `;

    div.innerHTML = `
      <div class="course-badge">${course.num}</div>
      <div class="course-code">${course.code}</div>
      <div class="course-name">${course.name}</div>
      ${counterHTML}
      ${badgeHTML}
      ${gradeHTML}
      ${retakeBtnHTML}
    `;

    const retakeBtn = div.querySelector('.retake-btn');
    retakeBtn?.addEventListener('click', (e) => {
      e.stopPropagation();
      retakeCourse(course.name, div);
    });

    div.addEventListener("click", (e) => {
      if (e.target.classList.contains('grade-select')) return;
      if (e.target.classList.contains('retake-btn')) return;

      const gradeDropdown = div.querySelector('.grade-dropdown');
      const retakeBtnEl = div.querySelector('.retake-btn');

      if (!div.classList.contains("selected") && !div.classList.contains("saved")) {
        div.classList.add("selected");
        gradeDropdown.style.display = 'none';
        if (retakeBtnEl) retakeBtnEl.style.display = 'none';
      } else if (div.classList.contains("selected")) {
        div.classList.remove("selected");
        div.classList.add("saved");
        gradeDropdown.style.display = 'block';
        if (retakeBtnEl) retakeBtnEl.style.display = 'inline-block';
      } else if (div.classList.contains("saved")) {
        div.classList.remove("saved");
        gradeDropdown.style.display = 'none';
        if (retakeBtnEl) retakeBtnEl.style.display = 'none';
        div.querySelector('.grade-select').value = '';
      }
    });

    container.appendChild(div);
  });
}

// ===== Load User Data =====
async function loadUserData() {
  try {
    const res = await fetch('/auth-status');
    const authData = await res.json();
    if (!authData.logged_in) {
      alert("⚠️ Please log in first.");
      window.location.href = "/login";
      return null;
    }
    const coursesRes = await fetch('/load-courses');
    const coursesData = await coursesRes.json();
    const savedState = {};
    coursesData.courses.forEach(course => {
      savedState[course.code] = { status: course.status, grade: course.grade || null, attempt_count: course.attempt_count || 1 };
    });
    return { student_id: authData.student_id, savedState, gpa: coursesData.gpa };
  } catch (err) {
    console.error("Failed:", err);
    return null;
  }
}

// ===== Init =====
let currentUser = null;

document.addEventListener('DOMContentLoaded', async () => {
  const data = await fetchCourseData();
  if (!data) return;
  currentUser = await loadUserData();
  if (!currentUser) return;
  const { savedState } = currentUser;

  const gpaInput = document.getElementById("gpa-input");
  if (gpaInput) {
    gpaInput.readOnly = true;
    gpaInput.style.backgroundColor = "#1a2530";
    gpaInput.style.color = "#38bdf8";
    gpaInput.style.fontWeight = "700";
  }

  await updateGPAFromServer();

  renderGrid("lvl1-sem1", data.level1.sem1, savedState);
  renderGrid("lvl1-sem2", data.level1.sem2, savedState);
  renderGrid("lvl2-sem1", data.level2.sem1, savedState);
  renderGrid("lvl2-sem2", data.level2.sem2, savedState);

  document.querySelectorAll(".collapsible .level-header").forEach(header => {
    header.addEventListener("click", () => header.parentElement.classList.toggle("active"));
  });

  const chooseBtn = document.getElementById("choose-spec-btn");
  const specOptions = document.getElementById("spec-options");
  const specLevels = document.getElementById("spec-levels");

  chooseBtn?.addEventListener("click", () => specOptions.classList.toggle("hidden"));
  specOptions?.querySelectorAll("button").forEach(btn => {
    btn.addEventListener("click", () => {
      const spec = btn.dataset.spec;
      specOptions.classList.add("hidden");
      specLevels.classList.remove("hidden");
      localStorage.setItem("selectedSpecialization", spec);
      renderGrid("lvl3-sem1", data[spec].level3.sem1, savedState);
      renderGrid("lvl3-sem2", data[spec].level3.sem2, savedState);
      renderGrid("lvl4-sem1", data[spec].level4.sem1, savedState);
      renderGrid("lvl4-sem2", data[spec].level4.sem2, savedState);
    });
  });
});

// ===== Save =====
document.getElementById("save-btn")?.addEventListener("click", async () => {
  if (!currentUser) { alert("Please log in first."); return; }

  const tiles = document.querySelectorAll(".course-tile");
  const courses = [];
  tiles.forEach(tile => {
    const code = tile.dataset.code || tile.querySelector(".course-code").textContent;
    const name = tile.dataset.name || tile.querySelector(".course-name").textContent;
    const level = parseInt(tile.dataset.level) || 0;
    const semester = parseInt(tile.dataset.semester) || 0;
    const gradeSelect = tile.querySelector('.grade-select');
    const grade = gradeSelect ? gradeSelect.value || null : null;
    let status = "none";
    if (tile.classList.contains("selected")) status = "selected";
    else if (tile.classList.contains("saved")) status = "saved";
    if (status !== "none") courses.push({ code, name, status, grade, level, semester });
  });

  const localGpa = recalculateGPA();
  const specialization = localStorage.getItem("selectedSpecialization") || "";

  try {
    const res = await fetch('/save-courses', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ courses, gpa: localGpa, specialization })
    });
    const data = await res.json();
    await updateGPAFromServer();
    if (data.warning_message) {
      showWarningAlert(data.warning_message, data.warning_sent, data.warning_type);
    } else {
      alert(data.message || "✅ Saved successfully!");
    }
  } catch (err) {
    alert("Failed to save to server.");
  }
});

// ===== Warning Alert =====
function showWarningAlert(message, emailSent, warningType) {
  const existing = document.getElementById('gpa-warning-alert');
  if (existing) existing.remove();

  const isDismissed = warningType === 'dismissed';
  const isCritical = message.includes('1.0') || message.includes('CRITICAL');

  let bgColor = 'linear-gradient(135deg, #c53030, #9b2c2c)';
  if (isDismissed) bgColor = 'linear-gradient(135deg, #450a0a, #7f1d1d)';
  else if (isCritical) bgColor = 'linear-gradient(135deg, #7c2d12, #9a3412)';

  const alertDiv = document.createElement('div');
  alertDiv.id = 'gpa-warning-alert';
  alertDiv.style.cssText = `
    position: fixed; top: 20px; left: 50%; transform: translateX(-50%);
    background: ${bgColor}; color: white; padding: 20px 30px; border-radius: 12px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.5); z-index: 9999;
    max-width: 560px; width: 90%; text-align: center;
    font-family: 'Segoe UI', sans-serif;
    border: 2px solid rgba(255,255,255,0.2);
  `;

  const emailNote = emailSent
    ? `<p style="margin:8px 0 0; font-size:13px; color:#fed7d7;">📧 An official notice has been sent to your email.</p>`
    : `<p style="margin:8px 0 0; font-size:13px; color:#fed7d7;">💡 Add your email in Chat settings to receive official notices.</p>`;

  alertDiv.innerHTML = `
    ${isDismissed ? '<p style="font-size:22px; margin:0 0 8px;">🚫</p>' : isCritical ? '<p style="font-size:22px; margin:0 0 8px;">🚨</p>' : ''}
    <p style="margin:0; font-weight:700; font-size:15px;">${message}</p>
    ${emailNote}
    <button onclick="document.getElementById('gpa-warning-alert').remove()"
      style="margin-top:14px; background:rgba(255,255,255,0.2); border:none; color:white;
             padding:6px 18px; border-radius:6px; cursor:pointer; font-weight:600;">
      Dismiss
    </button>
  `;

  document.body.appendChild(alertDiv);
  setTimeout(() => {
    if (document.getElementById('gpa-warning-alert')) document.getElementById('gpa-warning-alert').remove();
  }, 12000);
}

// ===== Analyze =====
document.getElementById("analyze-btn")?.addEventListener("click", async () => {
  const gpaStr = localStorage.getItem("userGPA");
  if (!gpaStr) { alert("Please add grades first."); return; }
  const gpa = parseFloat(gpaStr);
  if (isNaN(gpa) || gpa < 0 || gpa > 4) { alert("Invalid GPA."); return; }
  const savedTiles = document.querySelectorAll(".course-tile.saved");
  const completed = Array.from(savedTiles).map(t => t.querySelector(".course-name").textContent.trim()).filter(n => n);
  if (completed.length === 0) { alert("⚠️ Please mark at least one course as 'saved'."); return; }
  try {
    const response = await fetch('/recommend', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ gpa, completed })
    });
    if (!response.ok) { const err = await response.json(); alert("Error: " + (err.error || "Unknown")); return; }
    const result = await response.json();
    const resultsDiv = document.getElementById('recommendation-results');
    const contentDiv = document.getElementById('recommendation-content');
    if (!result.length) {
      contentDiv.innerHTML = `<div style="text-align:center; padding:24px; background:#fff8f8; border-radius:10px; border:1px solid #ffebee;"><p style="color:#c53030; font-weight:600; margin:0;">No courses recommended.</p></div>`;
    } else {
      let tableHTML = `<table style="width:100%; border-collapse:collapse; background:white; border-radius:10px; overflow:hidden; box-shadow:0 2px 6px rgba(0,0,0,0.06);"><thead><tr style="background:#2c5aa0; color:white;"><th style="padding:14px 16px; text-align:left;">Course Name</th><th style="padding:14px 16px; text-align:center;">Hours</th></tr></thead><tbody>`;
      result.forEach(c => { tableHTML += `<tr style="border-bottom:1px solid #edf2f7;"><td style="padding:14px 16px; color:#1a202c; font-weight:600;">${c.name}</td><td style="padding:14px 16px; text-align:center; color:#2b6cb0; font-weight:700;">${c.num}</td></tr>`; });
      tableHTML += `</tbody></table>`;
      contentDiv.innerHTML = tableHTML;
    }
    resultsDiv.style.display = 'block';
    resultsDiv.scrollIntoView({ behavior: 'smooth' });
  } catch (error) {
    alert("Could not connect to the server.");
  }
});

document.getElementById("back-home-btn")?.addEventListener("click", () => { window.location.href = "/"; });
document.getElementById("gpa-btn")?.addEventListener("click", () => { document.getElementById("gpa-popup")?.classList.toggle("hidden"); });
document.getElementById("save-gpa-btn")?.addEventListener("click", async () => { await updateGPAFromServer(); });