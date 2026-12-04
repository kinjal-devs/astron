"""ASTRON Python API foundation.

Run locally:
  python -m venv .venv
  pip install -r requirements.txt
  uvicorn backend.main:app --reload

AI responses require an OpenAI-compatible provider endpoint and API key.
No credentials are stored in source control.
"""
from __future__ import annotations

import json
import os
import sqlite3
import urllib.error
import urllib.request
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parent
DB_PATH = Path(os.getenv("ASTRON_DB_PATH", str(ROOT / "astron.db")))
app = FastAPI(title="ASTRON Python API", version="0.1.0", description="Private API foundation for the ASTRON assistant.")

allowed_origins = [x.strip() for x in os.getenv("ASTRON_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()]
app.add_middleware(CORSMiddleware, allow_origins=allowed_origins, allow_credentials=False, allow_methods=["GET", "POST", "DELETE"], allow_headers=["Content-Type"])

@contextmanager
def db() -> Generator[sqlite3.Connection, None, None]:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("""CREATE TABLE IF NOT EXISTS memories (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL,
            created_at TEXT NOT NULL)""")
        conn.execute("""CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, messages TEXT NOT NULL,
            updated_at TEXT NOT NULL)""")
        conn.commit()
        yield conn
    finally:
        conn.close()

class MemoryIn(BaseModel):
    title: str = Field(min_length=1, max_length=100)
    body: str = Field(default="", max_length=4000)

class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=12000)
    conversation_id: str | None = None

def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()

@app.get("/api/health")
def health():
    return {"status": "ok", "service": "astron-python-api", "version": app.version}

@app.get("/api/memories")
def list_memories():
    with db() as conn:
        rows = conn.execute("SELECT * FROM memories ORDER BY created_at DESC").fetchall()
        return [dict(row) for row in rows]

@app.post("/api/memories")
def save_memory(item: MemoryIn):
    memory_id = str(uuid4())
    with db() as conn:
        conn.execute("INSERT INTO memories VALUES (?, ?, ?, ?)", (memory_id, item.title.strip(), item.body.strip(), utc_now()))
    return {"id": memory_id, **item.model_dump()}

@app.delete("/api/memories/{memory_id}")
def delete_memory(memory_id: str):
    with db() as conn:
        cur = conn.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True}

def provider_reply(message: str) -> str:
    api_key = os.getenv("ASTRON_PROVIDER_API_KEY")
    base_url = os.getenv("ASTRON_PROVIDER_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    model = os.getenv("ASTRON_MODEL", "gpt-4.1-mini")
    if not api_key:
        raise HTTPException(status_code=503, detail="AI provider is not configured. Add ASTRON_PROVIDER_API_KEY on the server.")
    payload = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "You are ASTRON, a helpful personal assistant. Be clear, accurate, and concise."},
            {"role": "user", "content": message}
        ]
    }).encode()
    request = urllib.request.Request(
        f"{base_url}/chat/completions", data=payload,
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        method="POST"
    )
    try:
        with urllib.request.urlopen(request, timeout=45) as response:
            result = json.loads(response.read().decode())
        return result["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as exc:
        raise HTTPException(status_code=502, detail=f"AI provider returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, KeyError, IndexError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=502, detail="Could not get a valid response from the AI provider") from exc

@app.post("/api/chat")
def chat(item: ChatIn):
    reply = provider_reply(item.message.strip())
    conversation_id = item.conversation_id or str(uuid4())
    with db() as conn:
        row = conn.execute("SELECT messages FROM conversations WHERE id = ?", (conversation_id,)).fetchone()
        messages = json.loads(row["messages"]) if row else []
        messages.extend([
            {"role": "user", "content": item.message.strip(), "created_at": utc_now()},
            {"role": "assistant", "content": reply, "created_at": utc_now()}
        ])
        title = item.message.strip()[:70]
        conn.execute(
            "INSERT INTO conversations(id,title,messages,updated_at) VALUES(?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET messages=excluded.messages, updated_at=excluded.updated_at",
            (conversation_id, title, json.dumps(messages), utc_now())
        )
    return {"conversation_id": conversation_id, "reply": reply}

@app.get("/api/conversations")
def list_conversations():
    with db() as conn:
        rows = conn.execute("SELECT id,title,updated_at FROM conversations ORDER BY updated_at DESC").fetchall()
        return [dict(row) for row in rows]
