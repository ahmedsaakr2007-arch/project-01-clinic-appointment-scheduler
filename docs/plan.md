# Step 1 - Analyze (MediSlot)

## Users
| User | What they do in the app |
| --- | --- |
| Receptionist | Registers patients, books and cancels visits, reads the day plan, exports the CSV |
| Doctor | Reads the day schedule, adds a visit note after the visit |
| Clinic admin | Adds doctors and their shifts, exports reports |

## Three use cases
1. **Book appointment** - pick a doctor and a date, choose a free 30-minute slot, confirm.
2. **Cancel appointment** - cancel a booked visit at least 2 hours before it starts.
3. **View day schedule** - see every slot of one doctor on one day with the patient and the status.

## Sample data
3 doctors (Dr. Hana / Cardiology 09:00-15:00, Dr. Omar / General 10:00-16:00,
Dr. Salma / Dermatology 13:00-19:00), 5 patients with 11-digit phones, 5
appointments (2 finished visits with notes in the past, 3 booked tomorrow) and
1 waiting-list entry.

## Business rules
| ID | Rule | Enforced in | Message |
| --- | --- | --- | --- |
| R1 | Same doctor + same slot is rejected | Logic + UNIQUE index | Slot taken |
| R2 | Slot must fall inside the doctor shift | Logic | Slot is outside ... shift |
| R3 | Cancel only 2+ hours before the slot | Logic | Cancelling needs at least 2 hours notice |
| R4 | A patient cannot hold two appointments on the same day | Logic | You already have a visit that day |
| R5 | Visits last 30 minutes and start on :00 or :30 | Logic | Pick a 30-minute slot |
| R6 | A doctor has at most 16 appointments per day | Logic | Doctor is fully booked |
| R7 | Phone must be 11 digits and unique | Data + Logic | Phone number must be 11 digits / Phone already registered |
| R8 | Visit notes only after the visit time | Logic | Visit has not happened yet |
