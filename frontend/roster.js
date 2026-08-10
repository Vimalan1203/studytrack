// Roster page: renders the student cards and handles create / update / delete.

const rosterList = document.getElementById("roster-list");
const studentForm = document.getElementById("student-form");
const rosterCount = document.getElementById("roster-count");
const statTotal = document.getElementById("stat-total");
const statAvgAge = document.getElementById("stat-avg-age");

// Recomputed from the DOM so it stays right after an add, an edit or a delete.
function updateStats() {
  const cards = rosterList.querySelectorAll(".student-card");
  const ages = [...cards].map((card) => Number(card.dataset.age));
  const total = ages.length;

  rosterCount.textContent = total === 1 ? "1 student" : `${total} students`;
  statTotal.textContent = total;
  statAvgAge.textContent = total
    ? (ages.reduce((sum, age) => sum + age, 0) / total).toFixed(1)
    : "—";
}

function initialsOf(name) {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");
}

function buildStudentCard(student) {
  const card = document.createElement("article");
  card.className = "student-card";
  card.dataset.id = student.id;
  card.dataset.age = student.age;

  const head = document.createElement("div");
  head.className = "card-head";

  const avatar = document.createElement("span");
  avatar.className = "avatar";
  avatar.setAttribute("aria-hidden", "true");
  avatar.textContent = initialsOf(student.name);

  const identity = document.createElement("div");
  identity.className = "card-identity";

  const name = document.createElement("p");
  name.className = "student-name";
  name.textContent = student.name;
  name.title = student.name;

  const email = document.createElement("p");
  email.className = "student-email";
  email.textContent = student.email;
  email.title = student.email;

  identity.appendChild(name);
  identity.appendChild(email);
  head.appendChild(avatar);
  head.appendChild(identity);

  const age = document.createElement("p");
  age.className = "student-age";
  age.textContent = `Age: ${student.age}`;

  const actions = document.createElement("div");
  actions.className = "card-actions";

  const ageInput = document.createElement("input");
  ageInput.type = "number";
  ageInput.min = "1";
  ageInput.className = "age-input";
  ageInput.value = student.age;
  ageInput.setAttribute("aria-label", `Age for ${student.name}`);

  const saveBtn = document.createElement("button");
  saveBtn.type = "button";
  saveBtn.className = "save-age-btn";
  saveBtn.textContent = "Save Age";

  const deleteBtn = document.createElement("button");
  deleteBtn.type = "button";
  deleteBtn.className = "delete-btn";
  deleteBtn.textContent = "Delete";

  actions.appendChild(ageInput);
  actions.appendChild(saveBtn);
  actions.appendChild(deleteBtn);

  card.appendChild(head);
  card.appendChild(age);
  card.appendChild(actions);
  return card;
}

function renderRoster(students) {
  rosterList.textContent = "";
  students.forEach((student) => rosterList.appendChild(buildStudentCard(student)));
  updateStats();
}

async function loadRoster() {
  try {
    renderRoster(await apiRequest("/students/"));
    clearError();
  } catch (err) {
    showError(`Could not reach the StudyTrack backend. (${err.message})`);
  }
}

// ONE delegated listener for every card control in the roster.
rosterList.addEventListener("click", async (event) => {
  const card = event.target.closest(".student-card");
  if (!card) {
    return;
  }
  const studentId = card.dataset.id;

  if (event.target.classList.contains("save-age-btn")) {
    const newAge = Number(card.querySelector(".age-input").value);
    try {
      const updated = await apiRequest(`/students/${studentId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ age: newAge }),
      });
      card.querySelector(".student-age").textContent = `Age: ${updated.age}`;
      card.dataset.age = updated.age;
      updateStats();
      clearError();
    } catch (err) {
      showError(`Could not update that student's age. (${err.message})`);
    }
    return;
  }

  if (event.target.classList.contains("delete-btn")) {
    try {
      await apiRequest(`/students/${studentId}`, { method: "DELETE" });
      card.remove();
      updateStats();
      clearError();
    } catch (err) {
      showError(`Could not delete that student. (${err.message})`);
    }
  }
});

studentForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const payload = {
    name: document.getElementById("name-input").value.trim(),
    email: document.getElementById("email-input").value.trim(),
    age: Number(document.getElementById("age-input").value),
  };

  try {
    const created = await apiRequest("/students/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    rosterList.appendChild(buildStudentCard(created));
    updateStats();
    studentForm.reset();
    clearError();
  } catch (err) {
    showError(`Could not add that student. (${err.message})`);
  }
});

loadRoster();
