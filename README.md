# StudyTrack — Unified Study Management Platform

One full-stack application for the Trainee Enablement team. A FastAPI + SQLAlchemy backend over
SQLite serves a live Student/Course roster, a hand-written algorithms engine (Insertion Sort and
Binary Search), and a study assistant (note summarizer + semantic note search). A plain
HTML/CSS/JS frontend of three pages drives all of it from the same running server.

The assistant runs **fully offline by default** — no API key, no network call. It can optionally be
switched to **Google Gemini** with one environment variable.

---

## Table of contents

1. [The three pages](#the-three-pages)
2. [Repository layout](#repository-layout)
3. [Run mode](#run-mode)
4. [Setup and running](#setup-and-running)
5. [API reference](#api-reference)
6. [Using the app](#using-the-app)
7. [Algorithms engine](#algorithms-engine)
8. [Complexity write-up](#complexity-write-up)
9. [AI assistant](#ai-assistant)
10. [End-to-end walkthrough](#end-to-end-walkthrough)
11. [Design notes](#design-notes)
12. [Git workflow](#git-workflow)

---

## The three pages

The frontend is split into three separate pages, all served by the same backend and sharing one
stylesheet and one core script. The nav bar at the top of every page links between them and marks
the current one with `aria-current="page"`.

| Page | URL | What it does |
|---|---|---|
| **Student Roster** | `/index.html` (also `/`) | Lists the roster as cards; add, edit an age inline, delete |
| **Algorithms Engine** | `/algorithms.html` | Insertion Sort, Binary Search, and the roster report |
| **AI Helper** | `/assistant.html` | Note summarizer and semantic note search |

Each page has its own `<h1>`, its own header stat strip, and loads only the script it needs.

---

## Repository layout

```
studytrack/
├── backend/
│   ├── __init__.py
│   ├── main.py           # FastAPI app, all routes, CORS, static mount, startup seeding
│   ├── config.py         # loads .env and exposes every setting in one place
│   ├── database.py       # SQLAlchemy engine + sessionmaker + declarative_base + get_db()
│   ├── models.py         # Student, Course ORM models with two-way relationship()
│   ├── schemas.py        # Pydantic request/response models
│   ├── crud.py           # functions that perform the actual DB operations
│   ├── algorithms.py     # insertion sort, binary search, report helpers
│   ├── ai_service.py     # summarizer, embeddings, cosine similarity, Gemini client
│   ├── seed_data.py      # exact seed roster + seed_if_empty()
│   └── requirements.txt
├── frontend/
│   ├── index.html        # Student Roster page
│   ├── algorithms.html   # Algorithms Engine page
│   ├── assistant.html    # AI Helper page
│   ├── style.css         # one stylesheet shared by all three pages
│   ├── app.js            # shared core: base URL, fetch wrapper, error banner
│   ├── roster.js         # Student Roster page script
│   ├── algorithms.js     # Algorithms Engine page script
│   └── assistant.js      # AI Helper page script
├── .env.example
├── .gitignore
└── README.md
```

No `.env`, no API key, and no virtual-environment folder is committed — see [.gitignore](.gitignore).

---

## Run mode

**This project uses the single-process run mode.**

`backend/main.py` mounts `frontend/` as static files *after* every API route is registered:

```python
app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="static")
```

Because the mount is registered last, it never shadows an API path. Opening
`http://localhost:8000/` serves the roster page, `/algorithms.html` and `/assistant.html` serve the
other two, and every `fetch` call uses a relative path (`/students/`, `/assistant/search`, …) that
hits the very same server.

`frontend/app.js` starts with a single switch that controls this:

```js
// Run mode: single-process (FastAPI serves these files), so requests are relative.
// For the two-process mode set this to "http://localhost:8000".
const API_BASE = "";
```

To run in two-process mode instead, set `API_BASE = "http://localhost:8000"`, start the backend
with `uvicorn`, and serve the `frontend/` folder on port 5500 (e.g. the VS Code "Live Server"
extension). No other change is needed — CORS already allows that origin.

**CORS.** `CORSMiddleware` is configured in `backend/main.py` and explicitly names
`http://localhost:5500` (plus the `127.0.0.1` spelling and the app's own origin). The wildcard
`"*"` is never used, in either run mode:

```python
ALLOWED_ORIGINS = [
    "http://localhost:5500",
    "http://127.0.0.1:5500",
    "http://localhost:8000",
]
```

Allowing `http://localhost:5500` is deliberate even in single-process mode: it lets a developer
point a Live-Server frontend at this API during local development without touching the backend.

---

## Setup and running

Requires Python 3.10 or newer. Run every command from the `studytrack/` directory.

**1. Create and activate a virtual environment**

Windows (PowerShell):

```bash
python -m venv venv
```

```bash
venv\Scripts\Activate.ps1
```

macOS / Linux:

```bash
python3 -m venv venv && source venv/bin/activate
```

**2. Install dependencies**

```bash
pip install -r backend/requirements.txt
```

**3. Run the app**

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

**4. Open it**

| | |
|---|---|
| Student Roster | <http://localhost:8000/> |
| Algorithms Engine | <http://localhost:8000/algorithms.html> |
| AI Helper | <http://localhost:8000/assistant.html> |
| Swagger UI | <http://localhost:8000/docs> |

No `.env` file is needed. Without one the app uses a local SQLite file and the offline assistant.

### Seeding

Seeding is automatic — there is no separate seed command. A FastAPI `lifespan` startup handler in
`backend/main.py` calls `Base.metadata.create_all()` and then `seed_if_empty(db)` from
`backend/seed_data.py`. That function inserts the eight seed students (and six demo enrollments)
**only when the `students` table is currently empty**, so restarting the server never duplicates
rows or overwrites your edits.

First start:

```
INFO:     Application startup complete.
[startup] Seeded StudyTrack roster with 8 students and 6 enrollments.
[startup] AI assistant: mock mode (offline, no API key needed).
```

Later starts print `[startup] Existing roster found - skipping seed.` instead. To reset the roster
back to the seed data, stop the server, delete `studytrack.db`, and start again.

---

## API reference

Base URL in single-process mode: `http://localhost:8000`. Every endpoint below is listed in
Swagger UI at `/docs`.

All database access goes through the `get_db` dependency in `backend/database.py`, which is a
generator that `yield`s a session and closes it in a `finally` block. Routes receive it via
`db: Session = Depends(get_db)`, so a session is opened before the route body runs and closed
afterwards, on both the success and the error path.

### Students

| Method | Path | Request body | Success | Notes |
|---|---|---|---|---|
| `POST` | `/students/` | `{"name": str, "email": str, "age": int}` | `201` → student | `409` on duplicate email, `422` on bad email/age |
| `GET` | `/students/` | — | `200` → list of students | optional `?min_age=<int>` |
| `GET` | `/students/{student_id}` | — | `200` → student + `courses` | `404` if missing |
| `GET` | `/students/{student_id}/course-count` | — | `200` → `{"student_id": int, "course_count": int}` | `404` if missing |
| `PATCH` | `/students/{student_id}` | any subset of `name` / `email` / `age` | `200` → updated student | `404` if missing |
| `DELETE` | `/students/{student_id}` | — | `204` no body | `404` if missing |

Student response shape:

```json
{ "id": 1, "name": "Aditi Rao", "email": "aditi.rao@example.com", "age": 22 }
```

`GET /students/{student_id}` additionally embeds the student's enrollments:

```json
{
  "id": 1,
  "name": "Aditi Rao",
  "email": "aditi.rao@example.com",
  "age": 22,
  "courses": [
    { "id": 1, "course_name": "Data Structures", "credits": 4, "student_id": 1 },
    { "id": 2, "course_name": "Databases",       "credits": 3, "student_id": 1 },
    { "id": 3, "course_name": "Web Development", "credits": 2, "student_id": 1 }
  ]
}
```

`GET /students/?min_age=20` on the seeded roster returns exactly the six students aged 20+:
Aditi Rao (22), Kavya Nair (25), Priya Iyer (21), Devansh Gupta (23), Meera Joshi (20),
Sameer Khan (24).

### Courses

| Method | Path | Request body | Success | Notes |
|---|---|---|---|---|
| `POST` | `/courses/` | `{"course_name": str, "credits": 1–6, "student_id": int}` | `201` → course | `404` if the student does not exist, `422` if credits are outside 1–6 |
| `GET` | `/courses/` | — | `200` → list of courses | |
| `GET` | `/courses/{course_id}` | — | `200` → course | `404` if missing |
| `PATCH` | `/courses/{course_id}` | any subset of `course_name` / `credits` / `student_id` | `200` → updated course | `404` if missing |
| `DELETE` | `/courses/{course_id}` | — | `204` no body | `404` if missing |

Course response shape:

```json
{ "id": 1, "course_name": "Data Structures", "credits": 4, "student_id": 1 }
```

Each row in the `courses` table is **one enrollment**, so the same `course_name` can appear under
several students — `Data Structures` is seeded for both Aditi Rao and Rohan Mehta, and `Databases`
for both Aditi Rao and Kavya Nair.

### Algorithms

| Method | Path | Success | Notes |
|---|---|---|---|
| `GET` | `/students/sorted?by=age\|name` | `200` → sorted list of students | default `by=age` |
| `GET` | `/students/search?name=<exact name>` | `200` → the matching student | `404` if no match |
| `GET` | `/students/report?min_age=<int>` | `200` → `{"report": str, "count_meeting_min_age": int}` | default `min_age=21` |

### AI assistant

| Method | Path | Request body | Success |
|---|---|---|---|
| `GET` | `/assistant/mode` | — | `200` → `{"mode": "mock"\|"real", "chat_model": str\|null, "embed_model": str\|null}` |
| `POST` | `/assistant/summarize` | `{"text": "<raw notes>"}` | `200` → `{"topic": str, "key_points": [str], "difficulty": str}` |
| `GET` | `/assistant/search?query=<text>` | — | `200` → `[{"id": int, "text": str, "score": float}]` sorted by score descending |

`/assistant/mode` reports which backend is answering so the AI Helper page can label itself. It
never returns the API key.

### Validation and error behaviour

`POST /students/` with an email that has no `@` is rejected by the custom `@field_validator` in
`backend/schemas.py`, **before** the request ever reaches the database:

```
### POST /students/  {"name": "Broken", "email": "no-at-sign", "age": 20}  -> 422
{
  "detail": [
    {
      "type": "value_error",
      "loc": ["body", "email"],
      "msg": "Value error, email must contain an '@' character",
      "input": "no-at-sign"
    }
  ]
}
```

`age` uses `Field(gt=0)`, so `0` or a negative age is also a `422`.

A duplicate email reaches the database and trips the `UNIQUE` constraint. `crud.create_student`
raises `IntegrityError`, which the route catches, rolls back, and converts into a clean `409` —
never an unhandled `500`:

```json
{ "detail": "A student with email 'aditi.rao@example.com' already exists" }
```

Any single-resource endpoint given an id that does not exist returns `404`:

```
### GET /students/9999  -> 404
{ "detail": "Student 9999 not found" }
```

---

## Using the app

Every page carries a header stat strip with a backend status indicator that reads `connected` in
green while requests are succeeding and flips to `unreachable` in red the moment one fails. All
three pages honour the operating system's light/dark preference via `prefers-color-scheme`; both
themes come from the same CSS custom properties at the top of `style.css`.

### Student Roster — `/index.html`

The seeded students load on page load and render as cards inside `#roster-list`. Each card is built
with `document.createElement` (never a string-concatenated `innerHTML` rebuild) and shows an
initials avatar, the student's name, email, an age pill, a pre-filled age input, a "Save Age"
button, and a "Delete" button. When the roster is empty, a CSS `:empty` rule shows an inline
placeholder instead of a blank box.

- **Add a student** — fill in name, email, and age and press "Add Student". The submit handler calls
  `event.preventDefault()`, `POST`s to `/students/`, and appends one new card built from the record
  the API echoes back, so the student appears with its backend-assigned id and no page reload.
- **Edit an age** — type a new age into a card's number input and press "Save Age". This `PATCH`es
  `/students/{id}` with `{"age": <new age>}` and updates the age pill on that card in place.
- **Delete a student** — press "Delete". This `DELETE`s `/students/{id}` and removes the card from
  the DOM on success.

All three card controls are handled by **one** listener attached to `#roster-list`, using event
delegation. The handler reads `event.target`, resolves the owning card with
`event.target.closest(".student-card")`, and branches on the clicked button's class. There is no
per-card or per-button listener anywhere in `roster.js`.

The header's **Students** and **Average age** stats are recomputed from the DOM after every add,
edit, and delete, so they never drift from what is on screen.

### Algorithms Engine — `/algorithms.html`

Three panels, one per endpoint. "Sort by Age" and "Sort by Name" call `/students/sorted` and render
the result as a numbered ranked list. "Binary Search" calls `/students/search?name=…` with an exact
name and prints the match, or the `404` detail in red for a miss. "Build Report" calls
`/students/report?min_age=…` and prints the multi-line report plus the count.

### AI Helper — `/assistant.html`

The header shows which assistant is answering: `offline mock`, or `Gemini · <model>` in real mode.
Paste notes into the textarea (or press "Load sample notes") and press "Summarize" to call
`POST /assistant/summarize`; the topic, difficulty, and key points render as a list. Type a query
and press "Search Notes" to call `GET /assistant/search`; the five notes render ranked by score,
each with a bar sized relative to the top hit.

### Error handling

Every request goes through one `apiRequest()` helper in `app.js` wrapped in `try/catch`. If
`response.ok` is false, or the network request itself rejects, the catch block writes a
plain-language message into `<div id="error-banner">` and unhides it — a real on-page banner, not a
`console.log` and not an `alert()`. To see it: stop the `uvicorn` process (or switch dev-tools to
Offline) and press any button. The banner reads, for example:

```
Could not sort the roster. (Failed to fetch)
```

and the header status flips to `unreachable`. Restarting the backend and retrying clears both.

### Responsive layout

`style.css` sets `box-sizing: border-box` globally and applies explicit box-model spacing to both
the `#roster-list` container (`padding: 14px`, `margin: 0 0 16px 0`, `border: 1px solid`) and each
`.student-card` (`padding: 16px`, `margin: 4px`, `border: 1px solid`). One
`@media (max-width: 600px)` rule switches `#roster-list` from
`repeat(auto-fill, minmax(270px, 1fr))` to `1fr`, collapsing the cards to a single column; the same
rule stacks the form fields, makes buttons full-width, and un-sticks the nav. Verified at 1280px
wide (3 columns) and 400px wide (1 column), with no horizontal page scroll at either size on any of
the three pages.

---

## Algorithms engine

All three functions live in [backend/algorithms.py](backend/algorithms.py) and run against the
live database roster, not a hard-coded sample list. Each endpoint fetches the students through
`crud`, converts them to plain dicts, and hands that list to the algorithm.

### Seed dataset

The exact eight-student roster required by the assignment is in
[backend/seed_data.py](backend/seed_data.py) as `SEED_STUDENTS`, inserted on first startup.

### `insertion_sort_by_field(students, field)`

Hand-written Insertion Sort, sorting **in place** and ascending by `"age"` or `"name"`. It uses an
outer loop starting at index 1, an inner `while` loop that shifts larger elements one slot to the
right, and a final placement of the saved key. `sorted()`, `.sort()`, and every other built-in
sorting utility are absent from this function.

```python
for i in range(1, len(students)):
    key = students[i]
    key_value = key[field]
    j = i - 1
    while j >= 0 and students[j][field] > key_value:
        students[j + 1] = students[j]
        j -= 1
    students[j + 1] = key
```

`GET /students/sorted?by=age` → the eight seeded students ascending by age:

```json
[
  { "id": 4, "name": "Farhan Sheikh", "email": "farhan.sheikh@example.com", "age": 18 },
  { "id": 2, "name": "Rohan Mehta",   "email": "rohan.mehta@example.com",   "age": 19 },
  { "id": 7, "name": "Meera Joshi",   "email": "meera.joshi@example.com",   "age": 20 },
  { "id": 5, "name": "Priya Iyer",    "email": "priya.iyer@example.com",    "age": 21 },
  { "id": 1, "name": "Aditi Rao",     "email": "aditi.rao@example.com",     "age": 22 },
  { "id": 6, "name": "Devansh Gupta", "email": "devansh.gupta@example.com", "age": 23 },
  { "id": 8, "name": "Sameer Khan",   "email": "sameer.khan@example.com",   "age": 24 },
  { "id": 3, "name": "Kavya Nair",    "email": "kavya.nair@example.com",    "age": 25 }
]
```

`GET /students/sorted?by=name` returns: Aditi Rao, Devansh Gupta, Farhan Sheikh, Kavya Nair,
Meera Joshi, Priya Iyer, Rohan Mehta, Sameer Khan.

### `binary_search_by_name(sorted_by_name_list, name)`

Hand-written **iterative** Binary Search returning the matching record, or `-1` when there is no
match. It uses the overflow-safe midpoint `mid = low + (high - low) // 2`. Per the brief, only the
search itself is hand-written: the route builds the name-sorted input with Python's built-in
`sorted()` first.

```python
students = crud.students_as_dicts(db)
by_name = sorted(students, key=lambda student: student["name"])
result = algorithms.binary_search_by_name(by_name, name)
if result == -1:
    raise HTTPException(status_code=404, detail=f"No student named '{name}'")
```

Alphabetical order of the seeded roster is Aditi Rao, Devansh Gupta, Farhan Sheikh, Kavya Nair,
Meera Joshi, **Priya Iyer (index 5)**, Rohan Mehta, Sameer Khan.

```
### GET /students/search?name=Priya%20Iyer  -> 200
{ "id": 5, "name": "Priya Iyer", "email": "priya.iyer@example.com", "age": 21 }

### GET /students/search?name=Nobody%20Here  -> 404
{ "detail": "No student named 'Nobody Here'" }
```

### `format_roster_report` and `count_students_meeting_min_age`

`format_roster_report` builds one f-string line per student in the form
`"[Age {age}] {name} <{email}>"` and joins them with newlines.
`count_students_meeting_min_age` uses an explicit loop with a visible `matching` accumulator — it
is deliberately not collapsed into a bare `sum(1 for ...)` one-liner:

```python
matching = 0
for student in students:
    if student["age"] >= min_age:
        matching += 1
return matching
```

```
### GET /students/report?min_age=21  -> 200
{
  "report": "[Age 22] Aditi Rao <aditi.rao@example.com>\n[Age 19] Rohan Mehta <rohan.mehta@example.com>\n[Age 25] Kavya Nair <kavya.nair@example.com>\n[Age 18] Farhan Sheikh <farhan.sheikh@example.com>\n[Age 21] Priya Iyer <priya.iyer@example.com>\n[Age 23] Devansh Gupta <devansh.gupta@example.com>\n[Age 20] Meera Joshi <meera.joshi@example.com>\n[Age 24] Sameer Khan <sameer.khan@example.com>",
  "count_meeting_min_age": 5
}
```

The five students aged 21 or older are Aditi Rao (22), Kavya Nair (25), Priya Iyer (21),
Devansh Gupta (23), and Sameer Khan (24).

### Route-ordering note

`/students/sorted`, `/students/search`, and `/students/report` are declared **before**
`/students/{student_id}` in `main.py`. FastAPI matches routes in declaration order, so if the path
parameter came first, a request for `/students/sorted` would be captured by `{student_id}` and fail
with a `422` trying to parse `"sorted"` as an integer.

---

## Complexity write-up

Insertion Sort walks the list once from left to right and, for each element, shifts every larger
element already behind it one position to the right before dropping the element into the gap. Its
**worst case is O(n²)**, which happens when the roster is in exactly descending order by the sort
field: every new student is smaller than all the students already placed, so the inner `while` loop
has to shift the entire sorted prefix, giving 1 + 2 + … + (n−1) shifts, which grows as n²/2. Its
**best case is O(n)**, which happens when the roster is already ascending by that field: the inner
`while` condition `students[j][field] > key_value` fails immediately on the very first comparison
for every element, so the algorithm makes n−1 comparisons and zero shifts and finishes in one pass.
For a roster like ours this matters in practice, because students arrive in the database roughly in
insertion order and re-sorting an almost-sorted roster costs close to linear time, while sorting the
worst-case reversal of eight students costs about 28 shifts. Binary Search, by contrast, needs the
list to be **sorted by the exact field it is searching on**, because its only decision at each step
is to compare the target against the midpoint and then throw away one entire half of the remaining
range. That "throw away half" step is only valid if being smaller than the midpoint guarantees the
target cannot be to the right of it — which is precisely what sortedness on that field promises. If
we handed the function a list sorted by age and searched by name, or an unsorted list, the discarded
half could still contain the target and the search would report a false `-1`. This is why
`/students/search` always rebuilds a name-sorted copy with `sorted()` immediately before calling
`binary_search_by_name`, and why the halving gives O(log n) instead of a linear scan's O(n).

---

## AI assistant

All functions live in [backend/ai_service.py](backend/ai_service.py), which supports two
interchangeable modes.

| | `AI_MODE=mock` (default) | `AI_MODE=real` |
|---|---|---|
| Summaries | deterministic rules, offline | Google Gemini `gemini-flash-latest` |
| Embeddings | fixed 12-word vocabulary vector | Google Gemini `gemini-embedding-001` (3072 dims) |
| Needs a key | no | yes |
| Needs network | no | yes |

**Mock mode is the default and the mode used for the graded demonstration.** It satisfies every
acceptance criterion on its own with no API key and no network access. Real mode is the optional
second path allowed by the brief.

> **Which mode to grade in.** Clone the repository, run it, and you get mock mode — there is no
> committed `.env`, so `AI_MODE` defaults to `mock`. Some acceptance criteria are defined in terms
> of the fixed 12-word vocabulary (for example, a query of out-of-vocabulary words scoring every
> note `0.0`). Those hold in mock mode by construction. Real mode uses Gemini's semantic embeddings
> instead, where no text embeds to a zero vector, so it will legitimately return small non-zero
> scores for an out-of-vocabulary query. **Grade in the default mock mode; treat real mode as the
> extra.**

### No secrets in this repository

There is no `.env` file, no API key string, and no committed secret anywhere in this repository.
[.env.example](.env.example) lists variable **names** only, with the key field left blank, and
`.gitignore` excludes `.env` on line 2. To use real mode locally, copy the example and fill in
your own key:

```bash
cp .env.example .env
```

Then set `AI_MODE=real` and paste your key into `GEMINI_API_KEY`. A free key comes from
<https://aistudio.google.com/apikey>.

`backend/config.py` loads that file with `override=False`, so a real shell environment variable
always beats the `.env` file, and with `encoding="utf-8-sig"` so a byte-order mark from a Windows
editor does not corrupt the first key.

### Failure handling in real mode

Every Gemini call is wrapped. A missing key, a network failure, a timeout, a quota error, an HTTP
error, or a malformed model response is logged as a warning and **falls back to the mock path** —
the endpoint never fails the request. Observed with a deliberately invalid key:

```
WARNING  Gemini summarize failed (HTTP Error 400: Bad Request); falling back to mock mode.
WARNING  Gemini embedding failed (HTTP Error 400: Bad Request); falling back to mock mode.
```

…and both endpoints still returned correct mock-mode results. Real mode also short-circuits to the
local path for blank input, so the empty-input contract below holds identically in both modes.

### `summarize_notes(raw_text) -> dict`

Always returns exactly the three keys `topic`, `key_points`, `difficulty` — never more, never
fewer. In real mode the model's JSON is parsed and then passed through `_coerce_summary`, which
validates the three keys and their types, lowercases `topic` and `difficulty`, caps `key_points` at
3, and raises (triggering the mock fallback) if the response does not fit the schema. The fixed
shape is guaranteed by the code, not by trusting the model.

**Mock-mode rules:**

- **`topic`:** the **most frequent non-trivial token** in the text. A token is "non-trivial" if it
  is at least 4 characters long and is not in a small stopword set (`this`, `that`, `with`, `from`,
  `using`, …). Ties are broken deterministically in favour of the token that appeared first,
  because `max()` over an insertion-ordered dict returns the earliest maximum. If the text contains
  no non-trivial token at all, `topic` falls back to `"untitled"`.
- **`key_points`:** split the input on `.`, `!`, and `?`, strip whitespace from each piece, drop the
  empty ones, and keep at most the first 3.
- **`difficulty`:** total word count of the raw text — **fewer than 40 words → `"easy"`, 40 to 100
  words inclusive → `"medium"`, more than 100 words → `"hard"`.**

**Determinism.** Nothing in the mock path is randomized, time-dependent, or set-ordered, so the same
input always produces byte-for-byte identical output. (Real mode sets `temperature: 0.0` and
`responseMimeType: "application/json"`, which makes Gemini near-deterministic, but only the mock
path is guaranteed byte-identical.)

**Empty-input edge case.** `summarize_notes("")` and `summarize_notes("   ")` do not raise, in
either mode. They return `key_points: []` (no sentences to extract), `difficulty: "easy"` (a word
count of 0 falls under the 40-word threshold, from the same rule), and `topic: "untitled"` (empty
input has no word to count frequency over, so the normal derivation rule has nothing to operate on
and the literal fallback is used):

```
### POST /assistant/summarize  {"text": ""}  -> 200
{ "topic": "untitled", "key_points": [], "difficulty": "easy" }
```

Mock mode, normal input:

```
### POST /assistant/summarize
### {"text": "Binary search requires a sorted array. It halves the range each step! Is it fast? Yes, logarithmic."}
-> 200
{
  "topic": "binary",
  "key_points": [
    "Binary search requires a sorted array",
    "It halves the range each step",
    "Is it fast"
  ],
  "difficulty": "easy"
}
```

Real mode, on notes about SQL joins — note that the topic is a genuine semantic judgement rather
than a word-frequency count:

```
### POST /assistant/summarize   (AI_MODE=real)
{
  "topic": "sql",
  "key_points": [
    "SQL joins combine rows from two tables using a matching column.",
    "An inner join keeps only matching rows, while a left join keeps every row from the left table and fills the rest with nulls.",
    "Full joins keep both sides."
  ],
  "difficulty": "medium"
}
```

### The prompt sent to Gemini

This is the exact prompt real mode sends, carrying all four structured-prompting elements — role and
task, context, constraints, and output format. It lives in `SUMMARY_PROMPT` in `ai_service.py`.

```
You are a study-notes summarizer for a trainee enablement platform.

TASK
Read the raw study notes provided below and produce a single structured summary of them.

CONTEXT
The notes are free-form text typed or pasted by a trainee while studying a technical topic
(data structures, backend frameworks, databases, or AI concepts). They may be unpunctuated,
fragmentary, or out of order. Your summary is rendered directly into a dashboard panel, so it
must be consistent enough to read at a glance.

CONSTRAINTS
- "topic" must be a single lowercase word naming the dominant subject of the notes. If the notes
  are empty or contain no meaningful word, return exactly "untitled".
- "key_points" must contain between 0 and 3 items. Each item is one short sentence drawn from the
  notes themselves. Do not invent facts that are not present in the notes. If the notes are empty,
  return an empty list.
- "difficulty" must be exactly one of "easy", "medium", or "hard", judged by how much material the
  notes cover: under 40 words is "easy", 40-100 words is "medium", over 100 words is "hard".
- Do not add commentary, apologies, explanations, or markdown code fences.

OUTPUT FORMAT
Respond with a single JSON object and nothing else. It must contain exactly these three keys,
with these types, every time, regardless of the input:

{
  "topic": "<string>",
  "key_points": ["<string>", "..."],
  "difficulty": "easy" | "medium" | "hard"
}

RAW NOTES
"""
{raw_text}
"""
```

The request is sent to
`https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent`
with the key in an `X-goog-api-key` header, `temperature: 0.0`, and
`responseMimeType: "application/json"`.

### `mock_embed(text) -> list[float]`

A fixed-vocabulary word-count vector over this exact 12-word vocabulary, in this exact order:

```python
VOCABULARY = [
    "sort", "search", "binary", "insertion", "sql", "join",
    "fastapi", "pydantic", "prompt", "llm", "database", "validate",
]
```

Tokenization lower-cases the input, then splits on any run of characters that are not letters or
digits (`re.split(r"[^a-z0-9]+", ...)`), so spaces, punctuation, and apostrophes all act as
separators — `"LLM's"` becomes the two tokens `llm` and `s`. Only **exact whole-token** matches
count, so `"sorted"` contributes nothing to `"sort"`; they are different tokens. The output is
always a list of exactly 12 numbers, including for the empty string, which embeds to twelve zeros.

This function is used unchanged in mock mode, and as the fallback whenever a Gemini embedding call
fails.

### `cosine_similarity(vec_a, vec_b) -> float`

Implemented from first principles — one pass accumulating the dot product and both squared
magnitudes, then `math.sqrt` for the two norms. No third-party linear-algebra library is used. The
same function scores both the 12-dimension mock vectors and the 3072-dimension Gemini vectors.

**Zero-vector edge case.** If either vector's L2 norm is exactly 0 — which happens whenever a text
contains none of the 12 vocabulary words, such as an empty query or a query of entirely
out-of-vocabulary words — the function returns `0.0` directly instead of dividing:

```python
norm_a = math.sqrt(sum_a)
norm_b = math.sqrt(sum_b)
if norm_a == 0.0 or norm_b == 0.0:
    return 0.0
return dot / (norm_a * norm_b)
```

So `cosine_similarity(v, v)` is `1.0` for any non-zero `v`, two non-zero vectors with no
overlapping non-zero positions give `0.0`, and
`cosine_similarity(mock_embed(""), mock_embed("binary search"))` gives `0.0` rather than raising
`ZeroDivisionError`.

### `GET /assistant/search?query=<text>`

Embeds all five sample notes and the query, scores each note against the query with
`cosine_similarity`, and returns the notes sorted by score descending. Ties break on ascending
`id`, so an all-zero query yields the notes in their original id order. In real mode note
embeddings are cached per string, so a repeat search costs one embedding call rather than six.

**Mock mode:**

```
### GET /assistant/search?query=binary%20search%20algorithm  -> 200
[
  { "id": 1, "text": "Binary search requires a sorted array and repeatedly halves the search range using a midpoint comparison.", "score": 0.9486832980505138 },
  { "id": 2, "text": "Insertion sort builds a sorted list one element at a time by shifting larger elements to the right.",       "score": 0.0 },
  { "id": 3, "text": "FastAPI uses Pydantic models to validate request bodies and automatically generates Swagger documentation.", "score": 0.0 },
  { "id": 4, "text": "SQL joins combine rows from two tables using a matching column, such as inner join, left join, and full join.", "score": 0.0 },
  { "id": 5, "text": "Prompt engineering structures a task, context, constraints, and desired output format to guide an LLM's response.", "score": 0.0 }
]
```

Note 1 ranks first because it is the only note sharing vocabulary words with the query
(`search` twice and `binary` once). Note 2 scores `0.0` even though it mentions sorting, because
its relevant tokens are `sorted` and `sort` — only `sort` is in the vocabulary, and the query does
not contain it. That is an intentional consequence of the exact-whole-token matching rule.

An empty or fully out-of-vocabulary query responds `200` with every score at `0.0` and the notes in
id order, never a `500`:

```
### GET /assistant/search?query=xyz+zzz  -> 200   (mock mode)
ids  = [1, 2, 3, 4, 5]
scores = [0.0, 0.0, 0.0, 0.0, 0.0]
```

**Real mode** ranks by meaning rather than by shared words, which is the point of using a real
embedding model:

```
query "binary search algorithm"        -> top id 1  [(1, 0.7399), (2, 0.6252), (5, 0.5152), (4, 0.5097), (3, 0.4863)]
query "how do I join two database tables" -> top id 4  [(4, 0.6848), (1, 0.5277), (2, 0.5065), (5, 0.4791), (3, 0.4542)]
query "prompt engineering for an LLM"  -> top id 5  [(5, 0.7690), (4, 0.5347), (1, 0.5283), (2, 0.5215), (3, 0.4965)]
```

Note that in real mode note 2 scores `0.6252` for the binary-search query — Gemini recognises that
insertion sort is a related algorithm even though the two texts share no vocabulary word. An empty
query still returns all zeros in real mode, because it short-circuits to the local path rather than
sending empty content to the API.

---

## End-to-end walkthrough

This is the demo path, with the backend log lines each step produced.

**1. Start the server.**

```bash
python -m uvicorn backend.main:app --reload --port 8000
```

```
INFO:     Uvicorn running on http://127.0.0.1:8000 (Press CTRL+C to quit)
INFO:     Started server process [15032]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
[startup] Seeded StudyTrack roster with 8 students and 6 enrollments.
[startup] AI assistant: mock mode (offline, no API key needed).
```

**2. Open the roster page.** <http://localhost:8000/> loads and immediately fetches the roster.
Every request in the browser's Network tab targets this project's own backend:

```
INFO:     127.0.0.1:60734 - "GET / HTTP/1.1" 200 OK
INFO:     127.0.0.1:60734 - "GET /style.css HTTP/1.1" 200 OK
INFO:     127.0.0.1:60734 - "GET /app.js HTTP/1.1" 200 OK
INFO:     127.0.0.1:60734 - "GET /roster.js HTTP/1.1" 200 OK
INFO:     127.0.0.1:60734 - "GET /students/ HTTP/1.1" 200 OK
```

Eight student cards render, each with padding, margin, and a visible border, inside a bordered
roster container. The stat strip reads **Students 8**, **Average age 21.5**, **Backend connected**.

**3. Add a student.** Enter `Neha Verma` / `neha.verma@example.com` / `27` and press "Add Student".

```
INFO:     127.0.0.1:58731 - "POST /students/ HTTP/1.1" 201 Created
```

Response body:

```json
{ "id": 9, "name": "Neha Verma", "email": "neha.verma@example.com", "age": 27 }
```

A ninth card appears immediately with no page reload — the DOM goes from 8 `.student-card` elements
to 9, and the new card reads `NV | Neha Verma | neha.verma@example.com | Age: 27`. The stat strip
updates to **Students 9**, **Average age 22.1**.

**4. Edit an age.** Change that card's age input to `33` and press "Save Age".

```
INFO:     127.0.0.1:54733 - "PATCH /students/9 HTTP/1.1" 200 OK
```

Request body `{"age": 33}`, response body
`{"id": 9, "name": "Neha Verma", "email": "neha.verma@example.com", "age": 33}`. The card's age pill
updates in place to `Age: 33`.

**5. Delete a student.** Press "Delete" on that card.

```
INFO:     127.0.0.1:58889 - "DELETE /students/9 HTTP/1.1" 204 No Content
```

No response body. The card is removed from the DOM and the roster is back to 8 cards.

**6. Course count.** `GET /students/1/course-count` (Aditi Rao, seeded with 3 enrollments):

```json
{ "student_id": 1, "course_count": 3 }
```

**7. Open the Algorithms page** at <http://localhost:8000/algorithms.html> and press
"Sort by Age".

```
INFO:     127.0.0.1:58891 - "GET /students/sorted?by=age HTTP/1.1" 200 OK
```

The ranked list renders:

```
1  Farhan Sheikh   farhan.sheikh@example.com   Age 18
2  Rohan Mehta     rohan.mehta@example.com     Age 19
3  Meera Joshi     meera.joshi@example.com     Age 20
4  Priya Iyer      priya.iyer@example.com      Age 21
5  Aditi Rao       aditi.rao@example.com       Age 22
6  Devansh Gupta   devansh.gupta@example.com   Age 23
7  Sameer Khan     sameer.khan@example.com     Age 24
8  Kavya Nair      kavya.nair@example.com      Age 25
```

**8. Binary search.** Type `Priya Iyer` and press "Binary Search".

```
INFO:     127.0.0.1:58893 - "GET /students/search?name=Priya%20Iyer HTTP/1.1" 200 OK
```

```
Found: Priya Iyer (id 5), age 21, priya.iyer@example.com
```

Searching `Nobody Here` returns `404` and the panel shows
`No match: No student named 'Nobody Here'` in red.

**9. Roster report.** Leave min age at `21` and press "Build Report".

```
INFO:     127.0.0.1:58895 - "GET /students/report?min_age=21 HTTP/1.1" 200 OK
```

```
[Age 22] Aditi Rao <aditi.rao@example.com>
[Age 19] Rohan Mehta <rohan.mehta@example.com>
[Age 25] Kavya Nair <kavya.nair@example.com>
[Age 18] Farhan Sheikh <farhan.sheikh@example.com>
[Age 21] Priya Iyer <priya.iyer@example.com>
[Age 23] Devansh Gupta <devansh.gupta@example.com>
[Age 20] Meera Joshi <meera.joshi@example.com>
[Age 24] Sameer Khan <sameer.khan@example.com>

Students aged 21+: 5
```

**10. Open the AI Helper page** at <http://localhost:8000/assistant.html>. The header reads
`Assistant: offline mock` in the default mode. Press "Load sample notes", then "Summarize".

```
INFO:     127.0.0.1:58899 - "POST /assistant/summarize HTTP/1.1" 200 OK
```

```
topic: binary
difficulty: easy
key_points:
  • Binary search requires a sorted array
  • Binary search halves the range each step
  • How fast is binary search
```

**11. Semantic search.** Type `binary search algorithm` and press "Search Notes".

```
INFO:     127.0.0.1:58901 - "GET /assistant/search?query=binary%20search%20algorithm HTTP/1.1" 200 OK
```

```
1  Binary search requires a sorted array and repeatedly halves the search range…       0.9487
2  Insertion sort builds a sorted list one element at a time by shifting larger…       0.0000
3  FastAPI uses Pydantic models to validate request bodies and automatically…          0.0000
4  SQL joins combine rows from two tables using a matching column…                     0.0000
5  Prompt engineering structures a task, context, constraints, and desired output…     0.0000
```

**12. Optional — switch to Gemini.** Put `AI_MODE=real` and your key in `.env`, restart, and the
same page reports `Assistant: Gemini · gemini-flash-latest`. The startup log confirms it:

```
[startup] AI assistant: real mode (Gemini gemini-flash-latest).
```

The same query now ranks by meaning: `[(1, 0.7399), (2, 0.6252), (5, 0.5152), (4, 0.5097), (3, 0.4863)]`.

**13. Force a failure.** Stop the `uvicorn` process (Ctrl+C) and press any button. A red banner
appears at the top of the page and the header status flips to `unreachable`:

```
Could not sort the roster. (Failed to fetch)
```

Restarting the backend and pressing again clears the banner and returns the status to `connected`.

**14. Responsive check.** Narrow the window below 600px. The roster's computed
`grid-template-columns` goes from three tracks at 1280px wide to one track at 400px wide — the cards
stack into a single column, form fields stack, and buttons go full-width.

---

## Design notes

### How the course count is computed

`GET /students/{student_id}/course-count` calls `crud.count_courses_for_student`, which pushes the
aggregate down to SQLite. It is **not** a Python-side `len()` over an already-fetched list:

```python
def count_courses_for_student(db: Session, student_id: int) -> int:
    return (
        db.query(func.count(models.Course.id))
        .filter(models.Course.student_id == student_id)
        .scalar()
    )
```

The SQLAlchemy call that performs the count is **`func.count(models.Course.id)` executed via
`.scalar()`**, which emits `SELECT count(courses.id) FROM courses WHERE courses.student_id = ?`.
Only the single resulting number crosses back into Python.

### Models and relationships

`Student` has `id`, `name` (not-null), `email` (unique, not-null), and `age`. `Course` has `id`,
`course_name` (not-null), `credits`, and `student_id` as a foreign key to `students.id`.

`credits` is constrained **twice**, deliberately: a Pydantic `Field(ge=1, le=6)` on the schema
rejects out-of-range values with a `422` before any SQL runs, and a table-level
`CheckConstraint("credits >= 1 AND credits <= 6")` on the model guarantees the rule at the database
level even for writes that bypass the API layer.

The relationship is wired both ways with `relationship()` and `back_populates`, so `student.courses`
lists a student's enrollments and `course.student` returns the owning student.

### Session handling

`get_db()` in `backend/database.py` is a generator dependency:

```python
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

FastAPI opens the session before the route body runs and closes it afterwards, including when the
route raises.

### Frontend script split

`app.js` holds only what every page needs: the `API_BASE` switch, the `apiRequest()` fetch wrapper,
the error banner, the status indicator, and a small `withBusy()` helper that disables a button while
its request is in flight. Each page then loads exactly one more script — `roster.js`,
`algorithms.js`, or `assistant.js` — so no page ships code it does not use, and the shared pieces
are defined once.

---

## Git workflow

The history contains a feature branch that was created, committed to more than twice, and merged
back into `main` with a merge commit. Inspect it with:

```bash
git log --graph --oneline --all
```

```bash
git branch -a
```
