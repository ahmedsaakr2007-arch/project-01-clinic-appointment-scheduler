"""UI tier: the JSON actions the web page calls. Each one is a thin wrapper over ClinicHub."""

from __future__ import annotations

from typing import Callable

from logic.hub import ClinicHub


def _int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def build_routes(hub: ClinicHub) -> dict[str, Callable[[dict, dict], object]]:
    core = hub.core

    def export_csv(q: dict, b: dict):
        path = hub.export_day_csv(int(q["doctor_id"]), q["day"])
        rows = [dict(r) for r in hub.db.report_rows(int(q["doctor_id"]), q["day"])]
        return {"path": path, "rows": rows}

    return {
        "/api/dashboard": lambda q, b: hub.dashboard(),
        "/api/doctors": lambda q, b: hub.doctors(),
        "/api/doctor": lambda q, b: hub.doctor_card(int(q["id"]), q.get("day")),
        "/api/doctor/add": lambda q, b: hub.add_doctor(b),
        "/api/slots": lambda q, b: hub.free_slots(int(q["doctor_id"]), q["day"]),
        "/api/patients": lambda q, b: hub.patients(),
        "/api/patient": lambda q, b: hub.patient_profile(int(q["id"])),
        "/api/patient/add": lambda q, b: hub.add_patient(b),
        "/api/book": lambda q, b: hub.book(int(b.get("doctor_id") or 0), int(b.get("patient_id") or 0), b.get("slot", "")),
        "/api/cancel": lambda q, b: hub.cancel(int(b["id"]), b.get("reason", "")),
        "/api/no-show": lambda q, b: hub.mark_no_show(int(b["id"]), b.get("reason", "")),
        "/api/done": lambda q, b: hub.mark_done(int(b["id"])),
        "/api/reschedule": lambda q, b: hub.reschedule(int(b["id"]), b.get("slot", "")),
        "/api/waiting": lambda q, b: hub.waiting_list(),
        "/api/waiting/join": lambda q, b: hub.join_waiting_list(int(b["doctor_id"]), int(b["patient_id"]), b.get("slot", "")) or {"ok": True},
        "/api/schedule": lambda q, b: hub.schedule(q["day"]),
        "/api/appointments": lambda q, b: hub.appointments(q["start"], q["end"], _int(q.get("doctor_id"))),
        "/api/marks": lambda q, b: hub.month_marks(q["month"]),
        "/api/note": lambda q, b: hub.add_note(int(b["patient_id"]), b.get("diagnosis", ""), _int(b.get("appointment_id"))),
        "/api/rx": lambda q, b: hub.add_prescription(int(b["patient_id"]), int(b["doctor_id"]), b.get("medication", ""),
                                                     b.get("dose", ""), b.get("days"), _int(b.get("appointment_id"))),
        "/api/vitals": lambda q, b: hub.add_vitals(int(b["patient_id"]), b),
        "/api/review": lambda q, b: hub.add_review(int(b["doctor_id"]), int(b["patient_id"]), b.get("stars"), b.get("comment", "")),
        "/api/invoices": lambda q, b: hub.invoices(),
        "/api/pay": lambda q, b: hub.pay_invoice(int(b["id"]), b.get("method", "")),
        "/api/reports": lambda q, b: hub.reports(_int(q.get("days"), 30) or 30),
        "/api/search": lambda q, b: hub.search(q.get("q", "")),
        "/api/activity": lambda q, b: hub.activity(_int(q.get("limit"), 30) or 30),
        "/api/export": export_csv,
        "/api/free-slots-plain": lambda q, b: core.free_slots(int(q["doctor_id"]), q["day"]),
    }
