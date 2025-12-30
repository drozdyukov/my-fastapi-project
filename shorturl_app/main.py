from __future__ import annotations

import os
import secrets
import sqlite3
import string
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field

DB_PATH = os.getenv("DB_PATH", "data/shorturl.db")
ALPHABET = string.ascii_letters + string.digits

app = FastAPI(title="Short URL Service")


class ShortenRequest(BaseModel):
    url: str = Field(..., min_length=1)


class ShortenResponse(BaseModel):
    short_id: str
    short_url: str
    full_url: str


class StatsResponse(BaseModel):
    short_id: str
    full_url: str
    created_at: str


def _ensure_db_dir() -> None:
    db_dir = os.path.dirname(DB_PATH)
    if db_dir:
        os.makedirs(db_dir, exist_ok=True)


def _get_conn() -> sqlite3.Connection:
    _ensure_db_dir()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _init_db() -> None:
    with _get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS links (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                short_id TEXT NOT NULL UNIQUE,
                full_url TEXT NOT NULL,
                created_at TEXT NOT NULL
            )
            """
        )
        conn.commit()


def _generate_short_id(length: int = 6) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


@app.on_event("startup")
def on_startup() -> None:
    _init_db()


@app.post("/shorten", response_model=ShortenResponse)
def shorten_url(payload: ShortenRequest, request: Request) -> ShortenResponse:
    created_at = datetime.now(timezone.utc).isoformat()

    with _get_conn() as conn:
        for _ in range(10):
            short_id = _generate_short_id()
            try:
                conn.execute(
                    "INSERT INTO links (short_id, full_url, created_at) VALUES (?, ?, ?)",
                    (short_id, payload.url, created_at),
                )
                conn.commit()
                break
            except sqlite3.IntegrityError:
                short_id = ""
        else:
            raise HTTPException(status_code=500, detail="Failed to generate short id")

    base_url = str(request.base_url).rstrip("/")
    short_url = f"{base_url}/{short_id}"

    return ShortenResponse(short_id=short_id, short_url=short_url, full_url=payload.url)


@app.get("/{short_id}")
def redirect_short_id(short_id: str) -> RedirectResponse:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT full_url FROM links WHERE short_id = ?", (short_id,)
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Short URL not found")

    return RedirectResponse(url=row["full_url"], status_code=307)


@app.get("/stats/{short_id}", response_model=StatsResponse)
def get_stats(short_id: str) -> StatsResponse:
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT short_id, full_url, created_at FROM links WHERE short_id = ?",
            (short_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Short URL not found")

    return StatsResponse(
        short_id=row["short_id"],
        full_url=row["full_url"],
        created_at=row["created_at"],
    )
