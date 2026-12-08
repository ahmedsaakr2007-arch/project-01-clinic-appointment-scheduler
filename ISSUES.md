# MediSlot: findings for the partner

Each line carries a status: fixed in this build, disputed with the reason, or out of scope with the reason.

## Fixed in this build

1. **There was no no-show state** (change list 16.3). Fixed: `no_show` is a status on the appointment, set from the appointment dialog on a booked visit whose slot has passed, with rule R9 in the service layer (booked only, after the slot, reason required). The state shows as a badge, an amber block on the timeline, a filter in the appointments list, a slice in the reports donut and a card in the day summary.

2. **An appointment had no reason field** (change list 16.3). Fixed: a `reason` column on appointments, written when a visit is cancelled or marked as a no-show, shown in the appointment dialog and in the activity feed. A database file made by the previous build is upgraded in place on open (column added, table rebuilt for the new CHECK, rows and indexes kept).

3. **A no-show left the invoice open, not void** (rule change asked for by the tester after the first build). A missed visit is still owed, so only a cancellation inside the two-hour notice window voids the invoice, which is unchanged. The no-show dialog says so, the README says why in one line, and a test covers it.

4. **There was no printable or previewable appointment slip** (change list 16.5). Fixed: Print slip in the appointment dialog opens a slip with the clinic name, patient and phone, doctor and specialty, date, time and appointment number, and Print sends only the slip to the printer.

## Out of scope, with the reason

5. **The repo ships `__pycache__` folders with committed `.pyc` files** (`data/`, `logic/`, `ui/`, `tests/`, `docs/`). Out of scope: repository hygiene, nothing to do with this change list, and deleting them would be a repo-wide change of its own. The zip leaves them out.

## Disputed

None.

## Checked and confirmed in this repo, nothing to change

6. **16.2 slot grid per doctor per day, taken slots disabled.** Confirmed in the running app: `/api/slots?doctor_id=..&day=..` returns each slot with its state, and the booking screen disables everything that is not free (the booking screenshot shows the taken afternoon slots greyed out). `web/app.js:193`, `logic/services.py:69-118`.

7. **16.4 patient search by name or phone.** Confirmed by the repo's own test `test_patient_search_by_name_and_phone`, which passes, and by `/api/search` returning patients and doctors for a typed fragment. `web/app.js:40-52`.

8. **16.6 one invoice per visit, with the amount on the appointment row.** Confirmed through the API: each appointment row carries `amount` and `invoice_status`, and the appointment dialog shows both. `data/schema.sql:92-101`, `web/app.js:228`.
