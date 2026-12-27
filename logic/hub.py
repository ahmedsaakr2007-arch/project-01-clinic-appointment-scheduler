"""Logic tier, part 2: ClinicHub, the use cases behind the dashboard screens.

It builds on AppointmentService (rules R1-R8) and adds: billing (R9), prescriptions (R10),
vital signs (R11), doctor reviews (R12), rescheduling (R13) and the numbers for the
dashboard and the reports. Everything returns plain dicts/lists so the web tier can send
them as JSON.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from data.database import Database
from data.extras import ExtraStore

from .exceptions import ValidationError
from .models import parse_slot
from .services import CANCEL_WINDOW, AppointmentService

PAY_METHODS = ("cash", "card", "insurance")
BLOOD_TYPES = ("", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")


def _int(value, name: str, low: int, high: int) -> int:
    try:
        number = int(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be a number", "format") from None
    if not low <= number <= high:
        raise ValidationError(f"{name} must be between {low} and {high}", "format")
    return number


def _float(value, name: str, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        raise ValidationError(f"{name} must be a number", "format") from None
    if not low <= number <= high:
        raise ValidationError(f"{name} must be between {low:g} and {high:g}", "format")
    return number


class ClinicHub:
    def __init__(self, db: Database):
        self.db = db
        self.core = AppointmentService(db)
        self.store = ExtraStore(db)

    def doctors(self) -> list[dict]:
        return self.store.doctors_full()

    def doctor_card(self, doctor_id: int, day: str | None = None) -> dict:
        self.core.doctor(doctor_id)
        card = next(d for d in self.store.doctors_full() if d["id"] == doctor_id)
        card["reviews"] = self.store.reviews(doctor_id)
        day = day or date.today().isoformat()
        card["next_free"] = self.next_free_slot(doctor_id)
        card["today"] = self.core.day_counts(doctor_id, day)
        return card

    def next_free_slot(self, doctor_id: int, now: datetime | None = None) -> str | None:
        now = now or datetime.now()
        for offset in range(0, 14):
            day = (now + timedelta(days=offset)).strftime("%Y-%m-%d")
            for label in self.core.free_slots(doctor_id, day):
                if datetime.strptime(f"{day} {label}", "%Y-%m-%d %H:%M") > now:
                    return f"{day} {label}"
        return None

    def free_slots(self, doctor_id: int, day: str, now: datetime | None = None) -> list[dict]:
        """Every slot of the shift with a flag (free / taken / past) so the UI can draw the grid."""
        now = now or datetime.now()
        doctor = self.core.doctor(doctor_id)
        free = set(self.core.free_slots(doctor_id, day))
        start, end = doctor.shift_range()
        cursor = datetime.strptime(f"{day} {start[0]:02d}:{start[1]:02d}", "%Y-%m-%d %H:%M")
        limit = datetime.strptime(f"{day} {end[0]:02d}:{end[1]:02d}", "%Y-%m-%d %H:%M")
        out = []
        while cursor + timedelta(minutes=30) <= limit:
            label = cursor.strftime("%H:%M")
            state = "past" if cursor < now else ("free" if label in free else "taken")
            out.append({"time": label, "state": state})
            cursor += timedelta(minutes=30)
        return out

    def patients(self) -> list[dict]:
        return self.store.patients_full()

    def patient_profile(self, patient_id: int) -> dict:
        patient = next((p for p in self.store.patients_full() if p["id"] == patient_id), None)
        if patient is None:
            raise ValidationError("That patient does not exist", "lookup")
        patient["appointments"] = self.store.patient_appointments(patient_id)
        patient["notes"] = [dict(r) for r in self.db.notes_for_patient(patient_id)]
        patient["prescriptions"] = self.store.prescriptions(patient_id)
        patient["vitals"] = self.store.vitals(patient_id)
        patient["invoices"] = [i for i in self.store.invoices() if i["patient"] == patient["name"]]
        return patient

    def book(self, doctor_id: int, patient_id: int, slot_time: str, now: datetime | None = None) -> dict:
        appointment = self.core.book(doctor_id, patient_id, slot_time, now=now)
        doctor = self.core.doctor(doctor_id)
        patient = self.core.patient(patient_id)
        fee = next(d["fee"] for d in self.store.doctors_full() if d["id"] == doctor_id)
        self.store.add_invoice(appointment.id, patient_id, fee)
        self.store.log("booked", f"{patient.name} booked {doctor.name} on {slot_time}", patient_id, doctor_id)
        return self.store.appointment_detail(appointment.id) or {}

    def cancel(self, appointment_id: int, reason: str = "", now: datetime | None = None) -> dict:
        before = self.store.appointment_detail(appointment_id)
        moved = self.core.cancel(appointment_id, reason, now=now)
        invoice = self.store.invoice_for(appointment_id)
        if invoice and invoice["status"] == "unpaid":
            self.store.set_invoice(invoice["id"], "void")
        if before:
            why = f" - {reason.strip()}" if (reason or "").strip() else ""
            self.store.log("cancelled", f"{before['patient']} cancelled the visit on {before['slot_time']}{why}",
                           before["patient_id"], before["doctor_id"])
        refilled = None
        if moved is not None:
            fee = next(d["fee"] for d in self.store.doctors_full() if d["id"] == moved.doctor_id)
            self.store.add_invoice(moved.id, moved.patient_id, fee)
            refilled = self.store.appointment_detail(moved.id)
            if refilled:
                self.store.log("waitlist", f"{refilled['patient']} moved up from the waiting list to {moved.slot_time}",
                               moved.patient_id, moved.doctor_id)
        return {"cancelled": appointment_id, "refilled": refilled}

    def mark_done(self, appointment_id: int, now: datetime | None = None) -> dict:
        self.core.mark_done(appointment_id, now=now)
        detail = self.store.appointment_detail(appointment_id) or {}
        if detail:
            self.store.log("done", f"Visit finished: {detail['patient']} with {detail['doctor']}",
                           detail["patient_id"], detail["doctor_id"])
        return detail

    def mark_no_show(self, appointment_id: int, reason: str = "", now: datetime | None = None) -> dict:
        self.core.mark_no_show(appointment_id, reason, now=now)
        detail = self.store.appointment_detail(appointment_id) or {}
        # A missed visit is still owed, so the invoice stays open. Only a
        # cancellation inside the notice window voids it.
        if detail:
            self.store.log("no_show", f"No-show: {detail['patient']} missed the visit with {detail['doctor']} - {detail['reason']}",
                           detail["patient_id"], detail["doctor_id"])
        return detail

    def reschedule(self, appointment_id: int, slot_time: str, now: datetime | None = None) -> dict:
        """R13: move a live visit to another free slot of the same doctor (2 hours notice)."""
        now = now or datetime.now()
        current = self.store.appointment_detail(appointment_id)
        if current is None:
            raise ValidationError("That appointment does not exist", "lookup")
        if current["status"] != "booked":
            raise ValidationError("Only a booked visit can be moved", "R13")
        if parse_slot(current["slot_time"]) - now < CANCEL_WINDOW:
            raise ValidationError("Moving a visit needs at least 2 hours notice", "R13")
        new = parse_slot(slot_time)
        if new.minute not in (0, 30):
            raise ValidationError("Pick a 30-minute slot", "R5")
        if new < now:
            raise ValidationError("That slot is already in the past", "R2")
        doctor = self.core.doctor(current["doctor_id"])
        if not doctor.works_at(new):
            raise ValidationError(f"Slot is outside {doctor.name}'s shift ({doctor.shift_start}-{doctor.shift_end})", "R2")
        day = slot_time[:10]
        if slot_time in self.db.booked_slots(doctor.id, day):
            raise ValidationError("Slot taken", "R1")
        others = [a for a in self.db.patient_day_appointments(current["patient_id"], day) if a["id"] != appointment_id]
        if others:
            raise ValidationError("You already have a visit that day", "R4")
        self.store.reschedule(appointment_id, slot_time)
        self.store.log("moved", f"{current['patient']} moved the visit from {current['slot_time']} to {slot_time}",
                       current["patient_id"], current["doctor_id"])
        return self.store.appointment_detail(appointment_id) or {}

    def join_waiting_list(self, doctor_id: int, patient_id: int, slot_time: str) -> None:
        self.core.join_waiting_list(doctor_id, patient_id, slot_time)
        patient = self.core.patient(patient_id)
        self.store.log("waitlist", f"{patient.name} joined the waiting list for {slot_time}", patient_id, doctor_id)

    def waiting_list(self) -> list[dict]:
        return self.store.waiting_rows()

    def add_patient(self, data: dict) -> dict:
        patient = self.core.add_patient(data.get("name", ""), data.get("phone", ""), data.get("birth_year") or None)
        blood = data.get("blood_type", "")
        if blood not in BLOOD_TYPES:
            raise ValidationError("Unknown blood type", "format")
        self.store.update_patient_profile(patient.id, str(data.get("gender", ""))[:12], blood,
                                          str(data.get("email", ""))[:80], str(data.get("address", ""))[:120],
                                          str(data.get("allergies", ""))[:160], str(data.get("emergency_contact", ""))[:60])
        self.store.log("patient", f"New patient registered: {patient.name}", patient.id)
        return self.patient_profile(patient.id)

    def add_doctor(self, data: dict) -> dict:
        doctor = self.core.add_doctor(data.get("name", ""), data.get("specialty", ""),
                                      data.get("shift_start", ""), data.get("shift_end", ""))
        fee = _int(data.get("fee", 300), "Fee", 0, 100000)
        years = _int(data.get("years", 5), "Years of experience", 0, 70)
        self.store.update_doctor_profile(doctor.id, fee, years, str(data.get("bio", ""))[:300],
                                         str(data.get("room", ""))[:20], str(data.get("email", ""))[:80])
        self.store.log("doctor", f"{doctor.name} joined the clinic ({doctor.specialty})", None, doctor.id)
        return self.doctor_card(doctor.id)

    def add_note(self, patient_id: int, diagnosis: str, appointment_id: int | None = None) -> dict:
        note = self.core.add_visit_note(patient_id, diagnosis, appointment_id)
        self.store.log("note", "Visit note added to a patient file", patient_id)
        return {"id": note.id}

    def add_prescription(self, patient_id: int, doctor_id: int, medication: str, dose: str, days,
                         appointment_id: int | None = None) -> dict:
        """R10: needs a medicine name; the visit must have started if it is linked to one."""
        self.core.patient(patient_id)
        self.core.doctor(doctor_id)
        medication = (medication or "").strip()
        if len(medication) < 2:
            raise ValidationError("Write the medicine name", "R10")
        number = _int(days, "Days", 1, 365)
        if appointment_id:
            appt = self.store.appointment_detail(int(appointment_id))
            if appt is None:
                raise ValidationError("That appointment does not exist", "lookup")
            if parse_slot(appt["slot_time"]) > datetime.now():
                raise ValidationError("Visit has not happened yet", "R8")
        rid = self.store.add_prescription(patient_id, doctor_id, appointment_id or None, medication,
                                          (dose or "").strip()[:60], number)
        self.store.log("rx", f"Prescription added: {medication}", patient_id, doctor_id)
        return {"id": rid}

    def add_vitals(self, patient_id: int, data: dict) -> dict:
        """R11: values must be plausible, so a typing slip does not reach the chart."""
        self.core.patient(patient_id)
        sys_ = _int(data.get("bp_sys"), "Systolic pressure", 60, 260)
        dia = _int(data.get("bp_dia"), "Diastolic pressure", 30, 160)
        if dia >= sys_:
            raise ValidationError("Diastolic pressure must be lower than systolic", "R11")
        pulse = _int(data.get("pulse"), "Pulse", 20, 240)
        temp = _float(data.get("temp_c"), "Temperature", 30, 43)
        weight = _float(data.get("weight_kg"), "Weight", 1, 400)
        vid = self.store.add_vitals(patient_id, date.today().isoformat(), sys_, dia, pulse, temp, weight)
        self.store.log("vitals", "Vital signs recorded", patient_id)
        return {"id": vid}

    def add_review(self, doctor_id: int, patient_id: int, stars, comment: str) -> dict:
        """R12: only a patient with a finished visit can review that doctor, once."""
        self.core.doctor(doctor_id)
        self.core.patient(patient_id)
        number = _int(stars, "Stars", 1, 5)
        done = [a for a in self.store.patient_appointments(patient_id)
                if a["doctor_id"] == doctor_id and a["status"] == "done"]
        if not done:
            raise ValidationError("Only patients with a finished visit can review this doctor", "R12")
        if any(r["patient_id"] == patient_id for r in self.store.reviews(doctor_id)):
            raise ValidationError("This patient already reviewed this doctor", "R12")
        rid = self.store.add_review(doctor_id, patient_id, number, (comment or "").strip()[:240])
        self.store.log("review", f"New {number}-star review", patient_id, doctor_id)
        return {"id": rid}

    def invoices(self) -> list[dict]:
        return self.store.invoices()

    def pay_invoice(self, invoice_id: int, method: str) -> dict:
        """R9: only an unpaid invoice can be paid, with a known payment method."""
        invoice = self.store.get_invoice(int(invoice_id))
        if invoice is None:
            raise ValidationError("That invoice does not exist", "lookup")
        if invoice["status"] != "unpaid":
            raise ValidationError("This invoice is already settled", "R9")
        if method not in PAY_METHODS:
            raise ValidationError("Choose cash, card or insurance", "R9")
        self.store.set_invoice(invoice["id"], "paid", method)
        self.store.log("paid", f"Invoice #{invoice['id']} paid by {method}", invoice["patient_id"])
        return self.store.get_invoice(invoice["id"]) or {}

    def schedule(self, day: str) -> dict:
        """All doctors for one day, for the timeline."""
        rows = self.store.appointments_between(day, day)
        doctors = self.store.doctors_full()
        return {"day": day, "doctors": doctors, "appointments": rows}

    def week(self, start: str) -> list[dict]:
        end = (datetime.strptime(start, "%Y-%m-%d") + timedelta(days=6)).strftime("%Y-%m-%d")
        return self.store.appointments_between(start, end)

    def appointments(self, start: str, end: str, doctor_id: int | None = None) -> list[dict]:
        return self.store.appointments_between(start, end, doctor_id)

    def month_marks(self, month: str) -> dict:
        first = datetime.strptime(month + "-01", "%Y-%m-%d")
        last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        return {r["day"]: int(r["live"] or 0) for r in self.store.counts_per_day(first.strftime("%Y-%m-%d"), last.strftime("%Y-%m-%d"))}

    def dashboard(self, now: datetime | None = None) -> dict:
        now = now or datetime.now()
        today = now.strftime("%Y-%m-%d")
        month_start = now.replace(day=1).strftime("%Y-%m-%d")
        week_start = (now - timedelta(days=now.weekday())).strftime("%Y-%m-%d")
        week_end = (now + timedelta(days=6 - now.weekday())).strftime("%Y-%m-%d")
        today_rows = self.store.appointments_between(today, today)
        invoices = self.store.invoices()
        month_inv = [i for i in invoices if i["slot_time"][:10] >= month_start and i["status"] == "paid"]
        week_counts = self.store.status_counts(week_start, week_end)
        week_total = week_counts["done"] + week_counts["booked"]
        trend = self.store.counts_per_day((now - timedelta(days=13)).strftime("%Y-%m-%d"), today)
        return {
            "today": today,
            "stats": {
                "patients": len(self.db.list_patients()),
                "appointments_today": sum(1 for r in today_rows if r["status"] not in ("cancelled", "no_show")),
                "done_month": self.store.status_counts(month_start, today)["done"],
                "revenue_month": sum(i["amount"] for i in month_inv),
                "unpaid": sum(i["amount"] for i in invoices if i["status"] == "unpaid" and i.get("appt_status") != "cancelled" and month_start <= i["slot_time"][:10] <= today),
                "waiting": len(self.store.waiting_rows()),
                "doctors": len(self.db.list_doctors()),
            },
            "completion": round(100 * week_counts["done"] / week_total) if week_total else 0,
            "week_counts": week_counts,
            "today_rows": today_rows,
            "upcoming": self.store.upcoming(now.strftime("%Y-%m-%d %H:%M"), 8),
            "activity": self.store.activity(7),
            "trend": [{"day": r["day"], "live": int(r["live"] or 0)} for r in trend],
        }

    def reports(self, days: int = 30, now: datetime | None = None) -> dict:
        now = now or datetime.now()
        days = _int(days, "Days", 7, 365)
        start = (now - timedelta(days=days - 1)).strftime("%Y-%m-%d")
        end = now.strftime("%Y-%m-%d")
        return {
            "start": start, "end": end,
            "per_day": [{"day": r["day"], "live": int(r["live"] or 0), "cancelled": int(r["cancelled"] or 0)}
                        for r in self.store.counts_per_day(start, end)],
            "status": self.store.status_counts(start, end),
            "specialties": self.store.specialty_counts(start, end),
            "doctor_load": self.store.doctor_load(start, end),
            "revenue": self.store.revenue_per_day(start, end),
        }

    def search(self, text: str) -> dict:
        if not (text or "").strip():
            return {"patients": [], "doctors": []}
        return self.store.search(text)

    def activity(self, limit: int = 30) -> list[dict]:
        return self.store.activity(_int(limit, "Limit", 1, 200))

    def export_day_csv(self, doctor_id: int, day: str) -> str:
        return self.core.export_day_csv(doctor_id, day)
