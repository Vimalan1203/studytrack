from backend import ai_service
from backend.database import connect_args_for


# --- Bug 4: check_same_thread must only be sent to SQLite ------------------------
def test_sqlite_gets_check_same_thread():
    assert connect_args_for("sqlite:///app.db") == {"check_same_thread": False}


def test_postgres_gets_no_sqlite_options():
    assert connect_args_for("postgresql://u:p@localhost/db") == {}


# --- Bug 5: query embeddings must not be cached forever --------------------------
def test_only_notes_are_cached(monkeypatch):
    monkeypatch.setattr(ai_service, "real_mode_enabled", lambda: True)
    monkeypatch.setattr(ai_service, "_gemini_embed", lambda text: [1.0, 0.0])
    ai_service._note_embedding_cache.clear()

    for i in range(50):
        ai_service.search_notes(f"distinct query {i}")

    assert len(ai_service._note_embedding_cache) == len(ai_service.NOTES)
