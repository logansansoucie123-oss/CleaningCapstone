# seed.py - puts demo data in the database (run once on an empty database)
from datetime import date, timedelta
from werkzeug.security import generate_password_hash
from db import make_tables, run

make_tables()  # builds the tables if they are not there yet
today = date.today()
tomorrow = str(today + timedelta(days=1))  # this day gets 9 hours so the 10 hour pop up can be shown
later = str(today + timedelta(days=2))
house_sql = "INSERT INTO houses (name, nickname, address, phone, preferences, notes, est_hours) VALUES (%s, %s, %s, %s, %s, %s, %s)"

# houses (hours picked so tomorrow has 9 booked, phone numbers are made up 555 numbers)
lake = run(house_sql, ("Lake House", "Big one", "12 Lake Rd", "573-555-0147", "No bleach", "Dog in the backyard", 4.5))
mill = run(house_sql, ("Old Mill", "Mill", "88 Mill St", "573-555-0182", "Shoes off", "Key under the mat", 4.5))
smith = run(house_sql, ("Smith Home", "Mary", "5 Oak Ave", "573-555-0129", "Do the windows", "", 2.5))
jones = run(house_sql, ("Jones Cottage", "Cottage", "9 Pine Ct", "573-555-0163", "", "", 1))
run("UPDATE houses SET paid_through = %s WHERE id = %s", (str(today - timedelta(days=3)), smith))  # Mary is behind on paying

# accounts (passwords are only for the demo)
run("INSERT INTO users (username, password_hash, role, email) VALUES (%s, %s, %s, %s)",
    ("kelly", generate_password_hash("kelly123"), "owner", "kelly@example.com"))
crew = run("INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
           ("crew", generate_password_hash("crew123"), "cleaner"))
run("INSERT INTO users (username, password_hash, role, email, house_id) VALUES (%s, %s, %s, %s, %s)",
    ("mary", generate_password_hash("mary123"), "client", "mary@example.com", smith))
run("INSERT INTO users (username, password_hash, role, email, house_id) VALUES (%s, %s, %s, %s, %s)",
    ("logantest", generate_password_hash("logantest123"), "client", "lsansoucie1s@semo.edu", jones))  # my test client for real emails

# jobs
lake_job = run("INSERT INTO jobs (house_id, job_date) VALUES (%s, %s)", (lake, tomorrow))
run("INSERT INTO jobs (house_id, job_date) VALUES (%s, %s)", (mill, tomorrow))
smith_job = run("INSERT INTO jobs (house_id, job_date) VALUES (%s, %s)", (smith, later))

# a couple of notes so the Notes page has something on it
run("INSERT INTO notes (job_id, user_id, note_text, visible) VALUES (%s, %s, %s, %s)",
    (lake_job, crew, "Gate latch is broken, keep the dog in.", 0))
run("INSERT INTO notes (job_id, user_id, note_text, visible) VALUES (%s, %s, %s, %s)",
    (smith_job, crew, "We will do the back porch windows this time.", 1))
print("Demo data added. Logins are listed in the README")
