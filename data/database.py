"""Data tier: every SQL statement of MediSlot lives here.

The logic tier and the UI tier never build SQL themselves; they call this class.
"""

from __future__ import annotations

import os
import sqlite3
import sys

try:  # the hosted demo talks to Turso; the desktop build never has it
    import store  # type: ignore
except Exception:  # pragma: no cover - frozen build without store.py
    store = None

def remote_database() -> bool:
    """True when the app is talking to the shared Turso database, not a local file.

    Set TURSO_DATABASE_URL and TURSO_AUTH_TOKEN and every query goes over HTTPS to
    one database that all serverless instances share. Unset, nothing changes: a
    local SQLite file, the same code path the desktop build has always used.
    """
    return store is not None and store.enabled()

if getattr(sys, "frozen", False):
    _RESOURCE_DIR = getattr(sys, "_MEIPASS")
    _RUN_DIR = os.path.dirname(sys.executable)
else:
    _RESOURCE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _RUN_DIR = _RESOURCE_DIR

SCHEMA_PATH = os.path.join(_RESOURCE_DIR, "data", "schema.sql")
DEFAULT_DB = os.environ.get("APP_DB") or os.path.join(_RUN_DIR, "clinic.db")


class Database:
    """Thin, explicit CRUD layer over the SQLite file."""

    def __init__(self, path: str | None = None):
        self.path = path or DEFAULT_DB
        self._conn: sqlite3.Connection | None = None

    def _vis(self) -> str:
        """The visitor making this request; '' when nobody is signed in."""
        try:
            import tenancy
        except Exception:
            return ""
        return tenancy.current()

    def connect(self) -> sqlite3.Connection:
        if self._conn is None:
            if store is not None and store.enabled():
                # Hosted demo: one Turso database, reached over HTTPS with a
                # server-side token. Same SQL, same call sites.
                self._conn = store.connect()  # type: ignore[assignment]
            else:
                self._conn = sqlite3.connect(self.path, check_same_thread=False)
                self._conn.row_factory = sqlite3.Row
                self._conn.execute("PRAGMA foreign_keys = ON")
            self._upgrade()
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def init_schema(self) -> None:
        if remote_database():
            # The schema file starts with DROP TABLE. On the shared database that
            # would wipe every visitor's record, so it is never run against one.
            raise RuntimeError(
                "Refusing to rebuild the schema of the shared database; "
                "load a local file with tools/turso_load.py instead")
        with open(SCHEMA_PATH, encoding="utf-8") as fh:
            self.connect().executescript(fh.read())
        self.connect().commit()

    def reset(self) -> None:
        """Drop and recreate every table (used by the seed script and tests)."""
        self.init_schema()

    def _upgrade(self) -> None:
        """Bring a database file made by an older build up to the current schema.

        Two things changed for the no-show work: the appointments table gained a
        reason column, and its status CHECK gained 'no_show'. A missing column is
        added in place. A missing CHECK cannot be altered in place, and that needs
        the table rebuilt with its rows copied, which is a migration someone runs
        on purpose: this method refuses to do it to the shared database rather
        than rebuild a visitor's table the first time the app connects.
        """
        conn = self.connect()
        row = conn.execute(
            "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'appointments'"
        ).fetchone()
        if row is None:
            return
        sql = row["sql"] or ""
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(appointments)")}
        if "reason" in cols and "no_show" in sql:
            return
        if "reason" not in cols:
            conn.execute("ALTER TABLE appointments ADD COLUMN reason TEXT NOT NULL DEFAULT ''")
        if "no_show" not in sql:
            if remote_database():
                raise RuntimeError(
                    "Refusing to rebuild the appointments table of the shared "
                    "database; run the rebuild as a deliberate migration instead")
            conn.executescript(
                """
                PRAGMA foreign_keys = OFF;
                CREATE TABLE appointments_new (
                    id         INTEGER PRIMARY KEY AUTOINCREMENT,
                    doctor_id  INTEGER NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
                    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
                    slot_time  TEXT    NOT NULL,
                    status     TEXT    NOT NULL DEFAULT 'booked'
                               CHECK (status IN ('booked', 'done', 'cancelled', 'no_show')),
                    reason     TEXT    NOT NULL DEFAULT '',
                    created_at TEXT    NOT NULL DEFAULT (datetime('now'))
                );
                INSERT INTO appointments_new (id, doctor_id, patient_id, slot_time, status, reason, created_at)
                    SELECT id, doctor_id, patient_id, slot_time, status, reason, created_at FROM appointments;
                DROP TABLE appointments;
                ALTER TABLE appointments_new RENAME TO appointments;
                CREATE UNIQUE INDEX IF NOT EXISTS ux_appointment_slot
                    ON appointments (doctor_id, slot_time) WHERE status IN ('booked', 'done');
                CREATE INDEX IF NOT EXISTS idx_appt_day ON appointments (doctor_id, substr(slot_time, 1, 10));
                CREATE INDEX IF NOT EXISTS idx_appt_patient ON appointments (patient_id, slot_time);
                PRAGMA foreign_keys = ON;
                """
            )
        conn.commit()

    def add_doctor(self, name: str, specialty: str, shift_start: str, shift_end: str) -> int:
        cur = self.connect().execute(
            "INSERT INTO doctors (name, specialty, shift_start, shift_end) VALUES (?,?,?,?)",
            (name, specialty, shift_start, shift_end),
        )
        self.connect().commit()
        return int(cur.lastrowid or 0)

    def get_doctor(self, doctor_id: int) -> sqlite3.Row | None:
        return self.connect().execute(
            "SELECT * FROM doctors WHERE id = ?", (doctor_id,)
        ).fetchone()

    def list_doctors(self) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT * FROM doctors ORDER BY name"
        ).fetchall()

    def update_doctor_shift(self, doctor_id: int, shift_start: str, shift_end: str) -> None:
        self.connect().execute(
            "UPDATE doctors SET shift_start = ?, shift_end = ? WHERE id = ?",
            (shift_start, shift_end, doctor_id),
        )
        self.connect().commit()

    def add_patient(self, name: str, phone: str, birth_year: int | None) -> int:
        cur = self.connect().execute(
            "INSERT INTO patients (name, phone, birth_year, owner) VALUES (?,?,?,?)",
            (name, phone, birth_year, self._vis()),
        )
        self.connect().commit()
        return int(cur.lastrowid or 0)

    def get_patient(self, patient_id: int) -> sqlite3.Row | None:
        return self.connect().execute(
            "SELECT * FROM patients WHERE id = ? AND (owner = '' OR owner = ?)",
            (patient_id, self._vis()),
        ).fetchone()

    def find_patient(self, text: str) -> list[sqlite3.Row]:
        """Search by name fragment or phone (the Patients tab search box)."""
        like = f"%{text.strip()}%"
        return self.connect().execute(
            "SELECT * FROM patients WHERE (name LIKE ? OR phone LIKE ?) "
            "AND (owner = '' OR owner = ?) ORDER BY name",
            (like, like, self._vis()),
        ).fetchall()

    def patient_by_phone(self, phone: str) -> sqlite3.Row | None:
        return self.connect().execute(
            "SELECT * FROM patients WHERE phone = ? AND owner = ?",
            (phone, self._vis()),
        ).fetchone()

    def list_patients(self) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT * FROM patients WHERE owner = '' OR owner = ? ORDER BY name", (self._vis(),)
        ).fetchall()

    def delete_patient(self, patient_id: int) -> None:
        self.connect().execute(
            "DELETE FROM patients WHERE id = ? AND (owner = '' OR owner = ?)",
            (patient_id, self._vis()),
        )
        self.connect().commit()

    def add_appointment(self, doctor_id: int, patient_id: int, slot_time: str,
                        status: str = "booked") -> int:
        cur = self.connect().execute(
            "INSERT INTO appointments (doctor_id, patient_id, slot_time, status, owner) "
            "VALUES (?,?,?,?,?)",
            (doctor_id, patient_id, slot_time, status, self._vis()),
        )
        self.connect().commit()
        return int(cur.lastrowid or 0)

    def get_appointment(self, appointment_id: int) -> sqlite3.Row | None:
        return self.connect().execute(
            "SELECT * FROM appointments WHERE id = ? AND (owner = '' OR owner = ?)",
            (appointment_id, self._vis()),
        ).fetchone()

    def set_appointment_status(self, appointment_id: int, status: str,
                              reason: str | None = None) -> None:
        if reason is None:
            self.connect().execute(
                "UPDATE appointments SET status = ? WHERE id = ? AND (owner = '' OR owner = ?)",
                (status, appointment_id, self._vis()),
            )
        else:
            self.connect().execute(
                "UPDATE appointments SET status = ?, reason = ? WHERE id = ? "
                "AND (owner = '' OR owner = ?)",
                (status, reason, appointment_id, self._vis()),
            )
        self.connect().commit()

    def delete_appointment(self, appointment_id: int) -> None:
        self.connect().execute(
            "DELETE FROM appointments WHERE id = ? AND (owner = '' OR owner = ?)",
            (appointment_id, self._vis()),
        )
        self.connect().commit()

    def appointments_by_day(self, doctor_id: int, day: str) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT a.id, a.slot_time, a.status, p.name AS patient_name, p.id AS patient_id "
            "FROM appointments a JOIN patients p ON p.id = a.patient_id "
            "WHERE a.doctor_id = ? AND substr(a.slot_time, 1, 10) = ? "
            "AND (a.owner = '' OR a.owner = ?) "
            "ORDER BY a.slot_time",
            (doctor_id, day, self._vis()),
        ).fetchall()

    def booked_slots(self, doctor_id: int, day: str) -> list[str]:
        rows = self.connect().execute(
            "SELECT slot_time FROM appointments "
            "WHERE doctor_id = ? AND substr(slot_time, 1, 10) = ? "
            "AND status IN ('booked', 'done')",
            (doctor_id, day),
        ).fetchall()
        return [r["slot_time"] for r in rows]

    def count_day(self, doctor_id: int, day: str, statuses: tuple[str, ...] = ("booked", "done")) -> int:
        marks = ",".join("?" for _ in statuses)
        row = self.connect().execute(
            f"SELECT COUNT(*) AS n FROM appointments "
            f"WHERE doctor_id = ? AND substr(slot_time, 1, 10) = ? AND status IN ({marks})",
            (doctor_id, day, *statuses),
        ).fetchone()
        return int(row["n"])

    def patient_day_appointments(self, patient_id: int, day: str) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT * FROM appointments WHERE patient_id = ? "
            "AND substr(slot_time, 1, 10) = ? AND status IN ('booked', 'done') "
            "AND (owner = '' OR owner = ?)",
            (patient_id, day, self._vis()),
        ).fetchall()

    def patient_history(self, patient_id: int) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT a.slot_time, a.status, d.name AS doctor_name, d.specialty, "
            "       (SELECT group_concat(v.diagnosis, '; ') FROM visit_notes v "
            "        WHERE v.patient_id = a.patient_id AND v.date = substr(a.slot_time, 1, 10)) AS diagnosis "
            "FROM appointments a JOIN doctors d ON d.id = a.doctor_id "
            "WHERE a.patient_id = ? AND (a.owner = '' OR a.owner = ?) ORDER BY a.slot_time DESC",
            (patient_id, self._vis()),
        ).fetchall()

    def report_rows(self, doctor_id: int, day: str) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT a.slot_time, p.name AS patient, p.phone, d.name AS doctor, a.status "
            "FROM appointments a "
            "JOIN patients p ON p.id = a.patient_id "
            "JOIN doctors  d ON d.id = a.doctor_id "
            "WHERE a.doctor_id = ? AND substr(a.slot_time, 1, 10) = ? "
            "AND (a.owner = '' OR a.owner = ?) "
            "ORDER BY a.slot_time",
            (doctor_id, day, self._vis()),
        ).fetchall()

    def add_visit_note(self, patient_id: int, appointment_id: int | None,
                       day: str, diagnosis: str) -> int:
        cur = self.connect().execute(
            "INSERT INTO visit_notes (patient_id, appointment_id, date, diagnosis) "
            "VALUES (?,?,?,?)",
            (patient_id, appointment_id, day, diagnosis),
        )
        self.connect().commit()
        return int(cur.lastrowid or 0)

    def notes_for_patient(self, patient_id: int) -> list[sqlite3.Row]:
        return self.connect().execute(
            "SELECT v.* FROM visit_notes v JOIN patients p ON p.id = v.patient_id "
            "WHERE v.patient_id = ? AND (p.owner = '' OR p.owner = ?) ORDER BY v.date DESC",
            (patient_id, self._vis()),
        ).fetchall()

    def add_to_waiting_list(self, doctor_id: int, patient_id: int, slot_time: str) -> int:
        cur = self.connect().execute(
            "INSERT INTO waiting_list (doctor_id, patient_id, slot_time) VALUES (?,?,?)",
            (doctor_id, patient_id, slot_time),
        )
        self.connect().commit()
        return int(cur.lastrowid or 0)

    def first_waiter(self, doctor_id: int, slot_time: str) -> sqlite3.Row | None:
        return self.connect().execute(
            "SELECT w.* FROM waiting_list w JOIN patients p ON p.id = w.patient_id "
            "WHERE w.doctor_id = ? AND w.slot_time = ? AND (p.owner = '' OR p.owner = ?) "
            "ORDER BY w.created_at, w.id LIMIT 1",
            (doctor_id, slot_time, self._vis()),
        ).fetchone()

    def remove_waiter(self, waiter_id: int) -> None:
        self.connect().execute("DELETE FROM waiting_list WHERE id = ?", (waiter_id,))
        self.connect().commit()
