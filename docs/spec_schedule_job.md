# Spec: Schedule a job with the 10 hour limit

Requirements: FR-11, FR-12, FR-13 | Use case: UC-09 (includes UC-10) | Code: `src/app.py` (`job_new`, `over_limit`), `src/static/limit.js`

## User story

As Kelly (the owner), I want to book a house on a date and get warned when that day would go over 10 hours, so I do not overbook the one crew by accident, but I can still book it if I decide there is time.

## Rules

1. Only the Owner can schedule a job.
2. A job needs a house and a date. If either is missing nothing is saved and the page says what is missing.
3. The hours on a day are the estimated hours of every job on that day with the status Scheduled. Cancelled jobs do not count.
4. If the day's hours plus the new house's hours is 10 or less, the job is saved with no warning.
5. If it is more than 10, a pop up says "Do you want to schedule more than 10 hours?" with Continue and No.
6. Continue saves the job anyway and goes back to the schedule page.
7. No goes back to the last page and the job is not saved.
8. The server checks the rule too, so a job over 10 hours is never saved without the Continue answer.

## Examples

| Hours already booked | House hours | Total | Result |
|---|---|---|---|
| 0 | 4 | 4 | saved, no pop up |
| 6 | 4 | 10 | saved, no pop up (boundary) |
| 6.5 | 4 | 10.5 | pop up (boundary) |
| 9 | 2 | 11 | pop up |

## Given / When / Then

**Under the limit**
- Given Kelly is logged in and Tuesday has 6 hours booked
- When she schedules a 4 hour house on Tuesday
- Then the job is saved with status Scheduled and shows on Tuesday's list, with no pop up

**Over the limit, she continues**
- Given Tuesday has 9 hours booked
- When she schedules a 2 hour house on Tuesday and clicks Continue on the pop up
- Then the job is saved and Tuesday shows 11 hours

**Over the limit, she says no**
- Given Tuesday has 9 hours booked
- When she schedules a 2 hour house on Tuesday and clicks No
- Then she is sent back to the last page and nothing is saved

**Missing date**
- Given Kelly is logged in
- When she submits a house with no date
- Then the page says to pick a valid date and nothing is saved
