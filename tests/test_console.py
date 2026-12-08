"""Console tests (course requirement: 3 test cases including bad input).

Run from the project root:

    python tests/test_console.py
    python -m unittest -v tests.test_console

Every test uses its own temporary SQLite file, so clinic.db is never touched.
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database                     # noqa: E402
from logic.exceptions import ValidationError           # noqa: E402
from logic.services import AppointmentService          # noqa: E402


class ClinicTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        self.db = Database(self.tmp.name)
        self.db.reset()
        self.service = AppointmentService(self.db)
        self.doctor = self.service.add_doctor("Dr. Hana", "Cardiology", "09:00", "15:00")
        self.other = self.service.add_doctor("Dr. Omar", "General", "10:00", "16:00")
        self.sara = self.service.add_patient("Sara Ali", "01012345678", 1998)
        self.omar = self.service.add_patient("Omar Khaled", "01123456789", 1985)
        self.day = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

    def tearDown(self):
        self.db.close()
        os.unlink(self.tmp.name)

    def test_same_slot_twice_is_rejected(self):
        self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        with self.assertRaises(ValidationError) as ctx:
            self.service.book(self.doctor.id, self.omar.id, f"{self.day} 10:00")
        self.assertEqual(ctx.exception.message, "Slot taken")

    def test_slot_outside_shift_is_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            self.service.book(self.doctor.id, self.sara.id, f"{self.day} 18:00")
        self.assertIn("outside", ctx.exception.message)
        with self.assertRaises(ValidationError) as ctx2:
            self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:15")
        self.assertEqual(ctx2.exception.message, "Pick a 30-minute slot")

    def test_cancel_one_hour_before_is_rejected(self):
        night = self.service.add_doctor("Dr. Night", "Emergency", "00:00", "23:59")
        slot = datetime.now() + timedelta(hours=1)
        slot = slot.replace(minute=0 if slot.minute < 30 else 30, second=0, microsecond=0)
        appt = self.service.book(night.id, self.sara.id,
                                 slot.strftime("%Y-%m-%d %H:%M"), now=datetime.now())
        with self.assertRaises(ValidationError) as ctx:
            self.service.cancel(appt.id, now=datetime.now())
        self.assertEqual(ctx.exception.message, "Cancelling needs at least 2 hours notice")
        self.service.cancel(appt.id, now=datetime.now() - timedelta(hours=5))

    def test_bad_phone_and_duplicate_phone_are_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            self.service.add_patient("Bad Phone", "12345")
        self.assertEqual(ctx.exception.message, "Phone number must be 11 digits")
        with self.assertRaises(ValidationError) as ctx2:
            self.service.add_patient("Copy Cat", "01012345678")
        self.assertEqual(ctx2.exception.message, "Phone already registered")

    def test_patient_cannot_hold_two_visits_in_one_day(self):
        self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        with self.assertRaises(ValidationError) as ctx:
            self.service.book(self.other.id, self.sara.id, f"{self.day} 11:00")
        self.assertEqual(ctx.exception.message, "You already have a visit that day")

    def test_doctor_holds_at_most_sixteen_visits_per_day(self):
        long_day = self.service.add_doctor("Dr. Long", "Internal", "08:00", "18:00")
        patients = [self.service.add_patient(f"Patient {i}", f"010000000{i:02d}", 1990)
                    for i in range(17)]
        for i in range(16):
            hour = 8 + i // 2
            minute = 0 if i % 2 == 0 else 30
            self.service.book(long_day.id, patients[i].id, f"{self.day} {hour:02d}:{minute:02d}")
        with self.assertRaises(ValidationError) as ctx:
            self.service.book(long_day.id, patients[16].id, f"{self.day} 16:00")
        self.assertEqual(ctx.exception.message, "Doctor is fully booked")

    def test_visit_note_before_the_visit_is_rejected(self):
        appt = self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        with self.assertRaises(ValidationError) as ctx:
            self.service.add_visit_note(self.sara.id, "Flu", appt.id)
        self.assertEqual(ctx.exception.message, "Visit has not happened yet")

    def test_day_report_exports_csv(self):
        self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        path = self.service.export_day_csv(self.doctor.id, self.day, folder=self.tmp.name + "_reports")
        self.assertTrue(os.path.exists(path))
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("slot_time,patient,phone,doctor,status", text)
        self.assertIn("Sara Ali", text)

    def test_cancelled_slot_is_filled_from_waiting_list(self):
        appt = self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        self.service.join_waiting_list(self.doctor.id, self.omar.id, f"{self.day} 10:00")
        filled = self.service.cancel(appt.id)
        self.assertIsNotNone(filled)
        assert filled is not None
        self.assertEqual(filled.patient_id, self.omar.id)
        self.assertEqual(filled.slot_time, f"{self.day} 10:00")

    def test_patient_search_by_name_and_phone(self):
        self.assertEqual([p.name for p in self.service.find_patient("sara")], ["Sara Ali"])
        self.assertEqual([p.name for p in self.service.find_patient("0112")], ["Omar Khaled"])

    def test_no_show_needs_the_slot_to_be_past(self):
        appt = self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        with self.assertRaises(ValidationError) as ctx:
            self.service.mark_no_show(appt.id, "Did not arrive")
        self.assertEqual(ctx.exception.message,
                         "A visit can only be marked as a no-show after its slot")

    def test_no_show_needs_a_reason(self):
        past = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d 10:00")
        appt_id = self.db.add_appointment(self.doctor.id, self.sara.id, past, "booked")
        with self.assertRaises(ValidationError) as ctx:
            self.service.mark_no_show(appt_id, "x")
        self.assertEqual(ctx.exception.message, "Write a short reason for the no-show")

    def test_no_show_records_the_reason_and_frees_the_slot(self):
        past = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d 10:00")
        appt_id = self.db.add_appointment(self.doctor.id, self.sara.id, past, "booked")
        self.service.mark_no_show(appt_id, "Did not arrive")
        row = self.db.get_appointment(appt_id)
        self.assertEqual(row["status"], "no_show")
        self.assertEqual(row["reason"], "Did not arrive")
        with self.assertRaises(ValidationError):
            self.service.mark_no_show(appt_id, "Did not arrive")
        again = self.db.add_appointment(self.doctor.id, self.omar.id, past, "booked")
        self.assertGreater(again, 0)

    def test_cancel_keeps_the_reason(self):
        appt = self.service.book(self.doctor.id, self.sara.id, f"{self.day} 10:00")
        self.service.cancel(appt.id, "Patient called")
        self.assertEqual(self.db.get_appointment(appt.id)["reason"], "Patient called")


if __name__ == "__main__":
    unittest.main(verbosity=2)
