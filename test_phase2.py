"""12 test cases of phase 2 (TC-01 .. TC-12).

Each method name matches the test case ID in the Word document.
Run:  python -m unittest test_phase2 -v
"""
import unittest

import app as todo
from testbase import AppTestCase

BEYOND_MAX_ID = 2 ** 63      # یک واحد بیشتر از بزرگ‌ترین شناسه قابل ذخیره (2^63 - 1)


class PhaseTwoTestCases(AppTestCase):
    # ---------------------------------------------------------- ایجاد و مشاهده
    def test_tc01_create_valid_title(self):
        # ثبت وظیفه با عنوان معتبر (EP: کلاس معتبر)
        page = self.text(self.add("خرید نان", "از نانوایی محله"))
        row = self.rows()[0]
        self.assertEqual((row["title"], row["description"], row["status"]),
                         ("خرید نان", "از نانوایی محله", todo.STATUS_TODO))
        self.assertIn("خرید نان", page)

    def test_tc02_view_multiple_tasks(self):
        # مشاهده فهرست چند وظیفه با ترتیب جدیدترین در بالا
        for name in ("ZZ-first", "ZZ-second", "ZZ-third"):
            self.add(name)
        page = self.text(self.client.get("/"))
        self.assertLess(page.index("ZZ-third"), page.index("ZZ-second"))
        self.assertLess(page.index("ZZ-second"), page.index("ZZ-first"))
        self.assertIn("شناسه: 3", page)
        self.assertIn("زمان ایجاد", page)

    # ----------------------------------------------------- اعتبارسنجی ورودی
    def test_tc03_create_empty_title(self):
        # ثبت وظیفه با عنوان خالی (EP: کلاس نامعتبر)
        page = self.text(self.add(""))
        self.assertEqual(len(self.rows()), 0)
        self.assertIn("خالی باشد", page)

    def test_tc04_bva_title_100_chars(self):
        # مرز: عنوان ۱۰۰ کاراکتری (بیشترین طول معتبر)
        self.add("ا" * todo.MAX_TITLE)
        rows = self.rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(rows[0]["title"]), todo.MAX_TITLE)

    def test_tc05_bva_title_101_chars(self):
        # مرز: عنوان ۱۰۱ کاراکتری (یک واحد بیشتر از حد مجاز)
        page = self.text(self.add("ا" * (todo.MAX_TITLE + 1)))
        self.assertEqual(len(self.rows()), 0)
        self.assertIn(f"{todo.MAX_TITLE} کاراکتر", page)

    # ------------------------------------------------------------------ ویرایش
    def test_tc06_edit_valid(self):
        # ویرایش عنوان و توضیحات با مقدار معتبر (EP: کلاس معتبر)
        self.add("قدیمی", "شرح قدیمی")
        tid = self.rows()[0]["id"]
        page = self.text(self.post(f"/edit/{tid}", {"title": "جدید", "description": "شرح جدید"}))
        row = self.rows()[0]
        self.assertEqual((row["title"], row["description"]), ("جدید", "شرح جدید"))
        self.assertIn("با موفقیت ویرایش", page)

    def test_tc07_edit_invalid_title(self):
        # ویرایش با عنوان خالی: وظیفه نباید تغییر کند (EP: کلاس نامعتبر)
        self.add("سالم", "شرح")
        tid = self.rows()[0]["id"]
        page = self.text(self.post(f"/edit/{tid}", {"title": "", "description": "تغییر"}))
        self.assertIn("خالی باشد", page)
        row = self.rows()[0]
        self.assertEqual((row["title"], row["description"]), ("سالم", "شرح"))

    # ------------------------------------------------------ تغییر وضعیت و حذف
    def test_tc08_toggle_status_both_ways(self):
        # تغییر وضعیت به انجام‌شده و بازگرداندن به انجام‌نشده
        self.add("وظیفه")
        tid = self.rows()[0]["id"]
        self.post(f"/toggle/{tid}")
        self.assertEqual(self.rows()[0]["status"], todo.STATUS_DONE)
        self.post(f"/toggle/{tid}")
        self.assertEqual(self.rows()[0]["status"], todo.STATUS_TODO)

    def test_tc09_delete_task(self):
        # حذف وظیفه موجود
        self.add("اول")
        self.add("دوم")
        first = self.rows()[0]["id"]
        page = self.text(self.post(f"/delete/{first}"))
        self.assertEqual([r["title"] for r in self.rows()], ["دوم"])
        self.assertIn("حذف شد", page)

    # ------------------------------------------------------ عملیات نامعتبر
    def test_tc10_nonexistent_task(self):
        # ویرایش، حذف و تغییر وضعیت وظیفه ناموجود (EP: شناسه ناموجود)
        responses = [
            self.client.get("/edit/999", follow_redirects=True),
            self.post("/edit/999", {"title": "x", "description": ""}),
            self.post("/delete/999"),
            self.post("/toggle/999"),
        ]
        for resp in responses:
            self.assertEqual(resp.status_code, 200)
            self.assertIn("وجود ندارد", self.text(resp))
        self.assertEqual(len(self.rows()), 0)

    def test_tc11_bva_id_beyond_max(self):
        # مرز: شناسه 2^63 (یک واحد بیشتر از بزرگ‌ترین شناسه قابل ذخیره)
        responses = [
            self.client.get(f"/edit/{BEYOND_MAX_ID}", follow_redirects=True),
            self.post(f"/delete/{BEYOND_MAX_ID}"),
            self.post(f"/toggle/{BEYOND_MAX_ID}"),
        ]
        for resp in responses:
            self.assertEqual(resp.status_code, 200)
            self.assertIn("وجود ندارد", self.text(resp))

    # ------------------------------------------------------------ ماندگاری
    def test_tc12_persistence_after_restart(self):
        # ماندگاری ثبت، ویرایش، وضعیت و حذف پس از اجرای مجدد
        for name in ("PP-alpha", "PP-beta", "PP-gamma"):
            self.add(name)
        a, b, c = (r["id"] for r in self.rows())
        self.post(f"/edit/{a}", {"title": "PP-alpha-edited", "description": ""})
        self.post(f"/toggle/{b}")
        self.post(f"/delete/{c}")
        todo.init_db()                            # شبیه راه‌اندازی مجدد
        fresh = todo.app.test_client()            # کلاینت و نشست جدید
        page = self.text(fresh.get("/"))
        self.assertIn("PP-alpha-edited", page)
        self.assertIn("PP-beta", page)
        self.assertNotIn("PP-gamma", page)
        self.assertEqual([r["status"] for r in self.rows()],
                         [todo.STATUS_TODO, todo.STATUS_DONE])


if __name__ == "__main__":
    unittest.main()
