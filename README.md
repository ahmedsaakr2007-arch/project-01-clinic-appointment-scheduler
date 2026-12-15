# MediSlot - Clinic Appointment Scheduler

## Hosted demo
Live at https://medislot-demo-tan.vercel.app/ - no install.
The hosted demo seeds its database per instance, so it shows the screens with made-up
data and keeps your own choices in your browser.
Some write steps are turned off there (real payments, and the patient booking portal);
they work in the local build below.
Running it locally gives the desktop window and a real SQLite file in the project folder.
Every name, record and price in the demo is invented.

Python desktop app for clinic front desks: patient records, doctor schedules, appointments, billing and reports.

## Run

    python app.py

Demo data is created on first run. All names and records in the demo data are made up.

## Screens

![Day schedule](screenshots/day-schedule.png)

The day schedule: every doctor's day as one timeline, with booked, finished, cancelled and missed visits in their own colours.

![Booking](screenshots/booking.png)

Booking a visit: pick a day, a specialty and a doctor, then a free slot. Taken slots are disabled.

![Patient record](screenshots/patient-record.png)

A patient record: the profile, the allergy alert, the last diagnosis and the next visit, with visits, notes, prescriptions, vitals and invoices on the other tabs.

![No-show](screenshots/no-show.png)

Recording a no-show: the reason is saved on the appointment.

A missed visit is still owed, so a no-show leaves the invoice open; a cancellation with at least two hours' notice voids it.

![Appointment slip](screenshots/appointment-slip.png)

The appointment slip the desk previews or prints for the patient: clinic, patient, doctor, date and time.

---

## Desktop window

`python app.py` opens the app in a window of its own, never in a browser tab:

1. **pywebview** - a real desktop window (WebView2 on Windows). Install it once with
   `pip install pywebview`. The app still runs without it.
2. **Microsoft Edge or Google Chrome in app mode** - a window with no tabs and no
   address bar, used when pywebview is not installed.
3. **Your default browser** - the last resort, so the app always opens.

The server picks a free port every time, so all the projects can run at the same
time. Closing the window stops the server.

| Switch | What it does |
|---|---|
| `python app.py` | open the app window (the normal way) |
| `python app.py --browser` | use the default browser instead of a window |
| `python app.py --no-window` | serve only, open nothing (tests, servers) |
| `python app.py --check` | build everything and exit |

Building the .exe with auto-py-to-exe: **One File**, **Window Based**, Script
Location `app.py`, Additional Files `web` -> `web` and `data` -> `data`, an icon of your own
(this repository does not ship one), and in Advanced -> Hidden Imports add `webview`,
`webview.platforms.winforms`, `webview.platforms.edgechromium`, `clr` and
`clr_loader`. PyInstaller's bundled hooks then copy the WebView2 and .NET files
by themselves.

## Repository history

A later commit in this repository, "Build from the change list", was made with a file set that left out the launcher (`app.py`), `requirements.txt`, the page in `web/`, the server and desktop modules in `ui/`, and the `__init__.py` files that let `logic/`, `ui/` and `data/` be imported, so the tree at that point could not run. Those files were restored from the earlier commit "Add README title, remove code comments"; nothing was rewritten. With them back, `python app.py --check` builds 29 actions and the test suite passes (41 tests).

`docs/` and `tools/` also exist in that earlier commit and were not restored, because the app does not need them.
