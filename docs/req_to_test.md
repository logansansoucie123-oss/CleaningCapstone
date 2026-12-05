# Requirement to test table

All tests are in `tests/test_app.py`. Run them with `python -m pytest`.

| Requirement | Test(s) |
|---|---|
| FR-01 | test_fr01_login_needed, test_uc01_wrong_password, test_uc01_blank_field |
| FR-02, NFR-03 | test_fr02_client_cannot_see_houses, test_fr02_cleaner_cannot_change_house |
| FR-03 | test_fr03_owner_makes_cleaner |
| FR-04 | test_fr04_client_needs_house_and_email |
| NFR-02 | test_nfr02_password_is_hashed |
| FR-05 | test_fr05_add_house |
| FR-06 | test_fr06_hours_boundary (boundary), test_fr06_required_fields |
| FR-07 | test_fr07_edit_house |
| FR-08 | test_fr08_delete_house |
| FR-09 | test_fr09_search |
| FR-10 | test_fr10_house_details |
| FR-11 | test_fr11_schedule_job, test_fr11_missing_house_or_date |
| FR-12 | test_fr12_exactly_10_hours_no_warning (boundary), test_fr12_over_10_hours_warns_and_saves_nothing (boundary), test_fr12_check_route_for_popup |
| FR-13 | test_fr13_continue_books_anyway |
| FR-14 | test_fr14_weekly_dates, test_fr14_every_3_weeks, test_fr14_monthly_is_first_tuesday |
| FR-15 | test_fr15_recurring_skips_full_days |
| FR-16 | test_fr16_move_job, test_fr16_move_over_limit_needs_confirm |
| FR-17, FR-18 | test_fr17_client_cancels_own_job, test_fr17_nfr03_client_cannot_cancel_other_house, test_uc13_already_cancelled |
| FR-19 | test_fr19_cancelled_hours_do_not_count |
| FR-20 | test_fr20_client_cancel_emails_owner, test_fr20_owner_cancel_sends_no_email |
| FR-21 | test_fr21_day_list |
| FR-22 | test_fr22_empty_note_rejected |
| FR-23 | test_fr23_note_hidden_from_client_unless_marked |
| FR-24 | test_fr24_notes_show_author |
| FR-25 | test_fr25_cleaner_deletes_any_note |
| FR-26 | test_fr26_set_paid_through |
| FR-27 | test_fr27_client_page_empty_messages |
| FR-28 | test_fr28_late_message, test_fr28_paid_up_no_message (boundary) |
| FR-29 | test_fr29_reminder_goes_to_tomorrows_client_only |
| NFR-01 | test_nfr01_pages_load_in_3_seconds |

Not tested by a script: NFR-04 (2 minute first job), NFR-05 (backup and restore), NFR-06 (browsers).

## One feature end to end

| REQ | Use case | Model | Spec rule | Code file | Test | Demo |
|---|---|---|---|---|---|---|
| FR-12 | UC-09 / UC-10 | Activity diagram (Diagram 1) | Rule 5 in `spec_schedule_job.md` | `src/app.py` (`over_limit`, `job_new`), `src/static/limit.js` | test_fr12_over_10_hours_warns_and_saves_nothing | Schedule Smith Home on tomorrow (9 hours booked) |
