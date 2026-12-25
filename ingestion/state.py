import sqlite3

from pathlib import Path


DB_PATH = (
    Path(__file__).resolve().parents[1]
    / "ingestion_state.db"
)


def init_db():
    conn = sqlite3.connect(DB_PATH)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS sent_articles (
            article_id TEXT PRIMARY KEY
        )
    """)

    conn.commit()

    return conn


def is_sent(conn, article_id):
    result = conn.execute(
        "SELECT 1 FROM sent_articles WHERE article_id = ?",
        (article_id,)
    ).fetchone()

    return result is not None


def mark_sent(conn, article_id):
    conn.execute(
        "INSERT OR IGNORE INTO sent_articles VALUES (?)",
        (article_id,)
    )

    conn.commit()