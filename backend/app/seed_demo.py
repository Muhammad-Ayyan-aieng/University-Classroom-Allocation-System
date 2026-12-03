"""Load demonstration data (faculties, classrooms, teachers, unassigned lectures).

Usage:
    python -m app.seed_demo          # only runs on an empty database
For demos and testing only; real data is entered by the administrator.
Lectures are created unassigned so the allocation workflow can be tried end to end.
"""

import random
from datetime import time

from sqlalchemy import func, select

from app.db import SessionLocal
from app.models import Classroom, Faculty, Lecture, Teacher
from app.services.rules import overlaps

FACULTIES = {
    "Engineering": [("E-101", 40), ("E-102", 40), ("E-201", 60), ("E-Lab1", 25), ("E-Aud", 150)],
    "Business": [("B-101", 35), ("B-102", 50), ("B-201", 80)],
    "Arts & Sciences": [("A-101", 30), ("A-102", 45), ("A-Studio", 20)],
}
SHARED = [("Hall A", 200), ("Hall B", 120), ("S-301", 60), ("S-302", 45), ("S-303", 30)]
SUBJECTS = {
    "Engineering": ["Calculus I", "Linear Algebra", "Circuits", "Thermodynamics", "Data Structures",
                    "Signals & Systems", "Statics", "Machine Learning", "Digital Logic", "Fluid Mechanics"],
    "Business": ["Accounting I", "Microeconomics", "Marketing", "Finance", "Business Law",
                 "Statistics for Business", "Operations Management"],
    "Arts & Sciences": ["English Composition", "Psychology", "Sociology", "Physics I", "Chemistry I",
                        "World History", "Philosophy"],
}
TEACHERS = ["Dr. Amina Yusuf", "Dr. Kerem Demir", "Prof. Sara Lindqvist", "Dr. Omar Haddad", "Dr. Lena Novak",
            "Prof. Ravi Menon", "Dr. Elif Kaya", "Dr. Daniel Ortiz", "Prof. Mei Chen", "Dr. Hassan Ali",
            "Dr. Nora Fischer", "Prof. Tunde Bello"]
DAYS = ["MON", "TUE", "WED", "THU", "FRI"]
SLOTS = [(time(8, 30), time(10, 0)), (time(10, 10), time(11, 40)), (time(11, 50), time(13, 20)),
         (time(13, 40), time(15, 10)), (time(15, 20), time(16, 50)), (time(9, 0), time(9, 50)),
         (time(14, 0), time(15, 30)), (time(16, 0), time(17, 35))]


def main() -> int:
    rng = random.Random(42)
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Lecture)) or db.scalar(select(func.count()).select_from(Faculty)):
            print("Database is not empty; demo data not loaded.")
            return 1
        faculties = {}
        for name, rooms in FACULTIES.items():
            f = Faculty(name=name)
            db.add(f)
            db.flush()
            faculties[name] = f
            for room, cap in rooms:
                db.add(Classroom(name=room, capacity=cap, faculty_id=f.id))
        for room, cap in SHARED:
            db.add(Classroom(name=room, capacity=cap))
        teachers = [Teacher(name=n) for n in TEACHERS]
        db.add_all(teachers)
        db.flush()

        booked: dict[tuple[int, str], list[tuple[time, time]]] = {}
        created = 0
        for fac_name, subjects in SUBJECTS.items():
            for subject in subjects:
                for _ in range(rng.choice([2, 2, 3])):
                    for _attempt in range(20):
                        t = rng.choice(teachers)
                        day = rng.choice(DAYS)
                        start, end = rng.choice(SLOTS)
                        busy = booked.setdefault((t.id, day), [])
                        if any(overlaps(start, end, s, e) for s, e in busy):
                            continue  # never create teacher clashes (D1)
                        busy.append((start, end))
                        db.add(Lecture(subject_name=subject, teacher_id=t.id, faculty_id=faculties[fac_name].id,
                                       student_count=rng.choice([18, 25, 28, 32, 38, 42, 55, 70, 95, 130]),
                                       day=day, start_time=start, end_time=end))
                        created += 1
                        break
        db.commit()
        print(f"Loaded {len(faculties)} faculties, {sum(len(r) for r in FACULTIES.values()) + len(SHARED)} "
              f"classrooms, {len(teachers)} teachers, {created} unassigned lectures.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
