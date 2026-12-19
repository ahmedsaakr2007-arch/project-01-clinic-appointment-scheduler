-- MediSlot - Clinic Appointment Scheduler (v2: dashboard edition)
-- Data tier schema (SQLite). 4 related tables: doctors, patients, appointments, visit_notes
-- plus one bonus table (waiting_list) used by the "fill a cancelled slot" extension.

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS activity;
DROP TABLE IF EXISTS reviews;
DROP TABLE IF EXISTS vitals;
DROP TABLE IF EXISTS prescriptions;
DROP TABLE IF EXISTS invoices;
DROP TABLE IF EXISTS waiting_list;
DROP TABLE IF EXISTS visit_notes;
DROP TABLE IF EXISTS appointments;
DROP TABLE IF EXISTS patients;
DROP TABLE IF EXISTS doctors;

CREATE TABLE doctors (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    name         TEXT    NOT NULL,
    specialty    TEXT    NOT NULL,
    shift_start  TEXT    NOT NULL,          -- 'HH:MM', 24h
    shift_end    TEXT    NOT NULL,          -- 'HH:MM', 24h
    fee          INTEGER NOT NULL DEFAULT 300,      -- consultation fee
    years        INTEGER NOT NULL DEFAULT 5,        -- years of experience
    bio          TEXT    NOT NULL DEFAULT '',
    room         TEXT    NOT NULL DEFAULT '',
    email        TEXT    NOT NULL DEFAULT '',
    CHECK (shift_start GLOB '[0-2][0-9]:[0-5][0-9]'),
    CHECK (shift_end   GLOB '[0-2][0-9]:[0-5][0-9]'),
    CHECK (shift_start < shift_end)
);

CREATE TABLE patients (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT    NOT NULL,
    phone       TEXT    NOT NULL,           -- R7: 11 digits; unique per visitor, see index below
    birth_year  INTEGER,
    gender      TEXT    NOT NULL DEFAULT '',
    blood_type  TEXT    NOT NULL DEFAULT '',
    email       TEXT    NOT NULL DEFAULT '',
    address     TEXT    NOT NULL DEFAULT '',
    allergies   TEXT    NOT NULL DEFAULT '',
    emergency_contact TEXT NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    owner       TEXT    NOT NULL DEFAULT '',  -- '' = the demo's own data, else a visitor id
    CHECK (length(trim(name)) > 1),
    CHECK (length(phone) = 11 AND phone NOT GLOB '*[^0-9]*'),
    CHECK (birth_year IS NULL OR (birth_year BETWEEN 1900 AND 2026))
);

-- One person can be a patient once, per visitor. Two visitors may both type
-- the same phone number without colliding.
CREATE UNIQUE INDEX IF NOT EXISTS ux_patients_phone_owner ON patients(phone, owner);

CREATE TABLE appointments (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
    patient_id  INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    slot_time   TEXT    NOT NULL,           -- 'YYYY-MM-DD HH:MM'
    status      TEXT    NOT NULL DEFAULT 'booked'
                CHECK (status IN ('booked', 'done', 'cancelled', 'no_show')),
    reason      TEXT    NOT NULL DEFAULT '', -- why the visit was cancelled or missed
    created_at  TEXT    NOT NULL DEFAULT (datetime('now')),
    owner       TEXT    NOT NULL DEFAULT ''   -- '' = the demo's own data, else a visitor id
);

-- R1: the same doctor can never hold two live appointments in the same slot.
-- A cancelled or missed row is kept for the patient history, so the uniqueness is
-- enforced by a partial index instead of a plain UNIQUE column pair: once a
-- visit is cancelled or marked as a no-show the slot becomes bookable again.
CREATE UNIQUE INDEX ux_appointment_slot
    ON appointments (doctor_id, slot_time)
    WHERE status IN ('booked', 'done');

CREATE INDEX idx_appt_day     ON appointments (doctor_id, substr(slot_time, 1, 10));
CREATE INDEX idx_appt_patient ON appointments (patient_id, slot_time);

CREATE TABLE visit_notes (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL REFERENCES patients(id)     ON DELETE CASCADE,
    appointment_id INTEGER          REFERENCES appointments(id) ON DELETE SET NULL,
    date           TEXT    NOT NULL,        -- 'YYYY-MM-DD'
    diagnosis      TEXT    NOT NULL,
    CHECK (length(trim(diagnosis)) > 0)
);

CREATE TABLE waiting_list (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id  INTEGER NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
    patient_id INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    slot_time  TEXT    NOT NULL,
    created_at TEXT    NOT NULL DEFAULT (datetime('now')),
    UNIQUE (doctor_id, slot_time, patient_id)
);

-- v2 tables ---------------------------------------------------------------

CREATE TABLE invoices (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    appointment_id INTEGER NOT NULL UNIQUE REFERENCES appointments(id) ON DELETE CASCADE,
    patient_id     INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    amount         INTEGER NOT NULL CHECK (amount >= 0),
    status         TEXT    NOT NULL DEFAULT 'unpaid' CHECK (status IN ('unpaid', 'paid', 'void')),
    method         TEXT    NOT NULL DEFAULT '',
    created_at     TEXT    NOT NULL DEFAULT (datetime('now')),
    paid_at        TEXT
);

CREATE TABLE prescriptions (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id     INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    doctor_id      INTEGER NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
    appointment_id INTEGER          REFERENCES appointments(id) ON DELETE SET NULL,
    medication     TEXT    NOT NULL,
    dose           TEXT    NOT NULL DEFAULT '',
    days           INTEGER NOT NULL DEFAULT 5 CHECK (days BETWEEN 1 AND 365),
    created_at     TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE vitals (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id  INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    day         TEXT    NOT NULL,
    bp_sys      INTEGER NOT NULL,
    bp_dia      INTEGER NOT NULL,
    pulse       INTEGER NOT NULL,
    temp_c      REAL    NOT NULL,
    weight_kg   REAL    NOT NULL
);

CREATE TABLE reviews (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    doctor_id   INTEGER NOT NULL REFERENCES doctors(id)  ON DELETE CASCADE,
    patient_id  INTEGER NOT NULL REFERENCES patients(id) ON DELETE CASCADE,
    stars       INTEGER NOT NULL CHECK (stars BETWEEN 1 AND 5),
    comment     TEXT    NOT NULL DEFAULT '',
    created_at  TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE activity (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    kind        TEXT    NOT NULL,
    text        TEXT    NOT NULL,
    patient_id  INTEGER,
    doctor_id   INTEGER
);
CREATE INDEX idx_activity_ts ON activity (ts DESC);
