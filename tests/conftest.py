# conftest.py - sets up a fresh test database before every test
import os
import sys
import tempfile

import pytest

os.environ["SQLITE_FILE"] = os.path.join(tempfile.gettempdir(), "kellys_test.db")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from werkzeug.security import generate_password_hash
from db import make_tables, run
import app as kapp


@pytest.fixture
def c():
    if os.path.exists(os.environ["SQLITE_FILE"]):  # start clean each time
        os.remove(os.environ["SQLITE_FILE"])
    make_tables()
    kapp.sent_emails.clear()
    kapp.app.config["TESTING"] = True
    # two houses with a client each, one owner and one cleaner
    run("INSERT INTO houses (name, address, est_hours) VALUES ('House A', '1 A St', 4)")
    run("INSERT INTO houses (name, address, est_hours) VALUES ('House B', '2 B St', 2)")
    run("INSERT INTO users (username, password_hash, role, email) VALUES ('kelly', %s, 'owner', 'kelly@example.com')", (generate_password_hash("pw"),))
    run("INSERT INTO users (username, password_hash, role) VALUES ('crew', %s, 'cleaner')", (generate_password_hash("pw"),))
    run("INSERT INTO users (username, password_hash, role, email, house_id) VALUES ('ann', %s, 'client', 'ann@example.com', 1)", (generate_password_hash("pw"),))
    run("INSERT INTO users (username, password_hash, role, email, house_id) VALUES ('bob', %s, 'client', 'bob@example.com', 2)", (generate_password_hash("pw"),))
    return kapp.app.test_client()


def login(c, name):  # logs the test browser in, every test password is pw
    return c.post("/login", data={"username": name, "password": "pw"})
