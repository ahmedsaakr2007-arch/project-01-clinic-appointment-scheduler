# 2-minute demo script (MediSlot)

**0:00 - What it is.** "MediSlot books clinic visits and never double-books a
doctor. Three tiers: web UI, a logic tier with the rules, and SQLite."

**0:15 - Book tab.** Pick *Dr. Hana*, tomorrow's date, press *Show free slots*.
The radio list shows only the 30-minute slots inside her 09:00-15:00 shift that
are still free. Pick 10:00, pick *Mona Samir*, press *Confirm booking*. Green
"Visit booked" toast, and the slot disappears from the list.

**0:40 - Break a rule.** Try the same slot again for *Omar Khaled*: red toast
"Slot taken". Try 18:00: "Slot is outside Dr. Hana's shift". Add a patient with
a 5-digit phone: "Phone number must be 11 digits". Add one with an existing
phone: "Phone already registered".

**1:05 - Schedule tab.** Load Dr. Hana for tomorrow: the table lists id, time,
patient, status, and the summary line shows booked / free / done / cancelled.
Type the id of a booked visit and press *Cancel visit*: cancelled. Try a visit
that starts in less than 2 hours: "Cancelling needs at least 2 hours notice".

**1:25 - Patients tab.** Search "sara": one row. Open her file: visit history
with doctors, status and diagnosis, plus the visit count. Add a visit note for
an appointment in the future: "Visit has not happened yet".

**1:45 - Report.** Admin tab, export the day CSV and open it: one row per slot
with patient, phone, doctor and status.

**1:55 - Tests.** `python tests/test_console.py` - ten cases, all green.
