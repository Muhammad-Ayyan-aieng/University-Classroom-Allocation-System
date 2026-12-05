# Software Requirements Specification (SRS)
## University Classroom Allocation Management System

**Version:** 1.1  
**Project Type:** Web-Based Management System (for real use at the university)  
**Primary User:** University Administrator  
**Document Status:** Requirements Confirmed (decisions of 2026-12-03, see Section 16)

---

# 1. Project Introduction

## 1.1 Project Overview

The University Classroom Allocation Management System is designed to simplify and partially automate the process of assigning classrooms to university lectures.

Currently, university administrators manually assign classrooms based on student enrollment, classroom capacity, faculty restrictions, teacher availability, and lecture timings.

This system will provide an organized platform where administrators can register faculties, manage classrooms, schedule lectures, receive classroom recommendations, and manually confirm allocations.

The system will not make final allocation decisions automatically. It will assist the administrator by identifying suitable classrooms and highlighting potential conflicts.

## 1.2 Project Objectives

The main objectives are:

- Reduce manual effort in classroom allocation.
- Recommend suitable classrooms based on student enrollment.
- Prevent unauthorized faculty classroom usage.
- Detect teacher scheduling conflicts.
- Identify classroom scheduling conflicts.
- Provide a centralized weekly scheduling system.
- Allow administrators to manually control allocations.
- Provide faculty-wise, classroom-wise, and teacher-wise timetables.
- Maintain allocation history for accountability.

## 1.3 Project Scope

The system will focus exclusively on classroom management, lecture scheduling, and classroom allocation.

It will not manage student registration, examinations, attendance, grading, or other university academic processes.

---

# 2. User Management

## 2.1 Administrator

The application will initially support one administrator.

The administrator will have access to all system modules and will be responsible for:

- Managing faculties.
- Managing classrooms.
- Managing teachers.
- Creating lecture schedules.
- Reviewing classroom recommendations.
- Confirming classroom allocations.
- Modifying or cancelling allocations.
- Viewing timetables and reports.
- Reviewing allocation history.

No additional faculty-level user accounts are required in the initial version.

---

# 3. Functional Requirements

## 3.1 Faculty Management

The administrator must be able to:

- Add new faculties.
- View all registered faculties.
- Edit faculty information.
- Activate or deactivate faculties.
- View classrooms belonging to each faculty.

Each faculty should have a unique identifier and name.

## 3.2 Classroom Management

The administrator must be able to register and manage classrooms.

Each classroom should contain:

- Classroom ID.
- Classroom name or number.
- Classroom capacity.
- Assigned faculty (empty for shared classrooms).
- Active/inactive status.

The classroom type (faculty-specific or shared) is derived from whether a faculty is assigned; it is not stored separately.

### Classroom Categories

Two classroom categories will be supported:

**A. Faculty-Specific Classroom**

A classroom belonging to a particular faculty.

It can only be allocated to lectures belonging to that faculty.

**B. Shared Classroom**

A classroom that does not belong to any specific faculty.

It can be allocated to lectures from any faculty.

### Classroom Capacity

The system must compare classroom capacity with the number of students enrolled in a lecture.

If the classroom has insufficient capacity:

- Display a capacity warning.
- Inform the administrator about the capacity difference.
- Allow the administrator to continue after acknowledging the warning.

## 3.3 Teacher Management

The administrator should be able to maintain teacher information.

Teacher records should include:

- Teacher ID.
- Teacher name.
- Status.

Teacher information will be used to identify scheduling conflicts.

A teacher may conduct multiple lectures on the same day, provided their scheduled times do not overlap.

## 3.4 Lecture Management

The administrator will create lecture records manually.

Each lecture should contain:

- Lecture ID.
- Subject name.
- Teacher.
- Faculty.
- Number of students.
- Day of the week.
- Start time.
- End time.

### Scheduling Rules

- Lectures will be created individually for each scheduled day.
- Teaching days are Monday to Friday.
- Teaching hours are 08:30 to 17:35. A lecture must start and end within these hours.
- Times may be entered to any minute (e.g. 09:10–10:40).
- The administrator will enter the subject and teacher information.
- Start time and end time are mandatory.
- The system must validate that the end time is later than the start time.
- When a lecture is created or edited, the system must block it if it overlaps another lecture of the same teacher on the same day (see 5.1).
- The administrator must be able to edit or delete lecture records (deletion is a soft delete, see 11.4).

### Editing an Assigned Lecture

If the day, time, or student count of an assigned lecture changes, the system must re-run all allocation checks against its current classroom:

- If all checks pass, the classroom is kept.
- If a capacity or classroom conflict appears, the system shows the warning and the administrator either keeps the classroom (acknowledgement recorded in history) or cancels the allocation (lecture returns to Unassigned).
- Faculty restrictions cannot be overridden; if the lecture's faculty no longer matches a dedicated classroom, the allocation must be cancelled.

The system does not need to manage academic courses, student enrollment, or course sections.

---

# 4. Classroom Recommendation and Allocation

This is the core module of the application.

## 4.1 Recommendation Engine

When the administrator wants to allocate a classroom to a lecture, the system must identify suitable classroom options.

The recommendation engine will consider:

1. Student count.
2. Classroom capacity.
3. Faculty ownership.
4. Shared classroom availability.
5. Existing classroom allocations.
6. Lecture day.
7. Lecture start and end times.

The system should recommend classrooms that have sufficient capacity and no existing scheduling conflicts.

Only active classrooms that are either shared or belong to the lecture's faculty are considered.

### Ranking

Suitable classrooms (sufficient capacity, no conflict) are ordered by:

1. Classrooms of the lecture's own faculty before shared classrooms.
2. Smallest sufficient capacity.
3. Classroom name.

### No Classroom Large Enough

If no classroom has sufficient capacity, the system shows the largest available classrooms first, each marked with its capacity shortfall. The administrator may select one after acknowledging the capacity warning.

### Classrooms with a Time Conflict

Classrooms that already have an overlapping lecture are listed in a separate, collapsed "With conflict" section showing the existing lecture and the overlapping time. The administrator may select one only after confirming the override (see 5.2).

## 4.2 Manual Allocation

The administrator must make the final allocation decision.

The process will be:

1. Administrator selects an unassigned lecture.
2. System checks available classrooms.
3. System displays suitable classroom recommendations.
4. Administrator reviews the options.
5. Administrator selects a classroom.
6. System performs final validations.
7. Administrator confirms the allocation.
8. The lecture becomes assigned.

The system must never automatically confirm a classroom allocation.

## 4.3 Allocation Status

Each lecture must have one of the following statuses:

- Unassigned.
- Assigned.

Assigned lectures must display a tick mark and their allocated classroom.

Only unassigned lectures should appear in the available lecture allocation list.

The administrator should also be able to access previously assigned lectures through the appropriate timetable and allocation views.

When an allocation is cancelled, the lecture should return to the unassigned list.

---

# 5. Conflict Detection and Validation

The system must implement separate validation rules for teachers and classrooms.

## 5.1 Teacher Scheduling Conflict

A teacher cannot conduct two different lectures at overlapping times on the same day.

Example:

Monday:
- Mathematics: 09:00–10:00.
- Physics: 09:30–10:30.

The second lecture must not be saved because the teacher is already scheduled for another lecture.

This check runs when a lecture is created or edited, and compares against all of the teacher's lectures (assigned or not). Because of this, a teacher conflict can never exist in the data, and allocation never needs to re-check it.

**Rule: Teacher conflicts are strictly prohibited.**

The administrator cannot override this restriction.

## 5.2 Classroom Scheduling Conflict

A classroom should normally be assigned to only one lecture at a particular time.

If the administrator attempts to allocate a classroom that already has an overlapping lecture:

- Display a warning.
- Show details of the existing allocation.
- Explain the time conflict.
- Ask the administrator for confirmation.

According to the confirmed requirement, the administrator may proceed after acknowledging the warning.

Such an override must be recorded in the allocation history.

## 5.3 Time Overlap Validation

The system must compare the start and end times of lectures.

For example:

Lecture A: 09:00–10:00.

Lecture B: 09:30–10:30.

These lectures overlap.

However:

Lecture A: 09:00–10:00.

Lecture B: 10:00–11:00.

These lectures do not overlap because one ends when the other begins.

All conflict checks must be performed for the same day.

## 5.4 Faculty Validation

The system must enforce the following rule for every faculty:

- A faculty-specific classroom can only be used by lectures of the same faculty (e.g. Engineering classrooms only by Engineering lectures).
- Shared classrooms can be used by lectures from any faculty.

The administrator must not be able to allocate another faculty's dedicated classroom.

---

# 6. Weekly Timetable Management

The system must provide three timetable views.

## 6.1 Faculty-Wise Timetable

Displays all scheduled lectures belonging to a selected faculty.

Information:

- Faculty name.
- Subject name.
- Teacher name.
- Classroom.
- Day.
- Start time.
- End time.

## 6.2 Classroom-Wise Timetable

Displays all lectures scheduled in a selected classroom.

This view helps administrators understand classroom utilization and identify occupied and free time slots.

## 6.3 Teacher-Wise Timetable

Displays all lectures assigned to a selected teacher.

This view helps administrators review teacher schedules and identify possible scheduling problems.

## 6.4 Weekly Timetable Interface

The system should provide a visual weekly timetable.

The administrator should be able to:

- View schedules for each day.
- Switch between timetable views.
- Filter by faculty.
- Filter by classroom.
- Filter by teacher.
- View lecture details.
- Identify assigned and unassigned lectures.

---

# 7. Dashboard

The dashboard should provide an overview of the entire allocation system.

### Required Statistics

- Total faculties.
- Total classrooms.
- Total teachers.
- Total lectures.
- Assigned lectures.
- Unassigned lectures.
- Total shared classrooms.
- Classroom utilization.

### Dashboard Features

- Faculty-wise allocation statistics.
- Assigned versus unassigned lecture summary.
- Classroom availability overview.
- Recent allocation activities.
- Quick access to scheduling and allocation modules.

---

# 8. Allocation History

The system must maintain a history of classroom allocation changes.

For each relevant allocation activity, record:

- Lecture.
- Previous classroom.
- Newly assigned classroom.
- Action performed.
- Date and time of action.
- Administrator responsible.
- Whether a conflict override was confirmed.
- Whether a capacity warning was acknowledged.

History should include these action types:

- `ALLOCATE`: new allocation.
- `CHANGE`: classroom changed.
- `CANCEL`: allocation cancelled (including cancellations caused by editing a lecture).
- `REVALIDATE_KEEP`: an assigned lecture was edited and the administrator kept its classroom despite a warning.

Confirmed classroom conflict overrides and capacity acknowledgements are recorded as flags on these entries.

History records are never deleted or edited.

The administrator should be able to view historical allocation records.

---

# 9. Reports and Statistics

The system should provide reports that help administrators understand classroom usage.

Required reports:

1. Faculty-wise classroom allocation report.
2. Classroom utilization report.
3. Teacher-wise lecture schedule.
4. Weekly lecture allocation report.
5. Assigned and unassigned lecture report.
6. Classroom capacity mismatch report.
7. Classroom scheduling conflict report.

Reports should be filterable by faculty, teacher, classroom, and day where applicable.

### Classroom Utilization Definition

Available time per classroom = 5 days × 545 minutes (08:30–17:35) = 2,725 minutes per week.

Utilization = minutes covered by assigned lectures in that classroom ÷ available minutes. Overlapping lectures (overrides) are counted once.

Overall utilization = total covered minutes of all active classrooms ÷ (number of active classrooms × 2,725).

---

# 10. Proposed Database Structure

The following database entities are proposed.

All main entities use soft delete (`deleted_at`) so that allocation history always stays valid.

## 10.1 Faculties

- faculty_id (Primary Key)
- faculty_name (unique)
- status (active/inactive)
- created_at
- deleted_at

## 10.2 Classrooms

- classroom_id (Primary Key)
- classroom_name (unique)
- capacity (> 0)
- faculty_id (Foreign Key, NULL = shared classroom)
- status (active/inactive)
- created_at
- deleted_at

## 10.3 Teachers

- teacher_id (Primary Key)
- teacher_name
- status (active/inactive)
- created_at
- deleted_at

## 10.4 Lectures

- lecture_id (Primary Key)
- subject_name
- teacher_id (Foreign Key)
- faculty_id (Foreign Key)
- student_count (> 0)
- day (MON–FRI)
- start_time
- end_time (check: end_time > start_time, both within 08:30–17:35)
- created_at
- updated_at
- deleted_at

Allocation status (Assigned/Unassigned) is derived from whether an active allocation exists; it is not stored here.

## 10.5 Classroom Allocations

- allocation_id (Primary Key)
- lecture_id (Foreign Key)
- classroom_id (Foreign Key)
- allocated_at
- allocation_status (active/cancelled)
- capacity_warning_acknowledged
- conflict_override_confirmed

Constraint: at most one active allocation per lecture (unique partial index).

## 10.6 Allocation History

- history_id (Primary Key)
- lecture_id (Foreign Key)
- previous_classroom_id
- new_classroom_id
- action_type (ALLOCATE, CHANGE, CANCEL, REVALIDATE_KEEP)
- conflict_override
- capacity_acknowledged
- action_timestamp
- administrator_id

## 10.7 Administrator

- administrator_id (Primary Key)
- username
- password_hash
- created_at

The administrator account will be created securely during system setup.

---

# 11. Non-Functional Requirements

## 11.1 Usability

The application must provide an easy-to-use interface suitable for university administrative staff.

## 11.2 Performance

Target scale: 100–300 classrooms and 1,000–5,000 lectures per week.

At that scale:

- Classroom recommendations and conflict checks must return in under 1 second.
- Timetable views must load in under 2 seconds.

## 11.3 Security

- Secure administrator authentication.
- Password hashing.
- Role-based access, initially limited to one administrator.
- Protection against unauthorized access.
- Validation of all user inputs.

## 11.4 Data Integrity

- Prevent invalid time ranges.
- Maintain valid faculty and classroom relationships.
- Preserve allocation history.
- Ensure allocation updates are consistent.
- Prevent duplicate or inconsistent records.
- Records are never hard-deleted; deletion is a soft delete.
- A classroom, faculty, or teacher with active allocations cannot be deactivated or deleted, and a classroom's capacity cannot be reduced below an allocated lecture's student count. The system lists the affected lectures so the administrator can reassign or cancel them first.
- Allocation changes and their history entries are saved in one database transaction.

## 11.5 Maintainability

The application should be structured so additional faculties, classrooms, teachers, and scheduling features can be introduced later.

## 11.6 Technology and Deployment

- Backend: Python, FastAPI, SQLAlchemy, Alembic migrations.
- Database: PostgreSQL.
- Frontend: React with TypeScript (Vite).
- Packaging: Docker Compose (university server or any machine), or a single Docker image for free hosting on Render with a Neon database (see DEPLOY.md).
- Regular database backups are required once deployed.

---

# 12. Main System Workflow

1. Administrator logs into the system.
2. Registers university faculties.
3. Adds classrooms and defines their capacities.
4. Assigns classrooms to faculties or marks them as shared.
5. Registers teachers.
6. Creates lectures individually for each scheduled day.
7. Enters subject, teacher, faculty, student count, and lecture timings.
8. Opens the classroom allocation module.
9. Selects an unassigned lecture.
10. System recommends suitable classrooms.
11. Administrator selects a classroom.
12. System validates capacity, faculty restrictions, and scheduling conflicts.
13. Administrator confirms the allocation.
14. System updates the allocation status and history.
15. Administrator reviews the weekly timetable.

---

# 13. Acceptance Criteria

The system will be considered functionally complete when:

- Faculties can be created and managed.
- Classrooms can be assigned to faculties or designated as shared.
- Classroom capacities are correctly validated.
- Teachers can be registered and managed.
- Lectures can be scheduled individually for different days.
- Suitable classrooms are recommended automatically.
- Final classroom allocation remains under administrator control.
- Teacher scheduling conflicts are blocked.
- Classroom conflicts require confirmation.
- Capacity mismatches display warnings.
- Assigned and unassigned lectures are clearly distinguished.
- All three timetable views work correctly.
- Allocation changes are recorded in history.
- Dashboard statistics and reports display correct information.

---

# 14. Future Enhancements

These features are outside the initial development scope but could be considered later:

- Multiple administrator accounts.
- Importing lecture schedules from Excel.
- Exporting timetables to PDF and Excel.
- Email notifications.
- Advanced classroom utilization analytics.
- Semester-based scheduling.
- Integration with existing university systems.

---

# 15. Conclusion

The University Classroom Allocation Management System will provide a centralized and organized approach to managing university classroom assignments.

Its main purpose is to reduce administrative workload through intelligent recommendations while preserving human control over every allocation decision.

The administrator will remain responsible for selecting, confirming, modifying, and managing classroom assignments.

The system will act as an assistant that checks requirements, recommends suitable options, identifies scheduling issues, and maintains accurate allocation records.

**Development principle: Automation for assistance, human intervention for decisions.**

---

# 16. Confirmed Decisions (2026-12-03)

| # | Topic | Decision |
|---|-------|----------|
| D1 | Teacher clash | Blocked when a lecture is created or edited (all lectures of that teacher). |
| D2 | Editing an assigned lecture | Re-validate; keep the classroom if valid, otherwise warn and let the admin keep (logged) or cancel. |
| D3 | Deactivation / capacity reduction | Blocked while active allocations exist; affected lectures are listed. |
| D4 | Deletion | Soft delete only. |
| D5 | No classroom large enough | Show the largest rooms first with the shortfall; selectable after acknowledgement. |
| D6 | Rooms with a time conflict | Separate collapsed "With conflict" section; selectable with override. |
| D7 | Ranking | Own-faculty rooms, then shared; smallest sufficient capacity; then name. |
| D8 | Classroom type | Derived from faculty_id (NULL = shared); no separate column. |
| D9 | Teaching week | Monday–Friday, 08:30–17:35 (545 minutes/day). |
| D10 | Time precision | Any minute. |
| D11 | Stack | FastAPI + PostgreSQL + React (TypeScript), Docker Compose. |
| D12 | Purpose | Real use at the university. |
| D13 | Hosting | Free hosting for a single administrator: Render (web service) + Neon (PostgreSQL). Docker Compose stays available for a university server. |
| D14 | Scale | 100–300 classrooms, 1,000–5,000 lectures/week. |
| D15 | Initial data | Manual entry; Excel import stays a future enhancement. The production database starts empty except for the administrator account (no demo data). |
| D16 | End of semester | One action frees every classroom (all active allocations cancelled, each logged in the history with the semester name). The administrator chooses to keep the lectures (unassigned, for reuse) or delete them all. Faculties, classrooms, teachers and history are kept. Requires typing "CLOSE SEMESTER". |
| D17 | Free classrooms | A page lists the active classrooms that are empty for a whole chosen day and time range (optionally only rooms a faculty may use, and a minimum number of seats), with how long each stays empty and what occupies the busy ones. A second view shows a chosen classroom's empty periods for each day of the week. Touching times count as free. |