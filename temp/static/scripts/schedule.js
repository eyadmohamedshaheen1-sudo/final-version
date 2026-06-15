const DAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"];
const TIMES = [
  "8:00 AM", "9:00 AM", "10:00 AM", "11:00 AM",
  "12:00 PM", "1:00 PM", "2:00 PM", "3:00 PM",
  "4:00 PM", "5:00 PM"
];

// schedule: { "CourseName": { day, time, room, colorIndex } }
let schedule = {};
let savedCourses = [];
let colorMap = {};
let colorCounter = 0;

// ===== جيب لون لكل مادة =====
function getCourseColor(courseName) {
  if (colorMap[courseName] === undefined) {
    colorMap[courseName] = colorCounter % 8;
    colorCounter++;
  }
  return colorMap[courseName];
}

// ===== بنّي الجدول =====
function buildTable() {
  const tbody = document.getElementById('schedule-body');
  tbody.innerHTML = '';

  TIMES.forEach(time => {
    const tr = document.createElement('tr');

    // Time cell
    const timeTd = document.createElement('td');
    timeTd.textContent = time;
    tr.appendChild(timeTd);

    // Day cells
    DAYS.forEach(day => {
      const td = document.createElement('td');
      td.dataset.day = day;
      td.dataset.time = time;

      // شوف لو في مادة في الـ slot ده
      const entry = Object.entries(schedule).find(([name, s]) => s.day === day && s.time === time);
      if (entry) {
        const [courseName, data] = entry;
        const colorIdx = getCourseColor(courseName);
        td.innerHTML = `
          <div class="course-cell color-${colorIdx}">
            <button class="remove-btn" onclick="removeCourse('${courseName}')">×</button>
            <div class="course-name">${courseName}</div>
            ${data.room ? `<div class="course-room">📍 ${data.room}</div>` : ''}
          </div>
        `;
      }

      tr.appendChild(td);
    });

    tbody.appendChild(tr);
  });
}

// ===== شيل مادة من الجدول =====
function removeCourse(courseName) {
  delete schedule[courseName];
  buildTable();
}

// ===== حمّل المواد المحفوظة =====
async function loadSavedCourses() {
  try {
    const res = await fetch('/load-courses');
    const data = await res.json();
    savedCourses = data.courses
      ? data.courses.filter(c => c.status === 'saved').map(c => c.name)
      : [];

    const select = document.getElementById('course-select');
    select.innerHTML = '<option value="">-- Select Course --</option>';
    savedCourses.forEach(name => {
      const opt = document.createElement('option');
      opt.value = name;
      opt.textContent = name;
      select.appendChild(opt);
    });
  } catch (err) {
    console.error('Failed to load courses:', err);
  }
}

// ===== حمّل الجدول المحفوظ =====
async function loadSchedule() {
  try {
    const res = await fetch('/load-schedule');
    if (res.ok) {
      const data = await res.json();
      schedule = {};
      data.forEach(entry => {
        schedule[entry.course_name] = {
          day: entry.day,
          time: entry.time,
          room: entry.room || ''
        };
      });
      buildTable();
    }
  } catch (err) {
    console.error('Failed to load schedule:', err);
  }
}

// ===== أضف مادة للجدول =====
document.getElementById('add-btn').addEventListener('click', () => {
  const courseName = document.getElementById('course-select').value;
  const day = document.getElementById('day-select').value;
  const time = document.getElementById('time-select').value;
  const room = document.getElementById('room-input').value.trim();
  const msg = document.getElementById('add-msg');

  if (!courseName || !day || !time) {
    msg.innerHTML = '<span style="color:#ef4444;">❌ Please select course, day and time.</span>';
    return;
  }

  // شوف لو الـ slot مشغول
  const slotTaken = Object.entries(schedule).find(([name, s]) => s.day === day && s.time === time);
  if (slotTaken) {
    msg.innerHTML = `<span style="color:#ef4444;">❌ This slot is already taken by "${slotTaken[0]}".</span>`;
    return;
  }

  // شوف لو المادة موجودة بالفعل
  if (schedule[courseName]) {
    msg.innerHTML = `<span style="color:#f97316;">⚠️ "${courseName}" is already in the schedule. Remove it first.</span>`;
    return;
  }

  schedule[courseName] = { day, time, room };
  buildTable();
  msg.innerHTML = `<span style="color:#22c55e;">✅ "${courseName}" added to ${day} at ${time}.</span>`;

  // Reset selects
  document.getElementById('course-select').value = '';
  document.getElementById('day-select').value = '';
  document.getElementById('time-select').value = '';
  document.getElementById('room-input').value = '';

  setTimeout(() => { msg.innerHTML = ''; }, 3000);
});

// ===== احفظ الجدول =====
document.getElementById('save-schedule-btn').addEventListener('click', async () => {
  const entries = Object.entries(schedule).map(([name, data]) => ({
    course_name: name,
    day: data.day,
    time: data.time,
    room: data.room || ''
  }));

  try {
    const res = await fetch('/save-schedule', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ schedule: entries })
    });
    const data = await res.json();

    if (res.ok) {
      document.getElementById('add-msg').innerHTML = '<span style="color:#22c55e;">✅ Schedule saved successfully!</span>';
      setTimeout(() => { document.getElementById('add-msg').innerHTML = ''; }, 3000);
    } else {
      document.getElementById('add-msg').innerHTML = `<span style="color:#ef4444;">❌ ${data.error}</span>`;
    }
  } catch (err) {
    document.getElementById('add-msg').innerHTML = '<span style="color:#ef4444;">❌ Network error.</span>';
  }
});

// ===== امسح كل الجدول =====
document.getElementById('clear-schedule-btn').addEventListener('click', () => {
  if (confirm('Are you sure you want to clear the entire schedule?')) {
    schedule = {};
    buildTable();
  }
});

// ===== Initialize =====
document.addEventListener('DOMContentLoaded', async () => {
  buildTable();
  await loadSavedCourses();
  await loadSchedule();
});