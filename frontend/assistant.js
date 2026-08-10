// AI Helper page: note summarizer and semantic note search.

const notesInput = document.getElementById("notes-input");
const summaryOutput = document.getElementById("summary-output");
const notesOutput = document.getElementById("notes-output");
const statMode = document.getElementById("stat-mode");

const summarizeBtn = document.getElementById("summarize-btn");
const sampleNotesBtn = document.getElementById("sample-notes-btn");
const searchNotesBtn = document.getElementById("search-notes-btn");

const SAMPLE_NOTES = `Binary search requires a sorted array before it can run at all.
It compares the target against the midpoint and throws away half the range each step!
Why is that fast? Because halving repeatedly gives logarithmic time.
Insertion sort is different: it shifts larger elements to the right one at a time.`;

function labelledLine(label, value) {
  const line = document.createElement("p");
  const tag = document.createElement("span");
  tag.className = "summary-label";
  tag.textContent = `${label}: `;
  line.appendChild(tag);
  line.appendChild(document.createTextNode(value));
  return line;
}

// Shows which assistant is answering: the offline mock, or a real Gemini model.
(async () => {
  try {
    const info = await apiRequest("/assistant/mode");
    statMode.textContent = info.mode === "real" ? `Gemini · ${info.chat_model}` : "offline mock";
    statMode.title =
      info.mode === "real"
        ? `Summaries: ${info.chat_model} · Embeddings: ${info.embed_model}`
        : "Deterministic offline mode — no API key, no network call.";
    clearError();
  } catch (err) {
    statMode.textContent = "unknown";
    showError(`Could not reach the StudyTrack backend. (${err.message})`);
  }
})();

sampleNotesBtn.addEventListener("click", () => {
  notesInput.value = SAMPLE_NOTES;
  notesInput.focus();
});

summarizeBtn.addEventListener("click", async () => {
  try {
    await withBusy(summarizeBtn, async () => {
      const summary = await apiRequest("/assistant/summarize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: notesInput.value }),
      });

      summaryOutput.textContent = "";
      summaryOutput.appendChild(labelledLine("topic", summary.topic));
      summaryOutput.appendChild(labelledLine("difficulty", summary.difficulty));
      summaryOutput.appendChild(
        labelledLine("key_points", summary.key_points.length ? "" : "(none)")
      );

      const list = document.createElement("ul");
      summary.key_points.forEach((point) => {
        const item = document.createElement("li");
        item.textContent = point;
        list.appendChild(item);
      });
      summaryOutput.appendChild(list);
    });
    clearError();
  } catch (err) {
    showError(`Could not summarize those notes. (${err.message})`);
  }
});

searchNotesBtn.addEventListener("click", async () => {
  const query = document.getElementById("note-query-input").value;
  try {
    await withBusy(searchNotesBtn, async () => {
      const results = await apiRequest(`/assistant/search?query=${encodeURIComponent(query)}`);
      const best = results.length ? results[0].score : 0;

      notesOutput.textContent = "";
      results.forEach((note, index) => {
        const row = document.createElement("div");
        row.className = "rank-row";

        const rank = document.createElement("span");
        rank.className = "rank-index";
        rank.textContent = index + 1;

        const body = document.createElement("div");
        body.className = "rank-body";

        const text = document.createElement("p");
        text.className = "rank-title rank-title-wrap";
        text.textContent = note.text;

        const bar = document.createElement("div");
        bar.className = "score-bar";
        const fill = document.createElement("span");
        // Widths are relative to the top hit so the ranking stays readable.
        fill.style.width = best > 0 ? `${(note.score / best) * 100}%` : "0%";
        bar.appendChild(fill);

        body.appendChild(text);
        body.appendChild(bar);

        const tag = document.createElement("span");
        tag.className = "rank-tag score-tag";
        tag.textContent = note.score.toFixed(4);

        row.appendChild(rank);
        row.appendChild(body);
        row.appendChild(tag);
        notesOutput.appendChild(row);
      });
    });
    clearError();
  } catch (err) {
    showError(`Could not search the notes. (${err.message})`);
  }
});
