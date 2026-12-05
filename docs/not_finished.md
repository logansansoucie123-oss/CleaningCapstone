# What is not finished

- **Email service:** emails print to the console unless SMTP settings are set. The real service is still TBD-10 in the SRS. The SMTP code has not been tested against a real server.
- **Day-before reminders:** `src/reminders.py` has to be set to run every day at 3 pm by hand (Windows Task Scheduler). The app does not run it on its own.
- **SQLite instead of MySQL:** the SRS (2.4, 2.5) planned MySQL. I switched to SQLite so it runs with no database server to set up.
- **No CSRF protection** on the forms.
- **Owner cancellation email wording** is still open (TBD-3). The wording in the code is my own.
- **Deleting a house** deletes its jobs and notes too (TBD-2 was open, this is my choice).
- **Clients only see upcoming jobs** (TBD-7).
- **Monthly** always means the first Tuesday of the month (TBD-8).
- **Accounts:** the Owner can edit and delete accounts (an extra, not in the SRS). A deleted cleaner's notes stay with no author. The Owner account cannot be deleted. Roles cannot be changed, and there is no "forgot password" email.
- **NFR-04, NFR-05 and NFR-06** (2 minute first job, backups, browsers) have not been tested. There is no backup script yet.
- No phone layout, as the SRS says.
