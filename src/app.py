# Kelly's Cleaning Scheduling App
# Logan Sansoucie, CS445 final project
import calendar
import os
import smtplib
from datetime import date, datetime, timedelta
from email.message import EmailMessage
from flask import Flask, render_template, request, redirect, session, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_all, get_one, run

app = Flask(__name__)  # makes the website
app.secret_key = os.environ.get("SECRET_KEY", "dev-key-change-me")  # needed for the login session

LIMIT = 10  # the daily hour limit (E1-B3)
sent_emails = []  # keeps a copy of every email so the tests can check them
freqs = ["Weekly", "Every 2 weeks", "Every 3 weeks", "Monthly"]  # the repeat options (FR-14)


# ---------- helpers ----------

def blocked(roles):  # true if nobody is logged in or the role is wrong (FR-01, FR-02)
    if "role" not in session:
        return True
    if get_one("SELECT id FROM users WHERE id = %s", (session["user_id"],)) is None:  # the account was deleted
        session.clear()
        return True
    if session["role"] not in roles:
        return True
    return False


def deny():  # what the user gets when blocked() says true
    if "role" not in session:
        return redirect("/login")
    return "Access denied.", 403


def read_date(text):  # turns "2026-12-01" into a date, gives None if it is bad
    try:
        return datetime.strptime(text, "%Y-%m-%d").date()
    except ValueError:
        return None


def hours_on(day, skip_id=0):  # adds up the scheduled hours on one day (UC-10)
    row = get_one("SELECT SUM(h.est_hours) AS total FROM jobs j JOIN houses h ON j.house_id = h.id "
                  "WHERE j.job_date = %s AND j.status = 'Scheduled' AND j.id != %s", (str(day), skip_id))
    total = 0.0
    if row["total"] is not None:  # no jobs gives None
        total = float(row["total"])
    return total


def over_limit(day, house_id, skip_id=0):  # true if adding this house would go over 10 hours
    house = get_one("SELECT est_hours FROM houses WHERE id = %s", (house_id,))
    total = hours_on(day, skip_id) + float(house["est_hours"])
    return round(total, 2) > LIMIT


def check_house(form):  # checks the house form, gives back an error message or ""
    if form["name"].strip() == "" or form["address"].strip() == "" or form["est_hours"].strip() == "":
        return "Name, address and estimated hours are required"
    try:
        hrs = float(form["est_hours"])
    except ValueError:
        return "Estimated hours must be a number"
    if not (0 < hrs <= LIMIT):  # written this way so nan fails too
        return "Estimated hours must be more than 0 and no more than 10"
    return ""


def clean_phone(text):  # gives back the phone as 573-555-0123, "" if it was left blank, or None if it is not 10 digits
    digits = ""
    count = 0
    while count < len(text):
        if text[count] in "0123456789":
            digits += text[count]
        count += 1
    if digits == "":
        return ""
    if len(digits) == 11 and digits[0] == "1":  # a 1 in front is ok
        digits = digits[1:]
    if len(digits) != 10:
        return None
    return digits[0:3] + "-" + digits[3:6] + "-" + digits[6:]


def first_tuesday(year, month):  # monthly jobs go on the first tuesday (E1-Q17)
    d = date(year, month, 1)
    while d.weekday() != 1:  # 1 is tuesday
        d = d + timedelta(days=1)
    return d


def easter(year):  # works out the easter date for a year (the standard formula)
    a = year % 19
    b = year // 100
    c = year % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month = (h + l - 7 * m + 114) // 31
    day = ((h + l - 7 * m + 114) % 31) + 1
    return date(year, month, day)


def holiday_for(day):  # gives the symbol and name if the day is a holiday, or None
    if day.month == 7 and day.day == 4:
        return {"icon": "\U0001F386", "name": "4th of July"}  # fireworks
    if day.month == 12 and day.day == 25:
        return {"icon": "\U0001F384", "name": "Christmas"}  # christmas tree
    if day == easter(day.year):
        return {"icon": "\U0001F430", "name": "Easter"}  # bunny
    if day.month == 11 and day.weekday() == 3 and 22 <= day.day <= 28:  # 4th thursday of november
        return {"icon": "\U0001F983", "name": "Thanksgiving"}  # turkey
    return None


def make_dates(start, end, freq):  # every date for a recurring schedule (FR-14)
    dates = []
    if freq == "Monthly":
        y = start.year
        m = start.month
        while date(y, m, 1) <= end:
            d = first_tuesday(y, m)
            if d >= start and d <= end:
                dates.append(d)
            m += 1
            if m == 13:  # roll over to january
                m = 1
                y += 1
    else:
        gap = 7  # weekly
        if freq == "Every 2 weeks":
            gap = 14
        if freq == "Every 3 weeks":
            gap = 21
        d = start
        while d <= end:
            dates.append(d)
            d = d + timedelta(days=gap)
    return dates


def send_email(to, subject, body):  # sends an email (TBD-10 says which service is not picked yet)
    sent_emails.append({"to": to, "subject": subject, "body": body})
    host = os.environ.get("SMTP_HOST")
    if host is None:  # no email service set up so just print it
        print("EMAIL to", to, "|", subject, "|", body)
        return
    msg = EmailMessage()
    msg["From"] = os.environ.get("SMTP_USER")
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)
    with smtplib.SMTP(host, 587) as s:
        s.starttls()
        s.login(os.environ.get("SMTP_USER"), os.environ.get("SMTP_PASS"))
        s.send_message(msg)


def send_reminders():  # emails every client who has a job tomorrow (FR-29)
    tomorrow = str(date.today() + timedelta(days=1))
    rows = get_all("SELECT DISTINCT u.email FROM users u JOIN jobs j ON j.house_id = u.house_id "
                   "WHERE u.role = 'client' AND u.email IS NOT NULL AND j.status = 'Scheduled' AND j.job_date = %s", (tomorrow,))
    count = 0
    while count < len(rows):
        send_email(rows[count]["email"], "Cleaning tomorrow",
                   "Just to inform you, your house is on the schedule tomorrow to get cleaned.")
        count += 1
    return len(rows)


# ---------- login and accounts (4.1) ----------

@app.route("/")
def home():
    if "role" not in session:
        return redirect("/login")
    if session["role"] == "client":
        return redirect("/client")
    return redirect("/schedule")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        name = request.form["username"].strip()
        pw = request.form["password"]
        if name == "":  # A2 blank field
            flash("Username is missing")
        if pw == "":
            flash("Password is missing")
        if name != "" and pw != "":
            user = get_one("SELECT * FROM users WHERE username = %s", (name,))
            if user is None or not check_password_hash(user["password_hash"], pw):
                flash("Incorrect username or password")  # does not say which one was wrong
            else:
                session.clear()
                session["user_id"] = user["id"]
                session["username"] = user["username"]
                session["role"] = user["role"]
                session["house_id"] = user["house_id"]
                return redirect("/")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")


@app.route("/accounts", methods=["GET", "POST"])
def accounts():
    if blocked(["owner"]):
        return deny()
    if request.method == "POST":
        name = request.form["username"].strip()
        pw = request.form["password"]
        role = request.form["role"]
        email = request.form.get("email", "").strip()
        hid = request.form.get("house_id", "")
        if name == "" or pw == "":
            flash("Username and password are required")
        elif role not in ["cleaner", "client"]:
            flash("Role must be cleaner or client")
        elif get_one("SELECT id FROM users WHERE username = %s", (name,)) is not None:
            flash("That username is already taken")
        elif role == "client" and (email == "" or hid == ""):
            flash("A client needs an email and a house")
        elif role == "client" and get_one("SELECT id FROM users WHERE house_id = %s", (hid,)) is not None:
            flash("That house already has a client account")
        else:
            if role == "cleaner":  # cleaners have no house or email
                email = None
                hid = None
            run("INSERT INTO users (username, password_hash, role, email, house_id) VALUES (%s, %s, %s, %s, %s)",
                (name, generate_password_hash(pw), role, email, hid))
            flash("Account created")
    users = get_all("SELECT u.id, u.username, u.role, u.email, h.name AS house FROM users u LEFT JOIN houses h ON u.house_id = h.id ORDER BY u.role, u.username")
    houses = get_all("SELECT id, name FROM houses ORDER BY name")
    return render_template("accounts.html", users=users, houses=houses)


@app.route("/accounts/<int:uid>/edit", methods=["GET", "POST"])
def account_edit(uid):  # change a username, email, house or password (extra, not in the SRS)
    if blocked(["owner"]):
        return deny()
    user = get_one("SELECT * FROM users WHERE id = %s", (uid,))
    if user is None:
        return "Account not found", 404
    if request.method == "POST":
        name = request.form["username"].strip()
        pw = request.form["password"]  # blank means keep the old password
        email = request.form.get("email", "").strip()
        hid = request.form.get("house_id", "")
        if name == "":
            flash("Username is required")
        elif get_one("SELECT id FROM users WHERE username = %s AND id != %s", (name, uid)) is not None:
            flash("That username is already taken")
        elif user["role"] == "client" and (email == "" or hid == ""):
            flash("A client needs an email and a house")
        elif user["role"] == "client" and get_one("SELECT id FROM users WHERE house_id = %s AND id != %s", (hid, uid)) is not None:
            flash("That house already has a client account")
        else:
            if user["role"] == "cleaner":  # cleaners have no email or house
                email = ""
            if user["role"] != "client":
                hid = None
            if email == "":
                email = None
            run("UPDATE users SET username = %s, email = %s, house_id = %s WHERE id = %s", (name, email, hid, uid))
            if pw != "":
                run("UPDATE users SET password_hash = %s WHERE id = %s", (generate_password_hash(pw), uid))
            if uid == session["user_id"]:  # Kelly edited her own account
                session["username"] = name
            flash("Account saved")
            return redirect("/accounts")
    houses = get_all("SELECT id, name FROM houses ORDER BY name")
    return render_template("account_edit.html", u=user, houses=houses)


@app.route("/accounts/<int:uid>/delete", methods=["POST"])
def account_delete(uid):
    if blocked(["owner"]):
        return deny()
    user = get_one("SELECT role FROM users WHERE id = %s", (uid,))
    if user is None:
        return "Account not found", 404
    if user["role"] == "owner":  # so Kelly cannot lock herself out
        flash("The owner account cannot be deleted")
    else:
        run("DELETE FROM users WHERE id = %s", (uid,))  # notes they wrote stay, with no author
        flash("Account deleted")
    return redirect("/accounts")


# ---------- house records (4.2) ----------

@app.route("/houses")
def houses():
    if blocked(["owner"]):
        return deny()
    q = request.args.get("q", "").strip()
    like = "%" + q + "%"
    rows = get_all("SELECT * FROM houses WHERE name LIKE %s OR nickname LIKE %s OR address LIKE %s ORDER BY name", (like, like, like))
    return render_template("houses.html", houses=rows, q=q)


@app.route("/houses/new", methods=["GET", "POST"])
@app.route("/houses/<int:hid>/edit", methods=["GET", "POST"])
def house_form(hid=None):  # one form for adding and editing a house
    if blocked(["owner"]):
        return deny()
    house = {}
    if hid is not None:
        house = get_one("SELECT * FROM houses WHERE id = %s", (hid,))
        if house is None:
            return "House not found", 404
    if request.method == "POST":
        err = check_house(request.form)
        phone = clean_phone(request.form.get("phone", ""))
        if err == "" and phone is None:
            err = "Phone number needs 10 digits, like 573-555-0123"
        if err != "":
            flash(err)  # saves nothing
            house = request.form
        else:
            f = request.form
            if phone == "":  # phone is optional
                phone = None
            vals = (f["name"].strip(), f["nickname"].strip(), f["address"].strip(), phone, f["preferences"], f["notes"], float(f["est_hours"]))
            if hid is None:
                hid = run("INSERT INTO houses (name, nickname, address, phone, preferences, notes, est_hours) VALUES (%s, %s, %s, %s, %s, %s, %s)", vals)
            else:
                run("UPDATE houses SET name=%s, nickname=%s, address=%s, phone=%s, preferences=%s, notes=%s, est_hours=%s WHERE id=%s", vals + (hid,))
            flash("House saved")
            return redirect("/houses/" + str(hid))
    return render_template("house_form.html", h=house)


@app.route("/houses/<int:hid>")
def house_view(hid):
    if blocked(["owner", "cleaner"]):
        return deny()
    house = get_one("SELECT * FROM houses WHERE id = %s", (hid,))
    if house is None:
        return "House not found", 404
    return render_template("house.html", h=house)


@app.route("/houses/<int:hid>/delete", methods=["POST"])
def house_delete(hid):
    if blocked(["owner"]):
        return deny()
    run("DELETE FROM houses WHERE id = %s", (hid,))  # its jobs and notes go too (TBD-2)
    flash("House deleted")
    return redirect("/houses")


@app.route("/houses/<int:hid>/paid", methods=["POST"])
def house_paid(hid):
    if blocked(["owner"]):
        return deny()
    text = request.form["paid_through"]
    if text == "":  # blank clears it
        run("UPDATE houses SET paid_through = NULL WHERE id = %s", (hid,))
    elif read_date(text) is None:
        flash("That is not a good date")
        return redirect("/houses/" + str(hid))
    else:
        run("UPDATE houses SET paid_through = %s WHERE id = %s", (text, hid))
    flash("Paid-through date saved")
    return redirect("/houses/" + str(hid))


# ---------- job scheduling (4.3) ----------

@app.route("/schedule")
def schedule():
    if blocked(["owner", "cleaner"]):
        return deny()
    day = read_date(request.args.get("date", ""))
    if day is None:  # default is today (FR-21)
        day = date.today()
    jobs = get_all("SELECT j.id, h.id AS house_id, h.name, h.address, h.phone, h.est_hours FROM jobs j JOIN houses h ON j.house_id = h.id "
                   "WHERE j.job_date = %s AND j.status = 'Scheduled' ORDER BY h.name", (str(day),))
    return render_template("schedule.html", day=str(day), jobs=jobs, total=hours_on(day), limit=LIMIT, holiday=holiday_for(day))


@app.route("/calendar")
def calendar_page():  # month view with the booked hours on each day (extra, not in the SRS)
    if blocked(["owner", "cleaner"]):
        return deny()
    first = read_date(request.args.get("month", "") + "-01")  # month comes in like 2026-12
    if first is None:  # default is this month
        first = date.today().replace(day=1)
    weeks = calendar.Calendar(firstweekday=6).monthdatescalendar(first.year, first.month)  # sunday first
    rows = get_all("SELECT j.job_date, SUM(h.est_hours) AS total FROM jobs j JOIN houses h ON j.house_id = h.id "
                   "WHERE j.status = 'Scheduled' AND j.job_date >= %s AND j.job_date <= %s GROUP BY j.job_date",
                   (str(weeks[0][0]), str(weeks[-1][6])))
    booked = {}  # date text -> hours
    count = 0
    while count < len(rows):
        booked[str(rows[count]["job_date"])] = float(rows[count]["total"])
        count += 1
    grid = []
    w = 0
    while w < len(weeks):
        row = []
        d = 0
        while d < 7:
            day = weeks[w][d]
            hrs = booked.get(str(day), 0)
            level = "none"  # colour of the hours label
            if hrs > 0:
                level = "ok"
            if hrs >= 8:
                level = "busy"
            if hrs > LIMIT:
                level = "over"
            row.append({"iso": str(day), "num": day.day, "hours": hrs, "level": level, "holiday": holiday_for(day),
                        "inmonth": day.month == first.month, "today": day == date.today()})
            d += 1
        grid.append(row)
        w += 1
    prev_month = (first - timedelta(days=1)).replace(day=1)
    next_month = (first + timedelta(days=32)).replace(day=1)
    return render_template("calendar.html", grid=grid, title=first.strftime("%B %Y"), limit=LIMIT,
                           prev_month=str(prev_month)[:7], next_month=str(next_month)[:7])


@app.route("/jobs/check")
def job_check():  # the pop up asks this before saving (FR-12)
    if blocked(["owner"]):
        return deny()
    day = read_date(request.args.get("job_date", ""))
    hid = request.args.get("house_id", "")
    house = None
    if hid.isdigit():
        house = get_one("SELECT id FROM houses WHERE id = %s", (hid,))
    if day is None or house is None:  # the form will show what is missing
        return jsonify(over=False)
    return jsonify(over=over_limit(day, hid, int(request.args.get("skip", 0))))


@app.route("/jobs/new", methods=["GET", "POST"])
def job_new():
    if blocked(["owner"]):
        return deny()
    if request.method == "POST":
        hid = request.form.get("house_id", "")
        day = read_date(request.form.get("job_date", ""))
        house = None
        if hid.isdigit():
            house = get_one("SELECT id FROM houses WHERE id = %s", (hid,))
        if house is None:  # A2 something is missing
            flash("Please pick a house")
        if day is None:
            flash("Please pick a valid date")
        if house is not None and day is not None:
            if over_limit(day, hid) and request.form.get("confirmed") != "1":
                flash("Do you want to schedule more than 10 hours? Nothing was saved.")
            else:
                run("INSERT INTO jobs (house_id, job_date) VALUES (%s, %s)", (hid, str(day)))
                flash("Job scheduled")
                return redirect("/schedule?date=" + str(day))
    return render_template("job_new.html", houses=get_all("SELECT * FROM houses ORDER BY name"))


@app.route("/recurring/new", methods=["GET", "POST"])
def recurring_new():
    if blocked(["owner"]):
        return deny()
    if request.method == "POST":
        hid = request.form.get("house_id", "")
        start = read_date(request.form.get("start_date", ""))
        end = read_date(request.form.get("end_date", ""))
        freq = request.form.get("frequency", "")
        house = None
        if hid.isdigit():
            house = get_one("SELECT id FROM houses WHERE id = %s", (hid,))
        if house is None or start is None or end is None or freq not in freqs:
            flash("Pick a house, a start date, an end date and how often")
        elif end < start:
            flash("The end date is before the start date")
        else:
            rid = run("INSERT INTO recurring (house_id, start_date, end_date, frequency) VALUES (%s, %s, %s, %s)", (hid, str(start), str(end), freq))
            dates = make_dates(start, end, freq)
            made = 0
            skipped = []
            count = 0
            while count < len(dates):
                if over_limit(dates[count], hid):  # too full so skip it and tell Kelly (FR-15)
                    skipped.append(str(dates[count]))
                else:
                    run("INSERT INTO jobs (house_id, job_date, recurring_id) VALUES (%s, %s, %s)", (hid, str(dates[count]), rid))
                    made += 1
                count += 1
            return render_template("recurring_done.html", made=made, skipped=skipped)
    return render_template("recurring.html", houses=get_all("SELECT * FROM houses ORDER BY name"), freqs=freqs)


@app.route("/jobs/<int:jid>")
def job_view(jid):
    if blocked(["owner", "cleaner"]):
        return deny()
    job = get_one("SELECT j.*, h.name, h.address, h.est_hours FROM jobs j JOIN houses h ON j.house_id = h.id WHERE j.id = %s", (jid,))
    if job is None:
        return "Job not found", 404
    notes = get_all("SELECT n.*, u.username FROM notes n LEFT JOIN users u ON n.user_id = u.id WHERE n.job_id = %s ORDER BY n.created_at", (jid,))
    return render_template("job.html", job=job, notes=notes)


@app.route("/jobs/<int:jid>/move", methods=["POST"])
def job_move(jid):
    if blocked(["owner"]):
        return deny()
    job = get_one("SELECT * FROM jobs WHERE id = %s", (jid,))
    if job is None:
        return "Job not found", 404
    day = read_date(request.form.get("job_date", ""))
    if job["status"] != "Scheduled":
        flash("Only a scheduled job can be moved")
    elif day is None:
        flash("Please pick a valid date")
    elif over_limit(day, job["house_id"], jid) and request.form.get("confirmed") != "1":
        flash("Do you want to schedule more than 10 hours? The job was not moved.")
    else:
        run("UPDATE jobs SET job_date = %s WHERE id = %s", (str(day), jid))
        flash("Job moved")
    return redirect("/jobs/" + str(jid))


@app.route("/jobs/<int:jid>/cancel", methods=["POST"])
def job_cancel(jid):
    if blocked(["owner", "client"]):
        return deny()
    job = get_one("SELECT j.*, h.name FROM jobs j JOIN houses h ON j.house_id = h.id WHERE j.id = %s", (jid,))
    if job is None:
        return "Job not found", 404
    if session["role"] == "client" and job["house_id"] != session["house_id"]:  # A2 not their house
        return "Access denied.", 403
    if job["status"] == "Cancelled":  # A3
        flash("This job is already cancelled")
    else:
        run("UPDATE jobs SET status = 'Cancelled' WHERE id = %s", (jid,))  # kept on record (FR-18)
        flash("Job cancelled")
        if session["role"] == "client":  # tell Kelly (FR-20)
            owner = get_one("SELECT email FROM users WHERE role = 'owner'")
            if owner is not None and owner["email"]:
                send_email(owner["email"], "Job cancelled",
                           "The cleaning for " + job["name"] + " on " + str(job["job_date"]) + " was cancelled by the client.")
    if session["role"] == "client":
        return redirect("/client")
    return redirect("/jobs/" + str(jid))


# ---------- job notes (4.4) ----------

@app.route("/jobs/<int:jid>/notes", methods=["POST"])
def note_add(jid):
    if blocked(["owner", "cleaner"]):
        return deny()
    text = request.form["note_text"].strip()
    if text == "":
        flash("A note cannot be empty")
    else:
        vis = 0
        if request.form.get("visible") == "on":  # author can show it to the client (FR-23)
            vis = 1
        run("INSERT INTO notes (job_id, user_id, note_text, visible) VALUES (%s, %s, %s, %s)", (jid, session["user_id"], text, vis))
        flash("Note added")
    return redirect("/jobs/" + str(jid))


@app.route("/notes")
def notes_page():  # every recent note in one place (extra, not in the SRS)
    if blocked(["owner", "cleaner"]):
        return deny()
    rows = get_all("SELECT n.note_text, n.visible, n.created_at, n.job_id, u.username, j.job_date, h.name "
                   "FROM notes n JOIN jobs j ON n.job_id = j.id JOIN houses h ON j.house_id = h.id "
                   "LEFT JOIN users u ON n.user_id = u.id ORDER BY n.created_at DESC LIMIT 100")
    return render_template("notes.html", notes=rows)


@app.route("/notes/<int:nid>/delete", methods=["POST"])
def note_delete(nid):
    if blocked(["owner", "cleaner"]):
        return deny()
    note = get_one("SELECT job_id FROM notes WHERE id = %s", (nid,))
    if note is None:
        return "Note not found", 404
    run("DELETE FROM notes WHERE id = %s", (nid,))  # anyone on the crew can delete any note (E1-Q15)
    flash("Note deleted")
    return redirect("/jobs/" + str(note["job_id"]))


# ---------- client page and reminders (4.5) ----------

@app.route("/client")
def client_page():
    if blocked(["client"]):
        return deny()
    house = None
    if session["house_id"] is not None:
        house = get_one("SELECT * FROM houses WHERE id = %s", (session["house_id"],))
    jobs = []
    notes = []
    late = False
    if house is not None:
        today = str(date.today())
        jobs = get_all("SELECT id, job_date FROM jobs WHERE house_id = %s AND status = 'Scheduled' AND job_date >= %s ORDER BY job_date", (house["id"], today))
        notes = get_all("SELECT n.note_text, n.created_at FROM notes n JOIN jobs j ON n.job_id = j.id WHERE j.house_id = %s AND n.visible = 1 ORDER BY n.created_at", (house["id"],))
        if house["paid_through"] is not None and str(house["paid_through"]) < today:  # FR-28
            late = True
    return render_template("client.html", h=house, jobs=jobs, notes=notes, late=late)


@app.route("/reminders/send", methods=["POST"])
def reminders_send():  # Kelly's button, the daily script does the same thing at 3 pm
    if blocked(["owner"]):
        return deny()
    flash(str(send_reminders()) + " reminder email(s) sent")
    return redirect("/schedule")


if __name__ == "__main__":
    app.run(debug=True)  # runs on localhost:5000
