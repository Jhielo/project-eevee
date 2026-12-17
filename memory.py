"""Long-term notes. Uses Supabase if configured, otherwise a local JSON file."""
import json
import os
import time
from pathlib import Path

LOCAL = Path.home() / ".jarvis_notes.json"
_client = None


def _sb():
    global _client
    if _client is None and os.getenv("SUPABASE_URL") and os.getenv("SUPABASE_KEY"):
        from supabase import create_client
        _client = create_client(os.getenv("SUPABASE_URL"), os.getenv("SUPABASE_KEY"))
    return _client


def _load_local() -> list:
    try:
        return json.loads(LOCAL.read_text())
    except Exception:
        return []


def save_note(content: str) -> None:
    sb = _sb()
    if sb:
        try:
            sb.table("notes").insert({"content": content}).execute()
            return
        except Exception:
            pass  # fall back to local
    notes = _load_local()
    notes.append({"content": content, "created_at": time.time()})
    LOCAL.write_text(json.dumps(notes))


def recent_notes(n: int = 10) -> list[str]:
    sb = _sb()
    if sb:
        try:
            rows = (sb.table("notes").select("content").order("created_at", desc=True)
                    .limit(n).execute().data)
            return [r["content"] for r in rows]
        except Exception:
            pass
    return [x["content"] for x in _load_local()[-n:]][::-1]


def search_notes(query: str, limit: int = 10) -> list[str]:
    sb = _sb()
    if sb:
        try:
            rows = (sb.table("notes").select("content").ilike("content", f"%{query}%")
                    .order("created_at", desc=True).limit(limit).execute().data)
            return [r["content"] for r in rows]
        except Exception:
            pass
    q = query.lower()
    return [x["content"] for x in _load_local() if q in x["content"].lower()][-limit:]
