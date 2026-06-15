async function loadDashboard() {
  try {
    const infoRes = await fetch('/student-info');
    const infoData = await infoRes.json();

    const gpaRes = await fetch('/gpa-summary');
    const gpaData = await gpaRes.json();

    // CGPA
    const cgpa = gpaData.cgpa || 0;
    document.getElementById('cgpa').textContent = cgpa ? cgpa.toFixed(2) : '-';
    const progressBar = document.getElementById('cgpa-progress');
    setTimeout(() => { progressBar.style.width = ((cgpa / 4.0) * 100) + '%'; }, 200);

    // SGPA - آخر سيمستر
    const semesters = gpaData.semesters || [];
    let lastSem = null;
    if (semesters.length > 0) {
      lastSem = semesters.slice().sort((a, b) => {
        if (b.level !== a.level) return b.level - a.level;
        return b.semester - a.semester;
      })[0];
    }
    const sgpa = lastSem ? lastSem.sgpa : null;
    document.getElementById('sgpa').textContent = sgpa ? sgpa.toFixed(2) : '-';

    // Alarms
    const warnings = infoData.warnings_count || 0;
    const dismissalInfo = infoData.dismissal_info;
    const alarmEl = document.getElementById('alarm1');
    alarmEl.textContent = warnings;

    if (dismissalInfo && dismissalInfo.is_dismissed) {
      alarmEl.style.color = '#7f1d1d';
    } else if (warnings >= 4) {
      alarmEl.style.color = '#e53e3e';
    } else if (warnings >= 2) {
      alarmEl.style.color = '#f97316';
    } else {
      alarmEl.style.color = '#0284c7';
    }

    // Dismissal Panel
    renderDismissalPanel(dismissalInfo);

    // Grades
    const coursesRes = await fetch('/load-courses');
    const coursesData = await coursesRes.json();
    const completed = coursesData.courses ? coursesData.courses.filter(c => c.status === 'saved') : [];

    const gradesPreview = document.querySelector('.grades-preview');
    const gradesList = document.querySelector('.grades-list');

    if (completed.length > 0) {
      const first = completed[0];
      gradesPreview.textContent = first.grade ? `${first.name}: ${first.grade}` : first.name;
      gradesList.innerHTML = '';
      completed.forEach(course => {
        const div = document.createElement('div');
        div.textContent = course.grade ? `${course.name}: ${course.grade}` : course.name;
        gradesList.appendChild(div);
      });
    } else {
      gradesPreview.textContent = 'No courses yet';
      gradesList.innerHTML = '<div>No completed courses found.</div>';
    }

    updateChart(semesters, cgpa);

  } catch (err) {
    console.error('Dashboard load failed:', err);
  }
}

// ===== Dismissal Panel =====
function renderDismissalPanel(dismissalInfo) {
  const old = document.getElementById('dismissal-panel');
  if (old) old.remove();

  if (!dismissalInfo) return;

  const { consecutive_below_2, consecutive_below_1, total_below_1_7, is_dismissed, dismiss_reason } = dismissalInfo;

  // مفيش خطر - ماتعرضش
  if (!is_dismissed && consecutive_below_2 === 0 && consecutive_below_1 === 0 && total_below_1_7 === 0) return;

  const panel = document.createElement('div');
  panel.id = 'dismissal-panel';

  let bgColor = is_dismissed ? 'linear-gradient(135deg, #450a0a, #7f1d1d)' : 'linear-gradient(135deg, #1c0a00, #7c2d12)';
  let borderColor = is_dismissed ? '#fca5a5' : '#f97316';

  panel.style.cssText = `
    background: ${bgColor}; border: 2px solid ${borderColor};
    border-radius: 12px; padding: 20px; margin: 20px 0; color: white;
  `;

  let content = '';

  if (is_dismissed) {
    content = `
      <h3 style="color:#fca5a5; margin:0 0 10px; font-size:18px;">🚫 Academic Dismissal</h3>
      <p style="color:#fecaca; font-weight:600; margin:0 0 8px;">${dismiss_reason}</p>
      <p style="color:#fca5a5; font-size:13px; margin:0;">Please contact the Academic Affairs Office immediately.</p>
    `;
  } else {
    content = `<h3 style="color:#fb923c; margin:0 0 14px; font-size:16px;">⚠️ Academic Warning Tracker</h3>`;

    // ===== قاعدة 1: SGPA < 1.0 (الأشد) =====
    if (consecutive_below_1 > 0) {
      const remaining = 4 - consecutive_below_1;
      const pct = (consecutive_below_1 / 4) * 100;
      const barColor = consecutive_below_1 >= 3 ? '#ef4444' : '#f97316';
      content += `
        <div style="margin-bottom:14px;">
          <div style="display:flex; justify-content:space-between; margin-bottom:6px; align-items:center;">
            <span style="font-size:13px; color:#fca5a5; font-weight:600;">
              🚨 SGPA below 1.0 — consecutive
            </span>
            <span style="font-size:12px; background:rgba(239,68,68,0.3); color:#fca5a5; padding:2px 8px; border-radius:10px; font-weight:700;">
              ${consecutive_below_1}/4 • ${remaining} left
            </span>
          </div>
          <div style="background:rgba(255,255,255,0.1); border-radius:6px; height:10px; overflow:hidden;">
            <div style="background:${barColor}; width:${pct}%; height:10px; border-radius:6px; transition:width 0.5s;"></div>
          </div>
          <p style="color:#fca5a5; font-size:12px; margin:4px 0 0;">
            ${remaining} more consecutive semester(s) below 1.0 → dismissal
          </p>
        </div>
      `;
    }

    // ===== قاعدة 2: SGPA < 2.0 (متتالية) =====
    if (consecutive_below_2 > 0) {
      const remaining = 6 - consecutive_below_2;
      const pct = (consecutive_below_2 / 6) * 100;
      const barColor = consecutive_below_2 >= 4 ? '#ef4444' : '#f97316';
      content += `
        <div style="margin-bottom:14px;">
          <div style="display:flex; justify-content:space-between; margin-bottom:6px; align-items:center;">
            <span style="font-size:13px; color:#fed7aa; font-weight:600;">
              ⚠️ SGPA below 2.0 — consecutive
            </span>
            <span style="font-size:12px; background:rgba(249,115,22,0.3); color:#fed7aa; padding:2px 8px; border-radius:10px; font-weight:700;">
              ${consecutive_below_2}/6 • ${remaining} left
            </span>
          </div>
          <div style="background:rgba(255,255,255,0.1); border-radius:6px; height:10px; overflow:hidden;">
            <div style="background:${barColor}; width:${pct}%; height:10px; border-radius:6px; transition:width 0.5s;"></div>
          </div>
          <p style="color:#fed7aa; font-size:12px; margin:4px 0 0;">
            ${remaining} more consecutive semester(s) below 2.0 → dismissal
          </p>
        </div>
      `;
    }

    // ===== قاعدة 3: SGPA < 1.7 (غير متتالية) =====
    if (total_below_1_7 > 0) {
      const remaining = 6 - total_below_1_7;
      const pct = (total_below_1_7 / 6) * 100;
      const barColor = total_below_1_7 >= 4 ? '#ef4444' : '#eab308';
      content += `
        <div style="margin-bottom:4px;">
          <div style="display:flex; justify-content:space-between; margin-bottom:6px; align-items:center;">
            <span style="font-size:13px; color:#fde68a; font-weight:600;">
              ⚠️ SGPA below 1.7 — any semesters
            </span>
            <span style="font-size:12px; background:rgba(234,179,8,0.3); color:#fde68a; padding:2px 8px; border-radius:10px; font-weight:700;">
              ${total_below_1_7}/6 • ${remaining} left
            </span>
          </div>
          <div style="background:rgba(255,255,255,0.1); border-radius:6px; height:10px; overflow:hidden;">
            <div style="background:${barColor}; width:${pct}%; height:10px; border-radius:6px; transition:width 0.5s;"></div>
          </div>
          <p style="color:#fde68a; font-size:12px; margin:4px 0 0;">
            ${remaining} more semester(s) with SGPA below 1.7 (any order) → dismissal
          </p>
        </div>
      `;
    }
  }

  panel.innerHTML = content;

  const container = document.querySelector('.gpa-container');
  if (container) container.insertAdjacentElement('afterend', panel);
}

// ===== Chart =====
function updateChart(semesters, cgpa) {
  const ctx = document.getElementById('gpaChart').getContext('2d');
  const sorted = semesters.slice().sort((a, b) => {
    if (a.level !== b.level) return a.level - b.level;
    return a.semester - b.semester;
  });

  const labels = sorted.length > 0 ? sorted.map(s => `L${s.level}S${s.semester}`) : ['S1', 'S2', 'S3', 'S4', 'S5', 'S6', 'S7', 'S8'];
  const sgpaData = sorted.map(s => s.sgpa || 0);

  const cgpaData = [];
  let totalPoints = 0, totalCredits = 0;
  sorted.forEach(s => {
    s.courses.forEach(c => {
      const gp = {"A+":4,"A":4,"A-":3.7,"B+":3.3,"B":3,"B-":2.7,"C+":2.3,"C":2,"C-":1.7,"D+":1.3,"D":1,"F":0};
      if (c.grade && gp[c.grade] !== undefined) {
        totalPoints += gp[c.grade] * c.credits;
        totalCredits += c.credits;
      }
    });
    cgpaData.push(totalCredits > 0 ? parseFloat((totalPoints / totalCredits).toFixed(2)) : 0);
  });

  new Chart(ctx, {
    type: 'line',
    data: {
      labels,
      datasets: [
        { label: 'SGPA', data: sgpaData, backgroundColor: 'rgba(56,189,248,0.2)', borderColor: '#38bdf8', borderWidth: 3, tension: 0.4, fill: true, pointBackgroundColor: '#38bdf8' },
        { label: 'CGPA', data: cgpaData, backgroundColor: 'rgba(249,115,22,0.2)', borderColor: '#f97316', borderWidth: 3, tension: 0.4, fill: true, pointBackgroundColor: '#f97316' }
      ]
    },
    options: {
      responsive: true,
      scales: {
        y: { beginAtZero: true, max: 4, ticks: { color: '#cbd5e1' }, grid: { color: 'rgba(255,255,255,0.1)' } },
        x: { ticks: { color: '#cbd5e1' }, grid: { color: 'rgba(255,255,255,0.1)' } }
      },
      plugins: { legend: { labels: { color: '#cbd5e1' } } }
    }
  });
}

// ===== Grades Box =====
const gradesBox = document.getElementById('grades-box');
const gpaContainer = document.querySelector('.gpa-container');
gradesBox.addEventListener('click', () => {
  const isExpanded = gradesBox.classList.toggle('expanded');
  const gradesList = document.querySelector('.grades-list');
  if (isExpanded) { gpaContainer.classList.add('dimmed'); gradesList.style.display = 'block'; }
  else { gpaContainer.classList.remove('dimmed'); gradesList.style.display = 'none'; }
});

// ===== Alarm Click =====
const alarmWarning = document.querySelector('.alarm-warning');
alarmWarning.addEventListener('click', async e => {
  e.stopPropagation();
  try {
    const res = await fetch('/student-info');
    const data = await res.json();
    const di = data.dismissal_info;

    if (!di) { alert('✅ No academic warnings.'); return; }

    if (di.is_dismissed) {
      alert(`🚫 DISMISSED\n\nReason: ${di.dismiss_reason}\n\nPlease contact Academic Affairs immediately.`);
      return;
    }

    let msg = `⚠️ Academic Warning Status\n${'─'.repeat(35)}\n\n`;

    if (di.consecutive_below_1 > 0) {
      msg += `🚨 CRITICAL — SGPA below 1.0:\n   ${di.consecutive_below_1} consecutive semesters\n   ${4 - di.consecutive_below_1} more → DISMISSAL\n\n`;
    }
    if (di.consecutive_below_2 > 0) {
      msg += `⚠️ SGPA below 2.0 (consecutive):\n   ${di.consecutive_below_2} semesters\n   ${6 - di.consecutive_below_2} more → DISMISSAL\n\n`;
    }
    if (di.total_below_1_7 > 0) {
      msg += `⚠️ SGPA below 1.7 (any order):\n   ${di.total_below_1_7} semesters\n   ${6 - di.total_below_1_7} more → DISMISSAL\n\n`;
    }
    if (!di.consecutive_below_1 && !di.consecutive_below_2 && !di.total_below_1_7) {
      msg += '✅ No active warning counters.';
    }

    alert(msg);
  } catch (err) {
    alert(`Warnings: ${document.getElementById('alarm1').textContent}`);
  }
});

document.getElementById('back-btn').onclick = () => { window.location.href = '/'; };
loadDashboard();