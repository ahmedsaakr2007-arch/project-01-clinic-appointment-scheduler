# MediSlot: build notes

Repo: https://github.com/ahmedsaakr2007-arch/project-01-clinic-appointment-scheduler
Built against: commit 38bd93e on main, read-only clone, nothing pushed
Change list: 00-02-booking-apps-034ae441.md, section 16, items 16.1, 16.3 and 16.5
Built: 8 December 2026

## What is in this zip

Only the new and changed files, at their real paths under `02/project-01-clinic-appointment-scheduler/`, plus `CHANGES.md`, `ISSUES.md` and `screenshots/`. It is not a copy of the whole repo: unzip it over a fresh clone of the repo above and the app runs as before. The app creates its demo database (`clinic.db`) on first run, so that file and every `__pycache__` folder are left out, and there is no key, token or connection string anywhere in it.

## How the screenshots were taken

All eight apps in this batch are a pywebview window over a small stdlib HTTP server, so the shots come from that same server rather than from a browser stand-in. Clone the repo, start it headless with `PORT=8765 python3 app.py --no-window`, poll `/api/dashboard` until it answers, then drive Chrome through Playwright (node, `channel: 'chrome'`, `--hide-scrollbars`, `--force-device-scale-factor=1`, `colorScheme: 'light'`, and an init script that writes the app's own theme key `app_theme` as light before the first paint), open the hash route of the screen that changed at a 1280x800 viewport, click the steps that lead to the dialog being shown, wait for that screen's own selector and for networkidle, screenshot, and kill the server. Screens read the demo data the app writes into SQLite on first run, so each shot is taken against a seeded record chosen to show the changed part (here: one booked appointment in the past, made for the no-show and slip shots), and every PNG is opened and looked at before it is filed. A 390-wide shot is added only where the app really has a narrow layout; this app is a desk screen, so this build has none.

The no-show and slip screenshots come from a run against one freshly seeded database. The appointment shown on them was booked for that run only; the database is not in the zip.

## Changed files

### `data/schema.sql`: the no-show state and the reason (item 16.3)

`appointments.status` accepts `no_show` next to booked, done and cancelled, and a `reason` column (text, default empty) holds why a visit was cancelled or missed. The partial unique index on (doctor, slot) still covers only booked and done, so a missed or cancelled slot becomes bookable again.

### `data/database.py`: writing the reason, and upgrading an older file (item 16.3)

`set_appointment_status` takes an optional reason and writes it in the same statement. A new `_upgrade()` runs when a database file is opened: it adds the reason column if it is missing, and because SQLite cannot alter a CHECK in place, it rebuilds the appointments table with the rows kept, then recreates the three indexes. Opening a file made by the previous build was tested: rows, the visit-notes link and the indexes all survive, and writing `no_show` works afterwards.

### `logic/models.py`: the new status (item 16.3)

`STATUSES` gains `no_show`, so an Appointment validates with it.

### `logic/services.py`: the rules for a missed visit (item 16.3)

- New `mark_no_show(appointment_id, reason)`, rule R9: only a booked visit, only after its slot has passed, and only with a reason of at least three characters. It writes the status and the reason together.
- `cancel()` takes an optional reason and stores it, and refuses a visit that is already recorded as a no-show.
- `day_counts()` counts no-shows, so the day summary and reports can show them.

### `logic/hub.py`: what a no-show does to the rest of the day (item 16.3)

`mark_no_show` leaves the invoice open, because a missed visit is still owed; only a cancellation inside the two-hour notice window voids it. Both write an activity entry with the reason. The dashboard's "appointments today" no longer counts cancelled or missed visits as live.

### `data/extras.py`: the reason reaches the screens (item 16.3)

Appointment rows carry `reason`, and the status counts include a `no_show` key so reports have a zero rather than a missing value.

### `ui/api.py`: two routes (item 16.3)

`/api/no-show` marks a visit missed with a reason, and `/api/cancel` now accepts one.

### `web/app.js`: the screens (items 16.3 and 16.5)

- The status badge shows "No-show" in the warning colour, and the timeline draws a missed visit in amber.
- The appointment dialog shows the reason when there is one, and offers **No-show** on a booked visit whose slot has passed, next to Mark as done.
- Cancelling asks for a reason first (optional), instead of cancelling on the click.
- The no-show dialog takes a reason from a short list (Did not arrive, Called ahead, Wrong day or time, Other) plus a free note, and saves the two as one line. Its hint line says the visit is still owed and the invoice stays open.
- **Print slip** opens the appointment slip: clinic name, patient and phone, doctor and specialty, date, time and appointment number, with a footer telling the patient to arrive early and how to cancel. **Print** sends just the slip to the printer.
- The appointments list filter, the reports donut and the day summary all carry the no-show state, and the activity feed has an icon for it.

### `web/theme.css`: colour and paper (items 16.3 and 16.5)

Amber for a missed visit in both themes, the slip's sheet styling, and print rules that hide the app around the slip so only the slip is printed.

### `tests/test_console.py`: the rules under test (item 16.3)

Five new tests: a no-show before the slot is refused, a no-show without a reason is refused, a recorded no-show keeps the status and reason and frees the slot, a cancellation keeps its reason, and a no-show leaves the invoice unpaid while a cancellation still voids it.

### `README.md`: Screens (item 16.1)

A `## Screens` section with five images and captions: the day schedule, booking a visit, a patient record, recording a no-show, and the appointment slip. The README had no image before.

## Checks run

- `python3 -m pytest tests -q`: 40 passed, 1 skipped (the desktop-window test needs a display). Five of those tests are new.
- Live run against the app, headless: a booked appointment whose slot had passed was marked as a no-show from the dialog with the reason "Did not arrive". Afterwards the appointment reads `no_show` with that reason, its invoice is still `unpaid`, the day summary shows No-shows 1 and Booked 0, and the timeline block turned amber.
- The slip renders with every field the change list asks for, and Print calls the browser's print with the slip-only print rules in place.
- Upgrading a database file made with the previous schema was tested directly (columns, rows, visit-notes link, indexes).

## Judgment calls

- The clinic name on the slip is the app's own name, "MediSlot". The data has no clinic-name field and inventing a fake clinic for a demo seemed worse than using the product name. Say so if the partner wants a configurable clinic name instead.
- A no-show leaves the invoice open and only a cancellation inside the notice window voids it, on the partner tester's instruction after the first build. The README says why in one line: a missed visit is still owed, a cancelled one inside the notice window is not.
- No-show reasons are a short list plus a free note, saved into the one `reason` column. A fixed set alone would have lost the detail a desk usually needs.
