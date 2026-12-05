# reminders.py - run this every day at 3 pm (Windows Task Scheduler) to send the day-before emails (FR-29)
from app import send_reminders

count = send_reminders()  # emails every client who has a job tomorrow
print(count, "reminder email(s) sent")
