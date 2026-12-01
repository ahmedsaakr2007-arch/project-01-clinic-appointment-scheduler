"""Logic tier: OOP models with validation (W5, W6).

Doctor, Patient and Appointment are plain objects that know how to validate
themselves. They never touch SQL; the service layer does that.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime

from .exceptions import ValidationError

TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
PHONE_RE = re.compile(r"^\d{11}$")
SLOT_FORMAT = "%Y-%m-%d %H:%M"

STATUSES = ("booked", "done", "cancelled")


def parse_time(value: str) -> tuple[int, int]:
    """'09:30' -> (9, 30). Raises ValidationError on a malformed time."""
    if not isinstance(value, str) or not TIME_RE.match(value.strip()):
        raise ValidationError("Time must look like HH:MM, for example 09:30", "format")
    hour, minute = value.strip().split(":")
    return int(hour), int(minute)


def parse_slot(value: str) -> datetime:
    """'2026-11-20 09:30' -> datetime. Raises ValidationError when malformed."""
    if not isinstance(value, str):
        raise ValidationError("Pick a date and a 30-minute slot", "format")
    try:
        return datetime.strptime(value.strip(), SLOT_FORMAT)
    except ValueError:
        raise ValidationError("Pick a date and a 30-minute slot", "format") from None


@dataclass
class Doctor:
    id: int
    name: str
    specialty: str
    shift_start: str
    shift_end: str

    def validate(self) -> None:
        if not self.name or len(self.name.strip()) < 2:
            raise ValidationError("Doctor name is required", "format")
        if not self.specialty or len(self.specialty.strip()) < 2:
            raise ValidationError("Specialty is required", "format")
        start = parse_time(self.shift_start)
        end = parse_time(self.shift_end)
        if start >= end:
            raise ValidationError("Shift start must be before shift end", "format")

    def shift_range(self) -> tuple[tuple[int, int], tuple[int, int]]:
        return parse_time(self.shift_start), parse_time(self.shift_end)

    def works_at(self, slot: datetime) -> bool:
        """R2: the slot must fall inside the doctor shift."""
        start, end = self.shift_range()
        minutes = slot.hour * 60 + slot.minute
        return start[0] * 60 + start[1] <= minutes <= end[0] * 60 + end[1] - 30

    @classmethod
    def from_row(cls, row) -> "Doctor":
        return cls(row["id"], row["name"], row["specialty"],
                   row["shift_start"], row["shift_end"])


@dataclass
class Patient:
    id: int
    name: str
    phone: str
    birth_year: int | None = None

    def validate(self) -> None:
        if not self.name or len(self.name.strip()) < 2:
            raise ValidationError("Patient name is required", "format")
        # R7: 11 digits
        if not PHONE_RE.match((self.phone or "").strip()):
            raise ValidationError("Phone number must be 11 digits", "R7")
        if self.birth_year is not None:
            current = date.today().year
            if not (1900 <= int(self.birth_year) <= current):
                raise ValidationError("Birth year looks wrong", "format")

    @classmethod
    def from_row(cls, row) -> "Patient":
        return cls(row["id"], row["name"], row["phone"], row["birth_year"])


@dataclass
class Appointment:
    id: int
    doctor_id: int
    patient_id: int
    slot_time: str
    status: str = "booked"

    def validate(self) -> None:
        slot = parse_slot(self.slot_time)
        # R5: 30-minute appointments that start on :00 or :30
        if slot.minute not in (0, 30):
            raise ValidationError("Pick a 30-minute slot", "R5")
        if self.status not in STATUSES:
            raise ValidationError("Unknown appointment status", "format")

    @property
    def slot_datetime(self) -> datetime:
        return parse_slot(self.slot_time)

    @property
    def day(self) -> str:
        return self.slot_time[:10]

    @classmethod
    def from_row(cls, row) -> "Appointment":
        return cls(row["id"], row["doctor_id"], row["patient_id"],
                   row["slot_time"], row["status"])


@dataclass
class VisitNote:
    id: int
    patient_id: int
    appointment_id: int | None
    date: str
    diagnosis: str

    def validate(self) -> None:
        if not self.diagnosis or not self.diagnosis.strip():
            raise ValidationError("Write a short diagnosis before saving", "format")
