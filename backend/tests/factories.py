"""Direct-to-database helpers so tests can set up state without going through every endpoint."""

from datetime import time

from app.models import Allocation, Classroom, Faculty, Lecture, Teacher


def t(hhmm: str) -> time:
    h, m = hhmm.split(":")
    return time(int(h), int(m))


def faculty(db, name="Engineering", **kw) -> Faculty:
    f = Faculty(name=name, **kw)
    db.add(f)
    db.commit()
    return f


def classroom(db, name="E-101", capacity=40, faculty_id=None, **kw) -> Classroom:
    c = Classroom(name=name, capacity=capacity, faculty_id=faculty_id, **kw)
    db.add(c)
    db.commit()
    return c


def teacher(db, name="Dr. Ada", **kw) -> Teacher:
    x = Teacher(name=name, **kw)
    db.add(x)
    db.commit()
    return x


def lecture(db, teacher_id, faculty_id, subject="Mathematics", students=30, day="MON",
            start="09:00", end="10:00") -> Lecture:
    lec = Lecture(
        subject_name=subject, teacher_id=teacher_id, faculty_id=faculty_id, student_count=students,
        day=day, start_time=t(start), end_time=t(end),
    )
    db.add(lec)
    db.commit()
    return lec


def allocate(db, lecture_id, classroom_id) -> Allocation:
    a = Allocation(lecture_id=lecture_id, classroom_id=classroom_id)
    db.add(a)
    db.commit()
    return a
