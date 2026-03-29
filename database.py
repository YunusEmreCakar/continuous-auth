"""
Veritabanı işlemleri — SQLite
Kullanıcılar yüz resim yolu ile saklanır (encoding değil).
"""

import sqlite3
import os

DB_PATH = os.path.join("instance", "auth.db")


class Database:
    def __init__(self):
        os.makedirs("instance", exist_ok=True)
        self._init_db()

    def _connect(self):
        conn = sqlite3.connect(DB_PATH, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self):
        conn = self._connect()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                username  TEXT    UNIQUE NOT NULL,
                face_path TEXT    NOT NULL,
                created   TEXT    DEFAULT (datetime('now','localtime'))
            );
            CREATE TABLE IF NOT EXISTS logs (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id   INTEGER NOT NULL,
                username  TEXT    NOT NULL,
                success   INTEGER NOT NULL,
                note      TEXT,
                timestamp TEXT DEFAULT (datetime('now','localtime')),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );
        """)
        conn.commit()
        conn.close()

    def add_user(self, username: str, face_path: str) -> int:
        conn = self._connect()
        cur = conn.execute(
            "INSERT INTO users (username, face_path) VALUES (?, ?)",
            (username, face_path)
        )
        conn.commit()
        uid = cur.lastrowid
        conn.close()
        return uid

    def get_user(self, username: str):
        conn = self._connect()
        row = conn.execute(
            "SELECT id, username, face_path FROM users WHERE username = ?",
            (username,)
        ).fetchone()
        conn.close()
        if not row:
            return None
        return {"id": row["id"], "username": row["username"], "face_path": row["face_path"]}

    def user_exists(self, username: str) -> bool:
        conn = self._connect()
        row = conn.execute(
            "SELECT 1 FROM users WHERE username = ?", (username,)
        ).fetchone()
        conn.close()
        return row is not None

    def add_log(self, user_id: int, username: str, success: bool, note: str = ""):
        conn = self._connect()
        conn.execute(
            "INSERT INTO logs (user_id, username, success, note) VALUES (?, ?, ?, ?)",
            (user_id, username, int(success), note)
        )
        conn.commit()
        conn.close()

    def get_logs(self, user_id: int, limit: int = 50) -> list:
        conn = self._connect()
        rows = conn.execute(
            """SELECT success, note, timestamp FROM logs
               WHERE user_id = ? ORDER BY id DESC LIMIT ?""",
            (user_id, limit)
        ).fetchall()
        conn.close()
        return [{"success": bool(r["success"]), "note": r["note"], "timestamp": r["timestamp"]} for r in rows]

    def get_all_users(self) -> list:
        conn = self._connect()
        rows = conn.execute(
            "SELECT id, username, created FROM users ORDER BY id DESC"
        ).fetchall()
        conn.close()
        return [{"id": r["id"], "username": r["username"], "created": r["created"]} for r in rows]

    def get_user_by_id(self, user_id: int):
        conn = self._connect()
        row = conn.execute(
            "SELECT id, username, face_path FROM users WHERE id = ?", (user_id,)
        ).fetchone()
        conn.close()
        if not row:
            return None
        return {"id": row["id"], "username": row["username"], "face_path": row["face_path"]}

    def delete_user(self, user_id: int):
        conn = self._connect()
        conn.execute("DELETE FROM logs WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()

    def get_all_logs(self, limit: int = 50) -> list:
        conn = self._connect()
        rows = conn.execute(
            """SELECT username, success, note, timestamp FROM logs
               ORDER BY id DESC LIMIT ?""", (limit,)
        ).fetchall()
        conn.close()
        return [{"username": r["username"], "success": bool(r["success"]),
                 "note": r["note"], "timestamp": r["timestamp"]} for r in rows]
