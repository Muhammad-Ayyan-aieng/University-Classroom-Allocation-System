from datetime import datetime, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, StringConstraints, field_validator

HHMM = Annotated[time, PlainSerializer(lambda v: v.strftime("%H:%M"), return_type=str)]
Name =Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
Day = Literal["MON", "TUE", "WED", "THU", "FRI"]


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Faculties ----------
class FacultyIn(BaseModel):
    name: Name


class FacultyUpdate(BaseModel):
    name: Name | None = None
    is_active: bool | None = None


class FacultyOut(ORM):
    id: int
    name: str
    is_active: bool
    created_at: datetime
    classroom_count: int = 0


# ---------- Classrooms ----------
class ClassroomIn(BaseModel):
    name: Name
    capacity: int = Field(gt=0, le=10000)
    faculty_id: int | None = None  # None = shared classroom (D8)


class ClassroomUpdate(BaseModel):
    name: Name | None = None
    capacity: int | None = Field(default=None, gt=0, le=10000)
    faculty_id: int | None = None
    make_shared: bool = False  # explicit flag, since faculty_id=None also means "not changed"
    is_active: bool | None = None


class FacultyRef(ORM):
    id: int
    name: str


class ClassroomOut(ORM):
    id: int
    name: str
    capacity: int
    faculty_id: int | None
    faculty: FacultyRef | None
    is_shared: bool
    is_active: bool
    created_at: datetime


# ---------- Teachers ----------
class TeacherIn(BaseModel):
    name: Name


class TeacherUpdate(BaseModel):
    name: Name | None = None
    is_active: bool | None = None


class TeacherOut(ORM):
    id: int
    name: str
    is_active: bool
    created_at: datetime


# ---------- Lectures ----------
def _no_seconds(v: time | None) -> time | None:
    if v is not None and (v.second or v.microsecond):
        raise ValueError("times are entered to the minute (HH:MM)")
    if v is not None and v.tzinfo is not None:
        raise ValueError("times must not include a time zone")
    return v


class LectureIn(BaseModel):
    subject_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    teacher_id: int
    faculty_id: int
    student_count: int = Field(gt=0, le=10000)
    day: Day
    start_time: time
    end_time: time

    _v = field_validator("start_time", "end_time")(_no_seconds)


class LectureUpdate(BaseModel):
    subject_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = None
    teacher_id: int | None = None
    faculty_id: int | None = None
    student_count: int | None = Field(default=None, gt=0, le=10000)
    day: Day | None = None
    start_time: time | None = None
    end_time: time | None = None
    # D2: when the edit creates a capacity or classroom-conflict warning, the admin decides:
    #   None   -> respond 409 with the warnings, nothing saved
    #   "keep" -> save and keep the classroom (history REVALIDATE_KEEP)
    #   "unassign" -> save and cancel the allocation (history CANCEL)
    on_warning: Literal["keep", "unassign"] | None = None

    _v = field_validator("start_time", "end_time")(_no_seconds)


class TeacherRef(ORM):
    id: int
    name: str


class ClassroomRef(ORM):
    id: int
    name: str
    capacity: int


class LectureOut(ORM):
    id: int
    subject_name: str
    teacher: TeacherRef
    faculty: FacultyRef
    student_count: int
    day: Day
    start_time: HHMM
    end_time: HHMM
    status: Literal["assigned", "unassigned"]
    classroom: ClassroomRef | None
    created_at: datetime
    updated_at: datetime
