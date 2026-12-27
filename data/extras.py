"""Data tier, part 2: SQL for the dashboard edition (billing, prescriptions, vitals,
reviews, activity feed and the report queries). Same rule as database.py: all SQL lives
in the data tier, the logic tier only calls these methods.
"""

from __future__ import annotations

import sqlite3

from .database import Database


class ExtraStore:
    def __init__(self, db: Database):
        self.db = db

    @property
    def conn(self) -> sqlite3.Connection:
        return self.db.connect()

    def _vis(self) -> str:
        """The visitor making this request; '' when nobody is signed in."""
        try:
            import tenancy
        except Exception:
            return ""
        return tenancy.current()

    def _all(self, sql: str, args: tuple = ()) -> list[dict]:
        return [dict(r) for r in self.conn.execute(sql, args).fetchall()]

    def _one(self, sql: str, args: tuple = ()) -> dict | None:
        row = self.conn.execute(sql, args).fetchone()
        return dict(row) if row else None

    def update_doctor_profile(self, doctor_id: int, fee: int, years: int, bio: str,
                              room: str, email: str) -> None:
        self.conn.execute("UPDATE doctors SET fee=?, years=?, bio=?, room=?, email=? WHERE id=?",
                          (fee, years, bio, room, email, doctor_id))
        self.conn.commit()

    def update_patient_profile(self, patient_id: int, gender: str, blood_type: str, email: str,
                               address: str, allergies: str, emergency_contact: str) -> None:
        self.conn.execute(
            "UPDATE patients SET gender=?, blood_type=?, email=?, address=?, allergies=?, "
            "emergency_contact=? WHERE id=? AND (owner = '' OR owner = ?)",
            (gender, blood_type, email, address, allergies, emergency_contact, patient_id, self._vis()))
        self.conn.commit()

    def doctors_full(self) -> list[dict]:
        return self._all(
            "SELECT d.*, COALESCE((SELECT ROUND(AVG(stars),1) FROM reviews r WHERE r.doctor_id=d.id), 0) AS rating, "
            "(SELECT COUNT(*) FROM reviews r WHERE r.doctor_id=d.id) AS review_count, "
            "(SELECT COUNT(*) FROM appointments a WHERE a.doctor_id=d.id AND a.status='done') AS visits_done "
            "FROM doctors d ORDER BY d.name")

    def patients_full(self) -> list[dict]:
        return self._all(
            "SELECT p.*, (SELECT COUNT(*) FROM appointments a WHERE a.patient_id=p.id AND a.status IN ('booked','done')) AS visits, "
            "(SELECT MAX(slot_time) FROM appointments a WHERE a.patient_id=p.id AND a.status='done') AS last_visit, "
            "(SELECT MIN(slot_time) FROM appointments a WHERE a.patient_id=p.id AND a.status='booked' AND a.slot_time >= ?) AS next_visit "
            "FROM patients p WHERE (p.owner = '' OR p.owner = ?) ORDER BY p.name",
            (self._now(), self._vis()))

    @staticmethod
    def _now() -> str:
        from datetime import datetime
        return datetime.now().strftime("%Y-%m-%d %H:%M")

    APPT = ("SELECT a.id, a.slot_time, a.status, a.reason, a.doctor_id, a.patient_id, d.name AS doctor, d.specialty, "
            "p.name AS patient, p.phone, COALESCE(i.status,'') AS invoice_status, COALESCE(i.amount,0) AS amount "
            "FROM appointments a JOIN doctors d ON d.id=a.doctor_id JOIN patients p ON p.id=a.patient_id "
            "LEFT JOIN invoices i ON i.appointment_id=a.id ")

    def _appt_scope(self, sql: str, args: tuple) -> tuple[str, tuple]:
        return sql + "AND (a.owner = '' OR a.owner = ?) ", args + (self._vis(),)

    def appointments_between(self, start_day: str, end_day: str, doctor_id: int | None = None) -> list[dict]:
        sql = self.APPT + "WHERE substr(a.slot_time,1,10) BETWEEN ? AND ? "
        args: tuple = (start_day, end_day)
        if doctor_id:
            sql += "AND a.doctor_id=? "
            args += (doctor_id,)
        sql, args = self._appt_scope(sql, args)
        return self._all(sql + "ORDER BY a.slot_time", args)

    def appointment_detail(self, appointment_id: int) -> dict | None:
        sql, args = self._appt_scope(self.APPT + "WHERE a.id=? ", (appointment_id,))
        return self._one(sql, args)

    def upcoming(self, now: str, limit: int) -> list[dict]:
        sql, args = self._appt_scope(self.APPT + "WHERE a.status='booked' AND a.slot_time >= ? ", (now,))
        return self._all(sql + "ORDER BY a.slot_time LIMIT ?", args + (limit,))

    def patient_appointments(self, patient_id: int) -> list[dict]:
        sql, args = self._appt_scope(self.APPT + "WHERE a.patient_id=? ", (patient_id,))
        return self._all(sql + "ORDER BY a.slot_time DESC", args)

    def counts_per_day(self, start_day: str, end_day: str) -> list[dict]:
        return self._all(
            "SELECT substr(slot_time,1,10) AS day, "
            "SUM(status IN ('booked','done')) AS live, SUM(status='cancelled') AS cancelled, SUM(status='done') AS done "
            "FROM appointments WHERE substr(slot_time,1,10) BETWEEN ? AND ? "
            "AND (owner = '' OR owner = ?) GROUP BY 1 ORDER BY 1", (start_day, end_day, self._vis()))

    def status_counts(self, start_day: str, end_day: str) -> dict:
        rows = self._all("SELECT status, COUNT(*) AS n FROM appointments "
                         "WHERE substr(slot_time,1,10) BETWEEN ? AND ? AND (owner = '' OR owner = ?) "
                         "GROUP BY status", (start_day, end_day, self._vis()))
        out = {"booked": 0, "done": 0, "cancelled": 0, "no_show": 0}
        for r in rows:
            out[r["status"]] = r["n"]
        return out

    def specialty_counts(self, start_day: str, end_day: str) -> list[dict]:
        return self._all(
            "SELECT d.specialty AS label, COUNT(*) AS value FROM appointments a JOIN doctors d ON d.id=a.doctor_id "
            "WHERE a.status IN ('booked','done') AND substr(a.slot_time,1,10) BETWEEN ? AND ? "
            "AND (a.owner = '' OR a.owner = ?) "
            "GROUP BY d.specialty ORDER BY value DESC", (start_day, end_day, self._vis()))

    def doctor_load(self, start_day: str, end_day: str) -> list[dict]:
        return self._all(
            "SELECT d.id, d.name, d.specialty, COUNT(a.id) AS value FROM doctors d "
            "LEFT JOIN appointments a ON a.doctor_id=d.id AND a.status IN ('booked','done') "
            "AND substr(a.slot_time,1,10) BETWEEN ? AND ? AND (a.owner = '' OR a.owner = ?) "
            "GROUP BY d.id ORDER BY value DESC", (start_day, end_day, self._vis()))

    def reschedule(self, appointment_id: int, slot_time: str) -> None:
        self.conn.execute("UPDATE appointments SET slot_time=? WHERE id=? AND (owner = '' OR owner = ?)",
                          (slot_time, appointment_id, self._vis()))
        self.conn.commit()

    def waiting_rows(self) -> list[dict]:
        return self._all(
            "SELECT w.id, w.slot_time, w.created_at, d.name AS doctor, d.specialty, p.name AS patient, p.phone, "
            "w.doctor_id, w.patient_id FROM waiting_list w JOIN doctors d ON d.id=w.doctor_id "
            "JOIN patients p ON p.id=w.patient_id WHERE (p.owner = '' OR p.owner = ?) "
            "ORDER BY w.slot_time, w.id", (self._vis(),))

    def add_invoice(self, appointment_id: int, patient_id: int, amount: int) -> int:
        cur = self.conn.execute("INSERT OR IGNORE INTO invoices (appointment_id, patient_id, amount) VALUES (?,?,?)",
                                (appointment_id, patient_id, amount))
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def invoice_for(self, appointment_id: int) -> dict | None:
        return self._one("SELECT * FROM invoices WHERE appointment_id=?", (appointment_id,))

    def set_invoice(self, invoice_id: int, status: str, method: str = "") -> None:
        self.conn.execute("UPDATE invoices SET status=?, method=?, paid_at=CASE WHEN ?='paid' THEN datetime('now','localtime') END WHERE id=?",
                          (status, method, status, invoice_id))
        self.conn.commit()

    def get_invoice(self, invoice_id: int) -> dict | None:
        return self._one("SELECT * FROM invoices WHERE id=?", (invoice_id,))

    def invoices(self) -> list[dict]:
        return self._all(
            "SELECT i.id, i.appointment_id, i.amount, i.status, i.method, i.created_at, i.paid_at, a.slot_time, a.status AS appt_status, "
            "p.name AS patient, d.name AS doctor FROM invoices i JOIN appointments a ON a.id=i.appointment_id "
            "JOIN patients p ON p.id=i.patient_id JOIN doctors d ON d.id=a.doctor_id "
            "WHERE (p.owner = '' OR p.owner = ?) ORDER BY a.slot_time DESC", (self._vis(),))

    def revenue_per_day(self, start_day: str, end_day: str) -> list[dict]:
        return self._all(
            "SELECT substr(a.slot_time,1,10) AS day, SUM(CASE WHEN i.status='paid' THEN i.amount ELSE 0 END) AS paid, "
            "SUM(CASE WHEN i.status='unpaid' THEN i.amount ELSE 0 END) AS unpaid FROM invoices i "
            "JOIN appointments a ON a.id=i.appointment_id WHERE a.status!='cancelled' "
            "AND substr(a.slot_time,1,10) BETWEEN ? AND ? AND (a.owner = '' OR a.owner = ?) "
            "GROUP BY 1 ORDER BY 1", (start_day, end_day, self._vis()))

    def add_prescription(self, patient_id: int, doctor_id: int, appointment_id: int | None,
                         medication: str, dose: str, days: int) -> int:
        cur = self.conn.execute(
            "INSERT INTO prescriptions (patient_id, doctor_id, appointment_id, medication, dose, days) VALUES (?,?,?,?,?,?)",
            (patient_id, doctor_id, appointment_id, medication, dose, days))
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def prescriptions(self, patient_id: int) -> list[dict]:
        return self._all("SELECT r.*, d.name AS doctor FROM prescriptions r JOIN doctors d ON d.id=r.doctor_id "
                         "WHERE r.patient_id=? ORDER BY r.created_at DESC, r.id DESC", (patient_id,))

    def add_vitals(self, patient_id: int, day: str, sys_: int, dia: int, pulse: int, temp: float, weight: float) -> int:
        cur = self.conn.execute(
            "INSERT INTO vitals (patient_id, day, bp_sys, bp_dia, pulse, temp_c, weight_kg) VALUES (?,?,?,?,?,?,?)",
            (patient_id, day, sys_, dia, pulse, temp, weight))
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def vitals(self, patient_id: int) -> list[dict]:
        return self._all("SELECT * FROM vitals WHERE patient_id=? ORDER BY day, id", (patient_id,))

    def add_review(self, doctor_id: int, patient_id: int, stars: int, comment: str) -> int:
        cur = self.conn.execute("INSERT INTO reviews (doctor_id, patient_id, stars, comment) VALUES (?,?,?,?)",
                                (doctor_id, patient_id, stars, comment))
        self.conn.commit()
        return int(cur.lastrowid or 0)

    def reviews(self, doctor_id: int) -> list[dict]:
        return self._all("SELECT r.*, p.name AS patient FROM reviews r JOIN patients p ON p.id=r.patient_id "
                         "WHERE r.doctor_id=? AND (p.owner = '' OR p.owner = ?) "
                         "ORDER BY r.created_at DESC, r.id DESC", (doctor_id, self._vis()))

    def log(self, kind: str, text: str, patient_id: int | None = None, doctor_id: int | None = None,
            ts: str | None = None) -> None:
        if ts:
            self.conn.execute("INSERT INTO activity (ts, kind, text, patient_id, doctor_id) VALUES (?,?,?,?,?)",
                              (ts, kind, text, patient_id, doctor_id))
        else:
            self.conn.execute("INSERT INTO activity (kind, text, patient_id, doctor_id) VALUES (?,?,?,?)",
                              (kind, text, patient_id, doctor_id))
        self.conn.commit()

    def activity(self, limit: int) -> list[dict]:
        return self._all(
            "SELECT a.* FROM activity a LEFT JOIN patients p ON p.id = a.patient_id "
            "WHERE a.patient_id IS NULL OR (p.owner = '' OR p.owner = ?) "
            "ORDER BY a.ts DESC, a.id DESC LIMIT ?", (self._vis(), limit))

    def search(self, text: str) -> dict:
        like = f"%{text.strip()}%"
        return {
            "patients": self._all("SELECT id, name, phone FROM patients WHERE (name LIKE ? OR phone LIKE ?) "
                                  "AND (owner = '' OR owner = ?) ORDER BY name LIMIT 6", (like, like, self._vis())),
            "doctors": self._all("SELECT id, name, specialty FROM doctors WHERE name LIKE ? OR specialty LIKE ? ORDER BY name LIMIT 6", (like, like)),
        }
