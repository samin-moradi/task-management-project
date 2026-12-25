"""Tests for the task priority feature (phase 3).

Run:  python -m unittest test_phase3 -v
"""
import sqlite3
import unittest
from contextlib import closing

import app as todo
from testbase import AppTestCase


class PriorityTests(AppTestCase):
    def test_new_task_gets_default_priority_medium(self):
        # Test 1: ثبت وظیفه بدون تغییر اولویت، مقدار Medium را می‌گیرد و ذخیره می‌شود
        self.add("وظیفه بدون انتخاب اولویت")
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["priority"], "Medium")

    def test_edit_priority_medium_to_high_is_saved_and_shown(self):
        # Test 2: ویرایش اولویت از Medium به High در پایگاه داده ذخیره و در فهرست نمایش داده می‌شود
        self.add("وظیفه")
        tid = self.rows()[0]["id"]
        self.assertEqual(self.rows()[0]["priority"], "Medium")
        page = self.text(self.post(
            f"/edit/{tid}", {"title": "وظیفه", "description": "", "priority": "High"}))
        self.assertEqual(self.rows()[0]["priority"], "High")
        self.assertIn('data-priority="High"', page)


class UpgradeCompatibilityTests(AppTestCase):
    def test_old_database_keeps_tasks_and_gets_medium_priority(self):
        # بررسی سازگاری با نسخه قبلی: پایگاه داده قدیمی (بدون ستون priority) ارتقا می‌یابد
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("DROP TABLE tasks")
            db.execute(
                "CREATE TABLE tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "title TEXT NOT NULL, description TEXT, status TEXT NOT NULL, "
                "created_at TEXT NOT NULL)")
            db.execute("INSERT INTO tasks (title, description, status, created_at) "
                       "VALUES ('قدیمی اول', 'شرح', ?, '2026-01-01 10:00')", (todo.STATUS_TODO,))
            db.execute("INSERT INTO tasks (title, description, status, created_at) "
                       "VALUES ('قدیمی دوم', NULL, ?, '2026-01-02 10:00')", (todo.STATUS_DONE,))
            db.commit()
        todo.init_db()                                # شبیه اجرای نسخه جدید روی پایگاه داده قدیمی
        rows = self.rows()
        self.assertEqual([r["title"] for r in rows], ["قدیمی اول", "قدیمی دوم"])
        self.assertEqual([r["status"] for r in rows], [todo.STATUS_TODO, todo.STATUS_DONE])
        self.assertEqual([r["priority"] for r in rows], ["Medium", "Medium"])
        page = self.text(self.client.get("/"))
        self.assertIn("قدیمی اول", page)
        self.assertIn('data-priority="Medium"', page)


if __name__ == "__main__":
    unittest.main()
