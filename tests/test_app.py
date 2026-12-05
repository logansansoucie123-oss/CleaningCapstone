# test_app.py - tests for Kelly's Cleaning, each test has the requirement ID it checks in its name
import time
from datetime import date, timedelta

from conftest import login
from db import get_all, get_one, run
import app as kapp

day = str(date.today() + timedelta(days=5))  # a day to book jobs on


def count_jobs():  # how many jobs are in the database
    return len(get_all("SELECT id FROM jobs"))


# ---------- accounts (FR-01 to FR-04, NFR-02) ----------

def test_fr01_login_needed(c):
    r = c.get("/schedule")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_uc01_wrong_password(c):
    r = c.post("/login", data={"username": "kelly", "password": "nope"})
    assert b"Incorrect username or password" in r.data


def test_uc01_blank_field(c):
    r = c.post("/login", data={"username": "", "password": "pw"})
    assert b"Username is missing" in r.data


def test_fr02_client_cannot_see_houses(c):
    login(c, "ann")
    assert c.get("/houses").status_code == 403


def test_fr02_cleaner_cannot_change_house(c):
    login(c, "crew")
    assert c.get("/houses/1").status_code == 200  # can read it
    assert c.post("/houses/1/delete").status_code == 403  # cannot change it


def test_fr03_owner_makes_cleaner(c):
    login(c, "kelly")
    c.post("/accounts", data={"username": "newcrew", "password": "x", "role": "cleaner"})
    assert get_one("SELECT role FROM users WHERE username = 'newcrew'")["role"] == "cleaner"


def test_fr04_client_needs_house_and_email(c):
    login(c, "kelly")
    r = c.post("/accounts", data={"username": "cc", "password": "x", "role": "client", "email": "", "house_id": ""})
    assert b"needs an email and a house" in r.data
    assert get_one("SELECT id FROM users WHERE username = 'cc'") is None


def test_nfr02_password_is_hashed(c):
    row = get_one("SELECT password_hash FROM users WHERE username = 'kelly'")
    assert row["password_hash"] != "pw"


# ---------- house records (FR-05 to FR-10) ----------

def new_house(c, hrs):  # tries to add a house with the given hours
    return c.post("/houses/new", data={"name": "T", "nickname": "", "address": "9 T St", "preferences": "", "notes": "", "est_hours": hrs})


def test_fr05_add_house(c):
    login(c, "kelly")
    new_house(c, "3")
    assert get_one("SELECT id FROM houses WHERE name = 'T'") is not None


def test_fr06_hours_boundary(c):  # boundary test: 10 is ok, 10.5 and 0 are not
    login(c, "kelly")
    new_house(c, "10.5")
    new_house(c, "0")
    new_house(c, "abc")
    assert get_one("SELECT id FROM houses WHERE name = 'T'") is None
    new_house(c, "10")
    assert get_one("SELECT id FROM houses WHERE name = 'T'") is not None


def test_fr06_required_fields(c):
    login(c, "kelly")
    r = c.post("/houses/new", data={"name": "", "nickname": "", "address": "", "preferences": "", "notes": "", "est_hours": ""})
    assert b"are required" in r.data


def test_fr07_edit_house(c):
    login(c, "kelly")
    c.post("/houses/1/edit", data={"name": "House A", "nickname": "", "address": "1 A St", "preferences": "", "notes": "", "est_hours": "6"})
    assert float(get_one("SELECT est_hours FROM houses WHERE id = 1")["est_hours"]) == 6


def test_fr08_delete_house(c):
    login(c, "kelly")
    c.post("/houses/1/delete")
    assert get_one("SELECT id FROM houses WHERE id = 1") is None


def test_fr09_search(c):
    login(c, "kelly")
    r = c.get("/houses?q=B St")
    assert b"House B" in r.data and b"House A" not in r.data


def test_fr10_house_details(c):
    login(c, "crew")
    assert b"1 A St" in c.get("/houses/1").data


# ---------- scheduling and the 10 hour rule (FR-11 to FR-13) ----------

def test_fr11_schedule_job(c):
    login(c, "kelly")
    c.post("/jobs/new", data={"house_id": "1", "job_date": day})
    assert count_jobs() == 1


def test_fr11_missing_house_or_date(c):
    login(c, "kelly")
    c.post("/jobs/new", data={"house_id": "", "job_date": day})
    c.post("/jobs/new", data={"house_id": "1", "job_date": ""})
    assert count_jobs() == 0


def fill_day(hrs):  # books the day with a house of the given hours
    hid = run("INSERT INTO houses (name, address, est_hours) VALUES ('Filler', 'x', %s)", (hrs,))
    run("INSERT INTO jobs (house_id, job_date) VALUES (%s, %s)", (hid, day))


def test_fr12_exactly_10_hours_no_warning(c):  # boundary: 6 + 4 = 10 is allowed
    login(c, "kelly")
    fill_day(6)
    c.post("/jobs/new", data={"house_id": "1", "job_date": day})
    assert count_jobs() == 2


def test_fr12_over_10_hours_warns_and_saves_nothing(c):  # boundary: 6.5 + 4 = 10.5
    login(c, "kelly")
    fill_day(6.5)
    r = c.post("/jobs/new", data={"house_id": "1", "job_date": day})
    assert b"more than 10 hours" in r.data
    assert count_jobs() == 1


def test_fr12_check_route_for_popup(c):
    login(c, "kelly")
    fill_day(6.5)
    assert c.get("/jobs/check?house_id=1&job_date=" + day).get_json()["over"] is True
    assert c.get("/jobs/check?house_id=2&job_date=" + day).get_json()["over"] is False


def test_fr13_continue_books_anyway(c):
    login(c, "kelly")
    fill_day(6.5)
    c.post("/jobs/new", data={"house_id": "1", "job_date": day, "confirmed": "1"})
    assert count_jobs() == 2


# ---------- recurring (FR-14, FR-15) ----------

def test_fr14_weekly_dates():
    dates = kapp.make_dates(date(2026, 12, 1), date(2026, 12, 29), "Weekly")
    assert len(dates) == 5


def test_fr14_every_3_weeks():
    dates = kapp.make_dates(date(2026, 12, 1), date(2027, 1, 30), "Every 3 weeks")
    assert dates[1] == date(2026, 12, 22)


def test_fr14_monthly_is_first_tuesday():
    dates = kapp.make_dates(date(2026, 12, 1), date(2027, 2, 28), "Monthly")
    assert dates == [date(2026, 12, 1), date(2027, 1, 5), date(2027, 2, 2)]


def test_fr15_recurring_skips_full_days(c):
    login(c, "kelly")
    start = date.today() + timedelta(days=3)
    run("INSERT INTO houses (name, address, est_hours) VALUES ('Filler', 'x', 8)")
    run("INSERT INTO jobs (house_id, job_date) VALUES (3, %s)", (str(start + timedelta(days=7)),))  # second week is full
    r = c.post("/recurring/new", data={"house_id": "1", "start_date": str(start), "end_date": str(start + timedelta(days=14)), "frequency": "Weekly"})
    assert str(start + timedelta(days=7)).encode() in r.data  # it is in the skipped list
    assert len(get_all("SELECT id FROM jobs WHERE house_id = 1")) == 2


# ---------- move and cancel (FR-16 to FR-20) ----------

def test_fr16_move_job(c):
    login(c, "kelly")
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    new_day = str(date.today() + timedelta(days=6))
    c.post("/jobs/1/move", data={"job_date": new_day})
    assert str(get_one("SELECT job_date FROM jobs WHERE id = 1")["job_date"]) == new_day


def test_fr16_move_over_limit_needs_confirm(c):
    login(c, "kelly")
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    fill_day(1)  # keeps the new day at 1 hour for now
    other = str(date.today() + timedelta(days=6))
    hid = run("INSERT INTO houses (name, address, est_hours) VALUES ('Big', 'x', 7)")
    run("INSERT INTO jobs (house_id, job_date) VALUES (%s, %s)", (hid, other))
    c.post("/jobs/1/move", data={"job_date": other})  # 7 + 4 = 11
    assert str(get_one("SELECT job_date FROM jobs WHERE id = 1")["job_date"]) == day


def test_fr17_client_cancels_own_job(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "ann")
    c.post("/jobs/1/cancel")
    assert get_one("SELECT status FROM jobs WHERE id = 1")["status"] == "Cancelled"  # FR-18 it is kept


def test_fr17_nfr03_client_cannot_cancel_other_house(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (2, %s)", (day,))
    login(c, "ann")
    assert c.post("/jobs/1/cancel").status_code == 403
    assert get_one("SELECT status FROM jobs WHERE id = 1")["status"] == "Scheduled"


def test_uc13_already_cancelled(c):
    run("INSERT INTO jobs (house_id, job_date, status) VALUES (1, %s, 'Cancelled')", (day,))
    login(c, "kelly")
    r = c.post("/jobs/1/cancel", follow_redirects=True)
    assert b"already cancelled" in r.data


def test_fr19_cancelled_hours_do_not_count(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    assert kapp.hours_on(day) == 4
    login(c, "kelly")
    c.post("/jobs/1/cancel")
    assert kapp.hours_on(day) == 0


def test_fr20_client_cancel_emails_owner(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "ann")
    c.post("/jobs/1/cancel")
    assert len(kapp.sent_emails) == 1
    assert kapp.sent_emails[0]["to"] == "kelly@example.com"
    assert "House A" in kapp.sent_emails[0]["body"] and day in kapp.sent_emails[0]["body"]


def test_fr20_owner_cancel_sends_no_email(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "kelly")
    c.post("/jobs/1/cancel")
    assert len(kapp.sent_emails) == 0


def test_fr21_day_list(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "crew")
    r = c.get("/schedule?date=" + day)
    assert b"House A" in r.data and b"1 A St" in r.data


# ---------- notes (FR-22 to FR-25) ----------

def test_fr22_empty_note_rejected(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "crew")
    c.post("/jobs/1/notes", data={"note_text": "   "})
    assert len(get_all("SELECT id FROM notes")) == 0


def test_fr23_note_hidden_from_client_unless_marked(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "crew")
    c.post("/jobs/1/notes", data={"note_text": "secret note"})
    c.post("/jobs/1/notes", data={"note_text": "shown note", "visible": "on"})
    c.get("/logout")
    login(c, "ann")
    r = c.get("/client")
    assert b"shown note" in r.data and b"secret note" not in r.data


def test_fr24_notes_show_author(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    login(c, "crew")
    c.post("/jobs/1/notes", data={"note_text": "broken lamp"})
    r = c.get("/jobs/1")
    assert b"broken lamp" in r.data and b"crew" in r.data


def test_fr25_cleaner_deletes_any_note(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    run("INSERT INTO notes (job_id, user_id, note_text) VALUES (1, 1, 'kellys note')")  # written by the owner
    login(c, "crew")
    c.post("/notes/1/delete")
    assert len(get_all("SELECT id FROM notes")) == 0


# ---------- client page and reminders (FR-26 to FR-29) ----------

def test_fr26_set_paid_through(c):
    login(c, "kelly")
    c.post("/houses/1/paid", data={"paid_through": "2026-12-31"})
    assert str(get_one("SELECT paid_through FROM houses WHERE id = 1")["paid_through"]) == "2026-12-31"


def test_fr27_client_page_empty_messages(c):
    login(c, "ann")
    r = c.get("/client")
    assert b"None scheduled" in r.data and b"Not set" in r.data


def test_fr28_late_message(c):
    run("UPDATE houses SET paid_through = %s WHERE id = 1", (str(date.today() - timedelta(days=1)),))
    login(c, "ann")
    assert b"Please leave payment at your next cleaning." in c.get("/client").data


def test_fr28_paid_up_no_message(c):
    run("UPDATE houses SET paid_through = %s WHERE id = 1", (str(date.today()),))  # boundary: today is not late
    login(c, "ann")
    assert b"Please leave payment" not in c.get("/client").data


def test_fr29_reminder_goes_to_tomorrows_client_only(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (str(date.today() + timedelta(days=1)),))
    run("INSERT INTO jobs (house_id, job_date) VALUES (2, %s)", (str(date.today() + timedelta(days=2)),))
    assert kapp.send_reminders() == 1
    assert kapp.sent_emails[0]["to"] == "ann@example.com"
    assert "tomorrow" in kapp.sent_emails[0]["body"]


# ---------- NFR-01 ----------

def test_nfr01_pages_load_in_3_seconds(c):  # 100 houses, 95% of requests under 3 seconds
    login(c, "kelly")
    count = 0
    while count < 100:
        run("INSERT INTO houses (name, address, est_hours) VALUES (%s, 'x', 2)", ("Test house " + str(count),))
        count += 1
    times = []
    count = 0
    while count < 40:
        start = time.time()
        c.get("/houses")
        c.get("/schedule")
        times.append(time.time() - start)
        count += 1
    times.sort()
    assert times[37] < 3  # the 95th percentile of 40 requests
    print("slowest page pair:", round(times[-1], 3), "seconds")


# ---------- month calendar and holidays (extra, not in the SRS) ----------

def test_holidays_2026():
    assert kapp.holiday_for(date(2026, 11, 26))["name"] == "Thanksgiving"  # 4th thursday of november
    assert kapp.holiday_for(date(2026, 4, 5))["name"] == "Easter"
    assert kapp.holiday_for(date(2026, 7, 4))["name"] == "4th of July"
    assert kapp.holiday_for(date(2026, 12, 25))["name"] == "Christmas"


def test_not_a_holiday():
    assert kapp.holiday_for(date(2026, 11, 19)) is None  # 3rd thursday, not thanksgiving
    assert kapp.holiday_for(date(2026, 12, 24)) is None


def test_calendar_shows_hours_and_holiday(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, '2026-12-10')")  # house 1 is 4 hours
    login(c, "kelly")
    r = c.get("/calendar?month=2026-12")
    assert b"December 2026" in r.data and b"4.0 / 10" in r.data and b"Christmas" in r.data


def test_calendar_client_denied(c):
    login(c, "ann")
    assert c.get("/calendar").status_code == 403


# ---------- edit and delete accounts (extra, not in the SRS) ----------

def test_edit_account_changes_username_and_password(c):
    login(c, "kelly")
    c.post("/accounts/2/edit", data={"username": "crew2", "password": "newpw", "email": ""})  # account 2 is crew
    other = kapp.app.test_client()
    assert b"Incorrect" in other.post("/login", data={"username": "crew2", "password": "pw"}).data  # old password is dead
    assert other.post("/login", data={"username": "crew2", "password": "newpw"}).status_code == 302


def test_edit_account_blank_password_keeps_old_one(c):
    login(c, "kelly")
    c.post("/accounts/2/edit", data={"username": "crew2", "password": "", "email": ""})
    other = kapp.app.test_client()
    assert other.post("/login", data={"username": "crew2", "password": "pw"}).status_code == 302


def test_edit_account_duplicate_username_rejected(c):
    login(c, "kelly")
    r = c.post("/accounts/2/edit", data={"username": "kelly", "password": "", "email": ""}, follow_redirects=True)
    assert b"already taken" in r.data
    assert get_one("SELECT username FROM users WHERE id = 2")["username"] == "crew"


def test_edit_client_needs_email_and_house(c):
    login(c, "kelly")
    r = c.post("/accounts/3/edit", data={"username": "ann", "password": "", "email": "", "house_id": ""})
    assert b"needs an email and a house" in r.data


def test_edit_client_cannot_take_a_house_that_has_a_client(c):
    login(c, "kelly")
    r = c.post("/accounts/3/edit", data={"username": "ann", "password": "", "email": "a@x.com", "house_id": "2"})  # house 2 is bob's
    assert b"already has a client" in r.data


def test_delete_cleaner_keeps_their_notes(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    run("INSERT INTO notes (job_id, user_id, note_text) VALUES (1, 2, 'left by crew')")
    login(c, "kelly")
    c.post("/accounts/2/delete")
    assert get_one("SELECT id FROM users WHERE id = 2") is None
    assert b"left by crew" in c.get("/jobs/1").data and b"(deleted user)" in c.get("/jobs/1").data


def test_owner_account_cannot_be_deleted(c):
    login(c, "kelly")
    c.post("/accounts/1/delete")
    assert get_one("SELECT id FROM users WHERE id = 1") is not None


def test_cleaner_cannot_edit_or_delete_accounts(c):
    login(c, "crew")
    assert c.get("/accounts/3/edit").status_code == 403
    assert c.post("/accounts/3/delete").status_code == 403


def test_deleted_user_is_logged_out(c):
    login(c, "crew")
    run("DELETE FROM users WHERE id = 2")  # Kelly deletes the crew account while they are logged in
    r = c.get("/schedule")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


# ---------- phone numbers and the notes page (extras, not in the SRS) ----------

def house_with_phone(c, phone):  # adds a house with the given phone
    return c.post("/houses/new", data={"name": "P", "nickname": "", "address": "1 P St", "phone": phone,
                                       "preferences": "", "notes": "", "est_hours": "2"})


def test_clean_phone():
    assert kapp.clean_phone("") == ""
    assert kapp.clean_phone("(573) 555-0199") == "573-555-0199"
    assert kapp.clean_phone("1 573 555 0199") == "573-555-0199"
    assert kapp.clean_phone("555-0199") is None  # only 7 digits


def test_house_phone_saved(c):
    login(c, "kelly")
    house_with_phone(c, "(573) 555-0199")
    assert get_one("SELECT phone FROM houses WHERE name = 'P'")["phone"] == "573-555-0199"


def test_house_bad_phone_rejected(c):
    login(c, "kelly")
    r = house_with_phone(c, "555-12")
    assert b"10 digits" in r.data
    assert get_one("SELECT id FROM houses WHERE name = 'P'") is None


def test_house_phone_is_optional(c):
    login(c, "kelly")
    house_with_phone(c, "")
    assert get_one("SELECT phone FROM houses WHERE name = 'P'")["phone"] is None


def test_notes_page_lists_notes(c):
    run("INSERT INTO jobs (house_id, job_date) VALUES (1, %s)", (day,))
    run("INSERT INTO notes (job_id, user_id, note_text) VALUES (1, 2, 'gate is broken')")
    login(c, "crew")
    r = c.get("/notes")
    assert b"gate is broken" in r.data and b"House A" in r.data


def test_notes_page_client_denied(c):
    login(c, "ann")
    assert c.get("/notes").status_code == 403


# ---------- the SMTP part of the email code (FR-20, FR-29) ----------

def test_send_email_uses_smtp_when_host_is_set(monkeypatch):
    calls = []

    class FakeSMTP:  # pretends to be the mail server so nothing is really sent
        def __init__(self, host, port):
            calls.append(("connect", host, port))

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def starttls(self):
            calls.append(("starttls",))

        def login(self, user, pw):
            calls.append(("login", user, pw))

        def send_message(self, msg):
            calls.append(("send", msg["To"], msg["Subject"], msg.get_content().strip()))

    monkeypatch.setenv("SMTP_HOST", "mail.test")
    monkeypatch.setenv("SMTP_USER", "kelly@test")
    monkeypatch.setenv("SMTP_PASS", "secret")
    monkeypatch.setattr(kapp.smtplib, "SMTP", FakeSMTP)
    kapp.send_email("ann@example.com", "Hi", "Body text")
    assert calls[0] == ("connect", "mail.test", 587)
    assert ("starttls",) in calls and ("login", "kelly@test", "secret") in calls
    assert calls[-1] == ("send", "ann@example.com", "Hi", "Body text")
