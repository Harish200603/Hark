"""User storage and graphical-password checks (SQLite + salted hashes)."""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path

import cv2
import numpy as np
from werkzeug.security import check_password_hash, generate_password_hash

from .segmentation import segment_at

MIN_CLICKS = 3
MAX_CLICKS = 8
MAX_FAILED = 3
LOCKOUT_SECONDS = 300

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    username      TEXT PRIMARY KEY,
    password_hash TEXT NOT NULL,
    n_clicks      INTEGER NOT NULL,
    failed        INTEGER NOT NULL DEFAULT 0,
    locked_until  REAL NOT NULL DEFAULT 0,
    created_at    REAL NOT NULL
);
"""


class AuthError(Exception):
    pass


class UserStore:
    def __init__(self, data_dir: str | os.PathLike):
        self.data_dir = Path(data_dir)
        (self.data_dir / "users").mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "gpis.db"
        with self._conn() as c:
            c.executescript(SCHEMA)

    def _conn(self):
        return sqlite3.connect(self.db_path)

    def _user_dir(self, username: str) -> Path:
        return self.data_dir / "users" / username

    @staticmethod
    def sequence_key(segment_ids: list[int]) -> str:
        return "-".join(str(int(s)) for s in segment_ids)

    # ---------- files ----------
    def save_pending(self, username: str, image: np.ndarray, labels: np.ndarray) -> None:
        d = self._user_dir(username)
        d.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(d / "image.png"), image)
        np.save(d / "labels.npy", labels)

    def image_path(self, username: str) -> Path:
        return self._user_dir(username) / "image.png"

    def load_labels(self, username: str) -> np.ndarray:
        return np.load(self._user_dir(username) / "labels.npy")

    # ---------- users ----------
    def exists(self, username: str) -> bool:
        with self._conn() as c:
            return c.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone() is not None

    def register(self, username: str, clicks: list[tuple[float, float]]) -> list[int]:
        if self.exists(username):
            raise AuthError("That username is already taken.")
        if not (MIN_CLICKS <= len(clicks) <= MAX_CLICKS):
            raise AuthError(f"Pick between {MIN_CLICKS} and {MAX_CLICKS} regions.")
        labels = self.load_labels(username)
        seq = [segment_at(labels, x, y) for x, y in clicks]
        if len(set(seq)) < 2:
            raise AuthError("Use at least two different regions.")
        if any(a == b for a, b in zip(seq, seq[1:])):
            raise AuthError("Don't click the same region twice in a row.")
        with self._conn() as c:
            c.execute(
                "INSERT INTO users (username, password_hash, n_clicks, created_at) VALUES (?,?,?,?)",
                (username, generate_password_hash(self.sequence_key(seq)), len(seq), time.time()),
            )
        return seq

    def verify(self, username: str, clicks: list[tuple[float, float]]) -> bool:
        with self._conn() as c:
            row = c.execute(
                "SELECT password_hash, failed, locked_until FROM users WHERE username=?", (username,)
            ).fetchone()
        if row is None:
            raise AuthError("Unknown user.")
        pw_hash, failed, locked_until = row
        now = time.time()
        if locked_until > now:
            raise AuthError(f"Account locked. Try again in {int(locked_until - now)} seconds.")
        labels = self.load_labels(username)
        seq = [segment_at(labels, x, y) for x, y in clicks]
        ok = check_password_hash(pw_hash, self.sequence_key(seq))
        with self._conn() as c:
            if ok:
                c.execute("UPDATE users SET failed=0, locked_until=0 WHERE username=?", (username,))
            else:
                failed += 1
                lock = now + LOCKOUT_SECONDS if failed >= MAX_FAILED else 0
                c.execute(
                    "UPDATE users SET failed=?, locked_until=? WHERE username=?",
                    (0 if lock else failed, lock, username),
                )
        return ok
