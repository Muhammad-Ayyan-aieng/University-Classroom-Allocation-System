"""Database models (SRS section 10, decisions D4 and D8).

- Soft delete everywhere (`deleted_at`).
- Classroom type is derived: faculty_id NULL = shared.
- Lecture allocation status is derived from an active allocation.
"""

from datetime import datetime, time

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Time,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

DAY_CHECK = "day IN ('MON','TUE','WED','THU','FRI')"


def _now_col() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


class Administrator(Base):
    __tablename__ = "administrators"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    failed_logins: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now_col()


class Faculty(Base):
    __tablename__ = "faculties"
    __table_args__ = (
        Index(
            "uq_faculty_name_live",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    created_at: Mapped[datetime] = _now_col()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Classroom(Base):
    __tablename__ = "classrooms"
    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_classroom_capacity_positive"),
        Index(
            "uq_classroom_name_live",
            func.lower(text("name")),
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    faculty_id: Mapped[int | None] = mapped_column(ForeignKey("faculties.id"), index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    created_at: Mapped[datetime] = _now_col()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    faculty: Mapped[Faculty | None] = relationship(lazy="joined")

    @property
    def is_shared(self) -> bool:
        return self.faculty_id is None


class Teacher(Base):
    __tablename__ = "teachers"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default="true", nullable=False)
    created_at: Mapped[datetime] = _now_col()
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Lecture(Base):
    __tablename__ = "lectures"
    __table_args__ = (
        CheckConstraint(DAY_CHECK, name="ck_lecture_day"),
        CheckConstraint("end_time > start_time", name="ck_lecture_time_order"),
        CheckConstraint(
            "start_time >= '08:30' AND end_time <= '17:35'", name="ck_lecture_teaching_hours"
        ),
        CheckConstraint("student_count > 0", name="ck_lecture_students_positive"),
        Index("ix_lecture_teacher_day", "teacher_id", "day"),
        Index("ix_lecture_faculty", "faculty_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    subject_name: Mapped[str] = mapped_column(String(200), nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("teachers.id"), nullable=False)
    faculty_id: Mapped[int] = mapped_column(ForeignKey("faculties.id"), nullable=False)
    student_count: Mapped[int] = mapped_column(Integer, nullable=False)
    day: Mapped[str] = mapped_column(String(3), nullable=False)
    start_time: Mapped[time] = mapped_column(Time, nullable=False)
    end_time: Mapped[time] = mapped_column(Time, nullable=False)
    created_at: Mapped[datetime] = _now_col()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    teacher: Mapped[Teacher] = relationship(lazy="joined")
    faculty: Mapped[Faculty] = relationship(lazy="joined")


class Allocation(Base):
    __tablename__ = "allocations"
    __table_args__ = (
        CheckConstraint("status IN ('active','cancelled')", name="ck_allocation_status"),
        Index(
            "uq_allocation_one_active_per_lecture",
            "lecture_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
        Index("ix_allocation_classroom_status", "classroom_id", "status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id"), nullable=False)
    classroom_id: Mapped[int] = mapped_column(ForeignKey("classrooms.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(10), default="active", server_default="active", nullable=False)
    allocated_at: Mapped[datetime] = _now_col()
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    capacity_warning_acknowledged: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    conflict_override_confirmed: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )

    lecture: Mapped[Lecture] = relationship(lazy="joined")
    classroom: Mapped[Classroom] = relationship(lazy="joined")


class AllocationHistory(Base):
    __tablename__ = "allocation_history"
    __table_args__ = (
        CheckConstraint(
            "action_type IN ('ALLOCATE','CHANGE','CANCEL','REVALIDATE_KEEP')",
            name="ck_history_action",
        ),
        Index("ix_history_timestamp", "action_timestamp"),
        Index("ix_history_lecture", "lecture_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    lecture_id: Mapped[int] = mapped_column(ForeignKey("lectures.id"), nullable=False)
    previous_classroom_id: Mapped[int | None] = mapped_column(ForeignKey("classrooms.id"))
    new_classroom_id: Mapped[int | None] = mapped_column(ForeignKey("classrooms.id"))
    action_type: Mapped[str] = mapped_column(String(20), nullable=False)
    conflict_override: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false", nullable=False)
    capacity_acknowledged: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false", nullable=False
    )
    note: Mapped[str | None] = mapped_column(Text)
    action_timestamp: Mapped[datetime] = _now_col()
    administrator_id: Mapped[int] = mapped_column(ForeignKey("administrators.id"), nullable=False)

    lecture: Mapped[Lecture] = relationship(lazy="joined")
    previous_classroom: Mapped[Classroom | None] = relationship(
        foreign_keys=[previous_classroom_id], lazy="joined"
    )
    new_classroom: Mapped[Classroom | None] = relationship(foreign_keys=[new_classroom_id], lazy="joined")
    administrator: Mapped[Administrator] = relationship(lazy="joined")
