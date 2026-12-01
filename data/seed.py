"""Sample data for the demo: 8 doctors, 30 patients and about 200 visits spread over
the last 3 weeks and the next 2 weeks, with invoices, prescriptions, vitals and reviews.

Run:  python data/seed.py            (drops and rebuilds clinic.db)
"""

from __future__ import annotations

import os
import random
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from data.database import Database
from logic.exceptions import ValidationError
from logic.hub import ClinicHub

DOCTORS = [
    ("Dr. Hana Mostafa", "Cardiology", "09:00", "15:00", 450, 14, "Heart rhythm and blood pressure, 14 years in clinic and hospital practice.", "A-101"),
    ("Dr. Omar Nabil", "General", "10:00", "16:00", 250, 9, "Family medicine: checkups, flu, long-term care plans.", "A-102"),
    ("Dr. Salma Adel", "Dermatology", "13:00", "19:00", 400, 11, "Skin, hair and allergy care. Gentle with children.", "B-201"),
    ("Dr. Karim Fouad", "Pediatrics", "09:00", "14:00", 300, 12, "Child health from birth to 16, vaccines and growth checks.", "B-202"),
    ("Dr. Laila Samir", "Neurology", "11:00", "17:00", 550, 16, "Headaches, sleep and nerve conditions.", "C-301"),
    ("Dr. Youssef Ragab", "Orthopedics", "12:00", "18:00", 500, 13, "Joints, sports injuries and back pain.", "C-302"),
    ("Dr. Mariam Tarek", "Ophthalmology", "09:30", "14:30", 350, 8, "Eye exams, glasses and dry-eye treatment.", "D-401"),
    ("Dr. Adel Zaki", "Dentistry", "14:00", "20:00", 320, 10, "Check-ups, fillings and whitening.", "D-402"),
]
PATIENTS = ["Sara Ali", "Omar Khaled", "Mona Samir", "Youssef Adel", "Nada Fouad", "Ahmed Hassan", "Fatma Ibrahim",
            "Mahmoud Saeed", "Layla Mansour", "Karim Nasser", "Dina Farouk", "Tamer Gaber", "Heba Magdy", "Hossam Anwar",
            "Reem Sherif", "Ali Mourad", "Nour Eldin", "Salma Hegazy", "Mostafa Lotfy", "Yasmin Wael", "Amr Diab Jr.",
            "Rana Khalil", "Ziad Barakat", "Malak Emad", "Bassem Younes", "Jana Abdallah", "Sherif Okasha", "Menna Rashad",
            "Hady Soliman", "Farida Nagy"]
DIAGNOSES = ["Seasonal flu, rest and fluids", "Routine checkup, all normal", "Mild hypertension, follow up in 4 weeks",
             "Skin allergy, antihistamine prescribed", "Lower back strain, physiotherapy advised",
             "Tension headache, hydration and sleep plan", "Eye strain, new glasses prescription",
             "Dental cleaning, no cavities", "Vitamin D deficiency, supplement started", "Ear infection, antibiotics for 7 days"]
MEDS = [("Paracetamol", "500 mg twice daily", 5), ("Amoxicillin", "500 mg three times daily", 7),
        ("Ibuprofen", "400 mg after meals", 4), ("Cetirizine", "10 mg at night", 10),
        ("Vitamin D3", "2000 IU daily", 60), ("Omeprazole", "20 mg before breakfast", 14),
        ("Amlodipine", "5 mg once daily", 30), ("Saline eye drops", "2 drops, 3 times daily", 14)]
REVIEWS = [(5, "Very clear explanations and no waiting."), (5, "Kind and professional."), (4, "Good visit, clinic was busy."),
           (5, "Helped me a lot, thank you."), (4, "On time and helpful."), (3, "Fine, but the wait was long.")]
BLOOD = ["A+", "A-", "B+", "O+", "O-", "AB+", "B-", "O+"]


def seed(db_path: str | None = None) -> Database:
    db = Database(db_path)
    db.reset()
    hub = ClinicHub(db)
    rnd = random.Random(2026)
    now = datetime.now()

    doctors = []
    for name, spec, start, end, fee, years, bio, room in DOCTORS:
        card = hub.add_doctor({"name": name, "specialty": spec, "shift_start": start, "shift_end": end, "fee": fee,
                               "years": years, "bio": bio, "room": room,
                               "email": name.lower().replace("dr. ", "").replace(" ", ".") + "@medislot.clinic"})
        doctors.append(card)
    patients = []
    for i, name in enumerate(PATIENTS):
        patients.append(hub.add_patient({
            "name": name, "phone": "01%d%08d" % (rnd.choice([0, 1, 2, 5]), rnd.randrange(10_000_000, 99_999_999)),
            "birth_year": rnd.randrange(1952, 2016), "gender": "female" if i % 2 == 0 else "male",
            "blood_type": rnd.choice(BLOOD), "email": name.lower().replace(" ", ".").replace("..", ".") + "@mail.com",
            "address": rnd.choice(["Nasr City, Cairo", "Maadi, Cairo", "Benha", "Heliopolis, Cairo", "Giza", "Tanta"]),
            "allergies": rnd.choice(["", "", "Penicillin", "Pollen", "Peanuts", ""]),
            "emergency_contact": "01%d%08d" % (rnd.choice([0, 1, 2, 5]), rnd.randrange(10_000_000, 99_999_999))}))

    def at(day_offset: int, label: str) -> datetime:
        d = (now + timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        return d.replace(hour=int(label[:2]), minute=int(label[3:]))

    reviewed: set[tuple[int, int]] = set()
    for offset in range(-21, 15):
        day = (now + timedelta(days=offset)).strftime("%Y-%m-%d")
        if (now + timedelta(days=offset)).weekday() == 4:        # Friday: clinic closed
            continue
        for doc in doctors:
            labels = [s for s in hub.core.free_slots(doc["id"], day)]
            rnd.shuffle(labels)
            take = rnd.randrange(2, 7) if offset != 0 else rnd.randrange(5, 8)
            for label in labels[:take]:
                slot = at(offset, label)
                patient = rnd.choice(patients)
                try:
                    appt = hub.book(doc["id"], patient["id"], slot.strftime("%Y-%m-%d %H:%M"),
                                    now=slot - timedelta(days=rnd.randrange(1, 6)))
                except ValidationError:
                    continue
                if slot < now:
                    roll = rnd.random()
                    if roll < 0.12:
                        hub.cancel(appt["id"], now=slot - timedelta(days=1))
                        continue
                    hub.mark_done(appt["id"], now=slot + timedelta(minutes=40))
                    if rnd.random() < 0.55:
                        hub.add_note(patient["id"], rnd.choice(DIAGNOSES), appt["id"]) if False else \
                            hub.core.add_visit_note(patient["id"], rnd.choice(DIAGNOSES), appt["id"], now=slot + timedelta(minutes=45))
                    if rnd.random() < 0.5:
                        med = rnd.choice(MEDS)
                        hub.store.add_prescription(patient["id"], doc["id"], appt["id"], med[0], med[1], med[2])
                    invoice = hub.store.invoice_for(appt["id"])
                    if invoice and rnd.random() < 0.82:
                        hub.store.set_invoice(invoice["id"], "paid", rnd.choice(["cash", "card", "insurance"]))
                    key = (doc["id"], patient["id"])
                    if key not in reviewed and rnd.random() < 0.35:
                        reviewed.add(key)
                        stars, comment = rnd.choice(REVIEWS)
                        hub.store.add_review(doc["id"], patient["id"], stars, comment)
                elif rnd.random() < 0.06:
                    hub.cancel(appt["id"], now=now)

    for patient in patients:                                      # a short vitals history for each patient
        base_sys = rnd.randrange(108, 142)
        for k in range(3):
            day = (now - timedelta(days=60 - k * 25)).strftime("%Y-%m-%d")
            hub.store.add_vitals(patient["id"], day, base_sys + rnd.randrange(-6, 8), rnd.randrange(68, 90),
                                 rnd.randrange(60, 96), round(rnd.uniform(36.4, 37.4), 1),
                                 round(rnd.uniform(52, 98) + k * .3, 1))

    # waiting list: a few people waiting for slots that are already taken
    upcoming = hub.store.upcoming(now.strftime("%Y-%m-%d %H:%M"), 40)
    for appt in rnd.sample(upcoming, 4):
        waiter = rnd.choice(patients)
        if waiter["id"] != appt["patient_id"]:
            try:
                hub.core.join_waiting_list(appt["doctor_id"], waiter["id"], appt["slot_time"])
            except ValidationError:
                pass

    # a believable activity feed: keep the newest events and spread them over the last hours
    conn = db.connect()
    conn.execute("DELETE FROM activity")
    events = [("booked", "booked a visit", 0), ("paid", "paid an invoice", 0), ("done", "finished a visit", 0)]
    todays = hub.store.appointments_between(now.strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d"))
    for n, appt in enumerate(todays[:7]):
        kind, verb, _ = events[n % 3]
        when = (now - timedelta(minutes=25 * (n + 1))).strftime("%Y-%m-%d %H:%M:%S")
        text = {"booked": f"{appt['patient']} booked {appt['doctor']} on {appt['slot_time']}",
                "paid": f"Invoice paid by {appt['patient']}",
                "done": f"Visit finished: {appt['patient']} with {appt['doctor']}"}[kind]
        hub.store.log(kind, text, appt["patient_id"], appt["doctor_id"], ts=when)
    conn.commit()

    total = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
    print(f"Seeded {db.path}: {len(doctors)} doctors, {len(patients)} patients, {total} appointments.")
    return db


if __name__ == "__main__":
    seed()
