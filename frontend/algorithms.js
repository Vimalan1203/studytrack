// Algorithms page: drives the sort, binary search and report endpoints.

const sortedList = document.getElementById("sorted-list");
const searchOutput = document.getElementById("search-output");
const algorithmsOutput = document.getElementById("algorithms-output");
const statTotal = document.getElementById("stat-total");

const sortAgeBtn = document.getElementById("sort-age-btn");
const sortNameBtn = document.getElementById("sort-name-btn");
const searchNameBtn = document.getElementById("search-name-btn");
const reportBtn = document.getElementById("report-btn");

function renderRanked(container, rows) {
  container.textContent = "";
  rows.forEach((row, index) => {
    const item = document.createElement("div");
    item.className = "rank-row";

    const rank = document.createElement("span");
    rank.className = "rank-index";
    rank.textContent = index + 1;

    const body = document.createElement("div");
    body.className = "rank-body";

    const title = document.createElement("p");
    title.className = "rank-title";
    title.textContent = row.title;

    const meta = document.createElement("p");
    meta.className = "rank-meta";
    meta.textContent = row.meta;

    body.appendChild(title);
    body.appendChild(meta);

    const tag = document.createElement("span");
    tag.className = "rank-tag";
    tag.textContent = row.tag;

    item.appendChild(rank);
    item.appendChild(body);
    item.appendChild(tag);
    container.appendChild(item);
  });
}

async function runSort(field, button) {
  try {
    await withBusy(button, async () => {
      const students = await apiRequest(`/students/sorted?by=${field}`);
      statTotal.textContent = students.length;
      renderRanked(
        sortedList,
        students.map((student) => ({
          title: student.name,
          meta: student.email,
          tag: `Age ${student.age}`,
        }))
      );
    });
    clearError();
  } catch (err) {
    showError(`Could not sort the roster. (${err.message})`);
  }
}

sortAgeBtn.addEventListener("click", () => runSort("age", sortAgeBtn));
sortNameBtn.addEventListener("click", () => runSort("name", sortNameBtn));

searchNameBtn.addEventListener("click", async () => {
  const name = document.getElementById("search-name-input").value.trim();
  try {
    await withBusy(searchNameBtn, async () => {
      const student = await apiRequest(`/students/search?name=${encodeURIComponent(name)}`);
      searchOutput.textContent =
        `Found: ${student.name} (id ${student.id}), age ${student.age}, ${student.email}`;
      searchOutput.classList.remove("output-miss");
    });
    clearError();
  } catch (err) {
    // A 404 here is a real answer from the search, not a transport failure.
    searchOutput.textContent = `No match: ${err.message}`;
    searchOutput.classList.add("output-miss");
  }
});

reportBtn.addEventListener("click", async () => {
  const minAge = document.getElementById("report-age-input").value;
  try {
    await withBusy(reportBtn, async () => {
      const data = await apiRequest(`/students/report?min_age=${encodeURIComponent(minAge)}`);
      algorithmsOutput.textContent =
        `${data.report}\n\nStudents aged ${minAge}+: ${data.count_meeting_min_age}`;
    });
    clearError();
  } catch (err) {
    showError(`Could not build the roster report. (${err.message})`);
  }
});

// Fill the header count without waiting for a button press.
(async () => {
  try {
    const students = await apiRequest("/students/");
    statTotal.textContent = students.length;
    clearError();
  } catch (err) {
    showError(`Could not reach the StudyTrack backend. (${err.message})`);
  }
})();
