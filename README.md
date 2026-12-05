# Kelly's Cleaning Scheduling App

**Team:** Logan Sansoucie (solo project)

**Abstract:** This is a website for Kelly's Cleaning, a small cleaning business with one crew and about 80 to 100 houses. It replaces the calendar Kelly uses now. Kelly keeps a record for every house, books one-time and repeating jobs, and gets a warning before a day goes over 10 hours. Cleaners see the day's houses and leave notes, and clients who want to can see their own schedule, paid-through date and notes. It is built with Python, Flask and SQLite for CS445 at Southeast Missouri State University.

## How to run it

1. Install the packages (once): `python -m pip install -r requirements.txt`
2. Put the demo data in (once, or again to start fresh after deleting `src/kellys.db`): `python src/seed.py`
3. Start the site: `python src/app.py` and go to http://localhost:5000

The data is kept in the file `src/kellys.db`, so there is no database server to set up.
My SRS planned MySQL, but I switched to SQLite so it runs with no setup.

Demo logins: `kelly / kelly123` (owner), `crew / crew123` (cleaner), `mary / mary123` (client), `logantest / logantest123` (client of Jones Cottage, for testing real emails).

## Tests

`python -m pytest` (the tests use their own temporary database, so they do not touch your data)

## Folders

- `src/` the app (`app.py`, `db.py`, `schema.sql`, `seed.py`, `reminders.py`, `templates/`, `static/`)
- `tests/` the pytest tests
- `docs/` the spec, the requirement-to-test table and what is not finished

## Emails

Emails print to the console unless `SMTP_HOST`, `SMTP_USER` and `SMTP_PASS` are set (the email service is still TBD-10 in the SRS).
`python src/reminders.py` sends the day-before reminders. Set it to run every day at 3 pm.
