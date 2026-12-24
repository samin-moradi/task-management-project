"""کلاس پایه و توابع کمکی مشترک برای تمام آزمون‌ها."""
import os
import sqlite3
import tempfile
import unittest
from contextlib import closing

import app as todo

TOKEN = "test-csrf-token"


class AppTestCase(unittest.TestCase):
    """برای هر آزمون یک پایگاه داده موقت و یک کلاینت جدید می‌سازد."""

    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        todo.app.config["DATABASE"] = self.path
        todo.app.config["TESTING"] = True
        todo.init_db()
        self.client = todo.app.test_client()
        with self.client.session_transaction() as sess:
            sess["csrf_token"] = TOKEN

    def tearDown(self):
        os.remove(self.path)

    # ---- کمکی‌ها
    def post(self, url, data=None, follow=True):
        """ارسال POST همراه با توکن CSRF معتبر."""
        payload = dict(data or {})
        payload["csrf_token"] = TOKEN
        return self.client.post(url, data=payload, follow_redirects=follow)

    def add(self, title, description=""):
        return self.post("/", {"title": title, "description": description})

    def rows(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            return db.execute("SELECT * FROM tasks ORDER BY id").fetchall()

    def insert_raw(self, task_id, title="مستقیم"):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                "INSERT INTO tasks (id, title, description, status, created_at) "
                "VALUES (?, ?, NULL, ?, '2026-01-01 00:00')",
                (task_id, title, todo.STATUS_TODO),
            )
            db.commit()

    @staticmethod
    def text(resp):
        return resp.data.decode("utf-8")
