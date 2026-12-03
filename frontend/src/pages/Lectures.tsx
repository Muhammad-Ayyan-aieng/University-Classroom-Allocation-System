import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { ApiError, api } from '../api/client'
import { useFaculties, useLectures, useSave, useTeachers } from '../api/hooks'
import { DAYS, DAY_END, DAY_NAMES, DAY_START, type ConflictInfo, type Lecture, type Warning } from '../api/types'
import { Empty, ErrorBox, Loading, Modal, PageHead } from '../components/ui'

interface FormState {
  subject_name: string
  teacher_id: string
  faculty_id: string
  student_count: string
  day: string
  start_time: string
  end_time: string
}

const blank: FormState = {
  subject_name: '',
  teacher_id: '',
  faculty_id: '',
  student_count: '',
  day: 'MON',
  start_time: '09:00',
  end_time: '10:00',
}

function toPayload(s: FormState) {
  return {
    subject_name: s.subject_name,
    teacher_id: Number(s.teacher_id),
    faculty_id: Number(s.faculty_id),
    student_count: Number(s.student_count),
    day: s.day,
    start_time: s.start_time,
    end_time: s.end_time,
  }
}

export function WarningList({ warnings }: { warnings: Warning[] }) {
  return (
    <div className="alert alert-warning">
      <ul style={{ margin: 0 }}>
        {warnings.map((w, i) => (
          <li key={i}>
            {w.message}
            {w.conflicts && (
              <ul>
                {w.conflicts.map((c: ConflictInfo) => (
                  <li key={c.lecture_id}>
                    {c.subject_name} ({c.teacher}, {c.faculty}) {c.start_time}–{c.end_time}, overlapping {c.overlap}
                  </li>
                ))}
              </ul>
            )}
          </li>
        ))}
      </ul>
    </div>
  )
}

function LectureForm({ lecture, onClose }: { lecture: Lecture | null; onClose: () => void }) {
  const teachers = useTeachers({ include_inactive: false })
  const faculties = useFaculties({ include_inactive: false })
  const [f, setF] = useState<FormState>(
    lecture
      ? {
          subject_name: lecture.subject_name,
          teacher_id: String(lecture.teacher.id),
          faculty_id: String(lecture.faculty.id),
          student_count: String(lecture.student_count),
          day: lecture.day,
          start_time: lecture.start_time,
          end_time: lecture.end_time,
        }
      : blank,
  )
  const [pending, setPending] = useState<{ warnings: Warning[]; actions: string[] } | null>(null)
  const save = useSave((vars: { s: FormState; on_warning?: 'keep' | 'unassign' }) =>
    lecture
      ? api.patch(`/api/lectures/${lecture.id}`, { ...toPayload(vars.s), on_warning: vars.on_warning ?? null })
      : api.post('/api/lectures', toPayload(vars.s)),
  )

  const timeError =
    f.end_time <= f.start_time
      ? 'End time must be later than start time.'
      : f.start_time < DAY_START || f.end_time > DAY_END
        ? `Lectures must be between ${DAY_START} and ${DAY_END}.`
        : null

  function run(on_warning?: 'keep' | 'unassign') {
    save.mutate(
      { s: f, on_warning },
      {
        onSuccess: onClose,
        onError: (err) => {
          if (err instanceof ApiError && err.code === 'confirmation_required') {
            setPending({
              warnings: err.detail?.warnings as Warning[],
              actions: err.detail?.allowed_actions as string[],
            })
          }
        },
      },
    )
  }

  function submit(e: FormEvent) {
    e.preventDefault()
    if (!timeError) run()
  }

  const teacherConflicts =
    save.error instanceof ApiError && save.error.code === 'teacher_conflict'
      ? (save.error.detail?.conflicts as ConflictInfo[])
      : null

  return (
    <Modal title={lecture ? 'Edit lecture' : 'Add lecture'} onClose={onClose}>
      <form className="stack" onSubmit={submit}>
        <label className="field">
          <span>Subject</span>
          <input
            autoFocus
            value={f.subject_name}
            onChange={(e) => setF({ ...f, subject_name: e.target.value })}
            required
            maxLength={200}
          />
        </label>
        <div className="form-grid">
          <label className="field">
            <span>Teacher</span>
            <select value={f.teacher_id} onChange={(e) => setF({ ...f, teacher_id: e.target.value })} required>
              <option value="">Select…</option>
              {teachers.data?.map((t) => (
                <option key={t.id} value={t.id}>
                  {t.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Faculty</span>
            <select value={f.faculty_id} onChange={(e) => setF({ ...f, faculty_id: e.target.value })} required>
              <option value="">Select…</option>
              {faculties.data?.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Students</span>
            <input
              type="number"
              min={1}
              max={10000}
              value={f.student_count}
              onChange={(e) => setF({ ...f, student_count: e.target.value })}
              required
            />
          </label>
        </div>
        <div className="form-grid">
          <label className="field">
            <span>Day</span>
            <select value={f.day} onChange={(e) => setF({ ...f, day: e.target.value })}>
              {DAYS.map((d) => (
                <option key={d} value={d}>
                  {DAY_NAMES[d]}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Start</span>
            <input
              type="time"
              min={DAY_START}
              max={DAY_END}
              value={f.start_time}
              onChange={(e) => setF({ ...f, start_time: e.target.value })}
              required
            />
          </label>
          <label className="field">
            <span>End</span>
            <input
              type="time"
              min={DAY_START}
              max={DAY_END}
              value={f.end_time}
              onChange={(e) => setF({ ...f, end_time: e.target.value })}
              required
            />
          </label>
        </div>
        {timeError && <div className="alert alert-warning">{timeError}</div>}

        {teacherConflicts ? (
          <div className="alert alert-error">
            {save.error?.message}
            <ul>
              {teacherConflicts.map((c) => (
                <li key={c.lecture_id}>
                  {c.subject_name}: {DAY_NAMES[c.day]} {c.start_time}–{c.end_time}
                </li>
              ))}
            </ul>
          </div>
        ) : (
          !pending && <ErrorBox error={save.error} />
        )}

        {pending ? (
          <>
            <div className="alert alert-info">
              This lecture is assigned to <b>{lecture?.classroom?.name}</b>. Your change causes:
            </div>
            <WarningList warnings={pending.warnings} />
            <div className="row">
              <span className="spacer" />
              <button type="button" className="btn" onClick={() => setPending(null)}>
                Back
              </button>
              {pending.actions.includes('unassign') && (
                <button type="button" className="btn btn-danger" disabled={save.isPending} onClick={() => run('unassign')}>
                  Save and unassign classroom
                </button>
              )}
              {pending.actions.includes('keep') && (
                <button type="button" className="btn btn-warning" disabled={save.isPending} onClick={() => run('keep')}>
                  Save and keep {lecture?.classroom?.name}
                </button>
              )}
            </div>
          </>
        ) : (
          <div className="row">
            <span className="spacer" />
            <button type="button" className="btn" onClick={onClose}>
              Cancel
            </button>
            <button className="btn btn-primary" disabled={save.isPending || !!timeError}>
              Save
            </button>
          </div>
        )}
      </form>
    </Modal>
  )
}

export default function Lectures() {
  const faculties = useFaculties()
  const teachers = useTeachers()
  const [filters, setFilters] = useState({ faculty_id: '', teacher_id: '', day: '', status: '' })
  const lectures = useLectures(filters)
  const [editing, setEditing] = useState<Lecture | null | undefined>(undefined)
  const remove = useSave((l: Lecture) => api.del(`/api/lectures/${l.id}`))

  return (
    <div>
      <PageHead title="Lectures" sub="Create a lecture for each scheduled day. Times may be entered to the minute.">
        <button className="btn btn-primary" onClick={() => setEditing(null)}>
          + Add lecture
        </button>
      </PageHead>
      <div className="filters">
        <label className="field">
          <span>Faculty</span>
          <select value={filters.faculty_id} onChange={(e) => setFilters({ ...filters, faculty_id: e.target.value })}>
            <option value="">All</option>
            {faculties.data?.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Teacher</span>
          <select value={filters.teacher_id} onChange={(e) => setFilters({ ...filters, teacher_id: e.target.value })}>
            <option value="">All</option>
            {teachers.data?.map((t) => (
              <option key={t.id} value={t.id}>
                {t.name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Day</span>
          <select value={filters.day} onChange={(e) => setFilters({ ...filters, day: e.target.value })}>
            <option value="">All</option>
            {DAYS.map((d) => (
              <option key={d} value={d}>
                {DAY_NAMES[d]}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Status</span>
          <select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })}>
            <option value="">All</option>
            <option value="assigned">Assigned</option>
            <option value="unassigned">Unassigned</option>
          </select>
        </label>
      </div>
      <ErrorBox error={remove.error} />
      <div className="card mt">
        {lectures.isLoading ? (
          <Loading />
        ) : !lectures.data?.length ? (
          <Empty>No lectures found.</Empty>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Subject</th>
                  <th>Teacher</th>
                  <th>Faculty</th>
                  <th>Day</th>
                  <th>Time</th>
                  <th className="num">Students</th>
                  <th>Classroom</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {lectures.data.map((l) => (
                  <tr key={l.id}>
                    <td>{l.subject_name}</td>
                    <td>{l.teacher.name}</td>
                    <td>{l.faculty.name}</td>
                    <td>{DAY_NAMES[l.day]}</td>
                    <td className="nowrap">
                      {l.start_time}–{l.end_time}
                    </td>
                    <td className="num">{l.student_count}</td>
                    <td>
                      {l.classroom ? (
                        <span className="badge badge-success">✓ {l.classroom.name}</span>
                      ) : (
                        <span className="badge badge-warning">Unassigned</span>
                      )}
                    </td>
                    <td>
                      <div className="actions">
                        <Link className="btn btn-sm" to={`/allocate?lecture=${l.id}`}>
                          {l.classroom ? 'Change room' : 'Allocate'}
                        </Link>
                        <button className="btn btn-sm" onClick={() => setEditing(l)}>
                          Edit
                        </button>
                        <button
                          className="btn btn-sm btn-danger"
                          onClick={() =>
                            confirm(
                              `Delete "${l.subject_name}" (${DAY_NAMES[l.day]} ${l.start_time})?` +
                                (l.classroom ? ' Its classroom allocation will be cancelled.' : ''),
                            ) && remove.mutate(l)
                          }
                        >
                          Delete
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
      {editing !== undefined && <LectureForm lecture={editing} onClose={() => setEditing(undefined)} />}
    </div>
  )
}
