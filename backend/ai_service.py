"""Study assistant.

Two interchangeable modes:

* "mock"  (default) - fully offline. No API key, no network call. Deterministic.
* "real"            - Google Gemini for both the summary and the embeddings.

Real mode is opt-in via AI_MODE=real plus a GEMINI_API_KEY. Every real-mode call is
wrapped so that a missing key, a network failure, a quota error, or a malformed model
response falls back to the mock path instead of failing the request.
"""

import json
import logging
import math
import re
import urllib.error
import urllib.request
from typing import Dict, List, Optional, Union

from .config import (
    GEMINI_API_KEY,
    GEMINI_BASE_URL,
    GEMINI_CHAT_MODEL,
    GEMINI_EMBED_MODEL,
    GEMINI_TIMEOUT_SECONDS,
    real_mode_enabled,
)

logger = logging.getLogger("studytrack.ai")

NOTES = [
    {"id": 1, "text": "Binary search requires a sorted array and repeatedly halves the search range using a midpoint comparison."},
    {"id": 2, "text": "Insertion sort builds a sorted list one element at a time by shifting larger elements to the right."},
    {"id": 3, "text": "FastAPI uses Pydantic models to validate request bodies and automatically generates Swagger documentation."},
    {"id": 4, "text": "SQL joins combine rows from two tables using a matching column, such as inner join, left join, and full join."},
    {"id": 5, "text": "Prompt engineering structures a task, context, constraints, and desired output format to guide an LLM's response."},
]

VOCABULARY = [
    "sort", "search", "binary", "insertion", "sql", "join",
    "fastapi", "pydantic", "prompt", "llm", "database", "validate",
]

TOKEN_SPLIT_RE = re.compile(r"[^a-z0-9]+")
SENTENCE_SPLIT_RE = re.compile(r"[.!?]")
JSON_OBJECT_RE = re.compile(r"\{.*\}", re.DOTALL)

EASY_MAX_WORDS = 39
MEDIUM_MAX_WORDS = 100
DIFFICULTY_LEVELS = ("easy", "medium", "hard")

TOPIC_MIN_LENGTH = 4
TOPIC_STOPWORDS = {
    "this", "that", "these", "those", "with", "from", "into", "they", "them",
    "then", "than", "have", "were", "will", "your", "about", "which", "when",
    "what", "there", "their", "would", "could", "should", "been", "also",
    "each", "such", "using", "used", "some", "very", "more", "most", "over",
}

SUMMARY_PROMPT = """You are a study-notes summarizer for a trainee enablement platform.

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

{{
  "topic": "<string>",
  "key_points": ["<string>", "..."],
  "difficulty": "easy" | "medium" | "hard"
}}

RAW NOTES
\"\"\"
{raw_text}
\"\"\"
"""


# ---------------------------------------------------------------- shared helpers
def tokenize(text: str) -> List[str]:
    return [token for token in TOKEN_SPLIT_RE.split(text.lower()) if token]


def active_mode() -> str:
    return "real" if real_mode_enabled() else "mock"


# ------------------------------------------------------------- Gemini transport
def _gemini_post(url: str, payload: dict) -> dict:
    request = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "X-goog-api-key": GEMINI_API_KEY,
        },
    )
    with urllib.request.urlopen(request, timeout=GEMINI_TIMEOUT_SECONDS) as response:
        return json.loads(response.read())


def _gemini_generate(prompt: str) -> str:
    body = _gemini_post(
        f"{GEMINI_BASE_URL}/{GEMINI_CHAT_MODEL}:generateContent",
        {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
            },
        },
    )
    return body["candidates"][0]["content"]["parts"][0]["text"]


def _gemini_embed(text: str) -> List[float]:
    body = _gemini_post(
        f"{GEMINI_BASE_URL}/{GEMINI_EMBED_MODEL}:embedContent",
        {
            "model": f"models/{GEMINI_EMBED_MODEL}",
            "content": {"parts": [{"text": text}]},
        },
    )
    return [float(value) for value in body["embedding"]["values"]]


# --------------------------------------------------------------- summarization
def _derive_topic(raw_text: str) -> str:
    """Topic = most frequent non-trivial token; ties go to the earliest first appearance."""
    counts: Dict[str, int] = {}
    for token in tokenize(raw_text):
        if len(token) < TOPIC_MIN_LENGTH or token in TOPIC_STOPWORDS:
            continue
        counts[token] = counts.get(token, 0) + 1

    if not counts:
        return "untitled"
    return max(counts, key=lambda token: counts[token])


def _derive_key_points(raw_text: str) -> List[str]:
    points = []
    for sentence in SENTENCE_SPLIT_RE.split(raw_text):
        cleaned = sentence.strip()
        if cleaned:
            points.append(cleaned)
        if len(points) == 3:
            break
    return points


def _derive_difficulty(raw_text: str) -> str:
    word_count = len(raw_text.split())
    if word_count <= EASY_MAX_WORDS:
        return "easy"
    if word_count <= MEDIUM_MAX_WORDS:
        return "medium"
    return "hard"


def summarize_notes_mock(raw_text: str) -> dict:
    """Deterministic offline summarizer. Always returns exactly topic/key_points/difficulty."""
    if not raw_text or not raw_text.strip():
        return {"topic": "untitled", "key_points": [], "difficulty": _derive_difficulty("")}

    return {
        "topic": _derive_topic(raw_text),
        "key_points": _derive_key_points(raw_text),
        "difficulty": _derive_difficulty(raw_text),
    }


def _coerce_summary(candidate: dict, raw_text: str) -> dict:
    """Force any model response into the fixed three-key schema, or raise."""
    topic = candidate.get("topic")
    key_points = candidate.get("key_points")
    difficulty = candidate.get("difficulty")

    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("topic missing or not a string")
    if not isinstance(key_points, list) or not all(isinstance(p, str) for p in key_points):
        raise ValueError("key_points missing or not a list of strings")
    if not isinstance(difficulty, str) or difficulty.strip().lower() not in DIFFICULTY_LEVELS:
        raise ValueError(f"difficulty not one of {DIFFICULTY_LEVELS}")

    return {
        "topic": topic.strip().lower(),
        "key_points": [p.strip() for p in key_points if p.strip()][:3],
        "difficulty": difficulty.strip().lower(),
    }


def summarize_notes_real(raw_text: str) -> dict:
    raw_response = _gemini_generate(SUMMARY_PROMPT.format(raw_text=raw_text))
    match = JSON_OBJECT_RE.search(raw_response)
    if match is None:
        raise ValueError("model response contained no JSON object")
    return _coerce_summary(json.loads(match.group(0)), raw_text)


def summarize_notes(raw_text: str) -> dict:
    """Return {topic, key_points, difficulty} - exactly those three keys, always."""
    # Blank input is answered locally in both modes: there is nothing to summarize,
    # and the empty-input contract is fixed.
    if not raw_text or not raw_text.strip():
        return summarize_notes_mock(raw_text)

    if real_mode_enabled():
        try:
            return summarize_notes_real(raw_text)
        except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError,
                json.JSONDecodeError) as exc:
            logger.warning("Gemini summarize failed (%s); falling back to mock mode.", exc)

    return summarize_notes_mock(raw_text)


# ------------------------------------------------------------------ embeddings
def mock_embed(text: str) -> List[float]:
    """Fixed-vocabulary word-count vector; always 12 numbers, in VOCABULARY order."""
    tokens = tokenize(text)
    return [float(tokens.count(word)) for word in VOCABULARY]


def cosine_similarity(vec_a: List[float], vec_b: List[float]) -> float:
    dot = 0.0
    sum_a = 0.0
    sum_b = 0.0
    for a, b in zip(vec_a, vec_b):
        dot += a * b
        sum_a += a * a
        sum_b += b * b

    norm_a = math.sqrt(sum_a)
    norm_b = math.sqrt(sum_b)
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


# Only the fixed NOTES are cached (bounded to len(NOTES)). User queries are not cached,
# otherwise every distinct search string would grow the dict forever.
_note_embedding_cache: Dict[int, List[float]] = {}


def _note_embedding(note: dict) -> List[float]:
    if note["id"] not in _note_embedding_cache:
        _note_embedding_cache[note["id"]] = _gemini_embed(note["text"])
    return _note_embedding_cache[note["id"]]


def search_notes(query: str) -> List[Dict[str, Union[int, str, float]]]:
    """Rank the sample notes against the query, highest cosine similarity first."""
    vectors: Optional[List[List[float]]] = None

    # An empty query has no meaning to embed, and Gemini rejects empty content, so both
    # modes fall through to the mock path where it scores 0.0 against every note.
    if real_mode_enabled() and query.strip():
        try:
            vectors = [_gemini_embed(query)] + [_note_embedding(note) for note in NOTES]
        except (urllib.error.URLError, OSError, KeyError, IndexError, ValueError,
                json.JSONDecodeError) as exc:
            logger.warning("Gemini embedding failed (%s); falling back to mock mode.", exc)
            vectors = None

    if vectors is None:
        vectors = [mock_embed(query)] + [mock_embed(note["text"]) for note in NOTES]

    query_vector, note_vectors = vectors[0], vectors[1:]
    scored = [
        {
            "id": note["id"],
            "text": note["text"],
            "score": cosine_similarity(query_vector, note_vector),
        }
        for note, note_vector in zip(NOTES, note_vectors)
    ]
    # Ties (including the all-zero-query case) fall back to original id order.
    return sorted(scored, key=lambda note: (-note["score"], note["id"]))
