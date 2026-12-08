"""Tests for the v2 rules R9-R13 (billing, prescriptions, vitals, reviews, rescheduling).

    python tests/test_hub.py
"""

from __future__ import annotations

import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database                 # noqa: E402
from logic.exceptions import ValidationError       # noqa: E402
from logic.hub import ClinicHub                    # noqa: E402


class HubTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        tmp.close()
        self.path = tmp.name
        self.db = Database(self.path)
        self.db.reset()
        self.hub = ClinicHub(self.db)
        self.doc = self.hub.add_doctor({"name": "Dr. Test", "specialty": "General", "shift_start": "00:00",
                                        "shift_end": "23:30", "fee": 300, "years": 5, "bio": "", "room": "A1",
                                        "email": "t@x.org"})
        self.pat = self.hub.add_patient({"name": "Mona Test", "phone": "01011112222", "birth_year": 1990})
        self.later = (datetime.now() + timedelta(days=3)).replace(hour=10, minute=0, second=0, microsecond=0)

    def tearDown(self):
        os.unlink(self.path)

    def slot(self, hour: int = 10) -> str:
        return self.later.replace(hour=hour).strftime("%Y-%m-%d %H:%M")

    def book(self, hour: int = 10) -> dict:
        return self.hub.book(self.doc["id"], self.pat["id"], self.slot(hour))

    def test_booking_creates_unpaid_invoice_and_payment_settles_it(self):
        appt = self.book()
        invoice = self.hub.invoices()[0]
        self.assertEqual(invoice["status"], "unpaid")
        self.assertEqual(invoice["amount"], 300)
        paid = self.hub.pay_invoice(invoice["id"], "cash")
        self.assertEqual(paid["status"], "paid")
        self.assertTrue(appt["id"])

    def test_paying_twice_or_with_bad_method_is_rejected(self):
        self.book()
        invoice_id = self.hub.invoices()[0]["id"]
        with self.assertRaises(ValidationError):
            self.hub.pay_invoice(invoice_id, "bitcoin")
        self.hub.pay_invoice(invoice_id, "card")
        with self.assertRaises(ValidationError) as ctx:
            self.hub.pay_invoice(invoice_id, "card")
        self.assertEqual(ctx.exception.rule, "R9")

    def test_cancel_voids_unpaid_invoice(self):
        appt = self.book()
        self.hub.cancel(appt["id"])
        self.assertEqual(self.hub.invoices()[0]["status"], "void")

    def test_no_show_keeps_the_invoice_unpaid(self):
        past = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d 10:00")
        appt_id = self.db.add_appointment(self.doc["id"], self.pat["id"], past, "booked")
        self.hub.store.add_invoice(appt_id, self.pat["id"], 300)
        detail = self.hub.mark_no_show(appt_id, "Did not arrive")
        self.assertEqual(detail["status"], "no_show")
        self.assertEqual(detail["reason"], "Did not arrive")
        self.assertEqual(self.hub.invoices()[0]["status"], "unpaid")

    def test_prescription_needs_medicine_name_and_sane_days(self):
        self.hub.add_prescription(self.pat["id"], self.doc["id"], "Amoxicillin", "500mg", 7)
        with self.assertRaises(ValidationError):
            self.hub.add_prescription(self.pat["id"], self.doc["id"], "", "1", 7)
        with self.assertRaises(ValidationError):
            self.hub.add_prescription(self.pat["id"], self.doc["id"], "Aspirin", "1", 0)

    def test_vitals_reject_impossible_values(self):
        good = {"bp_sys": 120, "bp_dia": 80, "pulse": 70, "temp_c": 36.8, "weight_kg": 70}
        self.assertTrue(self.hub.add_vitals(self.pat["id"], good)["id"])
        for bad in ({"bp_sys": 80, "bp_dia": 90}, {"pulse": 500}, {"temp_c": 55}, {"weight_kg": "abc"}):
            with self.assertRaises(ValidationError):
                self.hub.add_vitals(self.pat["id"], {**good, **bad})

    def test_review_needs_finished_visit_and_only_once(self):
        with self.assertRaises(ValidationError) as ctx:
            self.hub.add_review(self.doc["id"], self.pat["id"], 5, "great")
        self.assertEqual(ctx.exception.rule, "R12")
        appt = self.book()
        self.hub.mark_done(appt["id"], now=self.later + timedelta(hours=1))
        self.hub.add_review(self.doc["id"], self.pat["id"], 5, "great")
        with self.assertRaises(ValidationError):
            self.hub.add_review(self.doc["id"], self.pat["id"], 4, "again")
        with self.assertRaises(ValidationError):
            self.hub.add_review(self.doc["id"], self.pat["id"], 9, "")

    def test_reschedule_moves_visit_and_checks_slot(self):
        appt = self.book(10)
        moved = self.hub.reschedule(appt["id"], self.slot(12))
        self.assertTrue(moved["slot_time"].endswith("12:00"))
        other = self.hub.add_patient({"name": "Other Pat", "phone": "01022223333", "birth_year": 1985})
        self.hub.book(self.doc["id"], other["id"], self.slot(14))
        with self.assertRaises(ValidationError) as ctx:
            self.hub.reschedule(appt["id"], self.slot(14))
        self.assertEqual(ctx.exception.rule, "R1")

    def test_reschedule_needs_two_hours_notice(self):
        now = datetime.now()
        near = (now + timedelta(minutes=30)).replace(second=0, microsecond=0)
        near = near.replace(minute=0 if near.minute < 30 else 30)
        appt = self.hub.book(self.doc["id"], self.pat["id"], near.strftime("%Y-%m-%d %H:%M"), now=near - timedelta(hours=5))
        with self.assertRaises(ValidationError) as ctx:
            self.hub.reschedule(appt["id"], self.slot(11), now=near - timedelta(minutes=30))
        self.assertEqual(ctx.exception.rule, "R13")

    def test_search_and_dashboard_work_on_small_data(self):
        self.book()
        self.assertTrue(self.hub.search("Mona")["patients"])
        self.assertIn("revenue", str(self.hub.dashboard()).lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
