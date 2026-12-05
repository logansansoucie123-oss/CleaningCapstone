# db.py - small helper so app.py does not repeat the connection code
import os
import sqlite3

folder = os.path.dirname(__file__)  # where schema.sql lives
sqlite_file = os.environ.get("SQLITE_FILE", os.path.join(folder, "kellys.db"))  # the whole database is this one file


def connect():
    con = sqlite3.connect(sqlite_file)
    con.execute("PRAGMA foreign_keys = ON")  # sqlite needs this for the deletes to cascade
    con.row_factory = sqlite3.Row  # lets me turn rows into dicts
    return con


def run(sql, args=(), fetch=None):
    # runs one sql statement. fetch can be "all", "one" or None (None gives back the new id)
    con = connect()
    sql = sql.replace("%s", "?")  # app.py writes %s, sqlite wants ?
    cur = con.cursor()
    cur.execute(sql, args)
    result = None
    if fetch == "all":
        rows = cur.fetchall()
        result = []
        count = 0
        while count < len(rows):  # turn each row into a dict
            result.append(dict(rows[count]))
            count += 1
    if fetch == "one":
        row = cur.fetchone()
        if row is not None:
            result = dict(row)
    if fetch is None:
        result = cur.lastrowid
    con.commit()
    con.close()
    return result


def get_all(sql, args=()):  # gives back a list of rows
    return run(sql, args, "all")


def get_one(sql, args=()):  # gives back one row or None
    return run(sql, args, "one")


def make_tables():  # builds the tables from schema.sql
    text = open(os.path.join(folder, "schema.sql")).read()
    parts = text.split(";")
    count = 0
    while count < len(parts):
        if parts[count].strip() != "":
            run(parts[count])
        count += 1
