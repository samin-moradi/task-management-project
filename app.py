import hmac
import os
import secrets
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path

from flask import (Flask, abort, flash, g, redirect, render_template,
                   request, session, url_for)

# ---------------------------------------------------------------- تنظیمات
MAX_TITLE = 100   # حداکثر طول عنوان (کاراکتر)
MAX_DESC = 500    # حداکثر طول توضیحات (کاراکتر)
STATUS_TODO = "انجام‌نشده"
STATUS_DONE = "انجام‌شده"
MAX_ID = 2 ** 63 - 1  # بزرگ‌ترین شناسه قابل ذخیره در SQLite

app = Flask(__name__)
app.config["DATABASE"] = str(Path(__file__).with_name("tasks.db"))
# کلید مخفی از متغیر محیطی SECRET_KEY خوانده می‌شود؛ در غیر این صورت هر بار
# اجرا یک کلید تصادفی ساخته می‌شود.
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


# ------------------------------------------------------------ حفاظت CSRF
def csrf_token():
    """توکن CSRF مخصوص نشست کاربر را برمی‌گرداند (در صورت نبود می‌سازد)."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_hex(16)
        session["csrf_token"] = token
    return token


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def verify_csrf():
    """هر درخواست POST باید توکن CSRF معتبر داشته باشد، وگرنه خطای ۴۰۰."""
    if request.method == "POST":
        sent = request.form.get("csrf_token", "").encode("utf-8")
        expected = session.get("csrf_token", "").encode("utf-8")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400)


# -------------------------------------------------------------- پایگاه داده
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    # closing() اتصال را حتماً می‌بندد (در ویندوز برای حذف فایل پایگاه داده لازم است)
    with closing(sqlite3.connect(app.config["DATABASE"])) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                title       TEXT NOT NULL,
                description TEXT,
                status      TEXT NOT NULL DEFAULT 'انجام‌نشده',
                created_at  TEXT NOT NULL
            )
            """
        )
        db.commit()


def get_task_or_none(task_id):
    # شناسه بزرگ‌تر از حد SQLite هرگز وجود ندارد (جلوگیری از OverflowError)
    if task_id > MAX_ID:
        return None
    return get_db().execute(
        "SELECT * FROM tasks WHERE id = ?", (task_id,)
    ).fetchone()


# ------------------------------------------------------------ اعتبارسنجی
def validate(title, description):
    """عنوان و توضیحات را بررسی می‌کند و فهرست پیام‌های خطا را برمی‌گرداند.

    این تابع هم برای ثبت وظیفه و هم برای ویرایش استفاده می‌شود تا قوانین
    در همه جا یکسان باشند. (محدودیت طول عنوان در سمت سرور اعمال می‌شود.)
    """
    errors = []
    if not title:
        errors.append("عنوان وظیفه نمی‌تواند خالی باشد.")
    elif not any(ch.isalnum() for ch in title):
        errors.append("عنوان نامعتبر است؛ باید حداقل شامل یک حرف یا عدد باشد.")
    elif len(title) > MAX_TITLE:
        errors.append(
            f"عنوان نباید بیشتر از {MAX_TITLE} کاراکتر باشد "
            f"(طول فعلی: {len(title)})."
        )
    if len(description) > MAX_DESC:
        errors.append(
            f"توضیحات نباید بیشتر از {MAX_DESC} کاراکتر باشد "
            f"(طول فعلی: {len(description)})."
        )
    return errors


# ------------------------------------------------------------------- صفحات
@app.route("/", methods=["GET", "POST"])
def index():
    errors = []
    title = description = ""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        errors = validate(title, description)
        if not errors:
            db = get_db()
            db.execute(
                "INSERT INTO tasks (title, description, status, created_at) "
                "VALUES (?, ?, ?, ?)",
                (title, description or None, STATUS_TODO,
                 datetime.now().strftime("%Y-%m-%d %H:%M")),
            )
            db.commit()
            flash("وظیفه با موفقیت ثبت شد.", "success")
            return redirect(url_for("index"))
    tasks = get_db().execute("SELECT * FROM tasks ORDER BY id DESC").fetchall()
    return render_template("index.html", tasks=tasks, errors=errors,
                           title=title, description=description,
                           max_title=MAX_TITLE, max_desc=MAX_DESC,
                           status_done=STATUS_DONE)


@app.route("/edit/<int:task_id>", methods=["GET", "POST"])
def edit(task_id):
    task = get_task_or_none(task_id)
    if task is None:
        flash("وظیفه مورد نظر وجود ندارد.", "error")
        return redirect(url_for("index"))

    errors = []
    title = task["title"]
    description = task["description"] or ""
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        errors = validate(title, description)
        if not errors:
            db = get_db()
            db.execute(
                "UPDATE tasks SET title = ?, description = ? WHERE id = ?",
                (title, description or None, task_id),
            )
            db.commit()
            flash("وظیفه با موفقیت ویرایش شد.", "success")
            return redirect(url_for("index"))
    return render_template("edit.html", task=task, errors=errors,
                           title=title, description=description,
                           max_title=MAX_TITLE, max_desc=MAX_DESC)


@app.route("/toggle/<int:task_id>", methods=["POST"])
def toggle(task_id):
    task = get_task_or_none(task_id)
    if task is None:
        flash("وظیفه مورد نظر وجود ندارد.", "error")
        return redirect(url_for("index"))
    new_status = STATUS_TODO if task["status"] == STATUS_DONE else STATUS_DONE
    db = get_db()
    db.execute("UPDATE tasks SET status = ? WHERE id = ?", (new_status, task_id))
    db.commit()
    return redirect(url_for("index"))


@app.route("/delete/<int:task_id>", methods=["POST"])
def delete(task_id):
    task = get_task_or_none(task_id)
    if task is None:
        flash("وظیفه مورد نظر وجود ندارد یا قبلاً حذف شده است.", "error")
        return redirect(url_for("index"))
    db = get_db()
    db.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
    db.commit()
    flash("وظیفه حذف شد.", "success")
    return redirect(url_for("index"))


@app.errorhandler(404)
def not_found(_e):
    return render_template("404.html"), 404


init_db()

if __name__ == "__main__":
    # حالت اشکال‌زدایی فقط با تنظیم متغیر محیطی FLASK_DEBUG=1 روشن می‌شود
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
