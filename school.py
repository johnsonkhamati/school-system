import os, sqlite3
from datetime import date
from flask import Blueprint, request, redirect, render_template_string

school = Blueprint("school", __name__, url_prefix="/school")
DB = os.path.join(os.path.dirname(__file__), "school.db")

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init():
    conn = db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        class_name TEXT NOT NULL,
        fee_total REAL NOT NULL DEFAULT 0
    );
    CREATE TABLE IF NOT EXISTS payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        amount REAL NOT NULL,
        paid_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        day TEXT NOT NULL,
        present INTEGER NOT NULL,
        UNIQUE (student_id, day)
    );
    """)
    conn.commit()
    conn.close()

init()

HEAD = """
<!doctype html>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>School System</title>
<body style="font-family:sans-serif;max-width:600px;margin:auto;padding:12px">
<p><a href="/">Shop</a> | <a href="/school/">Fees</a> | <a href="/school/attendance">Attendance</a></p>
"""

HOME = HEAD + """
<h2>School Fees</h2>
{% if msg %}<p style="color:#b00">{{ msg }}</p>{% endif %}

<h3>Add student</h3>
<form method="post" action="/school/add">
  <input name="name" placeholder="Name" required>
  <input name="class_name" placeholder="Class" required>
  <input name="fee_total" type="number" step="0.01" placeholder="Fees due" required>
  <button>Add</button>
</form>

<h3>Record payment</h3>
<form method="post" action="/school/pay">
  <select name="student_id">
    {% for s in students %}<option value="{{ s.id }}">{{ s.name }} ({{ s.class_name }})</option>{% endfor %}
  </select>
  <input name="amount" type="number" step="0.01" placeholder="Amount" required>
  <button>Pay</button>
</form>

<h3>Students</h3>
<table border="1" cellpadding="6" style="border-collapse:collapse;width:100%">
  <tr><th>Name</th><th>Class</th><th>Paid</th><th>Balance</th><th>Days present</th></tr>
  {% for s in students %}
  <tr>
    <td>{{ s.name }}</td><td>{{ s.class_name }}</td>
    <td>{{ s.paid }}</td><td>{{ s.fee_total - s.paid }}</td>
    <td>{{ s.days_present }}/{{ s.days_marked }}</td>
  </tr>
  {% endfor %}
</table>
<p>Total due: {{ total_fees }} | Collected: {{ total_paid }} | Outstanding: {{ total_fees - total_paid }}</p>
</body>
"""

ATT = HEAD + """
<h2>Attendance</h2>
<form method="get" action="/school/attendance">
  <input type="date" name="day" value="{{ day }}">
  <button>Go</button>
</form>
<form method="post" action="/school/attendance">
  <input type="hidden" name="day" value="{{ day }}">
  <table border="1" cellpadding="6" style="border-collapse:collapse;width:100%">
    <tr><th>Student</th><th>Present</th></tr>
    {% for s in students %}
    <tr>
      <td>{{ s.name }} ({{ s.class_name }})</td>
      <td><input type="checkbox" name="present" value="{{ s.id }}" {% if marks.get(s.id, 1) %}checked{% endif %}></td>
    </tr>
    {% endfor %}
  </table>
  <p><button>Save attendance for {{ day }}</button></p>
</form>
</body>
"""

@school.route("/")
def home():
    conn = db()
    students = conn.execute(
        "SELECT s.*, "
        "COALESCE((SELECT SUM(amount) FROM payments WHERE student_id = s.id), 0) AS paid, "
        "COALESCE((SELECT SUM(present) FROM attendance WHERE student_id = s.id), 0) AS days_present, "
        "(SELECT COUNT(*) FROM attendance WHERE student_id = s.id) AS days_marked "
        "FROM students s ORDER BY class_name, name"
    ).fetchall()
    conn.close()
    total_fees = sum(s["fee_total"] for s in students)
    total_paid = sum(s["paid"] for s in students)
    return render_template_string(HOME, students=students, total_fees=total_fees,
                                  total_paid=total_paid, msg=request.args.get("msg"))

@school.route("/add", methods=["POST"])
def add():
    conn = db()
    conn.execute("INSERT INTO students (name, class_name, fee_total) VALUES (?, ?, ?)",
                 (request.form["name"], request.form["class_name"], request.form["fee_total"]))
    conn.commit()
    conn.close()
    return redirect("/school/")

@school.route("/pay", methods=["POST"])
def pay():
    amount = float(request.form["amount"])
    if amount <= 0:
        return redirect("/school/?msg=Amount must be more than 0")
    conn = db()
    conn.execute("INSERT INTO payments (student_id, amount) VALUES (?, ?)",
                 (request.form["student_id"], amount))
    conn.commit()
    conn.close()
    return redirect("/school/")

@school.route("/attendance", methods=["GET", "POST"])
def attendance():
    conn = db()
    if request.method == "POST":
        day = request.form["day"]
        present_ids = set(request.form.getlist("present"))
        for s in conn.execute("SELECT id FROM students").fetchall():
            conn.execute(
                "INSERT OR REPLACE INTO attendance (student_id, day, present) VALUES (?, ?, ?)",
                (s["id"], day, 1 if str(s["id"]) in present_ids else 0))
        conn.commit()
        conn.close()
        return redirect("/school/attendance?day=" + day)
    day = request.args.get("day") or date.today().isoformat()
    students = conn.execute("SELECT * FROM students ORDER BY class_name, name").fetchall()
    marks = {r["student_id"]: r["present"] for r in
             conn.execute("SELECT student_id, present FROM attendance WHERE day = ?", (day,))}
    conn.close()
    return render_template_string(ATT, students=students, marks=marks, day=day)
