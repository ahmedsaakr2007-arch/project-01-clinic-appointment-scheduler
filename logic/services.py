"""Logic tier: business rules and use cases (R1-R8).

AppointmentService is the only class the UI tier talks to. Every rule is
enforced here, before anything is written to the database, and every rule
failure raises ValidationError with the exact message shown to the user.
"""

from __future__ import annotations

import csv
import os
import sys
from datetime import datetime, timedelta

from data.database import Database

from .exceptions import ValidationError
from .models import Appointment, Doctor, Patient, VisitNote, parse_slot

MAX_PER_DAY = 16
CANCEL_WINDOW = timedelta(hours=2)
SLOT_MINUTES = 30


class AppointmentService:
    def __init__(self, db: Database):
        self.db = db

    def add_doctor(self, name: str, specialty: str, shift_start: str, shift_end: str) -> Doctor:
        doctor = Doctor(0, (name or "").strip(), (specialty or "").strip(),
                        (shift_start or "").strip(), (shift_end or "").strip())
        doctor.validate()
        doctor.id = self.db.add_doctor(doctor.name, doctor.specialty,
                                       doctor.shift_start, doctor.shift_end)
        return doctor

    def doctors(self) -> list[Doctor]:
        return [Doctor.from_row(r) for r in self.db.list_doctors()]

    def doctor(self, doctor_id: int) -> Doctor:
        row = self.db.get_doctor(doctor_id)
        if row is None:
            raise ValidationError("That doctor does not exist", "lookup")
        return Doctor.from_row(row)

    def add_patient(self, name: str, phone: str, birth_year: int | None = None) -> Patient:
        patient = Patient(0, (name or "").strip(), (phone or "").strip(), birth_year)
        patient.validate()
        if self.db.patient_by_phone(patient.phone) is not None:
            raise ValidationError("Phone already registered", "R7")
        patient.id = self.db.add_patient(patient.name, patient.phone, patient.birth_year)
        return patient

    def find_patient(self, text: str) -> list[Patient]:
        return [Patient.from_row(r) for r in self.db.find_patient(text or "")]

    def patient(self, patient_id: int) -> Patient:
        row = self.db.get_patient(patient_id)
        if row is None:
            raise ValidationError("That patient does not exist", "lookup")
        return Patient.from_row(row)

    def patients(self) -> list[Patient]:
        return [Patient.from_row(r) for r in self.db.list_patients()]

    def patient_history(self, patient_id: int) -> list[dict]:
        return [dict(r) for r in self.db.patient_history(patient_id)]

    def free_slots(self, doctor_id: int, day: str) -> list[str]:
        """All 30-minute slots inside the shift that are still free on that day."""
        doctor = self.doctor(doctor_id)
        parse_slot(f"{day} 00:00")
        taken = set(self.db.booked_slots(doctor_id, day))
        start, end = doctor.shift_range()
        cursor = datetime.strptime(f"{day} {start[0]:02d}:{start[1]:02d}", "%Y-%m-%d %H:%M")
        limit = datetime.strptime(f"{day} {end[0]:02d}:{end[1]:02d}", "%Y-%m-%d %H:%M")
        slots: list[str] = []
        while cursor + timedelta(minutes=SLOT_MINUTES) <= limit:
            label = cursor.strftime("%H:%M")
            if f"{day} {label}" not in taken:
                slots.append(label)
            cursor += timedelta(minutes=SLOT_MINUTES)
        return slots

    def book(self, doctor_id: int, patient_id: int, slot_time: str,
             now: datetime | None = None) -> Appointment:
        """Book a visit. Enforces R1, R2, R4, R5, R6, R7 (phone) and past slots."""
        now = now or datetime.now()
        appointment = Appointment(0, doctor_id, patient_id, (slot_time or "").strip())
        appointment.validate()

        doctor = self.doctor(doctor_id)
        patient = self.patient(patient_id)
        patient.validate()
        slot = appointment.slot_datetime

        if slot < now:
            raise ValidationError("That slot is already in the past", "R2")
        if not doctor.works_at(slot):
            raise ValidationError(
                f"Slot is outside {doctor.name}'s shift "
                f"({doctor.shift_start}-{doctor.shift_end})", "R2")
        if self.db.patient_day_appointments(patient_id, appointment.day):
            raise ValidationError("You already have a visit that day", "R4")
        if self.db.count_day(doctor_id, appointment.day) >= MAX_PER_DAY:
            raise ValidationError("Doctor is fully booked", "R6")
        if f"{appointment.day} {slot.strftime('%H:%M')}" in self.db.booked_slots(
                doctor_id, appointment.day):
            raise ValidationError("Slot taken", "R1")

        try:
            appointment.id = self.db.add_appointment(
                doctor_id, patient_id, appointment.slot_time, "booked")
        except Exception as exc:
            if "UNIQUE" in str(exc):
                raise ValidationError("Slot taken", "R1") from None
            raise
        return appointment

    def cancel(self, appointment_id: int, reason: str = "",
               now: datetime | None = None) -> Appointment | None:
        """Cancel a visit at least 2 hours before it starts (R3).

        The optional reason is stored on the appointment so the desk can see why.
        Bonus: if somebody is on the waiting list for that slot, the first
        waiter is booked into it automatically and returned.
        """
        now = now or datetime.now()
        row = self.db.get_appointment(appointment_id)
        if row is None:
            raise ValidationError("That appointment does not exist", "lookup")
        appointment = Appointment.from_row(row)
        if appointment.status == "cancelled":
            raise ValidationError("This visit is already cancelled", "R3")
        if appointment.status == "no_show":
            raise ValidationError("This visit was recorded as a no-show", "R3")
        if appointment.status == "done":
            raise ValidationError("A finished visit cannot be cancelled", "R3")
        if appointment.slot_datetime - now < CANCEL_WINDOW:
            raise ValidationError("Cancelling needs at least 2 hours notice", "R3")

        self.db.set_appointment_status(appointment_id, "cancelled", (reason or "").strip())

        waiter = self.db.first_waiter(appointment.doctor_id, appointment.slot_time)
        if waiter is None:
            return None
        new_id = self.db.add_appointment(appointment.doctor_id, waiter["patient_id"],
                                         appointment.slot_time, "booked")
        self.db.remove_waiter(waiter["id"])
        return Appointment.from_row(self.db.get_appointment(new_id))

    def mark_done(self, appointment_id: int, now: datetime | None = None) -> Appointment:
        now = now or datetime.now()
        row = self.db.get_appointment(appointment_id)
        if row is None:
            raise ValidationError("That appointment does not exist", "lookup")
        appointment = Appointment.from_row(row)
        if appointment.status != "booked":
            raise ValidationError("Only a booked visit can be marked done", "R3")
        if appointment.slot_datetime > now:
            raise ValidationError("Visit has not happened yet", "R8")
        self.db.set_appointment_status(appointment_id, "done")
        appointment.status = "done"
        return appointment

    def mark_no_show(self, appointment_id: int, reason: str,
                     now: datetime | None = None) -> Appointment:
        """R9: a missed visit is recorded after its slot, with the reason why."""
        now = now or datetime.now()
        row = self.db.get_appointment(appointment_id)
        if row is None:
            raise ValidationError("That appointment does not exist", "lookup")
        appointment = Appointment.from_row(row)
        if appointment.status == "no_show":
            raise ValidationError("This visit is already recorded as a no-show", "R9")
        if appointment.status != "booked":
            raise ValidationError("Only a booked visit can be marked as a no-show", "R9")
        if appointment.slot_datetime > now:
            raise ValidationError("A visit can only be marked as a no-show after its slot", "R9")
        text = (reason or "").strip()
        if len(text) < 3:
            raise ValidationError("Write a short reason for the no-show", "R9")
        self.db.set_appointment_status(appointment_id, "no_show", text)
        appointment.status = "no_show"
        return appointment

    def join_waiting_list(self, doctor_id: int, patient_id: int, slot_time: str) -> None:
        slot = parse_slot(slot_time)
        self.doctor(doctor_id)
        self.patient(patient_id)
        if slot.minute not in (0, 30):
            raise ValidationError("Pick a 30-minute slot", "R5")
        self.db.add_to_waiting_list(doctor_id, patient_id, slot_time)

    def add_visit_note(self, patient_id: int, diagnosis: str,
                       appointment_id: int | None = None,
                       now: datetime | None = None) -> VisitNote:
        """R8: a note can only be recorded after the visit time."""
        now = now or datetime.now()
        self.patient(patient_id)
        note = VisitNote(0, patient_id, appointment_id, now.strftime("%Y-%m-%d"),
                         (diagnosis or "").strip())
        note.validate()
        if appointment_id is not None:
            row = self.db.get_appointment(appointment_id)
            if row is None:
                raise ValidationError("That appointment does not exist", "lookup")
            if Appointment.from_row(row).slot_datetime > now:
                raise ValidationError("Visit has not happened yet", "R8")
        note.id = self.db.add_visit_note(patient_id, appointment_id, note.date, note.diagnosis)
        return note

    def day_schedule(self, doctor_id: int, day: str) -> list[dict]:
        return [dict(r) for r in self.db.appointments_by_day(doctor_id, day)]

    def day_counts(self, doctor_id: int, day: str) -> dict:
        booked = self.db.count_day(doctor_id, day, ("booked",))
        done = self.db.count_day(doctor_id, day, ("done",))
        cancelled = self.db.count_day(doctor_id, day, ("cancelled",))
        no_show = self.db.count_day(doctor_id, day, ("no_show",))
        return {"booked": booked, "done": done, "cancelled": cancelled, "no_show": no_show,
                "free": len(self.free_slots(doctor_id, day))}

    def export_day_csv(self, doctor_id: int, day: str,
                       folder: str | None = None) -> str:
        """Reporting requirement: one report exported to CSV."""
        doctor = self.doctor(doctor_id)
        rows = self.db.report_rows(doctor_id, day)
        if folder is None:
            if getattr(sys, "frozen", False):
                base = os.path.dirname(sys.executable)
            else:
                base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
            folder = os.path.join(base, "reports")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, f"schedule_{doctor.name.replace(' ', '_')}_{day}.csv")
        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["slot_time", "patient", "phone", "doctor", "status"])
            for row in rows:
                writer.writerow([row["slot_time"], row["patient"], row["phone"],
                                 row["doctor"], row["status"]])
        return path
